---
case_id: AI-04A
project_type: client_project
stage: implemented
client: a German company
role: AI solution architect
provider: AWS
matches:
- embedded AI agent
- SaaS integration
- conversational analytics
- natural language reporting
- SQL reporting
- role-based access
- multi-tenancy
- Claude
- Amazon Bedrock
- tool calling
- API integration
- human approval
writer_use: "I designed and implemented an embedded Claude assistant that answers attendance questions through an existing SaaS API and previews reminder recipients. If someone replies before dispatch, the organizer reviews the updated list."
writer_limits: "Delivered for a German company under confidentiality: never name it or describe it beyond 'a German company'. The names, dates, amounts and scenarios in this case study are anonymized examples, not the client's data. No outcome metrics are recorded: never state results, volumes, savings or percentages. It uses predefined reporting queries: never claim unrestricted text-to-SQL."
---

# Embedded AI Agent for B2B SaaS

Implemented by Aleksei Bugrov for a German company · AWS

“How did attendance change last quarter? And who still needs a reminder for tomorrow?” An organizer can answer both questions from the event page without exporting a spreadsheet.

I designed and implemented a side panel that turns live attendance data into a short report and a draft reminder. The organizer sees the exact audience before sending.

![Embedded AI Agent for B2B SaaS](diagram.png)

## How it works

1. **Read the current page.** The SaaS backend verifies the organizer’s workspace, role and event access. Claude on Amazon Bedrock can request reports and draft reminders through a small set of application tools.
2. **Compare attendance.** The reporting API runs predefined SQL queries within the authorized workspace. In the example, 68 of 100 registrants attended in one quarter and 80 of 100 in the next. The report shows a 12 percentage point increase and links to the filtered records.
3. **Review the recipients.** Of 23 pending replies, five are contractors. The organizer previews 18 staff recipients. If one confirms before dispatch, the app pauses for approval of the remaining 17. The backend checks permission again and queues each approved reminder once.

**Acceptance tests.** Use two workspaces and a test mailbox. Verify that changing the event ID cannot expose another workspace, that a stale preview cannot send, and that replaying approval produces no duplicate reminders.

<details>
<summary>Architecture in Mermaid</summary>

```mermaid
flowchart TB
    UI["Event page"] --> Auth["Check workspace, role and event"]
    Auth --> Agent["Claude on Amazon Bedrock"]
    Agent --> Tools["Authorized application tools"]
    Tools -->|Report| Data["Scoped SQL queries"]
    Data --> View["Attendance report and records"]
    Tools -->|Reminders| Preview["Review message and recipients"]
    Preview -->|Approve| Check{"Access and list still valid?"}
    Check -->|Changed list| Preview
    Check -->|Access revoked| Stop["Block send"]
    Check -->|Yes| Send["Queue once per recipient"]
```

</details>

[Editable diagram](diagram.svg) · [AWS multi-tenant agent design](https://aws.amazon.com/blogs/machine-learning/building-multi-tenant-agents-with-amazon-bedrock-agentcore/) · [Bedrock return of control](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-returncontrol.html)
