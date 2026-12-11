"""Logger estruturado em JSONL com suporte a Trace ID / Correlation ID."""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.config import get_settings


_LOG_LOCK = threading.Lock()


def new_trace_id() -> str:
    """Gera um identificador único de rastreamento distribuído (trace_id)."""
    return f"trc-{uuid.uuid4().hex[:12]}"


class StructuredLogger:
    """Registra eventos de observabilidade em formato JSON Lines (JSONL)."""

    def __init__(self, log_file: Path | None = None) -> None:
        settings = get_settings()
        self.logs_dir = settings.logs_dir_path
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.log_file = log_file or (self.logs_dir / "app_structured.jsonl")

    def log(
        self,
        level: str,
        component: str,
        event: str,
        message: str,
        trace_id: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        entry: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": level.upper(),
            "trace_id": trace_id or "system",
            "component": component,
            "event": event,
            "message": message,
            "details": details or {},
        }
        line = json.dumps(entry, ensure_ascii=False)
        with _LOG_LOCK:
            self.log_file.parent.mkdir(parents=True, exist_ok=True)
            with self.log_file.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        return entry

    def info(self, component: str, event: str, message: str, trace_id: str | None = None, details: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.log("INFO", component, event, message, trace_id, details)

    def warning(self, component: str, event: str, message: str, trace_id: str | None = None, details: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.log("WARNING", component, event, message, trace_id, details)

    def error(self, component: str, event: str, message: str, trace_id: str | None = None, details: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.log("ERROR", component, event, message, trace_id, details)

    def read_recent(self, limit: int = 100, trace_id: str | None = None, level: str | None = None) -> list[dict[str, Any]]:
        """Lê os logs estruturados mais recentes com filtros opcionais."""
        if not self.log_file.exists():
            return []
        entries: list[dict[str, Any]] = []
        with _LOG_LOCK:
            with self.log_file.open("r", encoding="utf-8") as fh:
                for raw in fh:
                    raw = raw.strip()
                    if not raw:
                        continue
                    try:
                        item = json.loads(raw)
                    except json.JSONDecodeError:
                        continue
                    if trace_id and item.get("trace_id") != trace_id:
                        continue
                    if level and item.get("level", "").upper() != level.upper():
                        continue
                    entries.append(item)
        return list(reversed(entries[-limit:]))


_DEFAULT_LOGGER: StructuredLogger | None = None


def get_logger() -> StructuredLogger:
    global _DEFAULT_LOGGER
    if _DEFAULT_LOGGER is None:
        _DEFAULT_LOGGER = StructuredLogger()
    return _DEFAULT_LOGGER
