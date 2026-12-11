"""Persistência SQLite para interações, workflows, tickets, notificações e base de conhecimento."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.config import get_settings


class Database:
    """Gerencia a persistência relacional local do CorpAssist AI."""

    def __init__(self, db_path: Path | None = None) -> None:
        settings = get_settings()
        self.db_path = db_path or settings.db_file_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self.init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS kb_documents (
                    doc_code TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    department TEXT NOT NULL,
                    source_file TEXT NOT NULL,
                    file_format TEXT NOT NULL,
                    version TEXT,
                    updated_at TEXT,
                    owner TEXT,
                    sha256 TEXT,
                    word_count INTEGER DEFAULT 0,
                    chunk_count INTEGER DEFAULT 0,
                    indexed_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS kb_chunks (
                    chunk_id TEXT PRIMARY KEY,
                    doc_code TEXT NOT NULL,
                    title TEXT NOT NULL,
                    department TEXT NOT NULL,
                    section_title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    keywords_json TEXT NOT NULL,
                    token_count INTEGER DEFAULT 0,
                    FOREIGN KEY (doc_code) REFERENCES kb_documents(doc_code)
                );

                CREATE TABLE IF NOT EXISTS interactions (
                    interaction_id TEXT PRIMARY KEY,
                    trace_id TEXT NOT NULL,
                    workflow_execution_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    department_hint TEXT,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    provider_used TEXT NOT NULL,
                    model_used TEXT NOT NULL,
                    confidence_score REAL NOT NULL,
                    rag_top_score REAL NOT NULL,
                    sources_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    escalated INTEGER NOT NULL DEFAULT 0,
                    latency_ms REAL NOT NULL,
                    tokens_in INTEGER DEFAULT 0,
                    tokens_out INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS workflow_executions (
                    execution_id TEXT PRIMARY KEY,
                    trace_id TEXT NOT NULL,
                    workflow_name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    current_state TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    finished_at TEXT,
                    duration_ms REAL DEFAULT 0,
                    retry_count INTEGER DEFAULT 0,
                    fallback_used INTEGER DEFAULT 0,
                    error_message TEXT,
                    steps_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS tickets (
                    ticket_id TEXT PRIMARY KEY,
                    interaction_id TEXT NOT NULL,
                    trace_id TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    department TEXT NOT NULL,
                    category TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    requester TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS notifications (
                    notification_id TEXT PRIMARY KEY,
                    trace_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    channel TEXT NOT NULL,
                    recipient TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    delivery_status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            conn.commit()

    def replace_knowledge_base(self, documents: list[dict[str, Any]], chunks: list[dict[str, Any]]) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM kb_chunks")
            conn.execute("DELETE FROM kb_documents")
            for doc in documents:
                conn.execute(
                    """
                    INSERT INTO kb_documents
                    (doc_code, title, department, source_file, file_format, version, updated_at, owner, sha256, word_count, chunk_count, indexed_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        doc["doc_code"],
                        doc["title"],
                        doc["department"],
                        doc["source_file"],
                        doc["file_format"],
                        doc.get("version", "1.0"),
                        doc.get("updated_at", ""),
                        doc.get("owner", ""),
                        doc.get("sha256", ""),
                        doc.get("word_count", 0),
                        doc.get("chunk_count", 0),
                        now,
                    ),
                )
            for ch in chunks:
                conn.execute(
                    """
                    INSERT INTO kb_chunks
                    (chunk_id, doc_code, title, department, section_title, content, keywords_json, token_count)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        ch["chunk_id"],
                        ch["doc_code"],
                        ch["title"],
                        ch["department"],
                        ch["section_title"],
                        ch["content"],
                        json.dumps(ch.get("keywords", []), ensure_ascii=False),
                        ch.get("token_count", 0),
                    ),
                )
            conn.commit()

    def list_kb_documents(self) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM kb_documents ORDER BY doc_code").fetchall()
            return [dict(r) for r in rows]

    def save_interaction(self, record: dict[str, Any]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO interactions
                (interaction_id, trace_id, workflow_execution_id, user_id, department_hint,
                 question, answer, provider_used, model_used, confidence_score, rag_top_score,
                 sources_json, status, escalated, latency_ms, tokens_in, tokens_out, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record["interaction_id"],
                    record["trace_id"],
                    record["workflow_execution_id"],
                    record["user_id"],
                    record.get("department_hint"),
                    record["question"],
                    record["answer"],
                    record["provider_used"],
                    record["model_used"],
                    record["confidence_score"],
                    record["rag_top_score"],
                    json.dumps(record.get("sources", []), ensure_ascii=False),
                    record["status"],
                    1 if record.get("escalated") else 0,
                    record["latency_ms"],
                    record.get("tokens_in", 0),
                    record.get("tokens_out", 0),
                    record["created_at"],
                ),
            )
            conn.commit()

    def list_interactions(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM interactions ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            result = []
            for r in rows:
                d = dict(r)
                d["sources"] = json.loads(d.pop("sources_json", "[]"))
                d["escalated"] = bool(d["escalated"])
                result.append(d)
            return result

    def save_workflow_execution(self, execution: dict[str, Any]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO workflow_executions
                (execution_id, trace_id, workflow_name, status, current_state, started_at,
                 finished_at, duration_ms, retry_count, fallback_used, error_message, steps_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    execution["execution_id"],
                    execution["trace_id"],
                    execution["workflow_name"],
                    execution["status"],
                    execution["current_state"],
                    execution["started_at"],
                    execution.get("finished_at"),
                    execution.get("duration_ms", 0.0),
                    execution.get("retry_count", 0),
                    1 if execution.get("fallback_used") else 0,
                    execution.get("error_message"),
                    json.dumps(execution.get("steps", []), ensure_ascii=False),
                ),
            )
            conn.commit()

    def list_workflow_executions(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM workflow_executions ORDER BY started_at DESC LIMIT ?", (limit,)
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["steps"] = json.loads(d.pop("steps_json", "[]"))
                d["fallback_used"] = bool(d["fallback_used"])
                out.append(d)
            return out

    def get_workflow_execution(self, execution_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM workflow_executions WHERE execution_id = ?", (execution_id,)
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            d["steps"] = json.loads(d.pop("steps_json", "[]"))
            d["fallback_used"] = bool(d["fallback_used"])
            return d

    def save_ticket(self, ticket: dict[str, Any]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO tickets
                (ticket_id, interaction_id, trace_id, priority, department, category,
                 title, description, requester, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ticket["ticket_id"],
                    ticket["interaction_id"],
                    ticket["trace_id"],
                    ticket["priority"],
                    ticket["department"],
                    ticket["category"],
                    ticket["title"],
                    ticket["description"],
                    ticket["requester"],
                    ticket["status"],
                    ticket["created_at"],
                ),
            )
            conn.commit()

    def list_tickets(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM tickets ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    def save_notification(self, notif: dict[str, Any]) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO notifications
                (notification_id, trace_id, event_type, channel, recipient, subject,
                 payload_json, delivery_status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    notif["notification_id"],
                    notif["trace_id"],
                    notif["event_type"],
                    notif["channel"],
                    notif["recipient"],
                    notif["subject"],
                    json.dumps(notif.get("payload", {}), ensure_ascii=False),
                    notif["delivery_status"],
                    notif["created_at"],
                ),
            )
            conn.commit()

    def list_notifications(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM notifications ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["payload"] = json.loads(d.pop("payload_json", "{}"))
                out.append(d)
            return out

    def get_counts(self) -> dict[str, int]:
        with self._lock, self._connect() as conn:
            tables = ["kb_documents", "kb_chunks", "interactions", "workflow_executions", "tickets", "notifications"]
            return {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}


_DB_INSTANCE: Database | None = None


def get_database() -> Database:
    global _DB_INSTANCE
    if _DB_INSTANCE is None:
        _DB_INSTANCE = Database()
    return _DB_INSTANCE
