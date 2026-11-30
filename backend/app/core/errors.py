"""Application error hierarchy and the JSON error envelope {"error": {"code", "message"}}."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import request_id_var

logger = logging.getLogger(__name__)


class AppError(Exception):
    code: str = "INTERNAL_ERROR"
    status_code: int = 500
    default_message: str = "An unexpected error occurred."

    def __init__(self, message: str | None = None, headers: dict[str, str] | None = None) -> None:
        self.message = message or self.default_message
        self.headers = headers
        super().__init__(self.message)


class InvalidFileTypeError(AppError):
    code, status_code = "INVALID_FILE_TYPE", 400
    default_message = "Only PDF files are supported."


class EmptyFileError(AppError):
    code, status_code = "EMPTY_FILE", 400
    default_message = "The uploaded file is empty."


class FileTooLargeError(AppError):
    code, status_code = "FILE_TOO_LARGE", 413
    default_message = "The uploaded file is too large."


class DocumentNotFoundError(AppError):
    code, status_code = "DOCUMENT_NOT_FOUND", 404
    default_message = "Document not found."


class DocumentNotReadyError(AppError):
    code, status_code = "DOCUMENT_NOT_READY", 409
    default_message = "The document is still being processed."


class IngestionInProgressError(AppError):
    code, status_code = "INGESTION_IN_PROGRESS", 409
    default_message = "Another indexing job is already running. Please retry shortly."


class InvalidStateError(AppError):
    code, status_code = "INVALID_STATE", 409
    default_message = "This action is not allowed in the document's current state."


class AINotConfiguredError(AppError):
    code, status_code = "AI_NOT_CONFIGURED", 503
    default_message = "Question answering is not configured on this server yet."


class RateLimitedError(AppError):
    code, status_code = "RATE_LIMITED", 429
    default_message = "Too many questions. Please wait a moment and try again."


class StorageError(AppError):
    code, status_code = "STORAGE_ERROR", 502
    default_message = "Document storage is unavailable. Please try again."


class BedrockError(AppError):
    code, status_code = "BEDROCK_ERROR", 502
    default_message = "The AI service is unavailable. Please try again."


def error_body(code: str, message: str) -> dict:
    """Envelope used by every error; request_id lets users quote a reference (NFR-05)."""
    return {"error": {"code": code, "message": message, "request_id": request_id_var.get()}}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(exc.code, exc.message),
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(p) for p in first.get("loc", []))
        msg = f"{loc}: {first.get('msg', 'invalid request')}" if loc else "Invalid request."
        return JSONResponse(status_code=422, content=error_body("VALIDATION_ERROR", msg))

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error", exc_info=exc)
        body = error_body(AppError.code, AppError.default_message)
        return JSONResponse(status_code=500, content=body)
