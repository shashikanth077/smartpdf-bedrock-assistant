#!/usr/bin/env bash
# SmartPDF one-shot AWS + GitHub bootstrap (idempotent, safe to re-run).
#
# What it does, in order:
#   1. Checks aws + gh are installed and signed in.
#   2. Creates the document S3 bucket in us-east-1 (if missing) with public access blocked.
#   3. Finds the Knowledge Base + S3 data source (or uses KB_ID / DATA_SOURCE_ID if given).
#   4. Deploys infra/github-oidc/github-oidc-role.yaml (skips the OIDC provider if it exists).
#   5. Sets the GitHub Environment "aws" variables used by .github/workflows/aws-verify.yml.
#
# Usage:
#   BUCKET=my-smartpdf-docs-123 ./infra/bootstrap-aws.sh
#   BUCKET=... KB_ID=ABC123 DATA_SOURCE_ID=DEF456 ./infra/bootstrap-aws.sh
#
# Optional env: REGION (default us-east-1), GH_ENV (default aws), GH_REPO (default: current repo),
#               MODEL_ID (default amazon.nova-lite-v1:0), STACK (default smartpdf-github-oidc)

set -euo pipefail

REGION="${REGION:-us-east-1}"
GH_ENV="${GH_ENV:-aws}"
STACK="${STACK:-smartpdf-github-oidc}"
MODEL_ID="${MODEL_ID:-amazon.nova-lite-v1:0}"
S3_PREFIX="documents"
KB_ID="${KB_ID:-}"
DATA_SOURCE_ID="${DATA_SOURCE_ID:-}"
BUCKET="${BUCKET:-}"

die() { echo "ERROR: $*" >&2; exit 1; }
step() { echo; echo "==> $*"; }

# 1. Tools and login ---------------------------------------------------------
step "Checking tools"
command -v aws >/dev/null || die "AWS CLI not found (winget install Amazon.AWSCLI)"
command -v gh >/dev/null || die "GitHub CLI not found (winget install GitHub.cli, then gh auth login)"
ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)" \
  || die "AWS CLI is not signed in (aws configure / aws sso login)"
echo "AWS account ending ${ACCOUNT_ID: -4}, region $REGION"
gh auth status >/dev/null 2>&1 || die "GitHub CLI not signed in (gh auth login)"
GH_REPO="${GH_REPO:-$(gh repo view --json nameWithOwner --jq .nameWithOwner)}"
GH_ORG="${GH_REPO%%/*}"
GH_NAME="${GH_REPO##*/}"
echo "GitHub repo $GH_REPO, environment $GH_ENV"

# 2. S3 bucket ---------------------------------------------------------------
step "S3 bucket"
[[ -n "$BUCKET" ]] || die "Set BUCKET=<unique-bucket-name> (lowercase, 3-63 chars)"
if aws s3api head-bucket --bucket "$BUCKET" 2>/dev/null; then
  echo "Bucket $BUCKET already exists"
else
  aws s3api create-bucket --bucket "$BUCKET" --region "$REGION" >/dev/null
  echo "Created bucket $BUCKET"
fi
aws s3api put-public-access-block --bucket "$BUCKET" --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3api put-bucket-encryption --bucket "$BUCKET" --server-side-encryption-configuration \
  '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
BUCKET_REGION="$(aws s3api get-bucket-location --bucket "$BUCKET" --query LocationConstraint --output text)"
[[ "$BUCKET_REGION" == "None" || "$BUCKET_REGION" == "$REGION" ]] \
  || die "Bucket $BUCKET is in $BUCKET_REGION, not $REGION. Use a bucket in $REGION."

# 3. Knowledge Base ----------------------------------------------------------
step "Knowledge Base"
if [[ -z "$KB_ID" ]]; then
  KB_ID="$(aws bedrock-agent list-knowledge-bases --region "$REGION" \
    --query "knowledgeBaseSummaries[0].knowledgeBaseId" --output text 2>/dev/null || true)"
  [[ -n "$KB_ID" && "$KB_ID" != "None" ]] \
    || die "No Knowledge Base found in $REGION (or access denied). Pass KB_ID=<id>."
fi
if [[ -z "$DATA_SOURCE_ID" ]]; then
  DATA_SOURCE_ID="$(aws bedrock-agent list-data-sources --knowledge-base-id "$KB_ID" --region "$REGION" \
    --query "dataSourceSummaries[0].dataSourceId" --output text)"
fi
echo "KB $KB_ID, data source $DATA_SOURCE_ID"

# 4. OIDC provider + role stack ----------------------------------------------
step "OIDC role stack"
PROVIDER_ARN="arn:aws:iam::${ACCOUNT_ID}:oidc-provider/token.actions.githubusercontent.com"
if aws iam get-open-id-connect-provider --open-id-connect-provider-arn "$PROVIDER_ARN" >/dev/null 2>&1; then
  CREATE_PROVIDER=false
  echo "GitHub OIDC provider already exists; not creating it"
else
  CREATE_PROVIDER=true
fi
aws cloudformation deploy \
  --region "$REGION" \
  --stack-name "$STACK" \
  --template-file "$(dirname "$0")/github-oidc/github-oidc-role.yaml" \
  --capabilities CAPABILITY_NAMED_IAM \
  --no-fail-on-empty-changeset \
  --parameter-overrides \
    GitHubOrg="$GH_ORG" GitHubRepo="$GH_NAME" GitHubEnvironment="$GH_ENV" \
    CreateOidcProvider="$CREATE_PROVIDER" BucketName="$BUCKET" \
    KnowledgeBaseId="$KB_ID" FoundationModelId="$MODEL_ID"

ROLE_ARN="$(aws cloudformation describe-stacks --region "$REGION" --stack-name "$STACK" \
  --query "Stacks[0].Outputs[?OutputKey=='RoleArn'].OutputValue" --output text)"
echo "Role $ROLE_ARN"

# 5. GitHub environment variables ----------------------------------------------
step "GitHub environment '$GH_ENV' variables"
gh api -X PUT "repos/$GH_REPO/environments/$GH_ENV" >/dev/null
set_var() { gh variable set "$1" --env "$GH_ENV" --repo "$GH_REPO" --body "$2"; echo "set $1"; }
set_var AWS_ROLE_ARN "$ROLE_ARN"
set_var AWS_REGION "$REGION"
set_var S3_BUCKET "$BUCKET"
set_var S3_PREFIX "$S3_PREFIX"
set_var BEDROCK_KB_ID "$KB_ID"
set_var BEDROCK_DATA_SOURCE_ID "$DATA_SOURCE_ID"
set_var BEDROCK_MODEL_ARN "arn:aws:bedrock:${REGION}::foundation-model/${MODEL_ID}"

step "Done"
echo "Next: run the 'AWS verify' workflow (Actions tab) and expect 4 PASS lines."
