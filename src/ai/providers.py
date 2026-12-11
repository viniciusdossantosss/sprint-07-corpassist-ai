"""Implementação dos conectores de provedores de IA (Gemini, OpenAI, Amazon Bedrock e Fallback RAG)."""

from __future__ import annotations

import re
import time
from typing import Any

import httpx

from src.ai.base import (
    AIAuthError,
    AIProviderError,
    AIRateLimitError,
    AIResponse,
    AIServiceUnavailableError,
    AITimeoutError,
    BaseAIProvider,
    InferenceParams,
)
from src.pipeline.transform import tokenize


def _estimate_tokens(text: str) -> int:
    return max(1, int(len(text.split()) * 1.35))


class GeminiProvider(BaseAIProvider):
    """Conector REST oficial para Google Gemini API (ex.: gemini-2.5-flash)."""

    provider_name = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.5-flash",
        api_base: str = "https://generativelanguage.googleapis.com/v1beta",
        timeout: float = 20.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.api_key = api_key.strip()
        self.model = model
        self.api_base = api_base.rstrip("/")
        self.timeout = timeout
        self.transport = transport

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        params: InferenceParams,
        context_chunks: list[dict[str, Any]] | None = None,
        original_question: str = "",
    ) -> AIResponse:
        if not self.is_configured():
            raise AIAuthError("Chave GEMINI_API_KEY não configurada no ambiente.", provider=self.provider_name)

        url = f"{self.api_base}/models/{self.model}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,
        }
        payload = {
            "systemInstruction": {
                "parts": [{"text": system_prompt}],
            },
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": user_prompt}],
                }
            ],
            "generationConfig": {
                "temperature": params.temperature,
                "topP": params.top_p,
                "maxOutputTokens": params.max_output_tokens,
            },
        }

        t0 = time.perf_counter()
        try:
            with httpx.Client(timeout=self.timeout, transport=self.transport) as client:
                resp = client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise AITimeoutError(f"Timeout ao aguardar resposta do Gemini ({self.timeout}s): {exc}", provider=self.provider_name) from exc
        except httpx.HTTPError as exc:
            raise AIServiceUnavailableError(f"Erro de conectividade com Gemini API: {exc}", provider=self.provider_name, status_code=502) from exc

        latency_ms = round((time.perf_counter() - t0) * 1000, 2)

        if resp.status_code in (401, 403):
            raise AIAuthError(f"Credencial Gemini inválida ou sem permissão (HTTP {resp.status_code}).", provider=self.provider_name, status_code=resp.status_code)
        if resp.status_code == 429:
            raise AIRateLimitError("Limite de requisições da API Gemini excedido (HTTP 429).", provider=self.provider_name)
        if resp.status_code in (500, 502, 503, 504):
            raise AIServiceUnavailableError(
                f"Serviço Gemini temporariamente indisponível (HTTP {resp.status_code}).",
                provider=self.provider_name,
                status_code=resp.status_code,
            )
        if resp.status_code >= 400:
            raise AIProviderError(
                f"Erro na requisição à API Gemini (HTTP {resp.status_code}): {resp.text[:250]}",
                status_code=resp.status_code,
                retryable=False,
                provider=self.provider_name,
            )

        data = resp.json()
        candidates = data.get("candidates", [])
        if not candidates:
            raise AIProviderError("Resposta da API Gemini não retornou candidatos de texto.", status_code=502, retryable=True, provider=self.provider_name)

        first = candidates[0]
        parts = first.get("content", {}).get("parts", [])
        text = "".join(p.get("text", "") for p in parts).strip()
        if not text:
            raise AIProviderError("Candidato retornado pelo Gemini está vazio.", status_code=502, retryable=True, provider=self.provider_name)

        usage = data.get("usageMetadata", {})
        tokens_in = int(usage.get("promptTokenCount", _estimate_tokens(system_prompt + " " + user_prompt)))
        tokens_out = int(usage.get("candidatesTokenCount", _estimate_tokens(text)))

        return AIResponse(
            text=text,
            provider=self.provider_name,
            model=self.model,
            latency_ms=latency_ms,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            raw_status_code=resp.status_code,
            finish_reason=str(first.get("finishReason", "STOP")),
        )


