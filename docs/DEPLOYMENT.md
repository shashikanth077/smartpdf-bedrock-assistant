# Deployment Guide

SmartPDF ships as two containers: **frontend** (nginx serving the React build and proxying
`/api` to the backend) and **backend** (FastAPI, non-root, SQLite on a volume). AWS services
(S3, Bedrock Knowledge Base, Nova Lite) are reached from the backend with the normal AWS
credential chain. Complete [`AWS_SETUP.md`](AWS_SETUP.md) first, or run without AWS in
demo mode (uploads only).

```
Browser ──► :8080 nginx (frontend) ──/api──► backend:8000 (FastAPI) ──► S3 · Bedrock
                 static React build              SQLite volume
```

## Option A – your own computer (recommended on the free plan)

No compute charges; you only pay for Bedrock usage.

```bash
cp backend/.env.example backend/.env    # fill S3_BUCKET, BEDROCK_*; set AWS_PROFILE if you use one
docker compose up --build
```

Open http://localhost:8080. Your `~/.aws` folder is mounted **read-only** into the backend;
credentials are never copied into an image.

Check it with real AWS:

```bash
python scripts/smoke_test.py --pdf path/to/notes.pdf --base-url http://localhost:8080/api/v1 --cleanup
```

## Option B – a single small EC2 instance

> Check the EC2 console for which instance types are free-tier eligible on your account and
> whether a public IPv4 address is charged. Stop or terminate the instance when you are done.

1. **IAM role**: create a role for EC2 with the policy from [`infra/iam-policy.json`](../infra/iam-policy.json)
   and attach it to the instance (instance profile). No access keys on the server.
2. **Security group**: allow inbound **8080 from your IP only** (and SSH 22 from your IP).
   The app has no login, so do not open it to the whole internet.
3. **Install and run** (Amazon Linux 2023):
   ```bash
   sudo dnf install -y docker git && sudo systemctl enable --now docker
   sudo mkdir -p /usr/local/lib/docker/cli-plugins
   sudo curl -sSL https://github.com/docker/compose/releases/latest/download/docker-compose-linux-$(uname -m) \
     -o /usr/local/lib/docker/cli-plugins/docker-compose
   sudo chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
   git clone https://github.com/shashikanth077/smartpdf-bedrock-assistant.git
   cd smartpdf-bedrock-assistant
   cp backend/.env.example backend/.env && nano backend/.env   # S3_BUCKET, BEDROCK_*; no AWS_PROFILE needed
   sudo docker compose up -d --build
   ```
   Through the bundled nginx everything is same-origin, so `CORS_ORIGINS` only matters if you
   serve the frontend from somewhere else.
4. **HTTPS**: for anything beyond personal use put the app behind HTTPS (for example an
   Application Load Balancer with an ACM certificate, which is not free) or reach it through an
   SSH tunnel: `ssh -L 8080:localhost:8080 ec2-user@<instance>`.

## Option C – restricted Amazon ECS Fargate deployment

The repository includes an ECS deployment workflow for the existing `smartpdf-cluster`.
It builds the backend and frontend images on GitHub Actions, pushes them to ECR, and runs both
containers in one Fargate task. SQLite data is stored on encrypted EFS. The task receives a
public IPv4 address, but its security group permits HTTP only from the CIDR you configure.
There is no load balancer, so the task's URL can change when ECS replaces it. This is intended
for restricted personal testing, not public production; it does not provide TLS.

The foundation stack creates the frontend ECR repository, task and GitHub deploy roles, log
groups, EFS storage, and the task security group. It reuses the existing backend repository,
ECS cluster, VPC, and subnet:

```bash
aws cloudformation deploy \
  --stack-name smartpdf-ecs-foundation \
  --template-file infra/ecs-deployment-foundation.yaml \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides \
    VpcId=<VPC_ID> SubnetId=<PUBLIC_SUBNET_ID> AllowedIpv4Cidr=<YOUR_IP>/32 \
    BucketName=<S3_BUCKET> KnowledgeBaseId=<BEDROCK_KB_ID> \
    DataSourceId=<BEDROCK_DATA_SOURCE_ID> \
    ModelArn=arn:aws:bedrock:<REGION>::foundation-model/amazon.nova-lite-v1:0
```

In the GitHub `aws` environment, add `AWS_DEPLOY_ROLE_ARN` using the stack's `DeployRoleArn`
output. Keep `AWS_ROLE_ARN` set to the separate read-only verification role. Then run
**Actions → Deploy to ECS → Run workflow**. The workflow summary reports the current
IP-restricted URL. Fargate, EFS, and the task's public IPv4 address incur AWS charges.

