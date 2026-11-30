# CLAUDE.md – SmartPDF AI PDF Chat Assistant

Upload PDFs, ask questions, get answers grounded in the document (RAG via Amazon Bedrock
Knowledge Bases) with page citations.

- Requirements: `docs/REQUIREMENTS.md` (IDs like FR-01.4 — cite them in commits/tests).
- Phase plan & status: `docs/PLAN.md`.
- Per-phase interactive diagrams: `docs/diagrams/phase-<n>-<slug>.html`.

## Stack
| Layer | Tech |
|---|---|
| Frontend | React 18 + Vite, Bootstrap 5, SCSS (`frontend/`, from Phase 4) |
| Backend | Python 3.11+, FastAPI, Pydantic v2, boto3 (`backend/`) |
| AI | Amazon Bedrock: Knowledge Base (S3 data source, Titan Embeddings v2), RetrieveAndGenerate with Claude / Amazon Nova |
| Storage | S3 for PDFs, SQLite metadata (repository interface, DynamoDB-ready) |

## Branching workflow (mandatory)
- Every phase gets a new branch: `feature/phase-<n>-<slug>` (see PLAN.md for names),
  branched from the previous phase branch.
- Each phase must end with: tests green, diagram HTML added, PLAN.md status updated,
  **README.md updated** (public GitHub showcase: badges, status table, features, API), push
  with `git push -u origin <branch>`.
- Use the `phase-workflow` skill to start/finish a phase.

## Backend layout & rules
```
backend/app/
  main.py            # app factory: create_app()
  core/              # config, errors (AppError + handlers), logging, metrics, middleware
  api/routes/        # thin FastAPI routers – no AWS calls here
  services/          # business logic (validation, orchestration)
  clients/           # boto3 wrappers (S3, Bedrock agent, Bedrock agent runtime)
  repositories/      # persistence (DocumentRepository – SQLite)
  schemas/           # Pydantic request/response models
backend/tests/       # pytest; AWS mocked with moto / botocore Stubber
```
- Routes depend on services through `app/api/deps.py` (FastAPI `Depends`) so tests can override.
- All errors raise `AppError` subclasses → JSON `{"error": {"code", "message"}}`.
- Never hard-code AWS ids/regions; read from `Settings` (env vars, see `backend/.env.example`).
- Never log file contents or credentials. Log with `extra={...}` structured fields; the
  request id is added automatically (`app/core/logging.py`).
- Bedrock KB retrieval must always filter by the document's source URI
  (`x-amz-bedrock-kb-source-uri`) so answers are scoped to the selected document.

## Commands
```bash
cd backend && python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
pytest                      # tests + coverage
ruff check app tests        # lint
uvicorn app.main:create_app --factory --reload --port 8000
```
Frontend (Phase 4+): `cd frontend && npm install && npm run dev | npm test | npm run lint`.
End-to-end: `scripts/e2e.sh` (moto S3 + API + Playwright; in this sandbox set
`PW_CHROMIUM_PATH=/opt/pw-browsers/chromium PYTHON=backend/.venv/bin/python`).
Full stack: `docker compose up --build` → http://localhost:8080. Real-AWS check:
`python scripts/smoke_test.py --pdf <file>`. CI: `.github/workflows/ci.yml`.

## Conventions
- Python: type hints everywhere, ruff (line length 100), no bare `except`.
- Tests named `test_<behaviour>`; reference requirement IDs in docstrings when useful.
- React: function components + hooks, SCSS partials in `src/styles/`, Bootstrap utility
  classes first, accessible labels on every control.
- Diagrams: self-contained HTML (inline CSS/JS/SVG), light + dark theme, interactive
  (clickable nodes with detail panel, step-through for sequences). Use the
  `phase-diagram` skill.

## Agents & skills in this repo
- Agents (`.claude/agents/`): `backend-engineer`, `frontend-engineer`,
  `bedrock-architect`, `test-engineer`, `code-reviewer`.
- Skills (`.claude/skills/`): `phase-workflow`, `phase-diagram`, `fastapi-endpoint`,
  `bedrock-rag`, `react-component`.
