"""NFR-05: request ids, structured logs, metrics."""

import json
import logging
import sqlite3

from app.core.logging import JsonFormatter, RequestIdFilter, request_id_var
from app.repositories.chat_repository import ChatRepository
from tests.test_chat import _ready_doc


def test_request_id_generated_and_returned(client):
    r = client.get("/api/v1/health")
    rid = r.headers["x-request-id"]
    assert len(rid) == 32


def test_incoming_request_id_is_propagated(client):
    r = client.get("/api/v1/health", headers={"X-Request-ID": "trace-abc_123"})
    assert r.headers["x-request-id"] == "trace-abc_123"


def test_unsafe_request_id_is_replaced(client):
    r = client.get("/api/v1/health", headers={"X-Request-ID": "bad id\nwith newline"})
    assert r.headers["x-request-id"] != "bad id\nwith newline"
    assert len(r.headers["x-request-id"]) == 32


def test_error_envelope_includes_request_id(client):
    r = client.get("/api/v1/documents/missing", headers={"X-Request-ID": "req-42"})
    assert r.status_code == 404
    assert r.json()["error"]["request_id"] == "req-42"


def test_cors_exposes_request_id_header(client):
    r = client.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    assert "x-request-id" in r.headers.get("access-control-expose-headers", "").lower()


def test_metrics_count_requests_uploads_questions_and_errors(chat_client, kb, rag, pdf_bytes):
    doc = _ready_doc(chat_client, kb, pdf_bytes)
    chat_client.post(f"/api/v1/documents/{doc['id']}/chat", json={"question": "Q?"})
    chat_client.post(f"/api/v1/documents/{doc['id']}/actions/topics")
    rag.fail = True
    chat_client.post(f"/api/v1/documents/{doc['id']}/chat", json={"question": "Q?"})
    chat_client.get("/api/v1/documents/missing")

    m = chat_client.get("/api/v1/metrics").json()
    assert m["uploads_total"] == 1
    assert m["questions_total"] == 1
    assert m["study_actions_total"] == 1
    assert m["bedrock_errors_total"] == 1
    assert m["http_client_errors_total"] >= 1
    assert m["http_server_errors_total"] >= 1  # the 502
    assert m["http_requests_total"] >= 6
    assert m["avg_answer_latency_ms"] >= 0


def _record(msg="hello", **extra):
    record = logging.LogRecord("smartpdf.test", logging.INFO, __file__, 1, msg, (), None)
    for k, v in extra.items():
        setattr(record, k, v)
    return record


def test_json_formatter_includes_request_id_and_extras():
    token = request_id_var.set("rid-1")
    try:
        record = _record(event="rag_answer", latency_ms=12.5)
        RequestIdFilter().filter(record)
        out = json.loads(JsonFormatter().format(record))
    finally:
        request_id_var.reset(token)
    assert out["message"] == "hello"
    assert out["request_id"] == "rid-1"
    assert out["event"] == "rag_answer"
    assert out["latency_ms"] == 12.5
    assert out["level"] == "INFO"


def test_chat_table_migrated_from_phase_3_schema(tmp_path):
    db = tmp_path / "old.db"
    conn = sqlite3.connect(db)
    conn.execute(
        "CREATE TABLE chat_messages (id TEXT PRIMARY KEY, document_id TEXT NOT NULL, "
        "question TEXT NOT NULL, answer TEXT NOT NULL, citations TEXT NOT NULL, "
        "session_id TEXT, created_at TEXT NOT NULL)"
    )
    conn.execute(
        "INSERT INTO chat_messages VALUES ('m1','d1','q','a','[]',NULL,'2026-01-01T00:00:00')"
    )
    conn.commit()
    conn.close()

    repo = ChatRepository(str(db))
    [msg] = repo.list_for_document("d1")
    assert msg.action is None
