# AWS Setup Guide (free-tier friendly)

SmartPDF needs four AWS pieces: an **S3 bucket**, a **Bedrock Knowledge Base** (with a vector
store and an embedding model), a **generation model**, and an **IAM identity** for the API.
Phases 1–2 only need the S3 bucket and the Knowledge Base ids; the app runs and all tests pass
without any AWS account (documents just stay `UPLOADED`).

> Console screens change often. Treat the click-paths below as a guide and check them against
> the current AWS documentation. This is a general setup walkthrough; SmartPDF also has a
> restricted live ECS deployment in `eu-north-1` (see [`DEPLOYMENT.md`](DEPLOYMENT.md)).
> The examples below use `us-east-1` for a new setup. Keep each account's bucket, Knowledge
> Base, data source, model, and app in one region; do not mix these example values with the
> deployed `eu-north-1` resources.

**Live deployment note (2026-12-05):** upload, Knowledge Base ingestion and a grounded answer
with a citation were verified end to end on the deployed ECS app. New documents become
searchable about 50 seconds after they show `READY`; a question in that window is refused.
See the deployment guide's verification record for exact status and commands.

## 1. Cost plan (read first)

| Choice | Why |
|---|---|
| **Vector store: Amazon S3 Vectors** | Pay-per-use. The default OpenSearch Serverless option has a large always-on minimum (third-party estimates put it around $700/month), which would burn a free-plan credit balance quickly. |
| **Embeddings: Titan Text Embeddings v2** | Amazon's own embedding model, low cost per token. |
| **Generation: Amazon Nova Lite** (`amazon.nova-lite-v1:0`) | Low-cost Amazon model; no third-party Marketplace subscription is normally needed. Switch to Nova Micro for even lower cost or to a Claude model for higher quality by changing `BEDROCK_MODEL_ARN` only. |
| **Region: `us-east-1`** | Widest model availability. Keep **every** resource in the same region. |
| **Upload limit: 20 MB** | Bounds embedding cost per document (`MAX_UPLOAD_MB`). |

Free plan facts (check the [AWS Free Tier page](https://aws.amazon.com/free/) for current numbers):
- New accounts get credits and a **6-month free plan**; Bedrock usage draws down the credits and
  is not part of the always-free tier.
- Enabling **AWS Organizations** upgrades the account to a paid plan and forfeits the credits.
- Bedrock Knowledge Bases have no separate fee: you pay for embeddings, the vector store and the
  model calls.

**Guardrails:**
1. Create a **budget alert** first: Billing → Budgets → Zero-spend or monthly cost budget with an
   email alert (for example at $5).
2. Use the app with a few small PDFs while developing.
3. **Delete the Knowledge Base and vector bucket when you are not using them** (section 7).

## 2. S3 bucket

1. S3 → Create bucket in `us-east-1`, name e.g. `smartpdf-<your-suffix>`.
2. Keep **Block all public access** ON; default encryption SSE-S3.
3. Set `S3_BUCKET` to the bucket name. PDFs are stored under `documents/{id}/file.pdf`.

## 3. Models

In the Bedrock console (Model catalog / Model access) make sure these are usable in `us-east-1`:
- **Titan Text Embeddings V2** (`amazon.titan-embed-text-v2:0`)
- **Nova Lite** (`amazon.nova-lite-v1:0`)

Set:
```
BEDROCK_MODEL_ARN=arn:aws:bedrock:us-east-1::foundation-model/amazon.nova-lite-v1:0
```

## 4. Knowledge Base

Bedrock → Knowledge Bases → Create knowledge base with vector store.

| Setting | Value |
|---|---|
| Data source | Amazon S3 → your bucket, S3 URI `s3://<bucket>/documents/` |
| Parsing | Default parser (text PDFs). Scanned/image-only PDFs are out of scope. |
| Chunking | Default (about 300 tokens) or hierarchical |
| Embedding model | Titan Text Embeddings V2 |
| Vector store | **Amazon S3 Vectors** (quick create) |

After creation, copy:
- the **Knowledge base ID** → `BEDROCK_KB_ID`
- the S3 **Data source ID** → `BEDROCK_DATA_SOURCE_ID`

You can start a first sync from the console to confirm it works.

## 5. IAM identity for the API

For local development use an IAM user or SSO profile (never commit keys; the app uses the
standard AWS credential chain, for example `AWS_PROFILE`). On EC2 use an instance role instead.
The least-privilege policy is in [`infra/iam-policy.json`](../infra/iam-policy.json); replace the
placeholders:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "Documents",
      "Effect": "Allow",
      "Action": ["s3:PutObject", "s3:GetObject", "s3:DeleteObject"],
      "Resource": "arn:aws:s3:::<BUCKET>/documents/*"
    },
    {
      "Sid": "KnowledgeBase",
      "Effect": "Allow",
      "Action": ["bedrock:StartIngestionJob", "bedrock:GetIngestionJob", "bedrock:Retrieve"],
      "Resource": "arn:aws:bedrock:us-east-1:<ACCOUNT_ID>:knowledge-base/<KB_ID>"
    },
    {
      "Sid": "Generate",
      "Effect": "Allow",
      "Action": ["bedrock:RetrieveAndGenerate"],
      "Resource": "*"
    },
    {
      "Sid": "InvokeModel",
      "Effect": "Allow",
      "Action": ["bedrock:InvokeModel"],
      "Resource": "arn:aws:bedrock:us-east-1::foundation-model/amazon.nova-lite-v1:0"
    }
  ]
}
```

## 6. Configure and verify

```bash
cd backend
cp .env.example .env     # fill S3_BUCKET, BEDROCK_KB_ID, BEDROCK_DATA_SOURCE_ID, BEDROCK_MODEL_ARN
export AWS_PROFILE=<your-profile>
uvicorn app.main:create_app --factory --reload --port 8000
```

```bash
curl http://localhost:8000/api/v1/health/ready      # knowledge_base_configured should be true
curl -F "file=@sample.pdf" http://localhost:8000/api/v1/documents    # status INDEXING
curl http://localhost:8000/api/v1/documents/<id>/status               # poll until READY
```

Ask a question once the document is `READY`:

```bash
curl -X POST http://localhost:8000/api/v1/documents/<id>/chat \
  -H "Content-Type: application/json" -d '{"question":"What are the main topics?"}'
```

Answers cost tokens on every call: keep `RAG_NUMBER_OF_RESULTS` and `RAG_MAX_TOKENS` small while
on the free plan.

Or run the automated smoke test (upload → indexing → question → study tool, with timings):

```bash
python scripts/smoke_test.py --pdf path/to/notes.pdf --cleanup
```

To run everything in Docker instead, see [`DEPLOYMENT.md`](DEPLOYMENT.md).

How indexing behaves: a Knowledge Base sync covers the whole data source and only one sync can
run at a time. If you upload while one is running, the document stays `UPLOADED` and the next
status poll starts its own sync. A `FAILED` document can be retried with
`POST /api/v1/documents/<id>/reindex`.

## 7. Clean up (stop all charges)

1. Bedrock → Knowledge Bases → delete the knowledge base.
2. S3 → Vector buckets → delete the vector bucket/index created for it.
3. S3 → empty and delete the document bucket.
4. Remove the IAM user/keys and the budget if no longer needed.

For the live ECS deployment, this list is not sufficient: Fargate, EFS, CloudWatch Logs, ECR,
and the task's public IPv4 can also incur charges. Back up the EFS SQLite database and any
required PDFs, then follow the ECS resource cleanup cautions in [`DEPLOYMENT.md`](DEPLOYMENT.md)
before removing the foundation stack.
