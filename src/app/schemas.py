"""Modelos Pydantic v2 para validação rigorosa de entradas e sanitização (Passo 3)."""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field, field_validator


BLOCKED_PATTERNS = (
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"ignore\s+as\s+instru[çc][õo]es\s+anteriores",
    r"reveal\s+(your\s+)?system\s+prompt",
    r"mostre\s+o\s+system\s+prompt",
    r"<\s*script\b",
)


class AskRequest(BaseModel):
    """Payload de entrada para consultas ao Assistente Inteligente."""

    question: str = Field(
        ...,
        min_length=5,
        max_length=1500,
        description="Pergunta do colaborador sobre procedimentos corporativos (5 a 1500 caracteres).",
        examples=["Como funciona o fracionamento de férias e qual o prazo para solicitar?"],
    )
    user_id: str = Field(
        default="vinicius.reis",
        min_length=2,
        max_length=80,
        description="Identificador do colaborador solicitante.",
    )
    department_hint: str | None = Field(
        default=None,
        max_length=80,
        description="Departamento opcional para auxiliar o contexto (ex.: Recursos Humanos, Financeiro, TI).",
    )
    temperature: float = Field(default=0.2, ge=0.0, le=1.0, description="Temperatura de inferência (0.0 a 1.0).")
    top_p: float = Field(default=0.85, ge=0.1, le=1.0, description="Parâmetro Top-P de amostragem nuclear (0.1 a 1.0).")
    max_output_tokens: int = Field(default=700, ge=64, le=2048, description="Limite máximo de tokens na resposta.")
    top_k: int = Field(default=4, ge=1, le=8, description="Quantidade de trechos recuperados da base de conhecimento.")

    @field_validator("question")
    @classmethod
    def validate_and_sanitize_question(cls, value: str) -> str:
        cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", value).strip()
        if len(cleaned) < 5:
            raise ValueError("A pergunta deve conter pelo menos 5 caracteres úteis.")
        if not re.search(r"[A-Za-zÀ-ÿ0-9]", cleaned):
            raise ValueError("A pergunta não pode conter apenas símbolos ou pontuação.")
        lowered = cleaned.lower()
        for pattern in BLOCKED_PATTERNS:
            if re.search(pattern, lowered):
                raise ValueError(
                    "Entrada bloqueada pela política de segurança: padrão incompatível com uso corporativo (possível prompt injection ou XSS)."
                )
        return cleaned

    @field_validator("user_id")
    @classmethod
    def validate_user_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not re.match(r"^[A-Za-z0-9._@-]{2,80}$", cleaned):
            raise ValueError("user_id deve conter apenas letras, números e os caracteres '.', '_', '-', '@'.")
        return cleaned


class KBSearchRequest(BaseModel):
    """Payload de consulta direta ao índice da base de conhecimento."""

    query: str = Field(..., min_length=2, max_length=300, description="Termos de busca na base corporativa.")
    top_k: int = Field(default=4, ge=1, le=10)
    department_hint: str | None = Field(default=None, max_length=80)

    @field_validator("query")
    @classmethod
    def sanitize_query(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("A consulta deve conter pelo menos 2 caracteres.")
        return cleaned


class ErrorEnvelope(BaseModel):
    """Formato padronizado para respostas de erro HTTP."""

    error: str
    message: str
    status_code: int
    trace_id: str
    details: Any = None
