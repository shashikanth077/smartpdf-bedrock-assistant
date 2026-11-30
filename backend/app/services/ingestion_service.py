"""Document indexing lifecycle via Bedrock Knowledge Base ingestion jobs (FR-02).

A KB ingestion job syncs the *whole* S3 data source, and only one job may run at a time.
So a document whose job cannot start (conflict) simply stays UPLOADED; every status
refresh retries until a job of its own starts (FR-02.5).
When no Knowledge Base is configured the service is disabled and documents stay UPLOADED.
"""

import logging
from datetime import UTC, datetime

from app.clients.bedrock_kb_client import BedrockKnowledgeBaseClient, IngestionJob
from app.core.errors import BedrockError, IngestionInProgressError
from app.repositories.document_repository import DocumentRepository
from app.schemas.document import Document, DocumentStatus

logger = logging.getLogger(__name__)

_RUNNING = {"STARTING", "IN_PROGRESS", "STOPPING"}


class IngestionService:
    def __init__(
        self, repository: DocumentRepository, kb: BedrockKnowledgeBaseClient | None
    ) -> None:
        self._repo = repository
        self._kb = kb

    @property
    def enabled(self) -> bool:
        return self._kb is not None

    def start(self, doc: Document, *, raise_on_conflict: bool = False) -> Document:
        """Try to start indexing. Never raises for upload-time problems unless asked."""
        if self._kb is None:
            return doc
        try:
            job = self._kb.start_ingestion_job()
        except IngestionInProgressError:
            if raise_on_conflict:
                raise
            logger.info("Ingestion busy; document %s stays UPLOADED for retry", doc.id)
            return doc
        except BedrockError:
            if raise_on_conflict:
                raise
            return doc  # logged by the client; retried on next status refresh
        return self._save(doc, DocumentStatus.INDEXING, job_id=job.job_id, error=None)

    def refresh(self, doc: Document) -> Document:
        """Advance the document's status from Bedrock (FR-02.3)."""
        if self._kb is None or doc.status in (DocumentStatus.READY, DocumentStatus.FAILED):
            return doc
        if doc.status == DocumentStatus.UPLOADED or not doc.ingestion_job_id:
            return self.start(doc)
        return self._apply(doc, self._kb.get_ingestion_job(doc.ingestion_job_id))

    def sync_after_delete(self) -> None:
        """Best effort: let the KB drop vectors of a deleted PDF. Conflicts are harmless
        because retrieval is always filtered to a document's own source URI."""
        if self._kb is None:
            return
        try:
            self._kb.start_ingestion_job()
        except (IngestionInProgressError, BedrockError):
            logger.info("Post-delete sync skipped")

    def _apply(self, doc: Document, job: IngestionJob) -> Document:
        if job.status in _RUNNING:
            return doc
        if job.status == "COMPLETE" and job.documents_failed == 0:
            return self._save(doc, DocumentStatus.READY, error=None)
        reasons = "; ".join(job.failure_reasons)[:500]
        if job.status == "COMPLETE":
            reasons = reasons or f"{job.documents_failed} document(s) failed to index."
        return self._save(
            doc, DocumentStatus.FAILED, error=reasons or f"Indexing ended with {job.status}."
        )

    def _save(
        self,
        doc: Document,
        status: DocumentStatus,
        *,
        job_id: str | None = None,
        error: str | None,
    ) -> Document:
        updated = doc.model_copy(
            update={
                "status": status,
                "ingestion_job_id": job_id or doc.ingestion_job_id,
                "error_message": error,
                "updated_at": datetime.now(UTC),
            }
        )
        return self._repo.update(updated)
