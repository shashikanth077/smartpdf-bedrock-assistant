"""SmartPDF FastAPI application factory.

Run with: uvicorn app.main:create_app --factory --reload --port 8000
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.clients.aws import make_client
from app.clients.bedrock_kb_client import BedrockKnowledgeBaseClient
from app.clients.bedrock_rag_client import BedrockRagClient
from app.clients.s3_client import S3Client
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.repositories.chat_repository import ChatRepository
from app.repositories.document_repository import DocumentRepository
from app.services.chat_service import ChatService
from app.services.document_service import DocumentService
from app.services.ingestion_service import IngestionService


def create_app(
    settings: Settings | None = None,
    *,
    kb_client: BedrockKnowledgeBaseClient | None = None,
    rag_client: BedrockRagClient | None = None,
) -> FastAPI:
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
    if kb_client is None and settings.kb_configured:
        kb_client = BedrockKnowledgeBaseClient(
            make_client("bedrock-agent", settings.aws_region),
            settings.bedrock_kb_id,
            settings.bedrock_data_source_id,
        )
    ingestion = IngestionService(repository, kb_client)  # disabled while kb_client is None
    if rag_client is None and settings.rag_configured:
        rag_client = BedrockRagClient(
            make_client("bedrock-agent-runtime", settings.aws_region),
            settings.bedrock_kb_id,
            settings.bedrock_model_arn,
            number_of_results=settings.rag_number_of_results,
            max_tokens=settings.rag_max_tokens,
            temperature=settings.rag_temperature,
        )
    chat_history = ChatRepository(settings.database_path)
    documents = DocumentService(
        repository, storage, ingestion, settings.s3_prefix, settings.max_upload_bytes,
        chat_history=chat_history,
    )
    app.state.settings = settings
    app.state.document_service = documents
    app.state.chat_service = ChatService(documents, chat_history, storage, rag_client)

    app.include_router(api_router, prefix=settings.api_prefix)
    return app

