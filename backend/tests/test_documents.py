import hashlib

from tests.conftest import BUCKET


def _upload(client, data, name="notes.pdf", ctype="application/pdf"):
    return client.post("/api/v1/documents", files={"file": (name, data, ctype)})


def test_upload_stores_pdf_in_s3_and_returns_record(client, s3, pdf_bytes):
    """FR-01.5 / FR-01.6"""
    r = _upload(client, pdf_bytes, "Chapter 1.pdf")
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "UPLOADED"
    assert body["filename"] == "Chapter_1.pdf"
    assert body["size_bytes"] == len(pdf_bytes)

    key = f"documents/{body['id']}/Chapter_1.pdf"
    obj = s3.get_object(Bucket=BUCKET, Key=key)
    assert obj["Body"].read() == pdf_bytes
    assert obj["ContentType"] == "application/pdf"
    assert obj["ServerSideEncryption"] == "AES256"
    assert obj["Metadata"]["sha256"] == hashlib.sha256(pdf_bytes).hexdigest()


def test_upload_rejects_non_pdf_extension(client, pdf_bytes):
    r = _upload(client, pdf_bytes, "notes.txt", "text/plain")
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "INVALID_FILE_TYPE"


def test_upload_rejects_renamed_non_pdf(client):
    r = _upload(client, b"hello world", "fake.pdf")
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "INVALID_FILE_TYPE"


def test_upload_rejects_empty_file(client):
    r = _upload(client, b"", "empty.pdf")
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "EMPTY_FILE"


def test_upload_rejects_oversized_file(client, pdf_bytes):
    big = pdf_bytes + b"0" * (1024 * 1024)  # limit is 1 MB in test settings
    r = _upload(client, big, "big.pdf")
    assert r.status_code == 413
    assert r.json()["error"]["code"] == "FILE_TOO_LARGE"


def test_upload_without_file_is_validation_error(client):
    r = client.post("/api/v1/documents")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_list_and_get_documents(client, pdf_bytes):
    a = _upload(client, pdf_bytes, "a.pdf").json()
    b = _upload(client, pdf_bytes, "b.pdf").json()

    listing = client.get("/api/v1/documents").json()
    assert listing["total"] == 2
    assert {d["id"] for d in listing["items"]} == {a["id"], b["id"]}

    r = client.get(f"/api/v1/documents/{a['id']}")
    assert r.status_code == 200
    assert r.json()["filename"] == "a.pdf"
    assert "s3_key" not in r.json()  # internal fields not exposed


def test_get_unknown_document_404(client):
    r = client.get("/api/v1/documents/does-not-exist")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "DOCUMENT_NOT_FOUND"


def test_delete_document_removes_record_and_object(client, s3, pdf_bytes):
    doc = _upload(client, pdf_bytes).json()
    r = client.delete(f"/api/v1/documents/{doc['id']}")
    assert r.status_code == 204
    assert client.get(f"/api/v1/documents/{doc['id']}").status_code == 404
    assert s3.list_objects_v2(Bucket=BUCKET).get("KeyCount", 0) == 0


def test_delete_unknown_document_404(client):
    r = client.delete("/api/v1/documents/nope")
    assert r.status_code == 404


def test_storage_failure_returns_502(client, s3, pdf_bytes):
    s3.delete_bucket(Bucket=BUCKET)
    r = _upload(client, pdf_bytes)
    assert r.status_code == 502
    assert r.json()["error"]["code"] == "STORAGE_ERROR"
    assert client.get("/api/v1/documents").json()["total"] == 0  # nothing persisted


def test_cors_allows_frontend_origin(client):
    r = client.options(
        "/api/v1/documents",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"},
    )
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"
