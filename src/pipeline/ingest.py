"""Etapa 1 do Pipeline ETL: Ingestão multi-formato (Markdown, JSON, CSV)."""

from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path
from typing import Any


def compute_sha256(file_path: Path) -> str:
    hasher = hashlib.sha256()
    with file_path.open("rb") as fh:
        for block in iter(lambda: fh.read(8192), b""):
            hasher.update(block)
    return hasher.hexdigest()


def _parse_markdown(file_path: Path) -> dict[str, Any]:
    raw_text = file_path.read_text(encoding="utf-8")
    metadata: dict[str, Any] = {}
    body = raw_text

    fm_match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw_text, flags=re.DOTALL)
    if fm_match:
        fm_block, body = fm_match.group(1), fm_match.group(2)
        for line in fm_block.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                metadata[k.strip()] = v.strip()

    keywords_raw = metadata.get("keywords", "")
    keywords = [kw.strip() for kw in keywords_raw.split(",") if kw.strip()]

    sections: list[dict[str, str]] = []
    current_title = "Visão Geral"
    current_lines: list[str] = []

    for line in body.splitlines():
        heading_match = re.match(r"^##\s+(.+)$", line.strip())
        if heading_match:
            if current_lines:
                content = "\n".join(current_lines).strip()
                if content:
                    sections.append({"section_title": current_title, "content": content})
            current_title = heading_match.group(1).strip()
            current_lines = []
        elif not re.match(r"^#\s+", line.strip()):
            current_lines.append(line)

    if current_lines:
        content = "\n".join(current_lines).strip()
        if content:
            sections.append({"section_title": current_title, "content": content})

    return {
        "doc_code": metadata.get("doc_code", file_path.stem.upper()),
        "title": metadata.get("title", file_path.stem.replace("_", " ").title()),
        "department": metadata.get("department", "Corporativo"),
        "version": metadata.get("version", "1.0"),
        "updated_at": metadata.get("updated_at", ""),
        "owner": metadata.get("owner", "Operações"),
        "keywords": keywords,
        "source_file": file_path.name,
        "file_format": "markdown",
        "size_bytes": file_path.stat().st_size,
        "sha256": compute_sha256(file_path),
        "sections": sections,
        "raw_schema": ["doc_code", "title", "department", "version", "updated_at", "owner", "keywords", "sections"],
    }


def _parse_json(file_path: Path) -> dict[str, Any]:
    data = json.loads(file_path.read_text(encoding="utf-8"))
    sections: list[dict[str, str]] = []

    for sec in data.get("sections", []):
        title = sec.get("section_title", "Seção")
        parts: list[str] = []
        if "content" in sec:
            parts.append(str(sec["content"]))
        if "approval_tiers" in sec:
            for tier in sec["approval_tiers"]:
                tier_desc = (
                    f"Faixa {tier['faixa']}: exige no mínimo {tier['cotacoes_minimas']} cotação(ões); "
                    f"aprovadores: {tier['aprovadores']}; SLA de Compras: {tier['prazo_sla_compras']}. "
                    f"Observação: {tier['observacao']}"
                )
                parts.append(tier_desc)
        sections.append({"section_title": title, "content": "\n".join(parts).strip()})

    return {
        "doc_code": data.get("doc_code", file_path.stem.upper()),
        "title": data.get("title", file_path.stem.replace("_", " ").title()),
        "department": data.get("department", "Corporativo"),
        "version": str(data.get("version", "1.0")),
        "updated_at": data.get("updated_at", ""),
        "owner": data.get("owner", "Operações"),
        "keywords": data.get("keywords", []),
        "source_file": file_path.name,
        "file_format": "json",
        "size_bytes": file_path.stat().st_size,
        "sha256": compute_sha256(file_path),
        "sections": sections,
        "raw_schema": list(data.keys()),
    }


def _parse_csv(file_path: Path) -> dict[str, Any]:
    sections: list[dict[str, str]] = []
    columns: list[str] = []
    doc_code = "CAT-OPS-008"
    keywords = ["contato", "email", "ramal", "telefone", "horario", "atendimento", "sla", "departamento", "canal"]

    with file_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        columns = list(reader.fieldnames or [])
        for row in reader:
            doc_code = row.get("doc_code", doc_code)
            dept = row.get("department", "Geral")
            content = (
                f"Departamento: {dept}. "
                f"Canal de atendimento: {row.get('canal_atendimento', '')}. "
                f"E-mail de contato: {row.get('email_contato', '')}. "
                f"Telefone/Ramal: {row.get('ramal_ou_telefone', '')}. "
                f"Horário de atendimento: {row.get('horario_atendimento', '')}. "
                f"SLA de primeira resposta: {row.get('sla_primeira_resposta', '')}. "
                f"Escopo atendido: {row.get('escopo_atendimento', '')}."
            )
            sections.append({"section_title": f"Contatos e SLA - {dept}", "content": content})
            keywords.append(dept.lower())

    return {
        "doc_code": doc_code,
        "title": "Catálogo Oficial de Contatos Internos, Horários e SLAs por Departamento",
        "department": "Operações Corporativas",
        "version": "1.5",
        "updated_at": "2026-02-12",
        "owner": "Central de Operações Internas",
        "keywords": sorted(set(keywords)),
        "source_file": file_path.name,
        "file_format": "csv",
        "size_bytes": file_path.stat().st_size,
        "sha256": compute_sha256(file_path),
        "sections": sections,
        "raw_schema": columns,
    }


def ingest_directory(raw_dir: Path) -> list[dict[str, Any]]:
    """Ingere todos os documentos suportados (.md, .json, .csv) da pasta raw."""
    if not raw_dir.exists():
        raise FileNotFoundError(f"Diretório de dados brutos não encontrado: {raw_dir}")

    documents: list[dict[str, Any]] = []
    for file_path in sorted(raw_dir.iterdir()):
        if not file_path.is_file():
            continue
        suffix = file_path.suffix.lower()
        if suffix == ".md":
            documents.append(_parse_markdown(file_path))
        elif suffix == ".json":
            documents.append(_parse_json(file_path))
        elif suffix == ".csv":
            documents.append(_parse_csv(file_path))

    return documents
