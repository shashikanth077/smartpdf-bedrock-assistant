"""FastAPI dependencies – resolve services from app.state so tests can swap them."""

from fastapi import Request

from app.core.config import Settings
from app.services.chat_service import ChatService
from app.services.document_service import DocumentService


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings


def get_document_service(request: Request) -> DocumentService:
    return request.app.state.document_service


def get_chat_service(request: Request) -> ChatService:
    return request.app.state.chat_service
