"""Testes de integração HTTP da camada de IA (sucesso 200, erro 401, retry 429->200 e fallback 503)."""

from __future__ import annotations

import json

import httpx
import pytest

from src.ai.base import AIAuthError, InferenceParams
from src.ai.providers import GeminiProvider, OpenAIProvider
from src.ai.service import AIService
from src.config import Settings


SAMPLE_CHUNKS = [
    {
        "chunk_id": "POL-RH-001-CH03",
        "doc_code": "POL-RH-001",
        "title": "Política de Férias, Fracionamento e Licenças Corporativas",
        "department": "Recursos Humanos",
        "section_title": "3. Regras de Fracionamento e Abono Pecuniário",
        "content": "As férias podem ser fracionadas em até 3 períodos, sendo um de no mínimo 14 dias e os demais de no mínimo 5 dias.",
        "score": 0.86,
    }
]


def test_gemini_provider_http_200_success() -> None:
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["api_key"] = request.headers.get("x-goog-api-key")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": "Conforme a política POL-RH-001, as férias podem ser fracionadas em até 3 períodos (mínimo de 14 dias em um deles e 5 nos demais)."
                                }
                            ]
                        },
                        "finishReason": "STOP",
                    }
                ],
                "usageMetadata": {"promptTokenCount": 140, "candidatesTokenCount": 32},
            },
        )

    provider = GeminiProvider(
        api_key="fake-valid-gemini-key",
        model="gemini-2.5-flash",
        transport=httpx.MockTransport(handler),
    )
    svc = AIService(
        settings=Settings(ai_provider="gemini", ai_max_retries=3, ai_retry_base_delay=0.01),
        primary_provider=provider,
    )

    resp = svc.generate_answer(
        question="Como funciona o fracionamento de férias?",
        context_chunks=SAMPLE_CHUNKS,
        params=InferenceParams(temperature=0.15, top_p=0.8, max_output_tokens=400),
        allow_fallback=False,
        sleep_fn=lambda _: None,
    )

    assert resp.provider == "gemini"
    assert resp.model == "gemini-2.5-flash"
    assert resp.fallback_used is False
    assert resp.retries == 0
    assert resp.tokens_in == 140
    assert resp.tokens_out == 32
    assert "POL-RH-001" in resp.text
    assert captured["api_key"] == "fake-valid-gemini-key"
    assert captured["body"]["generationConfig"]["temperature"] == 0.15
    assert captured["body"]["generationConfig"]["topP"] == 0.8
    assert captured["body"]["generationConfig"]["maxOutputTokens"] == 400


def test_gemini_rate_limit_429_retries_and_succeeds() -> None:
    attempts = {"count": 0}
    sleeps: list[float] = []

    def handler(_request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        if attempts["count"] == 1:
            return httpx.Response(429, json={"error": {"message": "Quota exceeded"}})
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": "Resposta após retry bem-sucedido [POL-RH-001]."}]}}],
                "usageMetadata": {"promptTokenCount": 100, "candidatesTokenCount": 15},
            },
        )

    provider = GeminiProvider(api_key="fake-key", transport=httpx.MockTransport(handler))
    svc = AIService(
        settings=Settings(ai_provider="gemini", ai_max_retries=3, ai_retry_base_delay=0.25),
        primary_provider=provider,
    )

    resp = svc.generate_answer(
        question="Posso dividir férias?",
        context_chunks=SAMPLE_CHUNKS,
        allow_fallback=False,
        sleep_fn=sleeps.append,
    )

    assert attempts["count"] == 2
    assert resp.retries == 1
    assert sleeps == [0.25]
    assert resp.fallback_used is False
    assert "retry bem-sucedido" in resp.text


def test_gemini_401_raises_without_retry_when_fallback_disabled() -> None:
    attempts = {"count": 0}

    def handler(_request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        return httpx.Response(401, json={"error": {"message": "Invalid API Key"}})

    provider = GeminiProvider(api_key="bad-key", transport=httpx.MockTransport(handler))
    svc = AIService(
        settings=Settings(ai_provider="gemini", ai_max_retries=3),
        primary_provider=provider,
    )

    with pytest.raises(AIAuthError) as exc_info:
        svc.generate_answer(
            question="Qual a política de férias?",
            context_chunks=SAMPLE_CHUNKS,
            allow_fallback=False,
            sleep_fn=lambda _: None,
        )

    assert exc_info.value.status_code == 401
    assert attempts["count"] == 1  # Erro 401 não deve disparar retry


def test_gemini_503_exhausts_retries_and_triggers_grounded_fallback() -> None:
    attempts = {"count": 0}

    def handler(_request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        return httpx.Response(503, json={"error": {"message": "Service temporarily unavailable"}})

    provider = GeminiProvider(api_key="valid-key", transport=httpx.MockTransport(handler))
    svc = AIService(
        settings=Settings(ai_provider="gemini", ai_max_retries=3, ai_retry_base_delay=0.01),
        primary_provider=provider,
    )

    resp = svc.generate_answer(
        question="Como funciona o fracionamento de férias?",
        context_chunks=SAMPLE_CHUNKS,
        allow_fallback=True,
        sleep_fn=lambda _: None,
    )

    assert attempts["count"] == 3
    assert resp.retries == 2
    assert resp.fallback_used is True
    assert resp.provider == "local-rag-fallback"
    assert "POL-RH-001" in resp.text
    assert resp.metadata["primary_error_status"] == 503


def test_openai_provider_http_200_bearer_auth() -> None:
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["auth"] = request.headers.get("Authorization")
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "Resposta via OpenAI GPT-4o-mini [POL-RH-001]."}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 110, "completion_tokens": 22},
            },
        )

    provider = OpenAIProvider(api_key="sk-test-token", transport=httpx.MockTransport(handler))
    resp = provider.generate("sys", "user", InferenceParams())
    assert captured["auth"] == "Bearer sk-test-token"
    assert resp.provider == "openai"
    assert "OpenAI" in resp.text
