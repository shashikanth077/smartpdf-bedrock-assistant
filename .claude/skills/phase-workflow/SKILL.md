---
name: phase-workflow
description: Start, execute and finish a SmartPDF delivery phase – creates the feature/phase-N branch, implements against REQUIREMENTS.md, adds tests and the phase diagram, updates PLAN.md, commits and pushes. Use when asked to "start phase N", "next phase" or "finish phase".
---

# Phase workflow

## Start
1. Read `docs/PLAN.md` – find the phase row (branch name, requirements, scope).
2. Read the referenced requirement IDs in `docs/REQUIREMENTS.md`.
3. Branch from the previous phase branch:
   ```bash
   git fetch origin
   git checkout feature/phase-<n-1>-<slug>   # or current tip
   git checkout -b feature/phase-<n>-<slug>
   ```
   Branch names MUST start with `feature/`.

## Execute
- Backend work → follow `fastapi-endpoint` and `bedrock-rag` skills.
- Frontend work → follow `react-component` skill.
- Write tests alongside code; AWS is always mocked (moto / botocore Stubber).
- Keep routes thin; logic in services; boto3 in clients.

## Finish (Definition of Done)
1. `cd backend && pytest && ruff check app tests` (and `npm test && npm run lint` for frontend).
2. Create `docs/diagrams/phase-<n>-<slug>.html` using the `phase-diagram` skill.
3. Update the status column in `docs/PLAN.md` (this phase ✅, next phase ⏳ Next).
4. Commit with a message like `Phase <n>: <summary> (FR-xx)`.
5. `git push -u origin feature/phase-<n>-<slug>`.
