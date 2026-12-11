"""Tratamento centralizado e mapeamento semântico de erros HTTP (Passo 3)."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from src.ai.base import AIProviderError
from src.observability.logger import get_logger
from src.observability.metrics import get_metrics


def register_exception_handlers(app: FastAPI) -> None:
    """Registra handlers globais para garantir respostas de erro consistentes e rastreáveis."""

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        trace_id = getattr(request.state, "trace_id", "unknown")
        get_metrics().record_validation_error()
        sanitized_errors = [
            {
                "field": ".".join(str(loc) for loc in err.get("loc", [])),
                "message": err.get("msg", "Valor inválido"),
                "type": err.get("type", "value_error"),
            }
            for err in exc.errors()
        ]
        get_logger().warning(
            "api",
            "validation_error",
            "Erro de validação nos dados de entrada da requisição.",
            trace_id,
            {"path": str(request.url.path), "errors": sanitized_errors},
        )
        return JSONResponse(
            status_code=422,
            content={
                "error": "VALIDATION_ERROR",
                "message": "Os dados informados não passaram na validação de entrada.",
                "status_code": 422,
                "trace_id": trace_id,
                "details": sanitized_errors,
            },
            headers={"X-Trace-Id": trace_id},
        )

    @app.exception_handler(AIProviderError)
    async def ai_provider_error_handler(request: Request, exc: AIProviderError) -> JSONResponse:
        trace_id = getattr(request.state, "trace_id", "unknown")
        get_logger().error(
            "api",
            "ai_provider_error",
            exc.message,
            trace_id,
            {"provider": exc.provider, "status_code": exc.status_code, "retryable": exc.retryable},
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": "AI_PROVIDER_ERROR",
                "message": exc.message,
                "status_code": exc.status_code,
                "trace_id": trace_id,
                "details": {"provider": exc.provider, "retryable": exc.retryable},
            },
            headers={"X-Trace-Id": trace_id},
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        trace_id = getattr(request.state, "trace_id", "unknown")
        code_map = {
            400: "BAD_REQUEST",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            429: "RATE_LIMIT_EXCEEDED",
        }
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": code_map.get(exc.status_code, "HTTP_ERROR"),
                "message": str(exc.detail),
                "status_code": exc.status_code,
                "trace_id": trace_id,
                "details": None,
            },
            headers={"X-Trace-Id": trace_id},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        trace_id = getattr(request.state, "trace_id", "unknown")
        get_logger().error(
            "api",
            "unhandled_exception",
            f"Erro interno inesperado: {type(exc).__name__}",
            trace_id,
            {"detail": str(exc)[:300]},
        )
        return JSONResponse(
            status_code=500,
            content={
                "error": "INTERNAL_SERVER_ERROR",
                "message": "Ocorreu um erro interno ao processar sua solicitação. Informe o trace_id ao suporte.",
                "status_code": 500,
                "trace_id": trace_id,
                "details": None,
            },
            headers={"X-Trace-Id": trace_id},
        )
