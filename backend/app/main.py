"""SmartPDF FastAPI application factory.

Run with: uvicorn app.main:create_app --factory --reload --port 8000
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.clients.aws import make_client
from app.clients.s3_client import S3Client
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.repositories.document_repository import DocumentRepository
from app.services.document_service import DocumentService


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

    app = FastAPI(title=settings.app_name, version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["*"],
    )
    register_error_handlers(app)

    repository = DocumentRepository(settings.database_path)
    storage = S3Client(make_client("s3", settings.aws_region), settings.s3_bucket)
    app.state.settings = settings
    app.state.document_service = DocumentService(
        repository, storage, settings.s3_prefix, settings.max_upload_bytes
    )

    app.include_router(api_router, prefix=settings.api_prefix)
    return app

