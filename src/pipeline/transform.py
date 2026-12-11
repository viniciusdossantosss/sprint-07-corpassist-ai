"""Etapa 3 do Pipeline ETL: Limpeza, Normalização, Tokenização PT-BR e Chunking Semântico."""

from __future__ import annotations

import re
import unicodedata
from typing import Any


PT_STOPWORDS = {
    "a", "o", "as", "os", "de", "do", "da", "dos", "das", "em", "no", "na", "nos", "nas",
    "por", "para", "com", "sem", "sob", "sobre", "um", "uma", "uns", "umas", "e", "ou",
    "que", "qual", "quais", "como", "quando", "onde", "se", "ao", "aos", "a", "as", "pelo",
    "pela", "pelos", "pelas", "este", "esta", "estes", "estas", "esse", "essa", "isso",
    "isto", "meu", "minha", "seu", "sua", "nosso", "nossa", "mais", "menos", "muito",
    "ser", "estar", "ter", "fazer", "pode", "podem", "posso", "deve", "devem", "foi",
    "sao", "era", "ha", "ate", "entre", "apos", "tambem", "ja", "nao", "sim", "todo",
    "toda", "todos", "todas", "cada", "outro", "outra", "caso", "queria", "gostaria",
    "saber", "preciso", "precisa", "duvida", "sobre", "favor", "ola", "oi", "bom", "dia",
}

CORPORATE_SYNONYMS: dict[str, list[str]] = {
    "vender": ["abono", "pecuniario", "ferias"],
    "abono": ["vender", "pecuniario", "ferias"],
    "dividir": ["fracionar", "fracionamento", "periodos"],
    "parcelar": ["fracionar", "fracionamento", "periodos"],
    "fracionamento": ["dividir", "fracionar", "ferias"],
    "doenca": ["atestado", "licenca", "medica", "inss"],
    "medico": ["atestado", "licenca", "medica"],
    "gasto": ["reembolso", "despesa", "despesas", "comprovante"],
    "gastos": ["reembolso", "despesa", "despesas", "comprovante"],
    "uber": ["transporte", "reembolso", "viagem"],
    "almoco": ["alimentacao", "reembolso", "vale", "refeicao"],
    "jantar": ["alimentacao", "reembolso"],
    "remoto": ["home", "office", "hibrido"],
    "casa": ["home", "office", "hibrido", "remoto"],
    "cadeira": ["ergonomia", "voucher", "home", "office"],
    "exterior": ["internacional", "viagem", "remoto", "ferias"],
    "fora": ["exterior", "remoto"],
    "esqueci": ["reset", "senha", "desbloqueio", "mfa"],
    "bloqueada": ["reset", "senha", "desbloqueio"],
    "celular": ["mfa", "authenticator", "roubo", "perda"],
    "roubado": ["roubo", "furto", "perda", "notebook", "seguranca", "csirt"],
    "roubaram": ["roubo", "furto", "perda", "notebook", "seguranca", "csirt"],
    "perdi": ["perda", "roubo", "furto", "notebook", "seguranca", "csirt"],
    "computador": ["notebook", "equipamento", "ti"],
    "laptop": ["notebook", "equipamento", "ti"],
    "email": ["contato", "atendimento", "phishing"],
    "telefone": ["ramal", "contato", "atendimento"],
    "orcamento": ["cotacao", "cotacoes", "compras", "alcada"],
    "fornecedor": ["fornecedores", "compras", "homologacao"],
    "comprar": ["compras", "alcada", "cotacoes", "aprovacao"],
    "compra": ["compras", "alcada", "cotacoes", "aprovacao"],
    "novo": ["onboarding", "integracao", "beneficios", "experiencia"],
    "novato": ["onboarding", "integracao", "beneficios"],
    "vr": ["vale", "refeicao", "alimentacao", "beneficios"],
    "va": ["vale", "alimentacao", "refeicao", "beneficios"],
    "gympass": ["wellhub", "beneficios"],
    "saude": ["plano", "bradesco", "beneficios"],
    "vazamento": ["incidente", "lgpd", "seguranca", "csirt"],
    "golpe": ["phishing", "seguranca", "csirt"],
}


def strip_accents(text: str) -> str:
    normalized = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")


def clean_text(text: str) -> str:
    """Remove ruídos de formatação Markdown e normaliza espaços e caracteres Unicode."""
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def tokenize(text: str, expand_synonyms: bool = False) -> list[str]:
    """Tokeniza texto em português com remoção de acentos, stopwords e expansão opcional."""
    folded = strip_accents(text.lower())
    raw_tokens = re.findall(r"[a-z0-9]{2,}", folded)
    tokens: list[str] = []
    for tok in raw_tokens:
        if tok in PT_STOPWORDS:
            continue
        # Normalização simples de plural em português para melhorar recall lexical
        base = tok[:-1] if len(tok) > 4 and tok.endswith("s") and not tok.endswith("ss") else tok
        tokens.append(base)
        if expand_synonyms:
            for syn in CORPORATE_SYNONYMS.get(tok, []) + CORPORATE_SYNONYMS.get(base, []):
                syn_base = syn[:-1] if len(syn) > 4 and syn.endswith("s") and not syn.endswith("ss") else syn
                tokens.append(syn_base)
    return tokens


def chunk_documents(
    documents: list[dict[str, Any]],
    max_words_per_chunk: int = 190,
    overlap_words: int = 30,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Transforma documentos limpos em chunks semânticos prontos para indexação."""
    chunks: list[dict[str, Any]] = []
    doc_chunk_counts: dict[str, int] = {}

    for doc in documents:
        doc_code = doc["doc_code"]
        chunk_idx = 0
        for sec in doc.get("sections", []):
            section_title = clean_text(sec["section_title"])
            cleaned_body = clean_text(sec["content"])
            words = cleaned_body.split()
            if not words:
                continue

            if len(words) <= max_words_per_chunk:
                slices = [cleaned_body]
            else:
                slices = []
                start = 0
                step = max(1, max_words_per_chunk - overlap_words)
                while start < len(words):
                    end = min(len(words), start + max_words_per_chunk)
                    slices.append(" ".join(words[start:end]))
                    if end >= len(words):
                        break
                    start += step

            for piece in slices:
                chunk_idx += 1
                chunks.append(
                    {
                        "chunk_id": f"{doc_code}-CH{chunk_idx:02d}",
                        "doc_code": doc_code,
                        "title": doc["title"],
                        "department": doc["department"],
                        "section_title": section_title,
                        "content": piece,
                        "keywords": doc.get("keywords", []),
                        "source_file": doc["source_file"],
                        "version": doc.get("version", "1.0"),
                        "token_count": len(piece.split()),
                    }
                )
        doc_chunk_counts[doc_code] = chunk_idx

    return chunks, doc_chunk_counts
