---
case_id: AI-03B
project_type: client_project
stage: implemented
client: a German company
role: AI solution architect
provider: AWS
matches: [email automation, customer support, inbox triage, AI response drafting, human approval, Claude, Amazon Bedrock, RAG, Amazon SES, Step Functions]
writer_use: "I designed and implemented a Claude workflow for a shared support inbox. It drafts policy answers with references, asks for missing order details and routes complaints to a supervisor with a summary."
writer_limits: "Delivered for a German company under confidentiality: never name it or describe it beyond 'a German company'. The names, dates, amounts and scenarios in this case study are anonymized examples, not the client's data. No outcome metrics are recorded: never state results, volumes, savings or percentages. Replies go out only after staff approval: never claim automatic sending."
---

# Email Triage and Response Automation with Claude on AWS

Implemented by Aleksei Bugrov for a German company

“How do I return a part?” and “This is my third complaint” can arrive in the same inbox. The first needs a policy answer. The second needs someone to take ownership.

I designed and implemented a shared inbox workflow that gives the reviewer a sourced draft, a clarifying question or a summary for escalation. A staff member decides what goes out.

![Email Triage and Response Automation with Claude on AWS](diagram.png)

## How it works

1. **Triage incoming mail.** Amazon SES receives the message and S3 stores it with its thread headers. Claude on Amazon Bedrock suggests a topic, urgency and missing details. Lambda applies routing rules.
2. **Prepare the handoff.** Routine questions use approved passages from Bedrock Knowledge Bases. A missing order number prompts a request for that detail. Complaints, unclear intent and unsupported answers go to a specialist without a customer-facing draft.
3. **Review and send.** AWS Step Functions waits for approval. A separate sender can submit only the approved version via SES. An edit or a new message in the thread invalidates the approval.

**Acceptance tests.** Use three synthetic emails. Check for a policy citation, a request for the missing order number and a complaint summary with no draft. Edit an approved reply and verify that sending stays blocked until a reviewer approves it again.

<details>
<summary>Architecture in Mermaid</summary>

```mermaid
flowchart TB
    Mail["SES and S3"] --> Classify["Claude · topic and urgency"]
    Classify --> Route{"Lambda · routing rules"}
    Route -->|Policy question| KB{"Approved source found?"}
    KB -->|Yes| Draft["Draft with source"]
    KB -->|No| Specialist["Specialist review without draft"]
    Route -->|Complaint or unclear| Specialist
    Route -->|Missing detail| Ask["Draft a clarification"]
    Draft --> Review["Staff review"]
    Ask --> Review
    Review -->|Approved current version| Sender["Send via SES"]
    Review -->|Edited| Review
```

</details>

[Editable diagram](diagram.svg) · [AWS complaint management](https://docs.aws.amazon.com/solutions/agentic-complaint-management-on-aws/) · [Email pipeline](https://aws.amazon.com/blogs/messaging-and-targeting/build-an-ai-email-pipeline-with-amazon-bedrock-and-ses-mail-manager/) · [Bedrock retrieval](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-how-retrieval.html) · [Human approval](https://docs.aws.amazon.com/step-functions/latest/dg/tutorial-human-approval.html)
