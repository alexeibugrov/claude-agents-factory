#!/bin/bash
set -euo pipefail  # Exit on error, undefined vars, and pipeline failures
IFS=$'\n\t'       # Stricter word splitting

# 0. Stop the inner dockerd (Docker-in-Docker) if it runs: the flush below wipes its iptables
# chains, so it is restarted at the end of this script, after the rules are in place.
if pgrep -x dockerd >/dev/null; then
    echo "Stopping inner dockerd..."
    pkill -x dockerd
    for _ in $(seq 1 30); do pgrep -x dockerd >/dev/null || break; sleep 1; done
fi

# 1. Extract Docker DNS info BEFORE any flushing
DOCKER_DNS_RULES=$(iptables-save -t nat | grep "127\.0\.0\.11" || true)

# Flush existing rules and delete existing ipsets
iptables -F
iptables -X
iptables -t nat -F
iptables -t nat -X
iptables -t mangle -F
iptables -t mangle -X
ipset destroy allowed-domains 2>/dev/null || true

# 2. Selectively restore ONLY internal Docker DNS resolution
if [ -n "$DOCKER_DNS_RULES" ]; then
    echo "Restoring Docker DNS rules..."
    iptables -t nat -N DOCKER_OUTPUT 2>/dev/null || true
    iptables -t nat -N DOCKER_POSTROUTING 2>/dev/null || true
    echo "$DOCKER_DNS_RULES" | xargs -L 1 iptables -t nat
else
    echo "No Docker DNS rules to restore"
fi

# First allow DNS and localhost before any restrictions
# Allow outbound DNS
iptables -A OUTPUT -p udp --dport 53 -j ACCEPT
# Allow inbound DNS responses
iptables -A INPUT -p udp --sport 53 -j ACCEPT
# Allow outbound SSH
iptables -A OUTPUT -p tcp --dport 22 -j ACCEPT
# Allow inbound SSH responses
iptables -A INPUT -p tcp --sport 22 -m state --state ESTABLISHED -j ACCEPT
# Allow localhost
iptables -A INPUT -i lo -j ACCEPT
iptables -A OUTPUT -o lo -j ACCEPT

# Create ipset with CIDR support
ipset create allowed-domains hash:net