class OpenAIProvider(BaseAIProvider):
    """Conector REST compatível com OpenAI Chat Completions API (ex.: gpt-4o-mini)."""

    provider_name = "openai"

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o-mini",
        api_base: str = "https://api.openai.com/v1",
        timeout: float = 20.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.api_key = api_key.strip()
        self.model = model
        self.api_base = api_base.rstrip("/")
        self.timeout = timeout
        self.transport = transport

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        params: InferenceParams,
        context_chunks: list[dict[str, Any]] | None = None,
        original_question: str = "",
    ) -> AIResponse:
        if not self.is_configured():
            raise AIAuthError("Chave OPENAI_API_KEY não configurada.", provider=self.provider_name)

        url = f"{self.api_base}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": params.temperature,
            "top_p": params.top_p,
            "max_tokens": params.max_output_tokens,
        }

        t0 = time.perf_counter()
        try:
            with httpx.Client(timeout=self.timeout, transport=self.transport) as client:
                resp = client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise AITimeoutError(f"Timeout OpenAI API: {exc}", provider=self.provider_name) from exc
        except httpx.HTTPError as exc:
            raise AIServiceUnavailableError(f"Erro de rede OpenAI API: {exc}", provider=self.provider_name, status_code=502) from exc

        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        if resp.status_code in (401, 403):
            raise AIAuthError(f"Falha de autenticação OpenAI (HTTP {resp.status_code}).", provider=self.provider_name, status_code=resp.status_code)
        if resp.status_code == 429:
            raise AIRateLimitError("Rate limit atingido na OpenAI API (HTTP 429).", provider=self.provider_name)
        if resp.status_code >= 500:
            raise AIServiceUnavailableError(f"OpenAI indisponível (HTTP {resp.status_code}).", provider=self.provider_name, status_code=resp.status_code)
        if resp.status_code >= 400:
            raise AIProviderError(f"Erro OpenAI (HTTP {resp.status_code}): {resp.text[:250]}", status_code=resp.status_code, provider=self.provider_name)

        data = resp.json()
        choices = data.get("choices", [])
        if not choices:
            raise AIProviderError("OpenAI retornou lista de choices vazia.", status_code=502, retryable=True, provider=self.provider_name)

        text = choices[0].get("message", {}).get("content", "").strip()
        usage = data.get("usage", {})
        return AIResponse(
            text=text,
            provider=self.provider_name,
            model=self.model,
            latency_ms=latency_ms,
            tokens_in=int(usage.get("prompt_tokens", _estimate_tokens(system_prompt + " " + user_prompt))),
            tokens_out=int(usage.get("completion_tokens", _estimate_tokens(text))),
            raw_status_code=resp.status_code,
            finish_reason=str(choices[0].get("finish_reason", "stop")),
        )


class BedrockProvider(BaseAIProvider):
    """Conector compatível com Amazon Bedrock Converse API (usando boto3 quando instalado/configurado)."""

    provider_name = "bedrock"

    def __init__(self, region: str = "us-east-1", model_id: str = "amazon.nova-micro-v1:0") -> None:
        self.region = region
        self.model = model_id

    def is_configured(self) -> bool:
        try:
            import boto3  # type: ignore
            session = boto3.Session()
            return session.get_credentials() is not None
        except Exception:
            return False

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        params: InferenceParams,
        context_chunks: list[dict[str, Any]] | None = None,
        original_question: str = "",
    ) -> AIResponse:
        if not self.is_configured():
            raise AIAuthError("Credenciais AWS ou SDK boto3 não configurados para Amazon Bedrock.", provider=self.provider_name)

        import boto3  # type: ignore

        t0 = time.perf_counter()
        client = boto3.client("bedrock-runtime", region_name=self.region)
        try:
            resp = client.converse(
                modelId=self.model,
                system=[{"text": system_prompt}],
                messages=[{"role": "user", "content": [{"text": user_prompt}]}],
                inferenceConfig={
                    "temperature": params.temperature,
                    "topP": params.top_p,
                    "maxTokens": params.max_output_tokens,
                },
            )
        except Exception as exc:
            raise AIServiceUnavailableError(f"Erro na invocação do Amazon Bedrock: {exc}", provider=self.provider_name) from exc

        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        blocks = resp.get("output", {}).get("message", {}).get("content", [])
        text = "".join(b.get("text", "") for b in blocks).strip()
        usage = resp.get("usage", {})
        return AIResponse(
            text=text,
            provider=self.provider_name,
            model=self.model,
            latency_ms=latency_ms,
            tokens_in=int(usage.get("inputTokens", _estimate_tokens(user_prompt))),
            tokens_out=int(usage.get("outputTokens", _estimate_tokens(text))),
            raw_status_code=200,
            finish_reason=str(resp.get("stopReason", "end_turn")),
        )


