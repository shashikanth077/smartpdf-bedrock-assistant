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
   Run `scripts/e2e.sh` when UI or API behaviour changed; CI (`.github/workflows/ci.yml`) runs
   all of this plus a Docker smoke test on push.
2. Create `docs/diagrams/phase-<n>-<slug>.html` using the `phase-diagram` skill.
3. Update the status column in `docs/PLAN.md` (this phase ✅, next phase ⏳ Next).
4. Update `README.md` (it's the owner's public GitHub showcase, so keep it polished):
   - status badges (tests count, coverage, "Phase N of 6 complete") and the project status table
   - "Features delivered so far": add a section for this phase
   - API table (mark delivered endpoints ✅), project structure, getting-started commands
   - add a screenshot of the new diagram to `docs/images/phase-<n>-<slug>.png`
     (Playwright, deviceScaleFactor 2, screenshot of `.layout`) and link it in the diagrams table
   - AWS setup section: the owner will configure AWS later. Document the steps, never claim
     the app was run against real AWS.
5. Commit with a message like `Phase <n>: <summary> (FR-xx)`.
6. `git push -u origin feature/phase-<n>-<slug>`.
