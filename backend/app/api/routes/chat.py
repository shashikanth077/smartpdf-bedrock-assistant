from fastapi import APIRouter, Depends, Response, status

from app.api.deps import enforce_ai_rate_limit, get_chat_service
from app.schemas.chat import ChatHistory, ChatMessageOut, ChatRequest
from app.services.chat_service import ChatService

router = APIRouter(prefix="/documents/{document_id}/chat", tags=["chat"])


def _out(msg) -> ChatMessageOut:
    return ChatMessageOut(**msg.model_dump(exclude={"document_id"}))


@router.post(
    "", response_model=ChatMessageOut, dependencies=[Depends(enforce_ai_rate_limit)]
)
def ask_question(
    document_id: str, body: ChatRequest, service: ChatService = Depends(get_chat_service)
) -> ChatMessageOut:
    """Answer a question using only this document, with page citations."""
    return _out(service.ask(document_id, body.question, body.session_id))


@router.get("", response_model=ChatHistory)
def get_history(
    document_id: str, service: ChatService = Depends(get_chat_service)
) -> ChatHistory:
    items = [_out(m) for m in service.history(document_id)]
    return ChatHistory(items=items, total=len(items))


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def clear_history(
    document_id: str, service: ChatService = Depends(get_chat_service)
) -> Response:
    service.clear(document_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
