# Infrastructure

| File | Purpose |
|---|---|
| `iam-policy.json` | Least-privilege policy for the SmartPDF API identity. Replace `REPLACE_BUCKET`, `REPLACE_ACCOUNT_ID`, `REPLACE_KB_ID` (and the model ARN if you switch models). |
| `ecs-deployment-foundation.yaml` | Provisions the restricted Fargate task security group, encrypted EFS, frontend ECR repository, ECS task roles, and the separate GitHub OIDC deployment role. It reuses the existing `smartpdf/backend` ECR repository and ECS cluster. |
| `ecs/task-definition.json` | Two-container Fargate task definition template used by `.github/workflows/deploy-ecs.yml`. |

Create it with the AWS CLI:

```bash
aws iam create-policy --policy-name SmartPdfApi --policy-document file://infra/iam-policy.json
```

Use this policy as a reference for local development or an EC2 deployment; see
[`docs/AWS_SETUP.md`](../docs/AWS_SETUP.md) and [`docs/DEPLOYMENT.md`](../docs/DEPLOYMENT.md).
For ECS, the foundation stack creates the `smartpdf-ecs-task` runtime role with the required
application permissions. Do not attach the runtime policy to the GitHub deployment role.

## Live ECS deployment reference

Verified 2026-12-02 in `eu-north-1`:

- Stack: `smartpdf-ecs-foundation`; cluster/service: `smartpdf-cluster` / `smartpdf`.
- Runtime role: `smartpdf-ecs-task`; execution role: `smartpdf-ecs-execution`.
- Repositories: `smartpdf/backend` and `smartpdf/frontend`; images are tagged with the source
  Git commit SHA.
- Storage/AI: S3 bucket `smartpdf-docs-35979225`, Knowledge Base `UUNSQLE4J8`,
  data source `CHHIRFLZKK`, model `amazon.nova-lite-v1:0`.
- Encrypted EFS `fs-03969aa195d1d87ae` is mounted at `/app/data` for SQLite metadata.
- The task security group permits HTTP only from one trusted IPv4 `/32`, set by the
  `AllowedIpv4Cidr` stack parameter (updated 2026-12-05). The task public IP is ephemeral; see [`docs/DEPLOYMENT.md`](../docs/DEPLOYMENT.md) for how
  to find the current URL and update the allowlist safely.

The frontend nginx container proxies `/api/` to `http://127.0.0.1:8000` in the backend
container. They share the Fargate task network namespace. The backend uses the ECS task role
for S3 and Bedrock calls; the GitHub deployment role only builds/pushes images, registers the
task definition, and updates the service. Never grant the deployment role the application's
S3 or Bedrock runtime permissions.

The live UI, health routes, API actions, upload, Knowledge Base ingestion and a grounded answer
with a citation were verified end to end on 2026-12-05. A question asked within about 50 seconds
of `READY` is refused because new vectors are not yet searchable, and page citations are
chunk-level. See the deployment guide for details.
