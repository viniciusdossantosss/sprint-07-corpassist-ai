"""Executor completo do Pipeline de Dados (Ingestão -> Catálogo -> Transformação -> Índice -> SQLite)."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.config import get_settings
from src.observability.logger import get_logger, new_trace_id
from src.observability.metrics import get_metrics
from src.pipeline.catalog import build_data_catalog
from src.pipeline.indexer import build_search_index
from src.pipeline.ingest import ingest_directory
from src.pipeline.transform import chunk_documents
from src.storage.database import Database, get_database


def run_data_pipeline(
    raw_dir: Path | None = None,
    processed_dir: Path | None = None,
    db: Database | None = None,
    trace_id: str | None = None,
) -> dict[str, Any]:
    """Executa todas as etapas do pipeline de ingestão e disponibilização da base de conhecimento."""
    settings = get_settings()
    raw_path = raw_dir or settings.raw_dir_path
    proc_path = processed_dir or settings.processed_dir_path
    database = db or get_database()
    logger = get_logger()
    metrics = get_metrics()
    tid = trace_id or new_trace_id()

    proc_path.mkdir(parents=True, exist_ok=True)
    overall_start = time.perf_counter()
    stage_timings: dict[str, float] = {}

    logger.info("pipeline", "pipeline_started", "Iniciando execução do pipeline ETL de conhecimento.", tid)

    # Etapa 1: Ingestão
    t0 = time.perf_counter()
    documents = ingest_directory(raw_path)
    stage_timings["ingest_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    metrics.record_stage_latency("pipeline_ingest", stage_timings["ingest_ms"])

    # Etapa 2: Descoberta e Catalogação
    t0 = time.perf_counter()
    catalog = build_data_catalog(documents, proc_path / "data_catalog.json")
    stage_timings["catalog_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    metrics.record_stage_latency("pipeline_catalog", stage_timings["catalog_ms"])

    # Etapa 3: Limpeza, Normalização e Chunking
    t0 = time.perf_counter()
    chunks, chunk_counts = chunk_documents(documents)
    for doc in documents:
        doc["chunk_count"] = chunk_counts.get(doc["doc_code"], 0)
        doc["word_count"] = sum(len(s["content"].split()) for s in doc.get("sections", []))
    stage_timings["transform_chunk_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    metrics.record_stage_latency("pipeline_transform", stage_timings["transform_chunk_ms"])

    # Etapa 4: Indexação Híbrida BM25 + TF-IDF
    t0 = time.perf_counter()
    index_payload = build_search_index(
        chunks,
        proc_path / "knowledge_chunks.json",
        proc_path / "search_index.json",
    )
    stage_timings["index_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    metrics.record_stage_latency("pipeline_index", stage_timings["index_ms"])

    # Etapa 5: Carga no Banco Relacional (disponibilização estruturada)
    t0 = time.perf_counter()
    database.replace_knowledge_base(documents, chunks)
    stage_timings["load_sqlite_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    metrics.record_stage_latency("pipeline_load", stage_timings["load_sqlite_ms"])

    total_ms = round((time.perf_counter() - overall_start) * 1000, 2)
    report = {
        "status": "SUCCESS",
        "trace_id": tid,
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "raw_directory": str(raw_path),
        "processed_directory": str(proc_path),
        "documents_processed": len(documents),
        "chunks_generated": len(chunks),
        "vocabulary_size": index_payload["vocabulary_size"],
        "formats": catalog["formats_discovered"],
        "departments": catalog["departments_covered"],
        "average_quality_score": catalog["average_quality_score"],
        "stage_timings_ms": stage_timings,
        "total_duration_ms": total_ms,
    }

    (proc_path / "pipeline_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    logger.info("pipeline", "pipeline_completed", "Pipeline ETL finalizado com sucesso.", tid, report)
    return report


if __name__ == "__main__":
    result = run_data_pipeline()
    print(json.dumps(result, indent=2, ensure_ascii=False))
