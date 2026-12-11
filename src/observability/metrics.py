"""Coletor de métricas de desempenho, disponibilidade e confiabilidade."""

from __future__ import annotations

import math
import threading
from datetime import datetime, timezone
from typing import Any


class MetricsCollector:
    """Agrega indicadores operacionais e de observabilidade em tempo real."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self.started_at = datetime.now(timezone.utc).isoformat()
            self.total_requests = 0
            self.successful_requests = 0
            self.failed_requests = 0
            self.validation_errors = 0
            self.auth_errors = 0
            self.ai_retries = 0
            self.fallback_activations = 0
            self.escalations = 0
            self.tickets_created = 0
            self.notifications_sent = 0
            self.total_tokens_in = 0
            self.total_tokens_out = 0
            self.latencies_ms: list[float] = []
            self.stage_latencies_ms: dict[str, list[float]] = {}
            self.provider_usage: dict[str, int] = {}

    def record_request(
        self,
        success: bool,
        latency_ms: float,
        provider: str | None = None,
        retries: int = 0,
        fallback_used: bool = False,
        escalated: bool = False,
        tokens_in: int = 0,
        tokens_out: int = 0,
    ) -> None:
        with self._lock:
            self.total_requests += 1
            if success:
                self.successful_requests += 1
            else:
                self.failed_requests += 1
            self.latencies_ms.append(round(latency_ms, 2))
            self.ai_retries += retries
            if fallback_used:
                self.fallback_activations += 1
            if escalated:
                self.escalations += 1
            self.total_tokens_in += tokens_in
            self.total_tokens_out += tokens_out
            if provider:
                self.provider_usage[provider] = self.provider_usage.get(provider, 0) + 1

    def record_stage_latency(self, stage: str, latency_ms: float) -> None:
        with self._lock:
            self.stage_latencies_ms.setdefault(stage, []).append(round(latency_ms, 2))

    def record_validation_error(self) -> None:
        with self._lock:
            self.validation_errors += 1

    def record_auth_error(self) -> None:
        with self._lock:
            self.auth_errors += 1

    def record_ticket(self) -> None:
        with self._lock:
            self.tickets_created += 1

    def record_notification(self) -> None:
        with self._lock:
            self.notifications_sent += 1

    def hydrate_from_database(self, db: Any) -> None:
        """Carrega métricas históricas do SQLite caso o processo tenha sido reiniciado."""
        with self._lock:
            if self.total_requests > 0:
                return
        interactions = db.list_interactions(limit=200)
        workflows = db.list_workflow_executions(limit=200)
        wf_duration_map = {w["execution_id"]: float(w.get("duration_ms", 0.0)) for w in workflows}
        counts = db.get_counts()
        for item in interactions:
            wf_lat = wf_duration_map.get(item.get("workflow_execution_id", ""), float(item.get("latency_ms", 0.0)))
            self.record_request(
                success=True,
                latency_ms=wf_lat,
                provider=item.get("provider_used"),
                retries=0,
                fallback_used="fallback" in str(item.get("provider_used", "")),
                escalated=bool(item.get("escalated")),
                tokens_in=int(item.get("tokens_in", 0)),
                tokens_out=int(item.get("tokens_out", 0)),
            )
        for wf in workflows:
            for st in wf.get("steps", []):
                self.record_stage_latency(st["state"], float(st.get("duration_ms", 0.0)))
        with self._lock:
            self.tickets_created = max(self.tickets_created, counts.get("tickets", 0))
            self.notifications_sent = max(self.notifications_sent, counts.get("notifications", 0))


    @staticmethod
    def _percentile(values: list[float], pct: float) -> float:
        if not values:
            return 0.0
        ordered = sorted(values)
        idx = max(0, min(len(ordered) - 1, math.ceil((pct / 100.0) * len(ordered)) - 1))
        return round(ordered[idx], 2)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            total = self.total_requests
            availability = round((self.successful_requests / total) * 100.0, 2) if total > 0 else 100.0
            error_rate = round((self.failed_requests / total) * 100.0, 2) if total > 0 else 0.0
            avg_lat = round(sum(self.latencies_ms) / len(self.latencies_ms), 2) if self.latencies_ms else 0.0
            stage_summary = {
                stage: {
                    "count": len(vals),
                    "avg_ms": round(sum(vals) / len(vals), 2),
                    "p95_ms": self._percentile(vals, 95),
                }
                for stage, vals in self.stage_latencies_ms.items()
            }
            return {
                "started_at": self.started_at,
                "total_requests": total,
                "successful_requests": self.successful_requests,
                "failed_requests": self.failed_requests,
                "availability_pct": availability,
                "error_rate_pct": error_rate,
                "validation_errors": self.validation_errors,
                "auth_errors": self.auth_errors,
                "ai_retries": self.ai_retries,
                "fallback_activations": self.fallback_activations,
                "escalations": self.escalations,
                "tickets_created": self.tickets_created,
                "notifications_sent": self.notifications_sent,
                "tokens": {
                    "input_total": self.total_tokens_in,
                    "output_total": self.total_tokens_out,
                    "combined_total": self.total_tokens_in + self.total_tokens_out,
                },
                "latency_ms": {
                    "avg": avg_lat,
                    "p50": self._percentile(self.latencies_ms, 50),
                    "p95": self._percentile(self.latencies_ms, 95),
                    "max": round(max(self.latencies_ms), 2) if self.latencies_ms else 0.0,
                },
                "stage_latency_ms": stage_summary,
                "provider_usage": dict(self.provider_usage),
            }


_METRICS = MetricsCollector()


def get_metrics() -> MetricsCollector:
    return _METRICS
