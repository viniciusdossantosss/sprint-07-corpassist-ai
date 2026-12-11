"""Mecanismos de autorização HTTP (X-API-Key / Bearer Token) e controle de taxa (Rate Limit)."""

from __future__ import annotations

import threading
import time
from collections import deque

from fastapi import HTTPException, Request, status

from src.config import get_settings
from src.observability.logger import get_logger
from src.observability.metrics import get_metrics


class SlidingWindowRateLimiter:
    """Rate limiter simples em memória por cliente para proteção contra abuso."""

    def __init__(self, max_requests: int = 60, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, client_key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._hits.setdefault(client_key, deque())
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                return False
            q.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


rate_limiter = SlidingWindowRateLimiter()


def verify_authorization(request: Request) -> str:
    """Valida credenciais HTTP via X-API-Key ou Authorization: Bearer <token>."""
    settings = get_settings()
    logger = get_logger()
    metrics = get_metrics()
    trace_id = getattr(request.state, "trace_id", "unknown")

    if not settings.require_auth:
        return "auth-disabled"

    api_key = request.headers.get("X-API-Key", "").strip()
    auth_header = request.headers.get("Authorization", "").strip()

    authorized = False
    auth_method = "none"

    if api_key and api_key == settings.app_api_key:
        authorized = True
        auth_method = "api_key"
    elif auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        if token and token == settings.app_bearer_token:
            authorized = True
            auth_method = "bearer_token"

    if not authorized:
        metrics.record_auth_error()
        logger.warning(
            "security",
            "auth_rejected",
            "Requisição rejeitada por credencial ausente ou inválida.",
            trace_id,
            {"path": str(request.url.path), "method": request.method},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Não autorizado: forneça um header 'X-API-Key' ou 'Authorization: Bearer <token>' válido.",
        )

    client_id = request.client.host if request.client else "local"
    rate_limiter.max_requests = settings.rate_limit_per_minute
    if not rate_limiter.allow(client_id):
        logger.warning(
            "security",
            "rate_limit_exceeded",
            f"Limite de requisições excedido para cliente {client_id}.",
            trace_id,
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Limite de requisições por minuto excedido. Aguarde alguns segundos e tente novamente.",
        )

    return auth_method
