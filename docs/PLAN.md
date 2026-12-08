# SmartPDF – Delivery Plan

Each phase is delivered on its own branch named `feature/phase-<n>-<slug>`, branched from the
previous phase's branch, and ships with:

1. Working code + tests (green `pytest` / `npm test`).
2. An interactive HTML diagram at `docs/diagrams/phase-<n>-<slug>.html`.
3. An updated status row in this file and an updated `README.md`.

See `docs/REQUIREMENTS.md` for requirement IDs referenced below.

## Phase overview

| Phase | Branch | Goal | Requirements | Status |
|---|---|---|---|---|
| 0 | `feature/phase-0-foundation` | Requirements, plan, CLAUDE.md, skills, agents, architecture diagram | – | ✅ Done |
| 1 | `feature/phase-1-backend-upload` | FastAPI scaffold, config, error envelope, health, PDF upload → S3, document CRUD | FR-01, FR-07 | ✅ Done |
| 2 | `feature/phase-2-document-processing` | Bedrock KB ingestion job, status polling, job serialisation | FR-02 | ✅ Done |
| 3 | `feature/phase-3-rag-chat` | RetrieveAndGenerate scoped to document, citations with page numbers, sessions | FR-03, FR-04 | ✅ Done |
| 4 | `feature/phase-4-frontend` | React + Vite + Bootstrap 5 + SCSS: upload, document list, chat, citations | FR-06, FR-01.7, FR-04.3 | ✅ Done |
| 5 | `feature/phase-5-study-tools` | Summary / topics / 5 questions actions, prompt templates, logging & metrics | FR-05, NFR-05 | ✅ Done |
| 6 | `feature/phase-6-hardening-deploy` | IaC notes (KB, S3, IAM), Docker, CI, e2e test, perf check | NFR-01, NFR-06 | ✅ Done |

## Phase details

### Phase 0 – Foundation
- `docs/REQUIREMENTS.md`, `docs/PLAN.md`, `CLAUDE.md`.
- `.claude/skills/` – phase workflow, diagram, FastAPI endpoint, Bedrock RAG, React component.
- `.claude/agents/` – backend, frontend, AWS/Bedrock architect, test engineer, reviewer.
- Diagram: `docs/diagrams/phase-0-architecture.html` (system architecture + roadmap).

### Phase 1 – Backend scaffold & PDF upload
- `backend/app` layered layout: `api/` → `services/` → `clients/` + `repositories/`.
- `Settings` via pydantic-settings; `.env.example`.
- Error envelope + `AppError` hierarchy.
- `POST/GET/DELETE /api/v1/documents`, `GET /api/v1/health[/ready]`.
- Validation: extension, `%PDF-` magic bytes, size limit, empty file.
- S3 upload with SSE, filename sanitisation, sha256.
- SQLite `DocumentRepository`.
- Tests with `moto` (S3) and FastAPI `TestClient`.
- Diagram: `docs/diagrams/phase-1-backend-upload.html` (upload sequence + validation flow).
- Result: 30 tests passing, 97 % coverage, `ruff` clean. Run with
  `uvicorn app.main:create_app --factory --reload --port 8000` (Swagger at `/docs`).

### Phase 2 – Document processing (Bedrock KB ingestion)
- `BedrockKnowledgeBaseClient.start_ingestion_job / get_ingestion_job`.
- On upload → start ingestion → status `INDEXING`.
- `GET /documents/{id}/status` refreshes from Bedrock (`COMPLETE` → `READY`, `FAILED` → `FAILED`).
- Handle `ConflictException` (job already running) with queue/retry.
- Infra guide: KB with S3 data source, Titan Embeddings v2, default chunking, OpenSearch Serverless or S3 Vectors.
- Diagram: ingestion pipeline + status state machine.
- Free-tier decisions (see `docs/AWS_SETUP.md`): S3 Vectors store, Titan Embeddings v2, Nova Lite.
- Result: 49 tests passing, 97 % coverage. App runs without AWS (documents stay `UPLOADED`).

### Phase 3 – RAG chat
- `ChatService.ask(document_id, question, session_id)` → `retrieve_and_generate` with
  `vectorSearchConfiguration.filter.equals{key: x-amz-bedrock-kb-source-uri, value: s3://…}`.
- Grounded prompt template; map citations → `{page, excerpt, source_uri, score}`.
- 409 when not `READY`.
- Diagram: RAG sequence (retrieve → augment → generate → cite).
- Also delivered: chat history in SQLite (`GET`/`DELETE /documents/{id}/chat`), expired-session
  retry, cost knobs (`RAG_*` settings), `503 AI_NOT_CONFIGURED` when no model is set.
- Result: 67 tests passing, 98 % coverage; request shape verified with botocore Stubber.

### Phase 4 – Frontend
- Vite + React 18, Bootstrap 5, SCSS modules/partials, axios API client.
- Components: `UploadDropzone`, `DocumentList`, `StatusBadge`, `ChatPanel`, `MessageBubble`, `CitationList`.
- Polling hook for status; accessible chat.
- Vitest + Testing Library.
- Diagram: component tree + data flow.
- Also delivered: demo-mode banner (readiness check), suggested study questions, light/dark theme.
- Result: 29 Vitest tests, ESLint clean, production build OK; Playwright run of upload → INDEXING →
  READY → ask → cited answer → follow-up → reload against the real FastAPI app (S3 mocked, Bedrock faked).

### Phase 5 – Study tools & observability
- Prompt templates for summary/topics/questions; `/actions/{action}` endpoint.
- Request-id middleware, structured logs, latency metrics.
- Diagram: action templates flow.
- Also delivered: `GET /actions` (UI buttons come from the backend), `X-Request-ID` in headers,
  logs and error envelopes, JSON log format, `GET /metrics`, SQLite migration for the new
  `action` column, "Reference" id shown in UI errors.
- Result: 85 backend tests (98 % coverage), 31 frontend tests; Playwright run of the study tools.

### Phase 6 – Hardening & deployment
- Dockerfiles + docker-compose; GitHub Actions CI (lint + tests).
- IAM policy JSON, infra setup guide.
- Diagram: deployment topology.
- Delivered: backend/frontend Dockerfiles (non-root API, nginx with CSP + security headers,
  `/api` proxy), `docker-compose.yml`, GitHub Actions CI (lint, unit, Playwright e2e with moto S3,
  Docker smoke test), AI cost guard (per-client + daily limits, 429 + Retry-After),
  `infra/iam-policy.json`, `scripts/smoke_test.py` for real-AWS latency checks (NFR-01),
  `docs/DEPLOYMENT.md`, and a manual GitHub Actions ECS build/push/deploy workflow.
- Result: 91 backend tests (98 %), 31 frontend unit tests, 8 Playwright e2e tests; images built
  and the stack smoke-tested locally. A restricted ECS deployment is live in `eu-north-1`.
  UI/API routes, ingestion and a grounded answer were verified end to end on 2026-12-05. Known
  gaps: vectors become searchable about 50 s after `READY`, and page citations are
  chunk-level. See `docs/DEPLOYMENT.md`.

## Definition of Done (every phase)
- Tests pass and new code has tests.
- `ruff check` clean (backend) / `npm run lint` clean (frontend, from Phase 4).
- Diagram HTML opens standalone (no build step, no network required except optional fonts).
- PLAN.md status updated; README.md updated (status, features, API, diagram screenshot); branch pushed.
