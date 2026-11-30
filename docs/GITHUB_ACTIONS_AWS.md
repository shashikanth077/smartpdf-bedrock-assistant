# GitHub Actions ↔ AWS setup

Two workflows live in `.github/workflows/`:

| Workflow | Trigger | AWS access | Purpose |
|---|---|---|---|
| `ci.yml` | every PR / push to `master` | none (moto + Stubber) | `ruff check` + `pytest` (80 % coverage gate) |
| `aws-verify.yml` | manual run + changes to the smoke script | read-only via OIDC | `backend/scripts/aws_smoke_check.py`: STS identity, S3 bucket, Knowledge Base ACTIVE, model exists |

Authentication uses **GitHub OIDC**: no AWS access keys are stored in GitHub. The role trust
policy only accepts tokens from this repo running in the `aws` GitHub Environment.

> Nothing here has been run against a live account yet; review the template before deploying.

## 1. Deploy the IAM role (once)

Use the region of the Knowledge Base (`us-east-1`).

```bash
aws cloudformation deploy \
  --stack-name smartpdf-github-oidc \
  --template-file infra/github-oidc/github-oidc-role.yaml \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides BucketName=<S3_BUCKET> KnowledgeBaseId=<BEDROCK_KB_ID>
# add CreateOidcProvider=false if the GitHub OIDC provider already exists in the account
aws cloudformation describe-stacks --stack-name smartpdf-github-oidc \
  --query "Stacks[0].Outputs[?OutputKey=='RoleArn'].OutputValue" --output text
```

## 2. Configure GitHub

Repo → Settings → Environments → create **`aws`** (optionally require a reviewer, limit to
`master`). In that environment add these **variables** (none are secrets):

| Variable | Value |
|---|---|
| `AWS_ROLE_ARN` | stack output `RoleArn` |
| `AWS_REGION` | `us-east-1` |
| `S3_BUCKET` / `S3_PREFIX` | bucket name / `documents` |
| `BEDROCK_KB_ID` / `BEDROCK_DATA_SOURCE_ID` | from `docs/AWS_SETUP.md` section 4 |
| `BEDROCK_MODEL_ARN` | e.g. `arn:aws:bedrock:us-east-1::foundation-model/amazon.nova-lite-v1:0` |

## 3. Run

Actions → **AWS verify** → Run workflow. Expect four `PASS` lines. `FAIL … AccessDenied` means
the role policy or resource ids don't match. Output never includes credentials, and only the
last 4 digits of the account id are shown.

You can run the same check locally with your own profile:
`cd backend && PYTHONPATH=. python scripts/aws_smoke_check.py`.

## Not done yet
- A deploy job (container / App Runner / ECS) with a separate, narrower role.
- Pinning actions by commit SHA and Dependabot for `github-actions`.
