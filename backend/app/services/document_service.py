"""Document use-cases: upload, list, get, delete (FR-01)."""

import hashlib
import logging
import uuid
from datetime import UTC, datetime

from app.clients.s3_client import S3Client
from app.core.errors import DocumentNotFoundError, InvalidStateError
from app.core.metrics import Metrics
from app.repositories.chat_repository import ChatRepository
from app.repositories.document_repository import DocumentRepository
from app.schemas.document import Document, DocumentStatus
from app.services.ingestion_service import IngestionService
from app.services.pdf_validation import sanitize_filename, validate_pdf

logger = logging.getLogger(__name__)


class DocumentService:
    def __init__(
        self,
        repository: DocumentRepository,
        storage: S3Client,
        ingestion: IngestionService,
        s3_prefix: str,
        max_bytes: int,
        chat_history: ChatRepository | None = None,
        metrics: Metrics | None = None,
    ) -> None:
        self._repo = repository
        self._storage = storage
        self._ingestion = ingestion
        self._prefix = s3_prefix.strip("/")
        self._max_bytes = max_bytes
        self._chat_history = chat_history
        self._metrics = metrics or Metrics()

    def upload(self, filename: str | None, data: bytes) -> Document:
        validate_pdf(filename, data, self._max_bytes)
        doc_id = str(uuid.uuid4())
        safe_name = sanitize_filename(filename)
        key = f"{self._prefix}/{doc_id}/{safe_name}" if self._prefix else f"{doc_id}/{safe_name}"
        digest = hashlib.sha256(data).hexdigest()

        self._storage.put_pdf(key, data, metadata={"document-id": doc_id, "sha256": digest})

        now = datetime.now(UTC)
        doc = Document(
            id=doc_id, filename=safe_name, s3_key=key, size_bytes=len(data), sha256=digest,
            status=DocumentStatus.UPLOADED, created_at=now, updated_at=now,
        )
        self._repo.add(doc)
        self._metrics.incr("uploads_total")
        logger.info(
            "Uploaded document %s", doc_id,
            extra={"event": "upload", "document_id": doc_id, "size_bytes": len(data)},
        )
        return self._ingestion.start(doc)  # FR-02.1; stays UPLOADED if it cannot start

    def list(self) -> list[Document]:
        return self._repo.list()

    def get(self, doc_id: str) -> Document:
        doc = self._repo.get(doc_id)
        if doc is None:
            raise DocumentNotFoundError()
        return doc

    def refresh_status(self, doc_id: str) -> Document:
        return self._ingestion.refresh(self.get(doc_id))

    def reindex(self, doc_id: str) -> Document:
        """Retry indexing for a FAILED (or not yet started) document."""
        doc = self.get(doc_id)
        if doc.status not in (DocumentStatus.FAILED, DocumentStatus.UPLOADED):
            raise InvalidStateError("Only failed or not-yet-indexed documents can be re-indexed.")
        if not self._ingestion.enabled:
            raise InvalidStateError("Indexing is not configured on this server.")
        doc = doc.model_copy(
            update={"status": DocumentStatus.UPLOADED, "error_message": None,
                    "updated_at": datetime.now(UTC)}
        )
        self._repo.update(doc)
        return self._ingestion.start(doc, raise_on_conflict=True)

    def delete(self, doc_id: str) -> None:
        doc = self.get(doc_id)
        self._storage.delete(doc.s3_key)
        self._repo.delete(doc.id)
        if self._chat_history is not None:
            self._chat_history.delete_for_document(doc.id)
        self._ingestion.sync_after_delete()
        logger.info("Deleted document id=%s", doc_id)
