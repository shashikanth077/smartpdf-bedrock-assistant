"""FR-02: indexing lifecycle (UPLOADED -> INDEXING -> READY / FAILED)."""


def _upload(client, data, name="notes.pdf"):
    r = client.post("/api/v1/documents", files={"file": (name, data, "application/pdf")})
    assert r.status_code == 201
    return r.json()


def _status(client, doc_id):
    r = client.get(f"/api/v1/documents/{doc_id}/status")
    assert r.status_code == 200
    return r.json()


def test_without_knowledge_base_document_stays_uploaded(client, pdf_bytes):
    doc = _upload(client, pdf_bytes)
    assert doc["status"] == "UPLOADED"
    assert _status(client, doc["id"])["status"] == "UPLOADED"


def test_upload_starts_ingestion(kb_client, kb, pdf_bytes):
    """FR-02.1"""
    doc = _upload(kb_client, pdf_bytes)
    assert doc["status"] == "INDEXING"
    assert kb.starts == 1


def test_status_progresses_to_ready(kb_client, kb, pdf_bytes):
    """FR-02.3"""
    doc = _upload(kb_client, pdf_bytes)
    assert _status(kb_client, doc["id"])["status"] == "INDEXING"
    kb.job_status = "COMPLETE"
    assert _status(kb_client, doc["id"])["status"] == "READY"


def test_failed_job_reports_reason(kb_client, kb, pdf_bytes):
    doc = _upload(kb_client, pdf_bytes)
    kb.job_status = "FAILED"
    kb.failure_reasons = ("Could not parse PDF",)
    out = _status(kb_client, doc["id"])
    assert out["status"] == "FAILED"
    assert "Could not parse PDF" in out["error_message"]


def test_complete_with_failed_documents_is_failed(kb_client, kb, pdf_bytes):
    doc = _upload(kb_client, pdf_bytes)
    kb.job_status = "COMPLETE"
    kb.documents_failed = 1
    out = _status(kb_client, doc["id"])
    assert out["status"] == "FAILED"
    assert "failed to index" in out["error_message"]


def test_busy_knowledge_base_defers_then_retries_on_refresh(kb_client, kb, pdf_bytes):
    """FR-02.5: a conflicting job does not fail the upload; refresh starts it later."""
    kb.busy = True
    doc = _upload(kb_client, pdf_bytes)
    assert doc["status"] == "UPLOADED"
    assert _status(kb_client, doc["id"])["status"] == "UPLOADED"  # still busy

    kb.busy = False
    assert _status(kb_client, doc["id"])["status"] == "INDEXING"
    assert kb.starts == 1


def test_bedrock_failure_at_upload_does_not_fail_upload(kb_client, kb, pdf_bytes):
    kb.fail_start = True
    doc = _upload(kb_client, pdf_bytes)
    assert doc["status"] == "UPLOADED"


def test_ready_is_terminal(kb_client, kb, pdf_bytes):
    doc = _upload(kb_client, pdf_bytes)
    kb.job_status = "COMPLETE"
    _status(kb_client, doc["id"])
    kb.job_status = "FAILED"  # must not flip a READY document
    assert _status(kb_client, doc["id"])["status"] == "READY"


def test_status_unknown_document_404(kb_client):
    r = kb_client.get("/api/v1/documents/nope/status")
    assert r.status_code == 404


def test_reindex_failed_document(kb_client, kb, pdf_bytes):
    doc = _upload(kb_client, pdf_bytes)
    kb.job_status = "FAILED"
    _status(kb_client, doc["id"])
    r = kb_client.post(f"/api/v1/documents/{doc['id']}/reindex")
    assert r.status_code == 202
    assert r.json()["status"] == "INDEXING"
    assert r.json()["error_message"] is None


def test_reindex_rejected_when_indexing_or_ready(kb_client, pdf_bytes):
    doc = _upload(kb_client, pdf_bytes)  # INDEXING
    r = kb_client.post(f"/api/v1/documents/{doc['id']}/reindex")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "INVALID_STATE"


def test_reindex_conflict_returns_409(kb_client, kb, pdf_bytes):
    doc = _upload(kb_client, pdf_bytes)
    kb.job_status = "FAILED"
    _status(kb_client, doc["id"])
    kb.busy = True
    r = kb_client.post(f"/api/v1/documents/{doc['id']}/reindex")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "INGESTION_IN_PROGRESS"


def test_reindex_without_knowledge_base_409(client, pdf_bytes):
    doc = _upload(client, pdf_bytes)
    r = client.post(f"/api/v1/documents/{doc['id']}/reindex")
    assert r.status_code == 409


def test_delete_triggers_best_effort_sync(kb_client, kb, pdf_bytes):
    doc = _upload(kb_client, pdf_bytes)
    kb.busy = True  # sync conflict must not break deletion
    assert kb_client.delete(f"/api/v1/documents/{doc['id']}").status_code == 204
    kb.busy = False
    doc2 = _upload(kb_client, pdf_bytes)
    before = kb.starts
    assert kb_client.delete(f"/api/v1/documents/{doc2['id']}").status_code == 204
    assert kb.starts == before + 1
