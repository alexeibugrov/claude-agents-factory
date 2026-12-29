---
case_id: AI-03C
project_type: client_project
stage: implemented
client: a German company
role: AI solution architect
provider: AWS
matches: [accounts payable automation, invoice OCR, purchase order matching, two-way matching, duplicate detection, Amazon Textract, DynamoDB, AWS Lambda, Step Functions]
writer_use: "I designed and implemented an AWS invoice workflow that compares each line with a purchase order and flags duplicate invoices before ERP export. Reviewers see both unit prices and the difference."
writer_limits: "Delivered for a German company under confidentiality: never name it or describe it beyond 'a German company'. The names, dates, amounts and scenarios in this case study are anonymized examples, not the client's data. No outcome metrics are recorded: never state results, volumes, savings or percentages. It is two-way matching (invoice against purchase order): never claim three-way matching or automated payments."
---

# Invoice Processing and Purchase Order Matching on AWS

Implemented by Aleksei Bugrov for a German company

A supplier invoices 100 units at €14 each. The purchase order says €12. The invoice adds up correctly, but the buyer would pay €200 more than agreed.

I designed and implemented a two-way matching workflow that shows accounts payable the disputed line beside the original invoice and purchase order. It also catches repeat submissions before they reach the accounting system.

![Invoice Processing and Purchase Order Matching on AWS](diagram.png)

## How it works

1. **Read the invoice.** Amazon SES receives the email. Amazon S3 retains the original. AWS Step Functions coordinates extraction with Amazon Textract. Missing identifiers and uncertain fields go to a reviewer.
2. **Check for duplicates.** After supplier lookup, a conditional DynamoDB write reserves the buyer, supplier and normalized invoice number together. A repeated key links to the existing record for review and blocks another export.
3. **Reconcile the lines.** Lambda checks the ERP order, currency, quantities and unit prices. A mismatch puts the invoice on hold. An accountant must approve the draft before ERP export. Payment stays outside this workflow.

**Acceptance tests.** Compare two versions of a single-line order before tax. Expect the €1,200 invoice to reach draft review and the €1,400 version to show a €200 discrepancy. Use separate invoice IDs for those tests. Resubmit the first invoice and verify that no second draft appears.

<details>
<summary>Architecture in Mermaid</summary>

```mermaid
flowchart TB
    Input["SES and S3"] --> Read["Textract · invoice fields and rows"]
    Read --> Valid{"Required fields verified?"}
    Valid -->|No| Hold["Accounting review and hold"]
    Valid -->|Yes| Key{"DynamoDB · new invoice key?"}
    Key -->|No| Duplicate["Show prior record and block export"]
    Key -->|Yes| Compare{"Lambda · matches order?"}
    PO["ERP purchase order"] --> Compare
    Compare -->|No| Hold
    Compare -->|Yes| Draft["Draft for accountant review"]
    Draft -->|Approved| Export["ERP export"]
```

</details>

[Editable diagram](diagram.svg) · [AWS procurement architecture](https://docs.aws.amazon.com/wellarchitected/latest/supply-chain-lens/procurement-automation.html) · [Invoice extraction](https://docs.aws.amazon.com/textract/latest/dg/invoices-receipts.html) · [Conditional writes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.ConditionExpressions.html) · [Human approval](https://docs.aws.amazon.com/step-functions/latest/dg/tutorial-human-approval.html)
