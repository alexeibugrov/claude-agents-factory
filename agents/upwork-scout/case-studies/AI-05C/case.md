---
case_id: AI-05C
project_type: client_project
stage: implemented
client: a German company
role: AI solution architect
provider: Microsoft 365
matches:
- Microsoft 365
- Microsoft Teams
- sales automation
- meeting follow-up
- Dynamics 365 Sales
- CRM integration
- Dataverse
- Copilot Studio
- SharePoint
- Power Automate
- Word templates
- client briefings
writer_use: "I designed and implemented a Teams workflow that turns sales meeting notes into field-level Dynamics 365 suggestions and a separate customer brief. The seller can record a pricing request while leaving tentative dates and confidential discount limits out of the update."
writer_limits: "Delivered for a German company under confidentiality: never name it or describe it beyond 'a German company'. The names, dates, amounts and scenarios in this case study are anonymized examples, not the client's data. No outcome metrics are recorded: never state results, volumes, savings or percentages. The seller reviews every CRM change and message: never claim autonomous updates or sent messages."
---

# AI Sales & CRM Productivity Agent

Implemented by Aleksei Bugrov for a German company · Microsoft 365

“Please price 25 seats. June 1 might work.” The customer has requested a quote and floated a possible start date. Moving the opportunity’s close date would turn a suggestion into a forecast.

I designed and implemented a Teams agent that shows the seller exactly what would change in Dynamics 365 Sales. It also prepares a customer-specific Word brief and follow-up email for separate review.

![AI Sales & CRM Productivity Agent](diagram.png)

## How it works

1. **Match the meeting to the deal.** The seller selects the Teams meeting and opportunity. Copilot Studio checks the account against the meeting notes and the approved SharePoint proposal. A mismatch pauses the workflow until the seller resolves it.
2. **Review each CRM change.** The agent shows the current value, proposed value and supporting quote. The seller can set the custom “Requested seats” field to 25 and leave the close date unchanged. Power Automate rechecks access and the current record before updating only selected fields in Dataverse.
3. **Prepare the client brief.** A separate step fills a Word template and drafts an email using only approved facts for this customer. The internal discount ceiling stays outside the drafting step. The seller reviews the documents and sends them manually.

> **Client brief** · You requested pricing for 25 seats. June 1 is a possible start date. Please confirm whether it works for your team.

**Acceptance tests.** Use two accounts with similar names. Select the wrong proposal and verify that no draft or update proceeds. Correct the match, cancel once, then approve only the seat count. Check that the close date is unchanged and neither draft contains private pricing or another account’s details.

<details>
<summary>Architecture in Mermaid</summary>

```mermaid
flowchart TB
    Notes["Teams meeting notes"] --> Match{"Same customer and opportunity?"}
    Proposal["SharePoint proposal"] --> Match
    CRM["Dynamics 365 Sales"] --> Match
    Match -->|No or unclear| Stop["Resolve mismatch"]
    Match -->|Yes| Facts["Copilot Studio extracts supported facts"]
    Facts --> Fields["Seller reviews field changes"]
    Fields -->|Approved fields| Write["Power Automate checks access and record"]
    Write -->|Still current| Save["Update selected Dataverse fields"]
    Write -->|Changed| Fields
    Facts --> Filter["Approved client facts only"]
    Filter --> Word["Word brief"]
    Filter --> Email["Email draft"]
    Word --> Review["Seller reviews before sending"]
    Email --> Review
```

</details>

[Editable diagram](diagram.svg) · [Meeting notes in CRM](https://learn.microsoft.com/en-us/microsoft-sales-copilot/save-ai-notes-crm) · [Dataverse updates](https://learn.microsoft.com/en-us/power-automate/dataverse/update) · [Word templates](https://learn.microsoft.com/en-us/connectors/wordonlinebusiness/) · [User credentials](https://learn.microsoft.com/en-us/microsoft-copilot-studio/configure-no-maker-authentication)
