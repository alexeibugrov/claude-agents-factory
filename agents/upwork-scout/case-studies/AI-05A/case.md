---
case_id: AI-05A
project_type: client_project
stage: implemented
client: a German company
role: AI solution architect
provider: Microsoft 365
matches:
- Microsoft 365
- Microsoft Teams
- Copilot Studio
- employee self-service
- IT service desk
- SharePoint
- Microsoft Entra ID
- MCP
- software requests
- Power Automate
- approval workflows
writer_use: "I designed and implemented a Teams agent that checks an employee’s existing license before opening an IT request. It can point them to setup instructions or route a justified request to their manager."
writer_limits: "Delivered for a German company under confidentiality: never name it or describe it beyond 'a German company'. The names, dates, amounts and scenarios in this case study are anonymized examples, not the client's data. No outcome metrics are recorded: never state results, volumes, savings or percentages. Never claim automated license provisioning: requests go to the manager."
---

# Microsoft 365 AI Workspace & Employee Self-Service

Implemented by Aleksei Bugrov for a German company · Microsoft 365

“I need Visio to edit process diagrams before a client handover. Do I already have access?” The licensing policy lives in SharePoint, but only the IT catalog can tell the employee whether they already have a license.

I designed and implemented a Microsoft Teams agent that checks both sources in one conversation. Employees who already have access get setup instructions. Those who need a license can submit a request without retyping the business reason into a separate form.

![Microsoft 365 AI Workspace & Employee Self-Service](diagram.png)

## How it works

1. **Check the employee’s account.** Microsoft Entra ID identifies the caller. A Copilot Studio agent retrieves the policy from SharePoint and queries a read-only IT catalog tool through MCP. The tool restricts the lookup to the signed-in employee.
2. **Choose the next step.** For an assigned license, show the setup guide. For an eligible employee without a license, show the policy link and a draft justification. If the policy is unclear or the catalog is unavailable, offer a manual check and pause submission.
3. **Request approval.** The employee confirms the draft. Power Automate routes it to the manager. After approval, the workflow checks for an existing request or a newly assigned license before opening a ticket. It returns the ticket ID. IT controls the license grant.

> **Request preview** · Visio for the client project. I need to edit the process diagrams before handover. Send this to my manager for approval?

**Acceptance tests.** Use two test accounts. One receives a setup guide. The other requests Visio for a client project. Reject the first attempt, approve the next and replay the approval. Verify that only one ticket exists. Disconnect the catalog and check that the agent pauses.

<details>
<summary>Architecture in Mermaid</summary>

```mermaid
flowchart TB
    Ask["Employee in Teams"] --> Agent["Copilot Studio with Entra ID"]
    Agent --> Rules["SharePoint policy"]
    Agent --> Catalog["IT catalog via MCP"]
    Rules --> Check{"License and eligibility"}
    Catalog --> Check
    Check -->|Assigned| Guide["Setup guide"]
    Check -->|Unclear or ineligible| Hold["Explain and offer manual review"]
    Check -->|Eligible and unassigned| Preview["Employee reviews request"]
    Preview -->|Confirmed| Manager{"Manager approves?"}
    Manager -->|No| Stop["No ticket"]
    Manager -->|Yes| Flow["Power Automate rechecks license and tickets"]
    Flow -->|Still needed| Ticket["IT request ID"]
    Flow -->|Already covered| Status["Show current status"]
```

</details>

[Editable diagram](diagram.svg) · [IT self-service architecture](https://learn.microsoft.com/en-us/power-platform/architecture/reference-architectures/multilingual-it-self-service-agent) · [SharePoint permissions](https://learn.microsoft.com/en-us/microsoft-copilot-studio/knowledge-add-sharepoint) · [MCP integration](https://learn.microsoft.com/en-us/microsoft-copilot-studio/mcp-add-existing-server-to-agent) · [Teams approvals](https://learn.microsoft.com/en-us/power-automate/teams/native-approvals-in-teams)
