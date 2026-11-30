"""SQLite-backed document metadata repository (NFR-02: swap for DynamoDB later)."""

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from app.schemas.document import Document, DocumentStatus

_SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    s3_key TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    status TEXT NOT NULL,
    ingestion_job_id TEXT,
    error_message TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
)
"""
_INSERT = (
    "INSERT INTO documents (id, filename, s3_key, size_bytes, sha256, status, "
    "ingestion_job_id, error_message, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)"
)
_SELECT = (
    "SELECT id, filename, s3_key, size_bytes, sha256, status, ingestion_job_id, "
    "error_message, created_at, updated_at FROM documents"
)


class DocumentRepository:
    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        self._lock = threading.Lock()
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as conn:
            conn.execute(_SCHEMA)

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            conn = sqlite3.connect(self._db_path)
            conn.row_factory = sqlite3.Row
            try:
                yield conn
                conn.commit()
            finally:
                conn.close()

    @staticmethod
    def _to_model(row: sqlite3.Row) -> Document:
        data = dict(row)
        data["status"] = DocumentStatus(data["status"])
        data["created_at"] = datetime.fromisoformat(data["created_at"])
        data["updated_at"] = datetime.fromisoformat(data["updated_at"])
        return Document(**data)

    def add(self, doc: Document) -> Document:
        with self._conn() as conn:
            conn.execute(
                _INSERT,
                (
                    doc.id, doc.filename, doc.s3_key, doc.size_bytes, doc.sha256,
                    doc.status.value, doc.ingestion_job_id, doc.error_message,
                    doc.created_at.isoformat(), doc.updated_at.isoformat(),
                ),
            )
        return doc

    def get(self, doc_id: str) -> Document | None:
        with self._conn() as conn:
            row = conn.execute(
                _SELECT + " WHERE id = ?", (doc_id,)
            ).fetchone()
        return self._to_model(row) if row else None

    def list(self) -> list[Document]:
        with self._conn() as conn:
            rows = conn.execute(
                _SELECT + " ORDER BY created_at DESC"
            ).fetchall()
        return [self._to_model(r) for r in rows]

    def update(self, doc: Document) -> Document:
        with self._conn() as conn:
            conn.execute(
                "UPDATE documents SET status=?, ingestion_job_id=?, error_message=?, "
                "updated_at=? WHERE id=?",
                (
                    doc.status.value, doc.ingestion_job_id, doc.error_message,
                    doc.updated_at.isoformat(), doc.id,
                ),
            )
        return doc

    def delete(self, doc_id: str) -> None:
        with self._conn() as conn:
            conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
