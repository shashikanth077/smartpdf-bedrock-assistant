# GitHub Actions ↔ AWS setup

Three workflows live in `.github/workflows/`:

| Workflow | Trigger | AWS access | Purpose |
|---|---|---|---|
| `ci.yml` | PRs and pushes to `master` / `feature/**` | None (moto + Stubber) | Lint, tests, frontend build, Playwright, Docker smoke test |
| `aws-verify.yml` | Manual run; selected smoke-check changes | Read-only OIDC role | Check AWS identity, S3, Knowledge Base, and model configuration |
| `deploy-ecs.yml` | Manual `workflow_dispatch` | Scoped deployment OIDC role | Build/push images, register task definition, update ECS service, report URL |

No AWS access keys are stored in GitHub. Both AWS roles trust GitHub OIDC tokens for this
repository's `aws` environment, but the roles have different permissions:

- `AWS_ROLE_ARN` is read-only and used only by AWS verification.
- `AWS_DEPLOY_ROLE_ARN` is used by the ECS deployment workflow. It must not receive the
  application's S3 or Bedrock runtime permissions; those belong to the ECS task role.

## 1. Configure the read-only verification role

For a new account, deploy `infra/github-oidc/github-oidc-role.yaml` in the same region as the
Knowledge Base, then use its `RoleArn` output for `AWS_ROLE_ARN`:

```bash
aws cloudformation deploy \
  --stack-name smartpdf-github-oidc \
  --template-file infra/github-oidc/github-oidc-role.yaml \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides BucketName=<S3_BUCKET> KnowledgeBaseId=<BEDROCK_KB_ID>
# Add CreateOidcProvider=false if the GitHub OIDC provider already exists in the account.
aws cloudformation describe-stacks --stack-name smartpdf-github-oidc \
  --query "Stacks[0].Outputs[?OutputKey=='RoleArn'].OutputValue" --output text
```

The current deployment is in `eu-north-1`; set `AWS_REGION` to the Knowledge Base region and
keep the application resources in that region. IAM roles are account-global. The
[AWS setup guide](AWS_SETUP.md) uses `us-east-1` only for its generic new-account example.

## 2. Configure the ECS deployment role

The `smartpdf-ecs-foundation` CloudFormation stack creates the separate deployment role and
outputs `DeployRoleArn`. See [DEPLOYMENT.md](DEPLOYMENT.md) for stack parameters and live
resource values. The role is restricted to this repository/environment and the SmartPDF
deployment resources.

## 3. Configure GitHub environment variables

In the repository, open **Settings → Environments → `aws` → Variables**. These identifiers
and ARNs are not credentials; do not add long-lived AWS access keys.

| Variable | Used by | Current live value / source |
|---|---|---|
| `AWS_ROLE_ARN` | AWS verify | Read-only role output from the verification stack |
| `AWS_DEPLOY_ROLE_ARN` | Deploy to ECS | `DeployRoleArn` output of `smartpdf-ecs-foundation` |
| `AWS_REGION` | Both | `eu-north-1` |
| `S3_BUCKET` | AWS verify | `smartpdf-docs-35979225` |
| `S3_PREFIX` | AWS verify | `documents` |
| `BEDROCK_KB_ID` | AWS verify | `UUNSQLE4J8` |
| `BEDROCK_DATA_SOURCE_ID` | AWS verify | `CHHIRFLZKK` |
| `BEDROCK_MODEL_ARN` | AWS verify | `arn:aws:bedrock:eu-north-1::foundation-model/amazon.nova-lite-v1:0` |

For the current deployment, the deploy role ARN is
`arn:aws:iam::743050012983:role/smartpdf-github-actions-deploy`. The deploy workflow reads
the application values from the foundation stack, so it only requires `AWS_REGION` and
`AWS_DEPLOY_ROLE_ARN`.

## 4. Run AWS verification

Open **Actions → AWS verify → Run workflow**. The workflow should report four `PASS` lines.
An `AccessDenied` failure usually means the read-only role policy, region, or resource IDs do
not match. Output does not include credentials.

The same check can be run locally with a configured AWS profile:

```bash
cd backend
PYTHONPATH=. python scripts/aws_smoke_check.py
```

## 5. Deploy to ECS

Merge the desired source to `master`, then open **Actions → Deploy to ECS → Run workflow**.
The workflow:

1. Assumes `AWS_DEPLOY_ROLE_ARN` through OIDC.
2. Builds backend and frontend images and pushes them to ECR tagged with the commit SHA.
3. Registers the task definition from `infra/ecs/task-definition.json`.
4. Creates or updates the `smartpdf` Fargate service and waits for it to stabilize.
5. Writes the current task's IP-restricted URL to the workflow summary.

The public IP can change when ECS replaces a task. The workflow does not modify the ingress
allowlist; `AllowedIpv4Cidr` is managed by CloudFormation in
[`infra/ecs-deployment-foundation.yaml`](../infra/ecs-deployment-foundation.yaml).

Last successful deployment run: [46931050701](https://github.com/shashikanth077/smartpdf-bedrock-assistant/actions/runs/46931050701).
The live health checks and the Bedrock smoke-test result are documented in
[DEPLOYMENT.md](DEPLOYMENT.md).
