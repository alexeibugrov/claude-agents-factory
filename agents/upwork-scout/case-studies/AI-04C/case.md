---
case_id: AI-04C
project_type: client_project
stage: implemented
client: a German company
role: AI and cloud solution architect
provider: AWS
matches:
- Agentic DevOps
- SRE
- observability
- incident investigation
- root cause analysis
- AWS
- Claude
- Amazon Bedrock
- CloudWatch Logs Insights
- AWS X-Ray
- canary deployments
- rollback planning
writer_use: "I designed and implemented a read-only incident agent that compares canary and stable error rates against traces and release history. It proposes a mitigation with evidence and leaves production changes to the engineer-approved release pipeline."
writer_limits: "Delivered for a German company under confidentiality: never name it or describe it beyond 'a German company'. The names, dates, amounts and scenarios in this case study are anonymized examples, not the client's data. No outcome metrics are recorded: never state results, volumes, savings or percentages. The agent is read-only: never claim autonomous remediation or a rollback executed by the agent."
---

# AI-Powered Incident Investigation & Remediation

Implemented by Aleksei Bugrov for a German company · AWS

The payments API starts returning HTTP 500 errors two minutes after a release. The on-call engineer needs to decide whether to shift traffic back or investigate a shared dependency.

I designed and implemented an agent that builds a timeline inside the incident dashboard. It shows the evidence for each explanation and drafts a mitigation plan for the engineer to review.

![AI-Powered Incident Investigation & Remediation](diagram.png)

## How it works

1. **Compare versions.** A CloudWatch alarm starts a read-only investigation. Tools collect release events, version-specific metrics, CloudWatch Logs Insights results and AWS X-Ray traces for the same service, region and time window.
2. **Test the hypothesis.** In an anonymized example incident, the new version handles 10% of traffic. Its error rate is 6.2% versus 0.2% for the stable version. Claude on Amazon Bedrock links failing traces to database waits. This supports a canary-specific problem. The underlying cause still needs verification.
3. **Review and recover.** The agent proposes restoring traffic to the stable version. An engineer verifies capacity and compatibility, then approves or declines the plan. Only the release pipeline can change traffic. The engineer checks error rate and latency against the pre-release baseline before closing the incident.

**Acceptance tests.** Replay two synthetic incidents. When only the canary degrades, expect a traffic-shift proposal. When both versions fail equally, investigate shared dependencies first. Verify that declining the proposal leaves traffic untouched.

<details>
<summary>Architecture in Mermaid</summary>

```mermaid
flowchart TB
    Alert["CloudWatch alarm"] --> Scope["Read-only investigation"]
    Scope --> Metrics["Version metrics and logs"]
    Scope --> Trace["AWS X-Ray traces"]
    Scope --> Release["Deployment history"]
    Metrics --> Model["Claude on Amazon Bedrock"]
    Trace --> Model
    Release --> Model
    Model --> Evidence{"Failure isolated to canary?"}
    Evidence -->|Unclear| Investigate["Check shared dependencies"]
    Evidence -->|Likely| Review["Engineer reviews traffic shift"]
    Review -->|Decline| Investigate
    Review -->|Approve| Pipeline["Release pipeline"]
    Pipeline --> Verify["Check errors and latency"]
```

</details>

[Editable diagram](diagram.svg) · [AWS incident response example](https://aws.amazon.com/blogs/devops/leverage-agentic-ai-for-autonomous-incident-response-with-aws-devops-agent/) · [CloudWatch Logs Insights](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/AnalyzingLogData.html) · [AWS X-Ray](https://docs.aws.amazon.com/xray/latest/devguide/xray-concepts.html) · [Deployment configurations](https://docs.aws.amazon.com/codedeploy/latest/userguide/deployment-configurations.html)
