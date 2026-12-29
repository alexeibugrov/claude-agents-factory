---
case_id: AI-02
project_type: client_project
stage: implemented
client: a German company
role: AI solution architect
provider: AWS
matches: [SMB knowledge base, RAG, internal document search, support assistant, Amazon Bedrock, S3 Vectors]
writer_use: "I designed and implemented a retrieval-augmented generation (RAG) assistant that pairs a short answer with the relevant passage and document name."
writer_limits: "Delivered for a German company under confidentiality: never name it or describe it beyond 'a German company'. The names, dates, amounts and scenarios in this case study are anonymized examples, not the client's data. No outcome metrics are recorded: never state results, volumes, savings or percentages. The assistant has no document-level permissions or tenant isolation."
---

# AI Knowledge Base for Small Businesses on AWS

Implemented by Aleksei Bugrov for a German company

“Can we accept a return if the customer opened the box?” A support agent at a small online store needs the exact policy wording before replying. I designed and implemented a retrieval-augmented generation (RAG) assistant that pairs a short answer with the relevant passage and document name.

![Publishing policies and asking questions through Amazon Bedrock Knowledge Bases](diagram.png)

## How it works

1. **Publish a policy.** The owner uploads approved documents to Amazon S3 and starts a sync. Amazon Bedrock Knowledge Bases splits changed files into passages, generates embeddings and indexes them in Amazon S3 Vectors.
2. **Ask a question.** A staff member signs in with Amazon Cognito. API Gateway validates the access token. AWS Lambda calls `RetrieveAndGenerate` so Bedrock can retrieve passages and generate an answer with Claude.
3. **Check the source.** Lambda returns the answer with the cited excerpt and file name. If the response lacks a usable source reference, the app displays “No source found” and directs the agent to the policy owner.

**Design choice.** S3 Vectors suits occasional lookups without a dedicated search cluster. One team shares access to the full collection. Restricted HR files and customer records stay outside it.

**Acceptance test.** Change the return policy, sync it and verify that the answer cites the updated clause. Then ask about an undocumented exception and check the fallback.

<details>
<summary>Text version of the architecture</summary>

```mermaid
flowchart TB
    Owner["Policy owner"] -->|Upload| S3["Amazon S3"]
    S3 -->|Manual sync| Ingest["Bedrock Knowledge Bases · Ingestion"]
    Ingest -->|Index passages| Vectors["Amazon S3 Vectors"]
    Staff["Support agent"] -->|Sign in| Cognito["Amazon Cognito"]
    Cognito -->|Access token| App["Internal web app"]
    App -->|Question and token| API["API Gateway · JWT validation"]
    API --> Lambda["Lambda · Request and citation check"]
    Lambda -->|RetrieveAndGenerate| KB["Bedrock Knowledge Bases · Claude"]
    KB <-->|Search and matches| Vectors
    KB -->|Response and references| Lambda
    Lambda -->|Answer or fallback| API
    API -->|Display result| App
```

</details>

[AWS storage design](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors-bedrock-kb.html) · [Retrieval and citations](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-how-retrieval.html) · [Editable diagram](diagram.svg)
