"""Testes do Pipeline de Dados (Ingestão, Catálogo, Limpeza, Indexação e Recuperação RAG)."""

from __future__ import annotations

from pathlib import Path

from src.config import BASE_DIR
from src.pipeline.retriever import KnowledgeBaseRetriever
from src.pipeline.run_pipeline import run_data_pipeline
from src.storage.database import Database


def test_full_etl_pipeline_and_rag_retrieval(tmp_path: Path) -> None:
    raw_dir = BASE_DIR / "data" / "raw"
    processed_dir = tmp_path / "processed"
    db = Database(tmp_path / "test_kb.db")

    report = run_data_pipeline(raw_dir=raw_dir, processed_dir=processed_dir, db=db)

    assert report["status"] == "SUCCESS"
    assert report["documents_processed"] == 8
    assert report["chunks_generated"] >= 20
    assert set(report["formats"]) == {"csv", "json", "markdown"}
    assert report["average_quality_score"] == 1.0
    assert (processed_dir / "data_catalog.json").exists()
    assert (processed_dir / "knowledge_chunks.json").exists()
    assert (processed_dir / "search_index.json").exists()
    assert (processed_dir / "pipeline_report.json").exists()

    # Verifica carga no banco SQLite
    counts = db.get_counts()
    assert counts["kb_documents"] == 8
    assert counts["kb_chunks"] == report["chunks_generated"]

    # Verifica consultas relevantes em fontes Markdown, JSON e CSV
    retriever = KnowledgeBaseRetriever(processed_dir / "search_index.json")

    ferias_hits = retriever.search("Como funciona o fracionamento de férias e abono pecuniário?")
    assert ferias_hits
    assert ferias_hits[0]["doc_code"] == "POL-RH-001"
    assert ferias_hits[0]["score"] >= 0.55

    compras_hits = retriever.search("Para compra de R$ 28.000 quantas cotações são obrigatórias e qual alçada?")
    assert compras_hits
    assert compras_hits[0]["doc_code"] == "PROC-COMP-007"
    assert compras_hits[0]["score"] >= 0.50

    contatos_hits = retriever.search("Qual o email e horário de atendimento do setor Financeiro?")
    assert contatos_hits
    assert any(h["doc_code"] == "CAT-OPS-008" for h in contatos_hits[:2])

    # Verifica pergunta totalmente fora de escopo (score deve ficar abaixo do limiar de escalonamento 0.35)
    out_of_scope_hits = retriever.search("Como configurar um cluster Kubernetes multi-região na produção?")
    top_oos_score = out_of_scope_hits[0]["score"] if out_of_scope_hits else 0.0
    assert top_oos_score < 0.35
