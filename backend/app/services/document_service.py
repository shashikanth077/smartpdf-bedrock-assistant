"""Document use-cases: upload, list, get, delete (FR-01)."""

import hashlib
import logging
import uuid
from datetime import UTC, datetime

from app.clients.s3_client import S3Client
from app.core.errors import DocumentNotFoundError
from app.repositories.document_repository import DocumentRepository
from app.schemas.document import Document, DocumentStatus
from app.services.pdf_validation import sanitize_filename, validate_pdf

logger = logging.getLogger(__name__)


class DocumentService:
    def __init__(
        self, repository: DocumentRepository, storage: S3Client, s3_prefix: str, max_bytes: int
    ) -> None:
        self._repo = repository
        self._storage = storage
        self._prefix = s3_prefix.strip("/")
        self._max_bytes = max_bytes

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
        logger.info("Uploaded document id=%s size=%d", doc_id, len(data))
        return doc

    def list(self) -> list[Document]:
        return self._repo.list()

    def get(self, doc_id: str) -> Document:
        doc = self._repo.get(doc_id)
        if doc is None:
            raise DocumentNotFoundError()
        return doc

    def delete(self, doc_id: str) -> None:
        doc = self.get(doc_id)
        self._storage.delete(doc.s3_key)
        self._repo.delete(doc.id)
        logger.info("Deleted document id=%s", doc_id)
