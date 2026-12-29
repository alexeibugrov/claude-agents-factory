---
case_id: AI-03A
project_type: client_project
stage: implemented
client: a German company
role: AI solution architect
provider: Azure
matches: [RFQ automation, intelligent document processing, OCR, PDF extraction, Excel, catalog matching, ERP integration, Azure OpenAI, Azure Functions, Azure Logic Apps]
writer_use: "I designed and implemented an Azure workflow for matching incoming RFQ lines to ERP products. It preserves the original row and leaves ambiguous items unpriced for sales review."
writer_limits: "Delivered for a German company under confidentiality: never name it or describe it beyond 'a German company'. The names, dates, amounts and scenarios in this case study are anonymized examples, not the client's data. No outcome metrics are recorded: never state results, volumes, savings or percentages."
---

# RFQ Document Processing and ERP Product Matching on Azure

Implemented by Aleksei Bugrov for a German company

A distributor receives a request for quotation (RFQ) with three lines. One lists an exact part number. Another uses a familiar nickname. The last just says “blue hose.” Two sizes fit, and quoting the wrong one could cost the sale.

I designed and implemented a workflow that gives sales a draft quote and a short list of questions for the customer. Each suggested product links back to the original request.

![RFQ Document Processing and ERP Product Matching on Azure](diagram.png)

## How it works

1. **Read the request.** Azure Logic Apps saves email attachments in Blob Storage. Azure AI Document Intelligence reads PDFs and scans. A separate spreadsheet parser reads Excel cells. Each row retains its page or cell reference.
2. **Match products.** Azure OpenAI structures the description, quantity, unit and size. Azure Functions checks exact part numbers and approved aliases against the ERP catalog. Missing attributes or conflicting matches go to sales.
3. **Prepare the quote.** The ERP supplies price and stock for confirmed items. Sales can review the original row beside the proposed product, ask for clarification and approve the completed quote.

**Acceptance tests.** Use three synthetic lines. Expect BR-204 to match directly, “blue hose 12 mm” to resolve to H-12B through an approved alias, and “blue hose” to stay unpriced until the customer confirms the size.

<details>
<summary>Architecture in Mermaid</summary>

```mermaid
flowchart TB
    Mail["RFQ inbox and Logic Apps"] --> Files["Blob Storage"]
    Files -->|PDF or scan| OCR["Document Intelligence"]
    Files -->|XLSX| Excel["Spreadsheet parser"]
    OCR --> Rows["Azure OpenAI · structured rows"]
    Excel --> Rows
    Rows --> Match{"Azure Functions · one verified match?"}
    Catalog["ERP catalog"] --> Match
    Match -->|No| Review["Sales clarifies item"]
    Review --> Match
    Match -->|Yes| Price["ERP price and availability"]
    Price --> Draft["Quote draft for sales approval"]
```

</details>

[Editable diagram](diagram.svg) · [Azure Architecture Center](https://learn.microsoft.com/en-us/azure/architecture/ai-ml/idea/multi-modal-content-processing) · [Document layout](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/prebuilt/layout?view=doc-intel-4.0.0) · [Structured outputs](https://learn.microsoft.com/en-us/azure/ai-services/openai/how-to/structured-outputs) · [Sales quote workflow](https://learn.microsoft.com/en-us/dynamics365/business-central/sales-order-agent)
