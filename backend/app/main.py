"""SmartPDF FastAPI application factory.

Run with: uvicorn app.main:create_app --factory --reload --port 8000
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.clients.aws import make_client
from app.clients.bedrock_kb_client import BedrockKnowledgeBaseClient
from app.clients.bedrock_rag_client import BedrockRagClient
from app.clients.s3_client import S3Client
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.core.metrics import Metrics
from app.core.middleware import RequestContextMiddleware
from app.core.rate_limit import AIRateLimiter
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
    configure_logging(settings.log_level, settings.log_format)
    metrics = Metrics()

    app = FastAPI(title=settings.app_name, version="1.0.0")
    app.add_middleware(RequestContextMiddleware, metrics=metrics)
    app.add_middleware(  # added last = outermost, so CORS headers also cover errors
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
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
        metrics=metrics,
    )
    app.state.settings = settings
    app.state.metrics = metrics
    app.state.ai_rate_limiter = AIRateLimiter(
        settings.ai_requests_per_minute_per_client, settings.ai_requests_per_day
    )
    app.state.document_service = documents
    app.state.chat_service = ChatService(
        documents, chat_history, storage, rag_client,
        metrics=metrics,
        action_number_of_results=settings.rag_action_number_of_results,
        action_max_tokens=settings.rag_action_max_tokens,
    )

    app.include_router(api_router, prefix=settings.api_prefix)
    return app

