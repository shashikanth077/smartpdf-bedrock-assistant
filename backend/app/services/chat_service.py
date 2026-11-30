"""Question answering over one READY document (FR-03, FR-04, FR-06)."""

import logging
import time
import uuid
from datetime import UTC, datetime

from app.clients.bedrock_rag_client import BedrockRagClient
from app.clients.s3_client import S3Client
from app.core.errors import AINotConfiguredError, DocumentNotReadyError
from app.repositories.chat_repository import ChatRepository
from app.schemas.chat import ChatMessage
from app.schemas.document import DocumentStatus
from app.services.document_service import DocumentService

logger = logging.getLogger(__name__)


class ChatService:
    def __init__(
        self,
        documents: DocumentService,
        history: ChatRepository,
        storage: S3Client,
        rag: BedrockRagClient | None,
    ) -> None:
        self._documents = documents
        self._history = history
        self._storage = storage
        self._rag = rag

    def ask(self, document_id: str, question: str, session_id: str | None) -> ChatMessage:
        doc = self._documents.get(document_id)  # 404 if unknown
        if doc.status != DocumentStatus.READY:
            # Give the indexer a chance to finish before refusing (FR-02.4).
            doc = self._documents.refresh_status(document_id)
        if doc.status != DocumentStatus.READY:
            raise DocumentNotReadyError(
                f"The document is {doc.status.value.lower()}; ask again once it is ready."
            )
        if self._rag is None:
            raise AINotConfiguredError()

        started = time.perf_counter()
        result = self._rag.ask(question, self._storage.uri(doc.s3_key), session_id)
        logger.info(
            "Answered document=%s citations=%d latency_ms=%d",
            doc.id, len(result.citations), (time.perf_counter() - started) * 1000,
        )
        msg = ChatMessage(
            id=str(uuid.uuid4()), document_id=doc.id, question=question,
            answer=result.answer or "I couldn't find that in this document.",
            citations=result.citations, session_id=result.session_id,
            created_at=datetime.now(UTC),
        )
        return self._history.add(msg)

    def history(self, document_id: str) -> list[ChatMessage]:
        self._documents.get(document_id)
        return self._history.list_for_document(document_id)

    def clear(self, document_id: str) -> None:
        """FR-06.3: clearing the chat also forgets the Bedrock session (client drops its id)."""
        self._documents.get(document_id)
        self._history.delete_for_document(document_id)
