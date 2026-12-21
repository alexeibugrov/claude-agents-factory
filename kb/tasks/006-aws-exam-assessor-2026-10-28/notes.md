# Notes — queued updates

- CLAUDE.md / kb: the factory now hosts a *local-only* tool under `agents/` (no Dockerfile, CI
  caller, or deploy). Decide at finalize whether kb/conventions/agents.md needs a line for this
  shape.
- firewall: `chatgpt.com` + `auth.openai.com` added to init-firewall.sh; CLAUDE.md § Devcontainer
  allowlist summary should mention OpenAI/ChatGPT.
- `feat/upwork-agent` (unmerged) also edits init-firewall.sh's domain list → expect a merge
  conflict on whichever lands second.
