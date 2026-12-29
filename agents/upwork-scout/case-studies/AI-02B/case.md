---
case_id: AI-02B
project_type: client_project
stage: implemented
client: a German company
role: AI solution architect
provider: AWS
matches: [internal AI agents, company knowledge base, RAG, MCP, document ingestion, permission-aware search, SharePoint, Confluence, Amazon Bedrock, AgentCore Gateway]
writer_use: "I designed and implemented a shared knowledge base on AWS that lets internal AI agents search SharePoint and Confluence through one MCP tool using the signed-in employee’s permissions."
writer_limits: "Delivered for a German company under confidentiality: never name it or describe it beyond 'a German company'. The names, dates, amounts and scenarios in this case study are anonymized examples, not the client's data. No outcome metrics are recorded: never state results, volumes, savings or percentages."
---

# A Shared Knowledge Base for Internal AI Agents on AWS

Implemented by Aleksei Bugrov for a German company

A company’s policies, procedures, proposals and contracts are scattered across shared folders and wiki pages. Each new AI agent needs access to the same material, but employees have different permissions.

I designed and implemented a shared search service on AWS. Each agent can use one read-only MCP tool to retrieve relevant passages and link to the original documents. Teams update their files where they already work. Adding another agent requires no separate copy of the knowledge base.

![SharePoint and Confluence feed one managed knowledge base. Three internal agents use the same permission-aware search tool.](diagram.png)

## How it works

1. **Connect approved sources.** Content owners select SharePoint libraries and Confluence spaces. Scheduled syncs update documents, group memberships and access rules in Amazon Bedrock Managed Knowledge Base.
2. **Identify the employee.** AgentCore Gateway validates the employee’s token. A Lambda interceptor sets the search identity from the verified email claim and rejects requests without one. Only the gateway role can query the knowledge base.
3. **Return evidence.** The knowledge base filters results by document permissions and rechecks access with the source. Its `Retrieve` tool returns passages and references. The agent cites the original document or reports that it found no accessible source.

## One example · A new client signs

| Agent | Task | Source |
| --- | --- | --- |
| Sales | Summarize the agreed scope and exclusions | Signed proposal in SharePoint |
| Operations | Draft a kickoff checklist | Onboarding guide in Confluence |
| Finance | Check when the first invoice is due | Restricted billing addendum in SharePoint |

**Acceptance tests.** Ask the same agent “When is the first invoice due?” as a finance employee and a project lead. Only the finance account should receive the clause and its citation. Revoke its access, then repeat in a fresh session. Check the retrieved passages as well as the final answer.

<details>
<summary>Architecture in Mermaid</summary>

```mermaid
flowchart TB
    SP["SharePoint"] -->|Sync| KB["Amazon Bedrock Managed Knowledge Base"]
    CF["Confluence"] -->|Sync| KB
    Sales["Sales agent"] --> GW["AgentCore Gateway · MCP"]
    Ops["Operations agent"] --> GW
    Finance["Finance agent"] --> GW
    GW -->|Validated token| Auth["Lambda interceptor"]
    Auth -->|Verified user context| GW
    GW -->|Retrieve as employee| KB
    KB -->|Permitted passages and sources| GW
```

</details>

[Editable diagram](diagram.svg) · [AWS connector permissions](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-managed-acl.html) · [MCP retrieval](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-gateway-target.html) · [Verified user identity](https://aws.amazon.com/blogs/machine-learning/fine-grained-access-control-for-amazon-bedrock-managed-knowledge-base-tools/)
