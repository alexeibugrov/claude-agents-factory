---
case_id: DevOps-03
project_type: client_project
stage: implemented
client: a German company
role: Cloud & DevOps architect
provider: AWS
matches:
- AWS
- Amazon EKS
- Kubernetes
- Terraform
- Infrastructure as Code
- Helm
- Argo CD
- GitOps
- GitHub Actions
- Docker
- Amazon ECR
- platform engineering
- Kubernetes RBAC
- EKS Pod Identity
- Prometheus
- Grafana
- drift detection
- deployment automation
writer_use: "I designed and implemented an EKS platform that separates Terraform infrastructure changes from GitOps workload delivery. GitHub Actions builds images and proposes version changes to Helm values. Argo CD reconciles reviewed Git configuration into Kubernetes and supports a Git-based rollback."
writer_limits: "Delivered for a German company under confidentiality: never name it or describe it beyond 'a German company'. The names, dates, amounts and scenarios in this case study are anonymized examples, not the client's data. No outcome metrics are recorded: never state results, volumes, savings or percentages. It runs one cluster: never claim multi-cluster isolation."
---

# AWS EKS Infrastructure & Kubernetes GitOps

Implemented by Aleksei Bugrov for a German company · AWS

A SaaS team runs several containerized services. Cloud infrastructure changes are made manually, Kubernetes configurations drift, and releasing a second service requires copying deployment steps.

I designed and implemented an AWS EKS platform that gives the team a consistent infrastructure workflow and a Git-managed application release process. The first rollout covered two stateless services.

![AWS EKS Infrastructure & Kubernetes GitOps](diagram.png)

## How it works

1. **Provision the platform.** Terraform modules define the VPC, EKS cluster, private managed node groups, ECR and IAM. GitHub Actions authenticates with an environment-scoped OIDC role, plans changes and applies a reviewed plan. Use encrypted S3 remote state with locking and restricted permissions. Bootstrap Argo CD from an authorized runner or admin network with private cluster API access, then let Argo CD own the application resources.
2. **Deliver applications with GitOps.** GitHub Actions tests, scans and publishes Docker images to ECR. CI opens a pull request updating the image digest in environment-specific Helm values in a separate GitOps repository. After review and merge, Argo CD pulls the configuration and reconciles Kubernetes Deployments and Services. The AWS Load Balancer Controller provisions an external ALB for ingress.
3. **Operate consistently.** Use namespace-scoped RBAC, EKS Pod Identity for workloads that access AWS, Secrets Manager integration, and Prometheus/Grafana monitoring. Enable Argo CD self-healing for managed resources. Revert the Git commit to restore a previous stateless application image. Keep infrastructure changes in Terraform and data migrations in a separate recovery workflow.

**Acceptance tests.** Provision a sandbox EKS cluster with Terraform and onboard two stateless services via Helm. Promote a tested image by merging a GitOps pull request, change a replica count manually and verify Argo CD restores the declared state. Revert the release commit and verify the previous version returns. Use separate namespaces in the demo; production can use separate clusters and Terraform states when stronger isolation is required.

<details>
<summary>Architecture in Mermaid</summary>

```mermaid
flowchart TB
    Infra["Infrastructure repo"] --> TF["GitHub Actions Terraform plan and apply"]
    TF --> AWS["VPC EKS ECR IAM"]
    AWS --> Bootstrap["Authorized Argo CD bootstrap"]
    App["Application repository"] --> CI["GitHub Actions build and scan"]
    CI --> ECR["ECR image digest"]
    CI --> PR["GitOps pull request updates Helm values"]
    PR -->|Reviewed merge| Git["GitOps environment config"]
    Git --> Argo["Argo CD pulls desired state"]
    Bootstrap --> Argo
    Argo --> Work["EKS workloads"]
    ECR -.-> Work
    Users["Users"] --> ALB["AWS ALB ingress"]
    ALB --> Work
    Work --> Monitor["Prometheus and Grafana"]
```

</details>

[Editable diagram](diagram.svg) · [EKS Blueprints for Terraform](https://aws-ia.github.io/terraform-aws-eks-blueprints/) · [GitOps Bridge with Argo CD](https://aws-ia.github.io/terraform-aws-eks-blueprints/patterns/gitops/gitops-getting-started-argocd/) · [Multi-environment delivery with EKS Blueprints](https://aws.amazon.com/blogs/containers/continuous-deployment-and-gitops-delivery-with-amazon-eks-blueprints-and-argocd/) · [Argo CD architecture on EKS](https://docs.aws.amazon.com/prescriptive-guidance/latest/eks-gitops-tools/argo-cd.html) · [GitHub OIDC IAM roles](https://aws.amazon.com/blogs/security/use-iam-roles-to-connect-github-actions-to-actions-in-aws/)
