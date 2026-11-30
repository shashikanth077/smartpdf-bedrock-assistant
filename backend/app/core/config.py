"""Application settings loaded from environment variables (see .env.example)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "SmartPDF API"
    api_prefix: str = "/api/v1"

    aws_region: str = "us-east-1"
    s3_bucket: str = ""
    s3_prefix: str = "documents"

    bedrock_kb_id: str = ""
    bedrock_data_source_id: str = ""
    bedrock_model_arn: str = ""

    # RAG tuning (FR-03) – small defaults keep token cost low on a free-plan budget
    rag_number_of_results: int = Field(default=6, ge=1, le=20)
    rag_max_tokens: int = Field(default=700, ge=64, le=4096)
    rag_temperature: float = Field(default=0.2, ge=0.0, le=1.0)
    # Study tools (FR-05) read more of the document and write longer answers
    rag_action_number_of_results: int = Field(default=12, ge=1, le=50)
    rag_action_max_tokens: int = Field(default=1000, ge=64, le=4096)

    # Cost guard for AI endpoints (0 disables a limit)
    ai_requests_per_minute_per_client: int = Field(default=10, ge=0)
    ai_requests_per_day: int = Field(default=300, ge=0)
    # Only enable behind a trusted reverse proxy (docker-compose nginx sets X-Real-IP).
    trust_proxy_headers: bool = False

    # Observability (NFR-05)
    log_level: str = "INFO"
    log_format: Literal["text", "json"] = "text"

    max_upload_mb: int = Field(default=20, ge=1, le=200)
    cors_origins: list[str] = ["http://localhost:5173"]
    database_path: str = "./data/smartpdf.db"

    @property
    def kb_configured(self) -> bool:
        return bool(self.bedrock_kb_id and self.bedrock_data_source_id)

    @property
    def rag_configured(self) -> bool:
        return bool(self.bedrock_kb_id and self.bedrock_model_arn)

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
