"""Etapa 2 do Pipeline ETL: Descoberta e Catalogação de Dados (estilo AWS Glue Data Catalog)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def build_data_catalog(documents: list[dict[str, Any]], output_path: Path) -> dict[str, Any]:
    """Gera o catálogo de metadados estruturados da base de conhecimento."""
    now = datetime.now(timezone.utc).isoformat()
    tables: list[dict[str, Any]] = []

    for doc in documents:
        total_words = sum(len(sec["content"].split()) for sec in doc.get("sections", []))
        quality_checks = {
            "has_doc_code": bool(doc.get("doc_code")),
            "has_title": bool(doc.get("title")),
            "has_department": bool(doc.get("department")),
            "has_non_empty_sections": len(doc.get("sections", [])) > 0,
            "has_keywords": len(doc.get("keywords", [])) > 0,
        }
        quality_score = round(sum(quality_checks.values()) / len(quality_checks), 2)

        tables.append(
            {
                "table_name": f"kb_{doc['doc_code'].lower().replace('-', '_')}",
                "doc_code": doc["doc_code"],
                "title": doc["title"],
                "department": doc["department"],
                "source_file": doc["source_file"],
                "file_format": doc["file_format"],
                "version": doc.get("version", "1.0"),
                "updated_at": doc.get("updated_at", ""),
                "owner": doc.get("owner", ""),
                "size_bytes": doc.get("size_bytes", 0),
                "sha256": doc.get("sha256", ""),
                "section_count": len(doc.get("sections", [])),
                "word_count": total_words,
                "inferred_schema": doc.get("raw_schema", []),
                "quality_checks": quality_checks,
                "quality_score": quality_score,
                "classification": "Interno",
            }
        )

    catalog = {
        "catalog_name": "nexustech_corporate_kb_catalog",
        "compatible_with": "AWS Glue Data Catalog / Local JSON Metadata Store",
        "generated_at": now,
        "total_sources": len(tables),
        "formats_discovered": sorted({t["file_format"] for t in tables}),
        "departments_covered": sorted({t["department"] for t in tables}),
        "average_quality_score": round(
            sum(t["quality_score"] for t in tables) / len(tables), 2
        ) if tables else 0.0,
        "tables": tables,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")
    return catalog
