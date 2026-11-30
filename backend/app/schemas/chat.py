"""Chat (question answering) schemas – FR-03, FR-04, FR-06."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, StringConstraints

Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Citation(BaseModel):
    page: int | None = None
    excerpt: str
    source_uri: str | None = None


class ChatRequest(BaseModel):
    question: Question
    session_id: str | None = None  # reuse for follow-up questions (FR-03.5)


class ChatMessage(BaseModel):
    id: str
    document_id: str
    question: str
    answer: str
    citations: list[Citation]
    session_id: str | None = None
    created_at: datetime


class ChatMessageOut(BaseModel):
    id: str
    question: str
    answer: str
    citations: list[Citation]
    session_id: str | None = None
    created_at: datetime


class ChatHistory(BaseModel):
    items: list[ChatMessageOut]
    total: int
