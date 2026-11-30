"""SQLite chat history per document (FR-06.1)."""

import json
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from app.schemas.chat import ChatMessage, Citation

_SCHEMA = """
CREATE TABLE IF NOT EXISTS chat_messages (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    citations TEXT NOT NULL,
    session_id TEXT,
    created_at TEXT NOT NULL,
    action TEXT
)
"""
_INDEX = "CREATE INDEX IF NOT EXISTS ix_chat_doc ON chat_messages (document_id, created_at)"
_SELECT = (
    "SELECT id, document_id, question, answer, citations, session_id, created_at, action "
    "FROM chat_messages WHERE document_id = ? ORDER BY created_at, rowid"
)


class ChatRepository:
    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        self._lock = threading.Lock()
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as conn:
            conn.execute(_SCHEMA)
            conn.execute(_INDEX)
            # Migration for databases created before Phase 5 (no `action` column).
            columns = {r["name"] for r in conn.execute("PRAGMA table_info(chat_messages)")}
            if "action" not in columns:
                conn.execute("ALTER TABLE chat_messages ADD COLUMN action TEXT")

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

    def add(self, msg: ChatMessage) -> ChatMessage:
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO chat_messages (id, document_id, question, answer, citations, "
                "session_id, created_at, action) VALUES (?,?,?,?,?,?,?,?)",
                (
                    msg.id, msg.document_id, msg.question, msg.answer,
                    json.dumps([c.model_dump() for c in msg.citations]),
                    msg.session_id, msg.created_at.isoformat(), msg.action,
                ),
            )
        return msg

    def list_for_document(self, document_id: str) -> list[ChatMessage]:
        with self._conn() as conn:
            rows = conn.execute(_SELECT, (document_id,)).fetchall()
        return [
            ChatMessage(
                id=r["id"], document_id=r["document_id"], question=r["question"],
                answer=r["answer"],
                citations=[Citation(**c) for c in json.loads(r["citations"])],
                session_id=r["session_id"],
                action=r["action"],
                created_at=datetime.fromisoformat(r["created_at"]),
            )
            for r in rows
        ]

    def delete_for_document(self, document_id: str) -> None:
        with self._conn() as conn:
            conn.execute("DELETE FROM chat_messages WHERE document_id = ?", (document_id,))
