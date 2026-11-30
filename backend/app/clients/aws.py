"""Factory for boto3 clients with adaptive retries (NFR-04)."""

from typing import Any

import boto3
from botocore.config import Config

_RETRY_CONFIG = Config(retries={"mode": "adaptive", "max_attempts": 5})


def make_client(service: str, region: str) -> Any:
    return boto3.client(service, region_name=region, config=_RETRY_CONFIG)
