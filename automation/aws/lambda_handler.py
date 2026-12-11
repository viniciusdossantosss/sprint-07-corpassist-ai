"""
Adaptador Serverless AWS Lambda para integração com Amazon API Gateway + CorpAssist AI.
Permite implantar o mesmo núcleo de workflow, pipeline RAG e IA (Gemini ou Amazon Bedrock)
em arquitetura sem servidor na AWS com validação de entradas e mapeamento de respostas HTTP.
"""

from __future__ import annotations

import json
import os
from typing import Any

from src.ai.base import InferenceParams
from src.automation.workflow_engine import CorporateSupportWorkflow
from src.observability.logger import new_trace_id


_WORKFLOW: CorporateSupportWorkflow | None = None


def _get_workflow() -> CorporateSupportWorkflow:
    global _WORKFLOW
    if _WORKFLOW is None:
        _WORKFLOW = CorporateSupportWorkflow()
    return _WORKFLOW


def _http_response(status_code: int, body: dict[str, Any], trace_id: str) -> dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json; charset=utf-8",
            "X-Trace-Id": trace_id,
        },
        "body": json.dumps(body, ensure_ascii=False),
    }


def lambda_handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    """Ponto de entrada compatível com AWS API Gateway HTTP API (v2) e REST API (v1)."""
    trace_id = (
        (event.get("headers") or {}).get("x-trace-id")
        or (event.get("requestContext") or {}).get("requestId")
        or new_trace_id()
    )

    # Validação de autorização por header X-API-Key
    expected_key = os.getenv("APP_API_KEY", "corpassist-dev-key-2026")
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    if expected_key and headers.get("x-api-key") != expected_key:
        return _http_response(
            401,
            {"error": "UNAUTHORIZED", "message": "Chave X-API-Key ausente ou inválida.", "trace_id": trace_id},
            trace_id,
        )

    try:
        raw_body = event.get("body") or "{}"
        payload = json.loads(raw_body) if isinstance(raw_body, str) else raw_body
    except json.JSONDecodeError:
        return _http_response(
            400,
            {"error": "INVALID_JSON", "message": "Corpo da requisição não é um JSON válido.", "trace_id": trace_id},
            trace_id,
        )

    question = str(payload.get("question", "")).strip()
    if len(question) < 5 or len(question) > 1500:
        return _http_response(
            422,
            {
                "error": "VALIDATION_ERROR",
                "message": "O campo 'question' deve conter entre 5 e 1500 caracteres.",
                "trace_id": trace_id,
            },
            trace_id,
        )

    params = InferenceParams(
        temperature=float(payload.get("temperature", 0.2)),
        top_p=float(payload.get("top_p", 0.85)),
        max_output_tokens=int(payload.get("max_output_tokens", 700)),
    )

    try:
        workflow = _get_workflow()
        result = workflow.execute(
            question=question,
            user_id=str(payload.get("user_id", "aws.lambda.user")),
            department_hint=payload.get("department_hint"),
            inference_params=params,
            trace_id=trace_id,
        )
        return _http_response(200, result, trace_id)
    except Exception as exc:
        return _http_response(
            500,
            {"error": "INTERNAL_ERROR", "message": f"Erro interno ao processar solicitação: {exc}", "trace_id": trace_id},
            trace_id,
        )
