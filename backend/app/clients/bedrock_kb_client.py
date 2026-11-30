"""Bedrock Knowledge Base control-plane client (bedrock-agent): ingestion jobs (FR-02)."""

import logging
import uuid
from dataclasses import dataclass
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError

from app.core.errors import BedrockError, IngestionInProgressError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class IngestionJob:
    job_id: str
    status: str  # STARTING | IN_PROGRESS | COMPLETE | FAILED | STOPPING | STOPPED
    documents_failed: int = 0
    failure_reasons: tuple[str, ...] = ()


def _parse(job: dict[str, Any]) -> IngestionJob:
    stats = job.get("statistics") or {}
    return IngestionJob(
        job_id=job["ingestionJobId"],
        status=job["status"],
        documents_failed=int(stats.get("numberOfDocumentsFailed", 0)),
        failure_reasons=tuple(job.get("failureReasons") or ()),
    )


class BedrockKnowledgeBaseClient:
    def __init__(self, client: Any, knowledge_base_id: str, data_source_id: str) -> None:
        self._client = client
        self._kb_id = knowledge_base_id
        self._ds_id = data_source_id

    def start_ingestion_job(self) -> IngestionJob:
        """Sync the S3 data source. Only one job per data source may run at a time."""
        try:
            resp = self._client.start_ingestion_job(
                knowledgeBaseId=self._kb_id,
                dataSourceId=self._ds_id,
                clientToken=str(uuid.uuid4()),
                description="SmartPDF sync",
            )
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "ConflictException":
                raise IngestionInProgressError() from exc
            logger.error("start_ingestion_job failed: %s", exc)
            raise BedrockError() from exc
        except BotoCoreError as exc:
            logger.error("start_ingestion_job failed: %s", exc)
            raise BedrockError() from exc
        return _parse(resp["ingestionJob"])

    def get_ingestion_job(self, job_id: str) -> IngestionJob:
        try:
            resp = self._client.get_ingestion_job(
                knowledgeBaseId=self._kb_id, dataSourceId=self._ds_id, ingestionJobId=job_id
            )
        except (ClientError, BotoCoreError) as exc:
            logger.error("get_ingestion_job failed for job=%s: %s", job_id, exc)
            raise BedrockError() from exc
        return _parse(resp["ingestionJob"])
