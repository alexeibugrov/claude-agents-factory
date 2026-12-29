---
case_id: DevOps-02
project_type: client_project
stage: implemented
client: a German company
role: Cloud & DevOps architect
provider: Azure
matches:
- Azure
- Azure Container Apps
- Azure Static Web Apps
- Azure DevOps
- Azure Repos
- Azure Pipelines
- ACR
- Docker
- CI/CD
- frontend hosting
- React
- REST API
- managed identity
- Key Vault
- PostgreSQL
- custom domain
- HTTPS
- revision rollback
- Azure Monitor
writer_use: "I designed and implemented an Azure hosting architecture for a static frontend and containerized API. Azure Pipelines builds and promotes release artifacts from a separate staging pair to production. Static Web Apps proxies API requests to Container Apps, and API revisions support controlled traffic shifts and rollback."
writer_limits: "Delivered for a German company under confidentiality: never name it or describe it beyond 'a German company'. The names, dates, amounts and scenarios in this case study are anonymized examples, not the client's data. No outcome metrics are recorded: never state results, volumes, savings or percentages. This design assumes HTTP APIs compatible with Static Web Apps linked backend limits."
---

# Azure Container Apps & Static Web Apps

Implemented by Aleksei Bugrov for a German company · Azure

A business has a working web portal with a static frontend and a Dockerized HTTP API. The team needs Azure hosting, a custom domain and SSL, and a reliable way to release both components.

I designed and implemented a platform using Azure Static Web Apps for the UI, Azure Container Apps for the API, and Azure DevOps for automated releases. The frontend calls the API through the same public hostname.

![Azure Container Apps & Static Web Apps](diagram.png)

## How it works

1. **Build and validate.** Azure Repos holds the frontend and API. Azure Pipelines tests both, saves the static build artifact and publishes a versioned Docker image to Azure Container Registry. A federated Azure Resource Manager service connection deploys the API. A protected, environment-specific Static Web Apps deployment token publishes the static artifact. Test the full application using separate staging Static Web Apps and Container Apps resources with isolated data.
2. **Serve the application.** Azure Static Web Apps Standard serves the frontend over HTTPS and forwards /api requests to its linked Container App. The API uses the linked authentication configuration, external HTTPS ingress reachable by Static Web Apps, application-level user authorization and managed identity for ACR and Key Vault. VNet integration allows private access to Azure Database for PostgreSQL, with automated backups. The linked API supports HTTP requests with a 45-second limit, so use this design for ordinary REST calls.
3. **Release and monitor.** After approval, Azure Pipelines deploys the previously tested API image as a new revision, validates readiness, shifts production traffic and publishes the compatible frontend artifact. Retain the prior API revision and static artifact. Shift traffic back for a regression and republish the previous frontend bundle if needed. Azure Monitor, Log Analytics, health probes and alerts make release behavior visible. Keep API and schema changes backward compatible during promotion.

**Acceptance tests.** Deploy a small React portal with an HTTP API to the staging pair. Promote the same artifacts, verify the custom domain and same-origin API request, and test that a direct unauthenticated API request is rejected. Simulate an API regression, restore traffic to the earlier revision and republish the previous static build. Confirm a staging edit does not alter production data.

<details>
<summary>Architecture in Mermaid</summary>

```mermaid
flowchart TB
    Repo["Azure Repos"] --> CI["Azure Pipelines"]
    CI --> Static["Versioned static artifact"]
    CI --> ACR["Azure Container Registry"]
    Static --> Stage["Separate staging pair"]
    ACR --> Stage
    Stage --> Gate{"Smoke tests and approval"}
    Gate -->|Pass| SWA["Production Static Web Apps"]
    Gate -->|Pass| ACA["Production Container Apps revisions"]
    User["Browser"] --> SWA
    SWA -->|Linked API proxy| ACA
    ACA --> DB["Private Azure PostgreSQL"]
    ACA --> Logs["Azure Monitor and Log Analytics"]
    ACA --> Rev["Previous revision retained"]
    SWA --> Artifact["Previous static artifact retained"]
```

</details>

[Editable diagram](diagram.svg) · [Linked Container Apps API](https://learn.microsoft.com/en-us/azure/static-web-apps/apis-container-apps) · [API integration constraints](https://learn.microsoft.com/en-us/azure/static-web-apps/apis-overview) · [Container Apps architecture best practices](https://learn.microsoft.com/en-us/azure/well-architected/service-guides/azure-container-apps) · [Azure Pipelines static site build](https://learn.microsoft.com/en-us/azure/static-web-apps/build-configuration) · [Container Apps pipeline task](https://learn.microsoft.com/en-gb/azure/devops/pipelines/tasks/reference/azure-container-apps-v1?view=azure-pipelines) · [Azure service connection federation](https://learn.microsoft.com/en-us/azure/devops/pipelines/library/connect-to-azure) · [Revision traffic and rollback](https://learn.microsoft.com/en-us/azure/container-apps/blue-green-deployment)
