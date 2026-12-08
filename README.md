<div align="center">

# 📄 SmartPDF – AI PDF Chat Assistant

**Upload a PDF. Ask questions. Get answers grounded in your document, with page references.**

Built with **React**, **FastAPI** and **Amazon Bedrock** using Retrieval-Augmented Generation (RAG).

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![Bootstrap](https://img.shields.io/badge/Bootstrap-5-7952B3?logo=bootstrap&logoColor=white)
![AWS](https://img.shields.io/badge/Amazon%20Bedrock-RAG-FF9900?logo=amazonaws&logoColor=white)
[![CI](https://github.com/shashikanth077/smartpdf-bedrock-assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/shashikanth077/smartpdf-bedrock-assistant/actions/workflows/ci.yml)
![Tests](https://img.shields.io/badge/tests-130%20passing-brightgreen)
![Coverage](https://img.shields.io/badge/backend%20coverage-98%25-brightgreen)
![Docker](https://img.shields.io/badge/Docker-compose-2496ED?logo=docker&logoColor=white)
![Status](https://img.shields.io/badge/status-all%206%20phases%20complete-success)

</div>

![SmartPDF chat interface: answer with page citations](docs/images/ui-light.png)

<sub>UI preview: real frontend and backend; the AWS responses in this screenshot are simulated demo data.</sub>

---

## ✨ What it does

A student uploads university study material and asks:

| Question | What SmartPDF does |
|---|---|
| *What are the main topics covered in this document?* | One-click **Main topics** study tool: a numbered topic list |
| *Explain Chapter 2 in simple language.* | Finds the Chapter 2 passages and simplifies them |
| *Summarise the entire document.* | One-click **Summarise** study tool: overview, key points, takeaway |
| *What is machine learning?* | Answers from the document's own definition |
| *Give me five important questions from this document.* | One-click study tool: five exam-style questions with short answers |

Every answer comes with **source page references** so you can verify it in the original PDF.

## 🚦 Project status

The project is built in phases, each on its own `feature/phase-<n>-*` branch with tests and an interactive architecture diagram.

| Phase | Scope | Status |
|---|---|---|
| 0 | Requirements, delivery plan, architecture, Claude Code skills & agents | ✅ Done |
| 1 | FastAPI backend, PDF validation, upload to S3, document management API | ✅ Done |
| 2 | Bedrock Knowledge Base ingestion (chunking, embeddings, indexing status) | ✅ Done |
| 3 | RAG question answering with page citations | ✅ Done |
| 4 | React + Bootstrap 5 + SCSS chat interface | ✅ Done |
| 5 | Study tools: summary, main topics, practice questions; observability | ✅ Done |
| 6 | Docker, CI with end-to-end tests, AI cost guard, IAM policy, deployment guide | ✅ Done |

Full plan: [`docs/PLAN.md`](docs/PLAN.md) · Requirements: [`docs/REQUIREMENTS.md`](docs/REQUIREMENTS.md)

> **Live deployment:** a restricted ECS Fargate deployment is running in `eu-north-1`
> (access limited to one allow-listed IPv4 address, HTTP only). Delivery is automated with
> GitHub Actions through OIDC, with no stored AWS keys. See the
> [AWS deployment diagram](docs/diagrams/aws-deployment.html) and
> [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) for the current record and access limits.
>
> **Verified on the deployed app (2026-12-05):** upload, indexing and a grounded answer with a
> citation work end to end; the AWS verify workflow passes 4 of 4 checks; and the per-document
> retrieval filter returns only the selected document's chunks.
>
> **Known caveats:**
> - Page citations are chunk-level. The default parser returns multi-page chunks tagged page 1,
>   so the cited page can be wrong for multi-page chunks.
> - A document shows `READY` about 6 s after upload, but its vectors become searchable about
>   50 s later (OpenSearch Serverless indexing lag). A question asked in that window gets a
>   refusal with no citations; after it, answers are grounded.
> - If the app URL times out while the service is healthy, your network address probably no
>   longer matches the one-address allow-list. See the troubleshooting tab of the
>   [AWS deployment diagram](docs/diagrams/aws-deployment.html).
> - The live Knowledge Base uses OpenSearch Serverless, not S3 Vectors (see
>   [cost choices](#-built-for-an-aws-free-plan-budget)).

## 🏗️ Architecture

```mermaid
flowchart LR
    U([User]) --> SPA[React SPA<br/>Bootstrap 5 · SCSS]
    SPA -- REST/JSON --> API[FastAPI<br/>/api/v1]
    API --> DB[(Metadata<br/>SQLite)]
    API -- PutObject --> S3[(Amazon S3<br/>PDF storage)]
    API -- StartIngestionJob --> KB[Bedrock<br/>Knowledge Base]
    KB -- read PDF --> S3
    KB -- embed chunks --> EMB[Titan Text<br/>Embeddings v2]
    KB -- write vectors --> VS[(Vector store)]
    API -- question --> RAG[RetrieveAndGenerate]
    RAG -- search filtered to this PDF --> VS
    RAG -- prompt + context --> FM[Amazon Nova Lite]
    RAG -- answer + page citations --> API
    API --> DB
```

**How a question is answered (RAG):**
1. The PDF is stored in S3 and indexed by a Bedrock Knowledge Base: split into chunks, embedded, stored as vectors with page metadata.
2. A question is embedded and matched against chunks **from the selected document only**.
3. The best chunks plus a grounding prompt go to the foundation model (Amazon Nova Lite by default; Claude is a config change).
4. The answer is returned with citations: page number and excerpt.

### 💸 Built for an AWS free-plan budget

| Choice | Reason |
|---|---|
| **S3 Vectors** as the vector store (recommended) | Pay-per-use; the default OpenSearch Serverless has a large always-on minimum. **The live Knowledge Base currently uses OpenSearch Serverless**, so review its cost against your credits or switch to S3 Vectors |
| **Titan Text Embeddings v2** | Low-cost embeddings |
| **Amazon Nova Lite** for answers | Low-cost model, configurable (`BEDROCK_MODEL_ARN`) |
| **SQLite** for metadata | No database service to pay for |
| Runs **without AWS** | Documents simply stay `UPLOADED` until a Knowledge Base is configured |
| **Cost guard** | 10 AI requests per minute per client, 300 per day per server (configurable) |

Details, IAM policy and clean-up steps: [`docs/AWS_SETUP.md`](docs/AWS_SETUP.md)

### Interactive diagrams

Each phase ships with an interactive HTML diagram: click a component for its files and requirements, or step through a flow. Clone the repo and open the files in a browser.

| Phase 0 – Target architecture | Phase 1 – Backend & upload |
|---|---|
| [![Phase 0](docs/images/phase-0-architecture.png)](docs/diagrams/phase-0-architecture.html) | [![Phase 1](docs/images/phase-1-backend-upload.png)](docs/diagrams/phase-1-backend-upload.html) |

| Phase 2 – Document processing | Phase 3 – RAG chat |
|---|---|
| [![Phase 2](docs/images/phase-2-document-processing.png)](docs/diagrams/phase-2-document-processing.html) | [![Phase 3](docs/images/phase-3-rag-chat.png)](docs/diagrams/phase-3-rag-chat.html) |

| Phase 4 – React UI | Phase 5 – Study tools & observability |
|---|---|
| [![Phase 4](docs/images/phase-4-frontend.png)](docs/diagrams/phase-4-frontend.html) | [![Phase 5](docs/images/phase-5-study-tools.png)](docs/diagrams/phase-5-study-tools.html) |

| Phase 6 – Hardening & deployment | AWS deployment (ECS, CI/CD, identity) |
|---|---|
| [![Phase 6](docs/images/phase-6-hardening-deploy.png)](docs/diagrams/phase-6-hardening-deploy.html) | [![AWS deployment](docs/images/aws-deployment.png)](docs/diagrams/aws-deployment.html) |

## 🧰 Tech stack

| Layer | Technology |
|---|---|
| Frontend | React 18 (Vite), Bootstrap 5, SCSS |
| Backend | Python, FastAPI, Pydantic v2 |
| AI platform | Amazon Bedrock – Knowledge Bases, RetrieveAndGenerate |
| Models | Amazon Nova Lite (generation, configurable), Titan Text Embeddings v2 |
| Storage | Amazon S3 (documents), SQLite (metadata) |
| AWS SDK | Boto3 |
| Testing | pytest, moto, botocore Stubber, Vitest, Testing Library, Playwright |
| Delivery | Docker, docker compose, nginx, GitHub Actions |
| Tooling | ruff, ESLint, Git + GitHub, Claude Code |

## ✅ Features by phase

**Phase 1 – Backend & PDF upload**
- PDF upload with validation: `.pdf` extension, real PDF content (`%PDF-` signature), size limit, empty file
- Filename sanitisation (strips paths and unsafe characters)
- Encrypted storage in S3 (`SSE-AES256`) under `documents/{id}/file.pdf` with a SHA-256 checksum
- Document list, detail and delete endpoints
- Consistent JSON errors: `{"error": {"code": "FILE_TOO_LARGE", "message": "…"}}`
- Health and readiness checks, CORS restricted to the frontend origin
- 30 automated tests, 97% coverage, AWS mocked so tests never touch a real account

**Phase 2 – Document processing (Bedrock Knowledge Base)**
- Upload starts a Knowledge Base ingestion job; status moves `UPLOADED → INDEXING → READY` (or `FAILED` with the reason)
- `GET /documents/{id}/status` refreshes status from Bedrock; `POST /documents/{id}/reindex` retries failures
- Knowledge Base busy? The upload still succeeds and indexing is retried on the next status poll
- Works with no AWS configured (local development), documents just stay `UPLOADED`
- 49 automated tests, 97% coverage; the Bedrock client is verified against botocore's stubbed API contract

**Phase 3 – RAG chat with page citations**
- `POST /documents/{id}/chat` answers using Bedrock **RetrieveAndGenerate** with **Amazon Nova Lite**
- Retrieval is **filtered to the selected PDF**, so answers never mix documents
- Grounded prompt: when the document doesn't contain the answer, the assistant says so instead of guessing
- Each answer returns **citations**: page number + excerpt, de-duplicated and sorted by page
- Follow-up questions keep context via the Bedrock session; expired sessions restart transparently
- Chat history stored per document in SQLite (`GET` / `DELETE /documents/{id}/chat`)
- Cost knobs: chunks per question (6), max answer tokens (700), temperature (0.2)
- 67 automated tests, 98% coverage; the request shape is verified against botocore's API model

**Phase 4 – React chat interface**
- Drag-and-drop upload with client-side checks and a progress bar
- Document list with live status badges (polls every 5 s while indexing), retry and delete
- Chat panel: one-click study questions, Enter to send, typing indicator, inline errors with Retry, New chat
- Answers rendered as markdown; **page badges** reveal the cited excerpt
- Follow-up questions keep the Bedrock session; history survives a page reload
- "Demo mode" banner when AWS isn't configured yet; light/dark theme; responsive down to 360 px; accessible labels and live regions
- 29 frontend tests (Vitest + Testing Library) and a Playwright run through the full upload → ready → ask flow against the real backend

**Phase 5 – Study tools & observability**
- One-click **Summarise document**, **Main topics** and **5 important questions** (with short answers)
- Prompt templates live on the backend (`GET /actions` feeds the UI buttons), each with grounding rules and citations
- Study tools read more of the document (12 chunks, up to 1000 tokens), and the result stays in the chat so you can ask follow-ups
- Every request gets an **`X-Request-ID`**, returned in headers, logs and error responses; the UI shows it as a "Reference" on errors
- `LOG_FORMAT=json` for structured logs (`event`, `document_id`, `latency_ms`, `citations`)
- `GET /metrics`: request/error counts, uploads, questions, study tools, Bedrock errors, average latencies
- 85 backend tests (98% coverage) + 31 frontend tests

**Phase 6 – Hardening & deployment**
- `docker compose up --build` runs the whole app at http://localhost:8080
- Backend image runs as a **non-root** user; the API port isn't published, only nginx is
- nginx serves the React build, proxies `/api`, and sends **CSP** and other security headers (the app uses no inline scripts)
- **AI cost guard**: per-client and daily limits on questions and study tools, `429` with `Retry-After`
- **GitHub Actions CI**: backend, frontend, Playwright end-to-end (desktop + mobile, S3 mocked) and Docker smoke-test jobs
- Least-privilege [`infra/iam-policy.json`](infra/iam-policy.json), [`scripts/smoke_test.py`](scripts/smoke_test.py) for a real-AWS latency check, and a [deployment guide](docs/DEPLOYMENT.md)
- Restricted ECS Fargate deployment and manual GitHub Actions image-build/deploy workflow; live status and RAG verification caveat are documented in the deployment guide
- 91 backend tests (98% coverage) + 31 frontend tests + 8 end-to-end tests

**AWS deployment & CI/CD** ([diagram](docs/diagrams/aws-deployment.html), [guide](docs/GITHUB_ACTIONS_AWS.md))
- **ECS Fargate** in `eu-north-1`: one task runs nginx (React build) and FastAPI, with SQLite on encrypted EFS, images in ECR and logs in CloudWatch
- **No stored AWS keys**: GitHub Actions authenticates through OIDC. The trust policies accept both GitHub subject formats and only tokens from the `aws` GitHub Environment
- Two separate roles: a **read-only verify role** and a **deploy role** (ECR push + ECS update only). The runtime task role holds the S3 and Bedrock permissions
- **`aws-verify.yml`**: fails fast on missing variables, then runs [`aws_smoke_check.py`](backend/scripts/aws_smoke_check.py): STS identity, S3 bucket, Knowledge Base `ACTIVE`, model exists
- **`deploy-ecs.yml`**: manual workflow that builds and pushes both images tagged with the commit SHA, registers the task definition and updates the service
- CloudFormation: [`infra/ecs-deployment-foundation.yaml`](infra/ecs-deployment-foundation.yaml) (EFS, security groups, roles, repositories, logs) and [`infra/github-oidc/github-oidc-role.yaml`](infra/github-oidc/github-oidc-role.yaml) (verify role)
- [`infra/bootstrap-aws.sh`](infra/bootstrap-aws.sh): one script that creates the bucket, deploys the verify role and sets the GitHub variables
- Not built yet: load balancer and HTTPS. The task's public IP changes when ECS replaces it

## 📁 Project structure

```
smartpdf-bedrock-assistant/
├── backend/
│   ├── app/
│   │   ├── main.py            # app factory
│   │   ├── core/              # settings, errors, logging, metrics, rate limits
│   │   ├── api/routes/        # thin HTTP routes
│   │   ├── services/          # business logic, validation, indexing lifecycle
│   │   ├── clients/           # boto3 wrappers (S3, Bedrock)
│   │   ├── repositories/      # document metadata (SQLite)
│   │   └── schemas/           # Pydantic models
│   ├── tests/                 # pytest suite
│   ├── Dockerfile
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── api/               # axios client + endpoint wrappers
│   │   ├── hooks/             # useDocuments, useChat
│   │   ├── components/        # UploadDropzone, DocumentList, ChatPanel, CitationList…
│   │   └── styles/            # SCSS partials + Bootstrap overrides
│   ├── e2e/                   # Playwright end-to-end tests
│   ├── Dockerfile + nginx.conf
│   └── .env.example
├── docs/
│   ├── REQUIREMENTS.md        # end-to-end requirements
│   ├── AWS_SETUP.md           # free-tier friendly AWS guide
│   ├── DEPLOYMENT.md          # Docker / EC2 / ECS deployment and operations
│   ├── GITHUB_ACTIONS_AWS.md  # GitHub Actions ↔ AWS (OIDC roles and workflows)
│   ├── PLAN.md                # phased delivery plan
│   ├── diagrams/              # interactive HTML diagrams (per phase + aws-deployment)
│   └── images/                # diagram screenshots
├── infra/
│   ├── iam-policy.json        # least-privilege IAM policy
│   ├── ecs-deployment-foundation.yaml  # EFS, security groups, roles, ECR, logs
│   ├── ecs/task-definition.json        # two-container Fargate task template
│   ├── github-oidc/           # OIDC verify role (CloudFormation)
│   └── bootstrap-aws.sh       # bucket + role + GitHub variables
├── scripts/                   # e2e.sh, smoke_test.py
├── docker-compose.yml
├── .github/workflows/         # ci.yml, aws-verify.yml, deploy-ecs.yml
├── .claude/                   # Claude Code skills and agents
└── CLAUDE.md                  # project guide for AI-assisted development
```

## 🚀 Getting started

### Quick start with Docker

```bash
cp backend/.env.example backend/.env   # optional: add your AWS ids (docs/AWS_SETUP.md)
docker compose up --build
```

Open http://localhost:8080. Without AWS configured you can upload and manage PDFs, and a banner explains that questions unlock once Bedrock is set up. See [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) for Docker, EC2, and ECS deployment and operations.

### Local development

Prerequisites:
- Python 3.11+
- Node.js 20+
- An AWS account with Amazon Bedrock access (only to run against real AWS; the tests don't need it)

#### Run the backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env        # set S3_BUCKET etc.
```

```bash
uvicorn app.main:create_app --factory --reload --port 8000
```

API docs (Swagger UI): http://localhost:8000/docs

#### Run the frontend

```bash
cd frontend
npm install
cp .env.example .env        # VITE_API_BASE_URL=http://localhost:8000/api/v1
npm run dev
```

Open http://localhost:5173. Without AWS configured you can upload and manage PDFs; a banner explains that questions unlock once Bedrock is set up.

### Run the tests

```bash
cd backend && pytest && ruff check app tests
```

```bash
cd frontend && npm test && npm run lint
```

End-to-end (moto S3 + real API + production React build + Playwright):

```bash
pip install -r backend/requirements-dev.txt && (cd frontend && npx playwright install chromium)
```

```bash
scripts/e2e.sh
```

After setting up AWS, check the real integration and its latency:

```bash
python scripts/smoke_test.py --pdf path/to/notes.pdf --cleanup
```

### AWS setup

Follow [`docs/AWS_SETUP.md`](docs/AWS_SETUP.md): budget alert, S3 bucket, Bedrock models, Knowledge Base with S3 Vectors, a least-privilege IAM policy and clean-up steps. AWS credentials are never stored in the repository; the app uses the standard AWS credential chain.

> The AWS setup guide includes generic examples for a new account; the restricted live ECS
> environment is in `eu-north-1`. Check [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) before
> reusing example region or resource values.

To wire GitHub Actions to AWS (OIDC roles, the `aws` environment variables, the verify and deploy workflows), follow [`docs/GITHUB_ACTIONS_AWS.md`](docs/GITHUB_ACTIONS_AWS.md). Run **AWS verify** from the Actions tab and expect four `PASS` lines.

## 🛡️ Security & cost protections

- Uploads are validated (extension, PDF signature, size) and file names sanitised; PDFs are encrypted at rest in S3
- Every Bedrock search is filtered to the selected document
- AI endpoints have per-client and daily request limits (`429 RATE_LIMITED` with `Retry-After`)
- Containers: non-root API, private backend port, nginx with CSP, `X-Frame-Options`, `nosniff` and `Referrer-Policy`
- No credentials in code or images; least-privilege IAM policy in [`infra/iam-policy.json`](infra/iam-policy.json)
- Every request is traceable by `X-Request-ID` across logs and error responses

## 🔌 API

| Method | Endpoint | Description | Phase |
|---|---|---|---|
| `GET` | `/api/v1/health` | Liveness | 1 ✅ |
| `GET` | `/api/v1/health/ready` | Readiness (configuration checks) | 1 ✅ |
| `POST` | `/api/v1/documents` | Upload a PDF (`multipart/form-data`, field `file`) | 1 ✅ |
| `GET` | `/api/v1/documents` | List documents | 1 ✅ |
| `GET` | `/api/v1/documents/{id}` | Document details | 1 ✅ |
| `DELETE` | `/api/v1/documents/{id}` | Delete a document | 1 ✅ |
| `GET` | `/api/v1/documents/{id}/status` | Indexing status (refreshed from Bedrock) | 2 ✅ |
| `POST` | `/api/v1/documents/{id}/reindex` | Retry failed indexing | 2 ✅ |
| `POST` | `/api/v1/documents/{id}/chat` | Ask a question (answer + page citations) | 3 ✅ |
| `GET` | `/api/v1/documents/{id}/chat` | Chat history | 3 ✅ |
| `DELETE` | `/api/v1/documents/{id}/chat` | Clear chat / start new session | 3 ✅ |
| `GET` | `/api/v1/actions` | List study tools | 5 ✅ |
| `POST` | `/api/v1/documents/{id}/actions/{action}` | Run `summary`, `topics` or `questions` | 5 ✅ |
| `GET` | `/api/v1/metrics` | Counters and average latencies | 5 ✅ |

Questions and study tools can return `429 RATE_LIMITED` when the cost guard limits are reached (Phase 6).

Example upload:

```bash
curl -F "file=@notes.pdf" http://localhost:8000/api/v1/documents
```

```json
{
  "id": "3f1c…",
  "filename": "notes.pdf",
  "size_bytes": 482113,
  "status": "UPLOADED",
  "error_message": null,
  "created_at": "2026-11-30T10:00:00Z",
  "updated_at": "2026-11-30T10:00:00Z"
}
```

Example question:

```bash
curl -X POST http://localhost:8000/api/v1/documents/3f1c…/chat \
  -H "Content-Type: application/json" \
  -d '{"question": "What is machine learning?"}'
```

```json
{
  "id": "a81e…",
  "question": "What is machine learning?",
  "answer": "Machine learning is a branch of AI where computers learn patterns from data…",
  "session_id": "c5b2…",
  "citations": [
    {"page": 4, "excerpt": "Machine learning is the study of algorithms that improve through experience…", "source_uri": "s3://…/notes.pdf"}
  ],
  "created_at": "2026-11-30T10:05:00Z"
}
```

## 🎯 Learning goals

1. Understand Amazon Bedrock and foundation models
2. Integrate AWS services with Python (Boto3)
3. Understand embeddings and vector search
4. Implement Retrieval-Augmented Generation (RAG)
5. Build a practical AI application with React and FastAPI
6. Generate context-aware answers with document references

## 🤖 AI-assisted development

This project is developed with [Claude Code](https://claude.com/claude-code). The repository includes:
- [`CLAUDE.md`](CLAUDE.md): architecture rules, conventions and the branch-per-phase workflow
- [`.claude/skills/`](.claude/skills/): reusable workflows (phase workflow, diagrams, FastAPI endpoints, Bedrock RAG, React components)
- [`.claude/agents/`](.claude/agents/): specialised agents (backend, frontend, Bedrock architect, testing, code review)

## 👤 Author

[@shashikanth077](https://github.com/shashikanth077)

⭐ If you find this project useful, consider giving it a star!
