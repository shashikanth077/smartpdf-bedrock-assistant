"""FastAPI dependencies – resolve services from app.state so tests can swap them."""

from fastapi import Request

from app.core.config import Settings
from app.core.errors import RateLimitedError
from app.services.chat_service import ChatService
from app.services.document_service import DocumentService


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings


def get_document_service(request: Request) -> DocumentService:
    return request.app.state.document_service


def get_chat_service(request: Request) -> ChatService:
    return request.app.state.chat_service


def _client_key(request: Request) -> str:
    if request.app.state.settings.trust_proxy_headers:
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            return real_ip.strip()
    return request.client.host if request.client else "unknown"


def enforce_ai_rate_limit(request: Request) -> None:
    """Cost guard for endpoints that call Bedrock (questions and study tools)."""
    limited = request.app.state.ai_rate_limiter.check(_client_key(request))
    if limited is None:
        return
    scope, retry_after = limited
    request.app.state.metrics.incr("rate_limited_total")
    message = (
        "Too many questions. Please wait a moment and try again."
        if scope == "client"
        else "The daily question limit for this server has been reached. Try again later."
    )
    raise RateLimitedError(message, headers={"Retry-After": str(int(retry_after))})