class LocalRAGFallbackProvider(BaseAIProvider):
    """
    Motor determinístico grounded na base de conhecimento (fallback de resiliência).
    Garante continuidade operacional caso não haja chave externa configurada ou ocorra falha na API externa,
    sintetizando estritamente os trechos recuperados sem alucinação.
    """

    provider_name = "local-rag-fallback"

    def __init__(self, escalation_threshold: float = 0.35) -> None:
        self.model = "grounded-rag-synthesizer-v1"
        self.escalation_threshold = escalation_threshold

    def is_configured(self) -> bool:
        return True

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        params: InferenceParams,
        context_chunks: list[dict[str, Any]] | None = None,
        original_question: str = "",
    ) -> AIResponse:
        t0 = time.perf_counter()
        chunks = context_chunks or []
        top_score = chunks[0]["score"] if chunks else 0.0

        if not chunks or top_score < self.escalation_threshold:
            text = (
                "Não encontrei informações oficiais suficientes na base de conhecimento corporativa "
                "da NexusTech para responder com segurança a essa solicitação.\n\n"
                "Para evitar orientações incorretas, o fluxo automatizado de atendimento abrirá um "
                "chamado de triagem para a equipe responsável e notificará o departamento pertinente."
            )
        else:
            q_tokens = set(tokenize(original_question or user_prompt, expand_synonyms=True))
            selected_chunks = [c for c in chunks[:3] if c["score"] >= max(0.32, top_score * 0.62)]
            if not selected_chunks:
                selected_chunks = chunks[:1]

            # Se houver mais de um documento distinto relevante (ex.: pergunta combinando Férias + Home Office), inclui ambos
            seen_docs: list[str] = []
            bullet_lines: list[str] = []
            for ch in selected_chunks:
                code_ref = f"{ch['doc_code']} ({ch['section_title']})"
                if code_ref not in seen_docs:
                    seen_docs.append(code_ref)
                # Divide conteúdo em linhas/sentenças e prioriza as mais relevantes à pergunta
                raw_lines = [ln.strip("-• ").strip() for ln in ch["content"].splitlines() if ln.strip()]
                ranked_lines: list[tuple[int, int, str]] = []
                for idx, line in enumerate(raw_lines):
                    l_tokens = set(tokenize(line, expand_synonyms=False))
                    overlap = len(q_tokens & l_tokens)
                    ranked_lines.append((overlap, -idx, line))
                ranked_lines.sort(reverse=True)
                chosen = [ln for _, _, ln in ranked_lines[:4]]
                # Restaura ordem de leitura original para maior clareza
                chosen_ordered = [ln for ln in raw_lines if ln in chosen]
                bullet_lines.append(f"**{ch['title']} [{ch['doc_code']} — {ch['section_title']}]**")
                for item in chosen_ordered:
                    cleaned = re.sub(r"^\d+\.\s*", "", item)
                    bullet_lines.append(f"- {cleaned}")

            intro = (
                "Com base nos procedimentos oficiais da NexusTech Soluções Corporativas, "
                "seguem as orientações aplicáveis à sua solicitação:\n\n"
            )
            sources_footer = "\n\n**Fontes consultadas:** " + "; ".join(seen_docs) + "."
            text = intro + "\n".join(bullet_lines) + sources_footer

        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        return AIResponse(
            text=text,
            provider=self.provider_name,
            model=self.model,
            latency_ms=latency_ms,
            tokens_in=_estimate_tokens(system_prompt + " " + user_prompt),
            tokens_out=_estimate_tokens(text),
            fallback_used=True,
            raw_status_code=200,
            finish_reason="GROUNDED_FALLBACK",
        )
