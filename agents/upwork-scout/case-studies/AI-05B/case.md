---
case_id: AI-05B
project_type: client_project
stage: implemented
client: a German company
role: AI solution architect
provider: Microsoft 365
matches:
- Microsoft 365
- AI project management
- weekly status reports
- Microsoft Teams
- Azure DevOps
- Azure Boards
- MCP
- SharePoint
- Copilot Studio
- Power Automate
- client reporting
- work item automation
writer_use: "I designed and implemented a Teams reporting agent that compares approved SharePoint milestones with live Azure Boards work items. It links each delay to evidence, drafts a client update and asks the manager to approve a specific follow-up task."
writer_limits: "Delivered for a German company under confidentiality: never name it or describe it beyond 'a German company'. The names, dates, amounts and scenarios in this case study are anonymized examples, not the client's data. No outcome metrics are recorded: never state results, volumes, savings or percentages. The manager approves every update: never claim autonomous messaging."
---

# AI Project Management & Reporting Agent

Implemented by Aleksei Bugrov for a German company · Microsoft 365

On Friday, a delivery manager needs to report that payment integration testing missed Thursday’s milestone. The approved plan still shows Thursday. Azure Boards lists testing as blocked, and nobody has confirmed a revised date.

I designed and implemented a Teams agent that prepares an internal risk list and a separate client update. The manager can inspect the evidence, edit the wording and assign the next action without making a delivery promise.

![AI Project Management & Reporting Agent](diagram.png)

## How it works

1. **Compare the plan with live work.** The manager selects a project. Copilot Studio retrieves the approved milestone from SharePoint and reads Azure Boards item #482 through the Azure DevOps remote MCP server. The design restricts MCP to read tools under the manager’s delegated identity.
2. **Draft for each audience.** The internal report links the milestone and work item. A separate drafting step receives only facts cleared for the client. The draft stays unsent.
3. **Assign the follow-up.** The manager reviews the project, owner, due date and task “Confirm a revised testing date with QA.” On approval, Power Automate rechecks write access and uses the Azure DevOps connector to assign the task to Maya. It stores the work item ID against the approval so a replay returns the same ID.

> **Client draft** · Payment integration testing missed Thursday’s milestone. We’re confirming a revised date with QA and will share it once agreed.

**Acceptance tests.** Compare two test projects. Verify that a manager with access to only one sees no details from the other. Inspect the client draft for internal notes and invented dates. Replay the same approval and verify a single work item.

<details>
<summary>Architecture in Mermaid</summary>

```mermaid
flowchart TB
    Ask["Manager selects project in Teams"] --> Agent["Copilot Studio"]
    Agent --> Plan["SharePoint milestone plan"]
    Agent --> Board["Azure Boards via read-only MCP"]
    Plan --> Compare["Compare milestone and work item"]
    Board --> Compare
    Compare --> Risk["Internal risks and source links"]
    Compare --> Allowed["Client-cleared facts only"]
    Allowed --> Draft["Unsent client draft"]
    Risk --> Review{"Manager approves task?"}
    Review -->|No| Stop["No write"]
    Review -->|Yes| Flow["Power Automate checks access and approval ID"]
    Flow -->|New and authorized| Task["Create Azure Boards task"]
    Flow -->|Already created| Ref["Return work item ID"]
    Task --> Ref
```

</details>

[Editable diagram](diagram.svg) · [Azure DevOps remote MCP](https://learn.microsoft.com/en-us/azure/devops/mcp-server/remote-mcp-server) · [Work item connector](https://learn.microsoft.com/en-us/connectors/visualstudioteamservices/) · [User credentials](https://learn.microsoft.com/en-us/microsoft-copilot-studio/configure-no-maker-authentication) · [SharePoint permissions](https://learn.microsoft.com/en-us/microsoft-copilot-studio/knowledge-add-sharepoint)
