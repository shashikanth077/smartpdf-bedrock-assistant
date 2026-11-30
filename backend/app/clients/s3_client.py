"""Thin wrapper around boto3 S3 – converts AWS errors into StorageError."""

import logging
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError

from app.core.errors import StorageError

logger = logging.getLogger(__name__)


class S3Client:
    def __init__(self, client: Any, bucket: str) -> None:
        self._client = client
        self.bucket = bucket

    def uri(self, key: str) -> str:
        return f"s3://{self.bucket}/{key}"

    def put_pdf(self, key: str, data: bytes, metadata: dict[str, str]) -> None:
        try:
            self._client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=data,
                ContentType="application/pdf",
                ServerSideEncryption="AES256",
                Metadata=metadata,
            )
        except (ClientError, BotoCoreError) as exc:
            logger.error("S3 put_object failed for key=%s: %s", key, exc)
            raise StorageError() from exc

    def delete(self, key: str) -> None:
        try:
            self._client.delete_object(Bucket=self.bucket, Key=key)
        except (ClientError, BotoCoreError) as exc:
            logger.error("S3 delete_object failed for key=%s: %s", key, exc)
            raise StorageError() from exc