# Fetch GitHub meta information and aggregate + add their IP ranges
echo "Fetching GitHub IP ranges..."
gh_ranges=$(curl -s https://api.github.com/meta)
if [ -z "$gh_ranges" ]; then
    echo "ERROR: Failed to fetch GitHub IP ranges"
    exit 1
fi

if ! echo "$gh_ranges" | jq -e '.web and .api and .git' >/dev/null; then
    echo "ERROR: GitHub API response missing required fields"
    exit 1
fi

echo "Processing GitHub IPs..."
while read -r cidr; do
    if [[ ! "$cidr" =~ ^[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}/[0-9]{1,2}$ ]]; then
        echo "ERROR: Invalid CIDR range from GitHub meta: $cidr"
        exit 1
    fi
    echo "Adding GitHub range $cidr"
    ipset add allowed-domains "$cidr" -exist
done < <(echo "$gh_ranges" | jq -r '(.web + .api + .git)[]' | aggregate -q)

# Resolve and add other allowed domains.
# Egress is default-deny: a new external system needs an explicit entry here, by design.
#   pypi.org / files.pythonhosted.org  — uv resolving each agent's dependencies (claude-agent-sdk & co).
#   ghcr.io / *.githubusercontent.com  — GHCR image pulls and the trivy vulnerability DB.
#   semgrep.dev                        — the semgrep rule registry.
#   apify.com / api.apify.com          — the upwork agent's Apify scraper (actor docs + run/dataset API).
#   registry-1.docker.io / auth.docker.io / production.cloudflare.docker.com /
#   production.cloudfront.docker.com   — Docker Hub pulls for the inner dockerd (agent base images);
#                                        layer blobs redirect to either CDN.
#   deb.debian.org                     — apt-get inside agent image builds.
#   www.vhsit.berlin.de                — the VHS course search the vhs-sprachtest-watcher side project scrapes.
#   chatgpt.com / auth.openai.com      — aws-exam-assessor OCR via LiteLLM's ChatGPT-subscription
#                                        provider (API + one-time device-code login).
#
# Every entry here is REQUIRED: an unresolvable name aborts container startup by design, so a typo
# or a dead host fails loudly instead of silently losing egress. That also means a host must not be
# listed unless the agent genuinely needs it — the runtime VM, for instance, is reached over SSH,
# and outbound :22 is already permitted above, so it needs no entry. Hosts reached by IP rather
# than by name go in the static-IP block further down.
for domain in \
    "registry.npmjs.org" \
    "api.anthropic.com" \
    "sentry.io" \
    "statsig.com" \
    "marketplace.visualstudio.com" \
    "vscode.blob.core.windows.net" \
    "update.code.visualstudio.com" \
    "pypi.org" \
    "files.pythonhosted.org" \
    "ghcr.io" \
    "pkg-containers.githubusercontent.com" \
    "semgrep.dev" \
    "apify.com" \
    "api.apify.com" \
    "registry-1.docker.io" \
    "auth.docker.io" \
    "production.cloudflare.docker.com" \
    "production.cloudfront.docker.com" \
    "deb.debian.org" \
    "www.vhsit.berlin.de" \
    "chatgpt.com" \
    "auth.openai.com"; do
    echo "Resolving $domain..."
    ips=$(dig +noall +answer A "$domain" | awk '$4 == "A" {print $5}')
    if [ -z "$ips" ]; then
        echo "ERROR: Failed to resolve $domain"
        exit 1
    fi

    while read -r ip; do
        if [[ ! "$ip" =~ ^[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}$ ]]; then
            echo "ERROR: Invalid IP from DNS for $domain: $ip"
            exit 1
        fi
        echo "Adding $ip for $domain"
        ipset add allowed-domains "$ip" -exist
    done < <(echo "$ips")
done

# GitHub Actions log storage — serves job logs via signed Azure Blob URLs.
# Subdomain rotates per run as productionresultssa<N>; resolve a span tolerantly
# (no error-on-miss, since not every N is provisioned at any given time).
echo "Resolving GitHub Actions log storage..."
for N in $(seq 0 30); do
    domain="productionresultssa${N}.blob.core.windows.net"
    ips=$(dig +noall +answer A "$domain" 2>/dev/null | awk '$4 == "A" {print $5}')
    if [ -z "$ips" ]; then
        continue
    fi
    while read -r ip; do
        if [[ ! "$ip" =~ ^[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}$ ]]; then
            continue
        fi
        echo "Adding $ip for $domain"
        ipset add allowed-domains "$ip" -exist
    done < <(echo "$ips")
done

# Telegram data-center ranges (MTProto) — required for the read-only Telegram MCP server
# (.mcp.json -> telegram). Telegram DCs are reached by IP, not a resolvable domain, and
# core.telegram.org (which publishes the list) is itself blocked here, so the published
# IPv4 CIDRs are pinned statically. Source: https://core.telegram.org/resources/cidr.txt
for cidr in \
    "91.105.192.0/23" \
    "91.108.4.0/22" \
    "91.108.8.0/22" \
    "91.108.12.0/22" \
    "91.108.16.0/22" \
    "91.108.20.0/22" \
    "91.108.56.0/22" \
    "95.161.64.0/20" \
    "149.154.160.0/20" \
    "185.76.151.0/24"; do
    echo "Adding Telegram range $cidr"
    ipset add allowed-domains "$cidr" -exist
done

# Static IP allowlist — hosts reached directly by IP rather than by a resolvable name.
# The runtime VM is here rather than in the resolve list above because its DNS name is dead;
# it is addressed by IP everywhere (ssh-manager servers.conf, the deploy workflow, the runbooks).
# Note SSH itself does not depend on this entry — outbound :22 is already permitted near the
# top of this script — but any other traffic to the VM does.
for ip in \
    "157.90.18.149"; do
  echo "Adding static IP $ip"
  ipset add allowed-domains "$ip" -exist
done

# Get host IP from default route
HOST_IP=$(ip route | grep default | cut -d" " -f3)
if [ -z "$HOST_IP" ]; then
    echo "ERROR: Failed to detect host IP"
    exit 1
fi

HOST_NETWORK=$(echo "$HOST_IP" | sed "s/\.[0-9]*$/.0\/24/")
echo "Host network detected as: $HOST_NETWORK"

# Set up remaining iptables rules
iptables -A INPUT -s "$HOST_NETWORK" -j ACCEPT
iptables -A OUTPUT -d "$HOST_NETWORK" -j ACCEPT

# Set default policies to DROP first
iptables -P INPUT DROP
iptables -P FORWARD DROP
iptables -P OUTPUT DROP

# First allow established connections for already approved traffic
iptables -A INPUT -m state --state ESTABLISHED,RELATED -j ACCEPT
iptables -A OUTPUT -m state --state ESTABLISHED,RELATED -j ACCEPT

# Then allow only specific outbound traffic to allowed domains
iptables -A OUTPUT -m set --match-set allowed-domains dst -j ACCEPT

# Explicitly REJECT all other outbound traffic for immediate feedback
iptables -A OUTPUT -j REJECT --reject-with icmp-admin-prohibited

# Inner containers are FORWARDed, not OUTPUT: repeat the allowlist in DOCKER-USER (Docker never rewrites it).
EXT_IF=$(ip route | awk '/^default/ {print $5; exit}')
iptables -N DOCKER-USER
iptables -A DOCKER-USER ! -o "$EXT_IF" -j RETURN
iptables -A DOCKER-USER -m state --state ESTABLISHED,RELATED -j RETURN
iptables -A DOCKER-USER -p udp --dport 53 -j RETURN
iptables -A DOCKER-USER -d "$HOST_NETWORK" -j RETURN
iptables -A DOCKER-USER -m set --match-set allowed-domains dst -j RETURN
iptables -A DOCKER-USER -j REJECT --reject-with icmp-admin-prohibited

echo "Firewall configuration complete"
echo "Verifying firewall rules..."
if curl --connect-timeout 5 https://example.com >/dev/null 2>&1; then
    echo "ERROR: Firewall verification failed - was able to reach https://example.com"
    exit 1
else
    echo "Firewall verification passed - unable to reach https://example.com as expected"
fi

# Verify GitHub API access
if ! curl --connect-timeout 5 https://api.github.com/zen >/dev/null 2>&1; then
    echo "ERROR: Firewall verification failed - unable to reach https://api.github.com"
    exit 1
else
    echo "Firewall verification passed - able to reach https://api.github.com as expected"
fi

# Start the inner dockerd now that the rules exist. A failure is reported but does not abort
# container start: everything except `docker` still works.
if command -v dockerd >/dev/null; then
    # cgroup v2 nesting as in docker:dind: free the root cgroup, or `docker run` fails in "threaded mode".
    if [ -f /sys/fs/cgroup/cgroup.controllers ]; then
        mkdir -p /sys/fs/cgroup/init
        while read -r pid; do
            echo "$pid" >/sys/fs/cgroup/init/cgroup.procs 2>/dev/null || true
        done </sys/fs/cgroup/cgroup.procs
        # A docker cgroup left threaded by an earlier dockerd cannot be converted back; drop it.
        rmdir /sys/fs/cgroup/docker 2>/dev/null || true
        sed -e 's/ / +/g' -e 's/^/+/' /sys/fs/cgroup/cgroup.controllers >/sys/fs/cgroup/cgroup.subtree_control ||
            echo "WARNING: could not enable cgroup controllers; docker run may fail"
    fi
    echo "Starting inner dockerd..."
    setsid nohup dockerd >/var/log/dockerd.log 2>&1 < /dev/null &
    for _ in $(seq 1 30); do docker info >/dev/null 2>&1 && break; sleep 1; done
    if ! docker info >/dev/null 2>&1; then
        echo "WARNING: inner dockerd did not start; see /var/log/dockerd.log"
    elif ! iptables -C DOCKER-USER -j REJECT --reject-with icmp-admin-prohibited 2>/dev/null; then
        echo "ERROR: dockerd removed the DOCKER-USER egress filter"
        exit 1
    else
        echo "Inner dockerd running; its containers are behind the same allowlist"
    fi
fi
