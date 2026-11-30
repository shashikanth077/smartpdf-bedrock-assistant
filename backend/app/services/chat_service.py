"""Question answering and study tools over one READY document (FR-03 – FR-06)."""

import logging
import time
import uuid
from datetime import UTC, datetime

from app.clients.bedrock_rag_client import BedrockRagClient, RagAnswer
from app.clients.s3_client import S3Client
from app.core.errors import AINotConfiguredError, BedrockError, DocumentNotReadyError
from app.core.metrics import Metrics
from app.repositories.chat_repository import ChatRepository
from app.schemas.chat import ChatMessage
from app.schemas.document import Document, DocumentStatus
from app.services.document_service import DocumentService
from app.services.study_actions import STUDY_ACTIONS, StudyActionKey

logger = logging.getLogger(__name__)

NOT_FOUND_ANSWER = "I couldn't find that in this document."


class ChatService:
    def __init__(
        self,
        documents: DocumentService,
        history: ChatRepository,
        storage: S3Client,
        rag: BedrockRagClient | None,
        *,
        metrics: Metrics | None = None,
        action_number_of_results: int = 12,
        action_max_tokens: int = 1000,
    ) -> None:
        self._documents = documents
        self._history = history
        self._storage = storage
        self._rag = rag
        self._metrics = metrics or Metrics()
        self._action_n = action_number_of_results
        self._action_max_tokens = action_max_tokens

    def ask(self, document_id: str, question: str, session_id: str | None) -> ChatMessage:
        doc = self._ready_document(document_id)
        result = self._generate(doc, question, session_id, kind="question")
        self._metrics.incr("questions_total")
        return self._save(doc, question, result, action=None)

    def run_action(
        self, document_id: str, key: StudyActionKey, session_id: str | None = None
    ) -> ChatMessage:
        """FR-05: summary / topics / questions using backend prompt templates."""
        action = STUDY_ACTIONS[key]
        doc = self._ready_document(document_id)
        result = self._generate(
            doc, action.query, session_id, kind=f"action:{key.value}",
            prompt_template=action.prompt_template,
            number_of_results=self._action_n,
            max_tokens=self._action_max_tokens,
        )
        self._metrics.incr("study_actions_total")
        return self._save(doc, action.label, result, action=key.value)

    def history(self, document_id: str) -> list[ChatMessage]:
        self._documents.get(document_id)
        return self._history.list_for_document(document_id)

    def clear(self, document_id: str) -> None:
        """FR-06.3: clearing the chat also forgets the Bedrock session (client drops its id)."""
        self._documents.get(document_id)
        self._history.delete_for_document(document_id)

    # --- helpers -------------------------------------------------------------------------
    def _ready_document(self, document_id: str) -> Document:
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
        return doc

    def _generate(
        self, doc: Document, text: str, session_id: str | None, *, kind: str, **overrides
    ) -> RagAnswer:
        started = time.perf_counter()
        try:
            result = self._rag.ask(text, self._storage.uri(doc.s3_key), session_id, **overrides)
        except BedrockError:
            self._metrics.incr("bedrock_errors_total")
            raise
        latency_ms = (time.perf_counter() - started) * 1000
        self._metrics.record_answer(latency_ms)
        logger.info(
            "Answered %s for document %s", kind, doc.id,
            extra={"event": "rag_answer", "kind": kind, "document_id": doc.id,
                   "citations": len(result.citations), "latency_ms": round(latency_ms, 1)},
        )
        return result

    def _save(
        self, doc: Document, question: str, result: RagAnswer, *, action: str | None
    ) -> ChatMessage:
        msg = ChatMessage(
            id=str(uuid.uuid4()), document_id=doc.id, question=question,
            answer=result.answer or NOT_FOUND_ANSWER, citations=result.citations,
            session_id=result.session_id, action=action, created_at=datetime.now(UTC),
        )
        return self._history.add(msg)
