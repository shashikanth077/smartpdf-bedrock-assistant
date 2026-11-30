from fastapi import APIRouter, Body, Depends

from app.api.deps import enforce_ai_rate_limit, get_chat_service
from app.schemas.chat import ActionRequest, ChatMessageOut, StudyActionOut
from app.services.chat_service import ChatService
from app.services.study_actions import STUDY_ACTIONS, StudyActionKey

router = APIRouter(tags=["study tools"])


@router.get("/actions", response_model=list[StudyActionOut])
def list_study_actions() -> list[StudyActionOut]:
    """Study tools the UI can offer (labels live on the backend, FR-05.3)."""
    return [
        StudyActionOut(key=a.key.value, label=a.label, description=a.description)
        for a in STUDY_ACTIONS.values()
    ]


@router.post(
    "/documents/{document_id}/actions/{action}",
    response_model=ChatMessageOut,
    dependencies=[Depends(enforce_ai_rate_limit)],
)
def run_study_action(
    document_id: str,
    action: StudyActionKey,
    body: ActionRequest | None = Body(default=None),
    service: ChatService = Depends(get_chat_service),
) -> ChatMessageOut:
    msg = service.run_action(document_id, action, body.session_id if body else None)
    return ChatMessageOut(**msg.model_dump(exclude={"document_id"}))