### Current live deployment (verified 2026-12-02)

| Setting | Current value |
|---|---|
| AWS Region | `eu-north-1` |
| CloudFormation stack | `smartpdf-ecs-foundation` (`UPDATE_COMPLETE`) |
| ECS cluster / service | `smartpdf-cluster` / `smartpdf` |
| Desired / running tasks | `1 / 1` |
| Task sizing | `0.5 vCPU`, `1 GiB` memory |
| ECR repositories | `smartpdf/backend`, `smartpdf/frontend` |
| S3 document bucket | `smartpdf-docs-35979225` |
| Bedrock Knowledge Base / data source | `UUNSQLE4J8` / `CHHIRFLZKK` |
| Generation model | `amazon.nova-lite-v1:0` |
| Runtime task role | `smartpdf-ecs-task` |
| EFS database storage | `fs-03969aa195d1d87ae`, mounted at `/app/data` |
| Allowed HTTP source | One trusted IPv4 `/32`, set by the stack parameter `AllowedIpv4Cidr` (updated 2026-12-05) |
| Last observed task URL | `http://13.53.170.32/` |
| Deployed image tag | `220828786d7caad604b1d5d9c8dc315baf289016` |
| Successful deployment run | [GitHub Actions run 46931050701](https://github.com/shashikanth077/smartpdf-bedrock-assistant/actions/runs/46931050701) |

The task URL is not stable: ECS may assign a different public IP when replacing the task.
The security group allows HTTP only from the listed `/32`; update the CloudFormation parameter
when the trusted network's public egress changes. The value above is the egress observed during
the 2026-12-02 verification, not a permanent user IP. Do not broaden ingress to `0.0.0.0/0`.

The browser downloads the React app from nginx in the frontend container. Nginx proxies `/api/`
to `http://127.0.0.1:8000`; both containers share the Fargate task's `awsvpc` network namespace.
FastAPI obtains AWS credentials from the `smartpdf-ecs-task` task role, then accesses S3 and the
Bedrock Knowledge Base/runtime. No AWS keys are baked into the images. SQLite lives on encrypted
EFS so task replacements retain metadata.

### Verify the live deployment

Get the current task URL after a redeployment (PowerShell):

```powershell
$taskArn = aws ecs list-tasks --cluster smartpdf-cluster --service-name smartpdf `
  --region eu-north-1 --query 'taskArns[0]' --output text
$eni = aws ecs describe-tasks --cluster smartpdf-cluster --tasks $taskArn `
  --region eu-north-1 --query "tasks[0].attachments[0].details[?name=='networkInterfaceId'].value | [0]" `
  --output text
aws ec2 describe-network-interfaces --network-interface-ids $eni --region eu-north-1 `
  --query 'NetworkInterfaces[0].Association.PublicIp' --output text
```

Test the UI and backend through nginx from an allowlisted network:

```powershell
$base = "http://<CURRENT_TASK_PUBLIC_IP>"
curl.exe -i "$base/"
curl.exe -i "$base/healthz"
curl.exe -i "$base/api/v1/health"
curl.exe -i "$base/api/v1/health/ready"
curl.exe -i "$base/api/v1/actions"
```

`/api/v1/health/ready` only confirms that required configuration is present; it does not call
S3 or Bedrock. For an AWS-backed flow, use a small PDF and expect Bedrock ingestion and model
charges:

```bash
python scripts/smoke_test.py --pdf path/to/notes.pdf \
  --base-url http://<CURRENT_TASK_PUBLIC_IP>/api/v1 --cleanup --timeout 900
```

The smoke test uploads the PDF, waits for `READY`, asks one question, runs one study action,
and deletes the test document on success. If it exits after upload with an error, delete that
test document explicitly using the API before retrying. The script's successful exit code only
confirms successful HTTP responses; inspect the answer and citation count before calling RAG
verified.

**Last verification result (2026-12-05):** the UI, `/healthz`, API health/readiness, and actions
endpoint returned HTTP 200 from the allow-listed address. A test PDF showed `READY` after about
6 seconds, but its vectors became searchable only about 50 seconds later (OpenSearch Serverless
indexing lag). A question asked in that window returned “Sorry, I am unable to assist with this
request” with zero citations, which is what the earlier smoke test saw. Once searchable, the
same question returned a correct grounded answer with a citation. The cited page was 1 for text
on page 2, because the default parser returns multi-page chunks tagged page 1. The test
document was deleted afterwards.

So `scripts/smoke_test.py` can report a false failure if it asks immediately after `READY`; wait
about a minute, or retry the question, before judging the result.

**If the URL times out while the service is healthy:** the allow-listed address probably no
longer matches your public IP (check with `curl https://checkip.amazonaws.com` and compare it with
the task security group's ingress rule). Update `AllowedIpv4Cidr` using the reviewed change-set
procedure below.

### Changing the allowed source network

The allowed CIDR is managed by `AllowedIpv4Cidr` in the foundation stack. Before changing it,
confirm the public egress CIDR of the network that needs access. Update the existing stack with
the same VPC, subnet, bucket, Knowledge Base, data source, and model parameters, changing only
`AllowedIpv4Cidr`; review the CloudFormation change set and confirm only the security-group
ingress rule changes. Do not edit the security group out-of-band, or the stack will drift.

PowerShell example for this stack (replace the CIDR with the trusted network's current egress):

```powershell
$allowedCidr = "<TRUSTED_EGRESS_IP>/32"
aws cloudformation deploy --stack-name smartpdf-ecs-foundation `
  --template-file infra/ecs-deployment-foundation.yaml `
  --capabilities CAPABILITY_NAMED_IAM `
  --parameter-overrides `
    VpcId=vpc-0a2bb6c67642a7a9c `
    SubnetId=subnet-054661002c98343c2 `
    AllowedIpv4Cidr=$allowedCidr `
    BucketName=smartpdf-docs-35979225 `
    KnowledgeBaseId=UUNSQLE4J8 `
    DataSourceId=CHHIRFLZKK `
    ModelArn=arn:aws:bedrock:eu-north-1::foundation-model/amazon.nova-lite-v1:0 `
  --no-execute-changeset
```

Review the change set ARN printed by the command with `aws cloudformation describe-change-set`.
Execute it with `aws cloudformation execute-change-set --change-set-name <CHANGE_SET_ARN>` only
after confirming it changes the ingress CIDR as intended.

## Built-in protections

| Protection | Default | Setting |
|---|---|---|
| AI requests per client per minute | 10 | `AI_REQUESTS_PER_MINUTE_PER_CLIENT` |
| AI requests per day (whole server) | 300 | `AI_REQUESTS_PER_DAY` |
| Upload size | 20 MB | `MAX_UPLOAD_MB` (+ nginx `client_max_body_size`) |
| Answer size | 700 / 1000 tokens | `RAG_MAX_TOKENS` / `RAG_ACTION_MAX_TOKENS` |
| Security headers | CSP, X-Frame-Options, nosniff, Referrer-Policy | `frontend/security-headers.conf` |
| Backend exposure | not published; only reachable via nginx | `docker-compose.yml` |
| Container user | non-root (`smartpdf`, uid 10001) | `backend/Dockerfile` |

Limits are per backend process. Requests over a limit get `429 RATE_LIMITED` with a
`Retry-After` header, and the UI shows the message.

## Operations

| Task | Command |
|---|---|
| Logs (JSON) | `docker compose logs -f backend` |
| Metrics | `curl localhost:8080/api/v1/metrics` |
| Readiness | `curl localhost:8080/api/v1/health/ready` |
| Update | `git pull && docker compose up -d --build` |
| Backup metadata | `docker compose cp backend:/app/data/smartpdf.db ./smartpdf-backup.db` |
| Stop | `docker compose down` (add `-v` to delete the SQLite volume) |
| ECS backend logs | `aws logs tail /ecs/smartpdf/backend --follow --region eu-north-1` |

## Continuous integration

`.github/workflows/ci.yml` runs on every push to `master` / `feature/**` and on pull requests:

1. **Backend**: ruff + pytest (coverage ≥ 80 %)
2. **Frontend**: ESLint + Vitest + production build
3. **End-to-end**: Playwright (desktop + mobile) against the real API with S3 mocked by moto
4. **Docker**: builds both images, starts the stack and smoke-tests it through nginx

CI never uses AWS credentials and makes no Bedrock calls.

## Clean up

`docker compose down -v`, then follow the clean-up section of [`AWS_SETUP.md`](AWS_SETUP.md)
(delete the Knowledge Base, the S3 Vectors bucket and the document bucket) and terminate any
EC2 instance. The ECS deployment continues to incur Fargate, EFS, log-storage, and public IPv4
charges while its resources remain. Back up the EFS SQLite database and any required PDFs before
removing ECS resources; review the foundation stack before deleting it because it owns EFS,
ECR, IAM, security groups, and log groups.
