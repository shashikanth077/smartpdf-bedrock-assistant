---
name: fastapi-endpoint
description: Add or change a SmartPDF FastAPI endpoint following the project's layered pattern (schema → service → route → deps → tests). Use for any backend API work.
---

# Adding a FastAPI endpoint

1. **Schema** – Pydantic v2 models in `backend/app/schemas/<area>.py`
   (`model_config = ConfigDict(from_attributes=True)` for ORM-like objects).
2. **Errors** – reuse or add an `AppError` subclass in `backend/app/core/errors.py`
   with `code`, `status_code`; never raise `HTTPException` from services.
3. **Client** – any AWS call goes in `backend/app/clients/` and converts
   `botocore.exceptions.ClientError` into an `AppError` (`STORAGE_ERROR` / `BEDROCK_ERROR`).
4. **Service** – business logic in `backend/app/services/`; constructor-injected
   dependencies (clients, repository, settings) so tests can pass fakes.
5. **Route** – thin router in `backend/app/api/routes/`, `response_model` set, correct
   status code, dependencies from `backend/app/api/deps.py`. Register in `api/router.py`.
6. **Tests** – `backend/tests/test_<area>.py` using the `client` fixture from
   `conftest.py` (moto-backed S3, temp SQLite). Cover happy path + every error code.
7. Update the API table in `docs/REQUIREMENTS.md` §6.1 if a new route was added.
