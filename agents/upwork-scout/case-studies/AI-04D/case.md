---
case_id: AI-04D
project_type: client_project
stage: implemented
client: a German company
role: AI solution architect
provider: Azure
matches:
- in-app technical support
- SaaS troubleshooting
- Salesforce integration
- OAuth
- support escalation
- RAG
- Azure AI Search
- Azure OpenAI
- Azure Functions
- customer self-service
writer_use: "I designed and implemented an in-app support agent that combines connector diagnostics with product documentation. It guides authorized admins through a Salesforce reconnect and prepares a redacted ticket if the next sync fails."
writer_limits: "Delivered for a German company under confidentiality: never name it or describe it beyond 'a German company'. The names, dates, amounts and scenarios in this case study are anonymized examples, not the client's data. No outcome metrics are recorded: never state results, volumes, savings or percentages. The model never has direct access to credentials."
---

# In-App AI Technical Support Agent

Implemented by Aleksei Bugrov for a German company · Azure

“Why did Salesforce stop syncing overnight?” A customer needs to know what failed, whether they can fix it and what to send support if the problem persists.

I designed and implemented an assistant on the integrations page that checks the selected connection and explains the next step for the user’s role. It preserves the troubleshooting history for a support handoff.

![In-App AI Technical Support Agent](diagram.png)

## How it works

1. **Check the connection.** Azure Functions verifies access to the workspace and connector. It reads the last successful sync, recent errors and authorization status. Only approved diagnostic fields reach the assistant. Credentials and raw logs stay in the application.
2. **Guide the user.** Azure AI Search retrieves the relevant product guide. Azure OpenAI explains the verified error and cites the guide. If the connector requires reauthorization, an admin can open the app’s existing Salesforce sign-in flow. Other users can request help from their workspace admin.
3. **Verify or escalate.** The app checks the next sync result. If it still fails, the user reviews a ticket containing the error code, timestamps and steps tried. The support API creates the ticket only after confirmation and returns its reference.

**Acceptance tests.** Simulate a revoked connection and a temporary service outage. Offer reconnection only for the authorization failure. Test admin and member views, then inspect the escalation preview for sensitive data and verify that a canceled ticket is never submitted.

<details>
<summary>Architecture in Mermaid</summary>

```mermaid
flowchart TB
    Page["Integration page"] --> Auth["Azure Functions checks access"]
    Auth --> Facts["Approved connector diagnostics"]
    Facts --> Search["Azure AI Search retrieves the guide"]
    Search --> Model["Azure OpenAI explains the evidence"]
    Facts --> Model
    Model --> Next{"Reauthorization required?"}
    Next -->|Admin| Login["Application sign-in flow"]
    Next -->|Member| Request["Request admin help"]
    Next -->|No or unclear| Help["Review next diagnostic step"]
    Login --> Sync{"Sync restored?"}
    Sync -->|Yes| Done["Show verified recovery"]
    Sync -->|No| Preview["Preview redacted ticket"]
    Help -->|Unresolved| Preview
    Preview -->|User confirms| API["Support API returns ticket ID"]
```

</details>

[Editable diagram](diagram.svg) · [Azure tenant isolation](https://learn.microsoft.com/en-us/azure/architecture/guide/multitenant/considerations/agentic-systems) · [Azure AI Search retrieval](https://learn.microsoft.com/en-us/azure/search/retrieval-augmented-generation-overview) · [Human approval](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/add-human-in-the-loop)
