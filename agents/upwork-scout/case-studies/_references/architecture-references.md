# Upwork · Architecture references

Aleksei Bugrov  ·  23 December 2026  ·  8 portfolio cases

Each entry starts with the closest official example or review framework. The notes identify the part worth reusing in a short case study. Vendor examples describe design options. Only the individual case record establishes Aleksei’s work, delivery stage and results.

## AI-01 · AI architecture assessment for a B2B SaaS product

- [AWS Well-Architected · Generative AI Lens](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/generative-ai-lens.html) — Review one request from input to model output. Pick three risks that would change the launch decision.
- [AWS · Multi-tenant generative AI platform](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/multi-tenant-generative-ai-platform-scenario.html) — Trace how tenant identity reaches shared resources. Use the same SaaS scenario as AI-04.
- [Azure Well-Architected · AI workload assessment](https://learn.microsoft.com/en-us/azure/well-architected/ai/assessment) — Structure the review around findings, recommended changes and priorities. The case needs one annotated diagram and a short decision summary.

## AI-02 · AI knowledge base for small businesses on AWS

- [AWS · Cost-effective RAG with Bedrock Knowledge Bases and S3 Vectors](https://aws.amazon.com/blogs/machine-learning/building-cost-effective-rag-applications-with-amazon-bedrock-knowledge-bases-and-amazon-s3-vectors/) — Closest match for the indexing and retrieval design. Use the current service guide below for implementation details.
- [Amazon S3 · S3 Vectors with Bedrock Knowledge Bases](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors-bedrock-kb.html) — Distinguish the document bucket from the vector index. Check permissions and vector store limits.
- [AWS · Contextual chatbot with Bedrock Knowledge Bases](https://aws.amazon.com/blogs/machine-learning/build-a-contextual-chatbot-application-using-amazon-bedrock-knowledge-bases/) — Borrow the question and answer flow. The first demo only needs single questions.
- [Amazon Bedrock · Sync a data source](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-data-source-sync-ingest.html) — Show how to publish a policy change with an explicit incremental sync.
- [Amazon Bedrock · Retrieve and generate](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-how-retrieval.html) — Connect the answer to retrieved passages and source references.
- [Amazon API Gateway · JWT authorizers](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-jwt-authorizer.html) — Validate the staff access token and require the appropriate scope on the question route.

## AI-03 · AI workflow automation with Claude

- [AWS · Prompt chaining with human review](https://aws.amazon.com/blogs/machine-learning/building-generative-ai-prompt-chaining-workflows-with-human-in-the-loop/) — Separate classification, drafting and review. For Scout, draw the actual PostgreSQL and Telegram workflow and label any future steps.
- [AWS · Human review for critical decisions](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentsec04-bp02.html) — Show who approves the draft and what happens if the reviewer rejects it. Keep the final send manual.

## AI-04 · Customer support agent inside a SaaS product

- [AWS · Customer service bot with Bedrock Agents](https://aws.amazon.com/blogs/machine-learning/build-a-foundation-model-fm-powered-customer-service-bot-with-amazon-bedrock-agents/) — Use the separation between a read operation and a transaction. Adapt the shopping example to subscription lookup and support ticket creation.
- [Amazon Bedrock · User confirmation before an action](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-userconfirmation.html) — Ask for confirmation before submitting a ticket. The backend still checks tenant ownership.
- [AWS · Multi-tenant generative AI platform](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/multi-tenant-generative-ai-platform-scenario.html) — Follow the authenticated tenant through the API. Keep tenant-specific records outside AI-02’s shared collection.

## AI-05 · Microsoft 365 Copilot and MCP

- [Microsoft Copilot Studio · Solution architecture](https://learn.microsoft.com/en-us/microsoft-copilot-studio/guidance/architecture-overview) — Draw the user channel, agent, knowledge sources and connected systems for the existing project.
- [Microsoft Copilot Studio · Model Context Protocol](https://learn.microsoft.com/en-us/microsoft-copilot-studio/agent-extend-action-mcp) — Show the boundary between the agent and a tool server. Include only operations present in the project.

## DEV-01 · AWS app deployment with Docker and CI/CD

- [AWS Prescriptive Guidance · Dockerized web API on EC2](https://docs.aws.amazon.com/prescriptive-guidance/latest/patterns/run-an-asp-net-core-web-api-docker-container-on-an-amazon-ec2-linux-instance.html) — Reuse the image and Linux host deployment pattern. The sample application is ASP.NET Core.
- [AWS · GitHub Actions and CodeDeploy for EC2](https://aws.amazon.com/blogs/devops/integrating-with-github-actions-ci-cd-pipeline-to-deploy-a-web-app-to-amazon-ec2/) — Reuse the path from a commit to a deployment. This example deploys a Java artifact. In our proposed demo, deploy a versioned container image and show how to restore the previous version.

## DEV-02 · Azure hosting for containerized applications

- [Azure Architecture Center · Microservices on Container Apps](https://learn.microsoft.com/en-us/azure/architecture/example-scenario/serverless/microservices-with-container-apps) — Start with the public endpoint, internal service, registry and logs. Omit unrelated components from the first diagram.
- [Azure Container Apps · GitHub Actions](https://learn.microsoft.com/en-us/azure/container-apps/github-actions) — Follow a commit through image publication and creation of a revision.
- [Azure Container Apps · Blue-green deployment](https://learn.microsoft.com/en-us/azure/container-apps/blue-green-deployment) — Show a revision check and traffic switch. Include a way back to the previous revision.

## DEV-03 · Kubernetes platform with Terraform and GitOps

- [AWS · SaaS applications on Amazon EKS with GitOps](https://docs.aws.amazon.com/solutions/building-saas-applications-on-amazon-eks-using-gitops/) — Use the Terraform environment layout. This example also uses Flux and Argo Workflows.
- [AWS · Continuous deployment with EKS Blueprints and Argo CD](https://aws.amazon.com/blogs/containers/continuous-deployment-and-gitops-delivery-with-amazon-eks-blueprints-and-argocd/) — Use the Git-to-cluster reconciliation flow for the Argo CD variant. Keep it separate from a past migration unless the project used Argo CD.

## Additional references for Writer

| Case | Official source | Use |
| --- | --- | --- |
| AI-06 | [AWS · Automated code review](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/generative-ai-automated-code-review.html) | Review step in a development workflow |
| AI-07 | [Amazon Bedrock · RAG evaluation metrics](https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base-evaluation-metrics.html) | Evaluate retrieval separately from answer quality |
| AI-08 | [AWS · Claude Code at LEGIC](https://aws.amazon.com/blogs/alps/from-claude-code-to-company-wide-ai-how-legic-built-on-amazon-bedrock/) | Example of a team rollout, with no transfer of the vendor’s customer results |
| AI-09 | [Amazon Bedrock · Guardrails](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails.html) | Model input and output controls alongside application authorization |
| DEV-10 | [Azure Architecture Center · Single Windows VM](https://learn.microsoft.com/en-us/azure/architecture/reference-architectures/n-tier/windows-vm) | Single-host requests, disk and network layout |
| DEV-11 | [Azure Architecture Center · Basic web app](https://learn.microsoft.com/en-us/azure/architecture/web-apps/app-service/architectures/basic-web-app) | App Service and SQL for an existing web application |

## Diagram references

[AWS architecture icons and diagrams](https://aws.amazon.com/architecture/icons/) · [Azure architecture icons and diagrams](https://learn.microsoft.com/en-us/azure/architecture/icons/)

Use a consistent reading order, original layouts and a labeled cloud boundary. Keep each public case to a short description and one diagram.
