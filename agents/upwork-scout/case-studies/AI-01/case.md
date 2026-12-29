---
case_id: AI-01
project_type: architecture_assessment
stage: delivered
client: a German company
role: AI solution architect
provider: AWS
matches: [AI architecture review, fractional CTO, B2B SaaS, AI agent integration, production readiness, tenant isolation, tool calling, human approval, idempotency, Amazon Bedrock]
writer_use: "In an architecture review of a B2B SaaS support agent, I traced how a chat message could create a ticket in the wrong workspace or trigger a duplicate. I proposed a draft-first rollout with three release checks."
writer_limits: "Delivered for a German company under confidentiality: never name it or describe it beyond 'a German company'. The names, dates, amounts and scenarios in this case study are anonymized examples, not the client's data. No outcome metrics are recorded: never state results, volumes, savings or percentages."
---

# AI Architecture Assessment for a B2B SaaS Support Agent

Architecture assessment by Aleksei Bugrov for a German company · AWS

“Can you help me with a failed export?” In the client's prototype, a support agent can interpret that question as permission to open a ticket. It also picks the customer workspace, and a network timeout can turn one request into two tickets.

**Launch recommendation.** Pilot ticket drafting first. Keep submission disabled until the application can enforce workspace access, confirm the exact draft and handle retries safely.

![Prototype and proposed AWS architecture for creating support tickets](diagram.png)

## Three findings that change the launch decision

| Risk | Recommended change | Release check |
| --- | --- | --- |
| A ticket lands in another customer’s workspace. | Derive the workspace from the authenticated session. Recheck membership and write permission at submission. | As a user of workspace A, request a ticket in B. Verify B receives no ticket. |
| A request for help triggers an unwanted action. | Use Amazon Bedrock Agents’ return of control to send a draft to the app. Bind approval to the user, workspace and exact draft version. | Edit the draft after approval. Verify the app requires fresh confirmation before writing. |
| A lost response creates duplicate work. | Give each approved request a stable ID. Lambda writes to DynamoDB only if the workspace and request key is new. | Drop the first response after a successful write. Retry and verify one record and the same ticket ID. |

**Rollout.** After all three checks pass, enable submission for one pilot workspace. Track confirmed requests, created ticket IDs and rejected writes. Keep a switch to return to draft-only mode.

<details>
<summary>Architecture in Mermaid</summary>

```mermaid
flowchart TB
    subgraph Prototype["Client prototype"]
        User["Chat message"] --> Agent["Bedrock agent selects workspace"]
        Agent --> Function["Lambda trusts supplied ID"]
        Function --> Store["DynamoDB creates a new ticket per call"]
    end
    subgraph Proposed["Recommended design"]
        App["Backend verifies session and workspace"] --> Draft["Bedrock agent returns draft"]
        Draft --> Review{"User approves this version?"}
        Review -->|No| Stop["Keep draft"]
        Review -->|Yes| API["Ticket API rechecks access and approval"]
        API --> Write{"Conditional write in DynamoDB"}
        Write -->|New request| New["Return new ticket ID"]
        Write -->|Matching retry| Same["Return original ticket ID"]
    end
```

</details>

[Editable diagram](diagram.svg) · [AWS multi-tenant design](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/multi-tenant-generative-ai-platform-scenario.html) · [Bedrock return of control](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-returncontrol.html) · [Safe retries](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/) · [DynamoDB conditional writes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.ConditionExpressions.html)
