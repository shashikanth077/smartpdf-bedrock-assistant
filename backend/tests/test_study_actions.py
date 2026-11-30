"""FR-05: study tools with backend-owned prompt templates."""

import pytest

from app.services.study_actions import STUDY_ACTIONS
from tests.test_chat import _ready_doc


def test_list_actions(client):
    """FR-05.3: labels come from the backend."""
    r = client.get("/api/v1/actions")
    assert r.status_code == 200
    assert [a["key"] for a in r.json()] == ["summary", "topics", "questions"]
    assert all(a["label"] and a["description"] for a in r.json())


@pytest.mark.parametrize("key", ["summary", "topics", "questions"])
def test_run_action_uses_its_template(chat_client, kb, rag, pdf_bytes, key):
    """FR-05.1, FR-05.2"""
    doc = _ready_doc(chat_client, kb, pdf_bytes)
    r = chat_client.post(f"/api/v1/documents/{doc['id']}/actions/{key}")
    assert r.status_code == 200
    body = r.json()
    action = STUDY_ACTIONS[key]
    assert body["action"] == key
    assert body["question"] == action.label
    assert body["citations"][0]["page"] == 4

    question, _, session = rag.calls[-1]
    assert question == action.query
    assert session is None
    assert rag.overrides[-1] == {
        "prompt_template": action.prompt_template,
        "number_of_results": 12,
        "max_tokens": 1000,
    }


def test_templates_keep_required_placeholders():
    for action in STUDY_ACTIONS.values():
        for placeholder in ("$search_results$", "$output_format_instructions$", "$query$"):
            assert placeholder in action.prompt_template, (action.key, placeholder)


def test_action_result_saved_in_history_and_session_reused(chat_client, kb, rag, pdf_bytes):
    doc = _ready_doc(chat_client, kb, pdf_bytes)
    chat_client.post(
        f"/api/v1/documents/{doc['id']}/actions/summary", json={"session_id": "sess-7"}
    )
    assert rag.calls[-1][2] == "sess-7"
    items = chat_client.get(f"/api/v1/documents/{doc['id']}/chat").json()["items"]
    assert items[-1]["action"] == "summary"


def test_unknown_action_is_422(chat_client, kb, pdf_bytes):
    doc = _ready_doc(chat_client, kb, pdf_bytes)
    r = chat_client.post(f"/api/v1/documents/{doc['id']}/actions/translate")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_action_on_not_ready_document_is_409(chat_client, pdf_bytes):
    doc = chat_client.post(
        "/api/v1/documents", files={"file": ("a.pdf", pdf_bytes, "application/pdf")}
    ).json()
    r = chat_client.post(f"/api/v1/documents/{doc['id']}/actions/summary")
    assert r.status_code == 409


def test_regular_questions_have_no_action(chat_client, kb, rag, pdf_bytes):
    doc = _ready_doc(chat_client, kb, pdf_bytes)
    body = chat_client.post(
        f"/api/v1/documents/{doc['id']}/chat", json={"question": "Hi?"}
    ).json()
    assert body["action"] is None
    assert rag.overrides[-1] == {}
