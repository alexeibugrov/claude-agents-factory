---
case_id: AI-04B
project_type: client_project
stage: implemented
client: a German company
role: AI solution architect
provider: Azure
matches:
- billing assistant
- subscription management
- self-service SaaS
- Stripe
- invoice comparison
- plan changes
- Azure Functions
- Azure OpenAI
- tool calling
- role-based access
writer_use: "I designed and implemented a billing agent that explains invoice differences from Stripe line items and previews a subscription change. The backend refreshes the quote and checks the owner’s permissions before applying the change."
writer_limits: "Delivered for a German company under confidentiality: never name it or describe it beyond 'a German company'. The names, dates, amounts and scenarios in this case study are anonymized examples, not the client's data. No outcome metrics are recorded: never state results, volumes, savings or percentages."
---

# AI Billing & Subscription Management Agent

Implemented by Aleksei Bugrov for a German company · Azure

“Why did my monthly bill go from €240 to €340?” A workspace owner wants to see what changed and whether another plan would suit the team.

I designed and implemented an assistant for the billing page that explains each difference using the customer’s invoices. The owner can compare a proposed plan with the current one before authorizing a change.

![AI Billing & Subscription Management Agent](diagram.png)

## How it works

1. **Compare the invoices.** Azure Functions maps the signed-in workspace to its Stripe customer and checks billing permissions. Backend code compares invoice lines in the same currency and reconciles the differences with the totals.
2. **Explain the increase.** Azure OpenAI requests the comparison through a tool. In this example, three extra seats add €60, API overage adds €25 and storage adds €15. Each amount links to its invoice line.
3. **Preview the change.** The app requests a Stripe preview for the selected plan, including timing and any prorated charges. The owner confirms the terms. The backend rechecks access and pricing, requests new approval if the terms changed and submits the approved update once.

**Acceptance tests.** Use Stripe test data. Reconcile all €100 of the increase, allow a billing viewer to read but not change the plan, and block an update when the quote changes after preview.

<details>
<summary>Architecture in Mermaid</summary>

```mermaid
flowchart TB
    UI["Billing page"] --> Auth["Azure Functions checks billing access"]
    Auth --> Model["Azure OpenAI selects a tool"]
    Model --> Backend["Backend validates the request"]
    Backend -->|Compare| Lines["Stripe invoices"]
    Lines --> Diff["Reconcile and explain line items"]
    Backend -->|Change plan| Preview["Stripe invoice preview"]
    Preview --> Review["Owner reviews plan, price and date"]
    Review -->|Confirm| Verify{"Owner authorized and terms current?"}
    Verify -->|Price changed| Preview
    Verify -->|Access denied| Stop["Block update"]
    Verify -->|Yes| Update["Submit Stripe update once"]
```

</details>

[Editable diagram](diagram.svg) · [Azure function calling](https://learn.microsoft.com/en-us/azure/ai-services/openai/how-to/function-calling) · [Stripe invoice preview](https://docs.stripe.com/api/invoices/create_preview) · [Subscription updates](https://docs.stripe.com/api/subscriptions/update)
