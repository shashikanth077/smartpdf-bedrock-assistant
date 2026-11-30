"""FR-03 / FR-04 / FR-06: question answering over one READY document."""

from tests.conftest import BUCKET


def _ready_doc(client, kb, data, name="ml.pdf"):
    doc = client.post(
        "/api/v1/documents", files={"file": (name, data, "application/pdf")}
    ).json()
    kb.job_status = "COMPLETE"
    assert client.get(f"/api/v1/documents/{doc['id']}/status").json()["status"] == "READY"
    return doc


def _ask(client, doc_id, question, session_id=None):
    body = {"question": question}
    if session_id:
        body["session_id"] = session_id
    return client.post(f"/api/v1/documents/{doc_id}/chat", json=body)


def test_answer_with_citations_scoped_to_document(chat_client, kb, rag, pdf_bytes):
    """FR-03.2, FR-03.3, FR-04.1, FR-04.2"""
    doc = _ready_doc(chat_client, kb, pdf_bytes)
    r = _ask(chat_client, doc["id"], "  What is machine learning?  ")
    assert r.status_code == 200
    body = r.json()
    assert body["answer"].startswith("Machine learning")
    assert body["citations"][0]["page"] == 4
    assert body["session_id"] == "sess-1"

    question, source_uri, session = rag.calls[0]
    assert question == "What is machine learning?"  # whitespace stripped
    assert source_uri == f"s3://{BUCKET}/documents/{doc['id']}/ml.pdf"
    assert session is None


def test_follow_up_reuses_session(chat_client, kb, rag, pdf_bytes):
    """FR-03.5"""
    doc = _ready_doc(chat_client, kb, pdf_bytes)
    first = _ask(chat_client, doc["id"], "What is ML?").json()
    _ask(chat_client, doc["id"], "Give an example", first["session_id"])
    assert rag.calls[1][2] == "sess-1"


def test_not_ready_document_returns_409(chat_client, kb, pdf_bytes):
    """FR-02.4"""
    doc = chat_client.post(
        "/api/v1/documents", files={"file": ("a.pdf", pdf_bytes, "application/pdf")}
    ).json()  # INDEXING
    r = _ask(chat_client, doc["id"], "Hi?")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "DOCUMENT_NOT_READY"


def test_ask_refreshes_status_before_refusing(chat_client, kb, rag, pdf_bytes):
    doc = chat_client.post(
        "/api/v1/documents", files={"file": ("a.pdf", pdf_bytes, "application/pdf")}
    ).json()
    kb.job_status = "COMPLETE"  # finished, but nobody polled yet
    assert _ask(chat_client, doc["id"], "Hi?").status_code == 200


def test_unknown_document_404(chat_client):
    r = _ask(chat_client, "missing", "Hi?")
    assert r.status_code == 404


def test_question_validation(chat_client, kb, pdf_bytes):
    """FR-03.1: 1–2000 characters, whitespace-only rejected."""
    doc = _ready_doc(chat_client, kb, pdf_bytes)
    for q in ["", "   ", "x" * 2001]:
        r = _ask(chat_client, doc["id"], q)
        assert r.status_code == 422, q
        assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_ai_not_configured_returns_503(settings, s3, kb, pdf_bytes):
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app(settings, kb_client=kb)) as c:
        doc = _ready_doc(c, kb, pdf_bytes)
        r = _ask(c, doc["id"], "Hi?")
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "AI_NOT_CONFIGURED"


def test_bedrock_failure_returns_502_and_saves_nothing(chat_client, kb, rag, pdf_bytes):
    doc = _ready_doc(chat_client, kb, pdf_bytes)
    rag.fail = True
    r = _ask(chat_client, doc["id"], "Hi?")
    assert r.status_code == 502
    assert r.json()["error"]["code"] == "BEDROCK_ERROR"
    assert chat_client.get(f"/api/v1/documents/{doc['id']}/chat").json()["total"] == 0


def test_history_and_clear(chat_client, kb, pdf_bytes):
    """FR-06.1, FR-06.3"""
    doc = _ready_doc(chat_client, kb, pdf_bytes)
    _ask(chat_client, doc["id"], "Q1?")
    _ask(chat_client, doc["id"], "Q2?")
    hist = chat_client.get(f"/api/v1/documents/{doc['id']}/chat").json()
    assert [m["question"] for m in hist["items"]] == ["Q1?", "Q2?"]
    assert hist["items"][0]["citations"][0]["page"] == 4

    assert chat_client.delete(f"/api/v1/documents/{doc['id']}/chat").status_code == 204
    assert chat_client.get(f"/api/v1/documents/{doc['id']}/chat").json()["total"] == 0


def test_history_is_per_document(chat_client, kb, pdf_bytes):
    a = _ready_doc(chat_client, kb, pdf_bytes, "a.pdf")
    b = _ready_doc(chat_client, kb, pdf_bytes, "b.pdf")
    _ask(chat_client, a["id"], "About A?")
    assert chat_client.get(f"/api/v1/documents/{b['id']}/chat").json()["total"] == 0


def test_deleting_document_deletes_history(chat_client, kb, pdf_bytes):
    doc = _ready_doc(chat_client, kb, pdf_bytes)
    _ask(chat_client, doc["id"], "Q?")
    chat_client.delete(f"/api/v1/documents/{doc['id']}")
    assert chat_client.get(f"/api/v1/documents/{doc['id']}/chat").status_code == 404
