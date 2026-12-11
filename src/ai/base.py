"""Contratos base, parâmetros de inferência e exceções da integração com IA."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class InferenceParams:
    """Parâmetros de inferência que controlam criatividade, diversidade e tamanho da resposta."""

    temperature: float = 0.2
    top_p: float = 0.85
    max_output_tokens: int = 700


@dataclass(slots=True)
class AIResponse:
    """Resposta padronizada retornada por qualquer provedor de IA."""

    text: str
    provider: str
    model: str
    latency_ms: float
    tokens_in: int = 0
    tokens_out: int = 0
    retries: int = 0
    fallback_used: bool = False
    raw_status_code: int = 200
    finish_reason: str = "STOP"
    metadata: dict[str, Any] = field(default_factory=dict)


class AIProviderError(Exception):
    """Erro padronizado na comunicação com APIs de modelos de IA."""

    def __init__(
        self,
        message: str,
        status_code: int = 502,
        retryable: bool = False,
        provider: str = "unknown",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.retryable = retryable
        self.provider = provider
        self.details = details or {}


class AIAuthError(AIProviderError):
    """Falha de autenticação ou autorização (HTTP 401/403) junto ao provedor de IA."""

    def __init__(self, message: str, provider: str = "unknown", status_code: int = 401) -> None:
        super().__init__(message, status_code=status_code, retryable=False, provider=provider)


class AIRateLimitError(AIProviderError):
    """Limite de requisições atingido (HTTP 429) — elegível para retentativa com backoff."""

    def __init__(self, message: str, provider: str = "unknown") -> None:
        super().__init__(message, status_code=429, retryable=True, provider=provider)


class AITimeoutError(AIProviderError):
    """Tempo limite excedido na chamada HTTP (HTTP 504) — elegível para retentativa."""

    def __init__(self, message: str, provider: str = "unknown") -> None:
        super().__init__(message, status_code=504, retryable=True, provider=provider)


class AIServiceUnavailableError(AIProviderError):
    """Serviço externo temporariamente indisponível (HTTP 502/503) — elegível para retentativa."""

    def __init__(self, message: str, provider: str = "unknown", status_code: int = 503) -> None:
        super().__init__(message, status_code=status_code, retryable=True, provider=provider)


class BaseAIProvider(ABC):
    """Interface abstrata para provedores de IA acessíveis por API (Strategy Pattern)."""

    provider_name: str = "base"

    @abstractmethod
    def is_configured(self) -> bool:
        """Indica se as credenciais necessárias estão presentes."""

    @abstractmethod
    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        params: InferenceParams,
        context_chunks: list[dict[str, Any]] | None = None,
        original_question: str = "",
    ) -> AIResponse:
        """Envia a solicitação ao modelo de IA e retorna resposta padronizada."""
