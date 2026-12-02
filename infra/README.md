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

Attach it to the IAM user / role the API runs as (an EC2 instance role when deployed; see
[`docs/DEPLOYMENT.md`](../docs/DEPLOYMENT.md)). Full setup: [`docs/AWS_SETUP.md`](../docs/AWS_SETUP.md).

For ECS deployment, use the separate `smartpdf-ecs-task` runtime role from the foundation
stack. Do not grant the GitHub deploy role the application's S3 or Bedrock permissions.
