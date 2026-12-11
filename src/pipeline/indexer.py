"""Etapa 4 do Pipeline ETL: Indexação Híbrida (BM25 + TF-IDF) e Armazenamento."""

from __future__ import annotations

import json
import math
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.pipeline.transform import tokenize


def build_search_index(
    chunks: list[dict[str, Any]],
    chunks_output_path: Path,
    index_output_path: Path,
) -> dict[str, Any]:
    """Constrói e persiste o índice BM25 + TF-IDF para consulta rápida pela aplicação."""
    chunks_output_path.parent.mkdir(parents=True, exist_ok=True)
    chunks_output_path.write_text(
        json.dumps(chunks, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    n_docs = len(chunks)
    doc_freq: Counter[str] = Counter()
    indexed_entries: list[dict[str, Any]] = []
    lengths: list[int] = []

    for ch in chunks:
        # Combina título, seção, departamento, palavras-chave e conteúdo com pesos semânticos
        combined_text = (
            f"{ch['title']} {ch['title']} "
            f"{ch['section_title']} {ch['section_title']} "
            f"{ch['department']} "
            f"{' '.join(ch.get('keywords', []))} "
            f"{ch['content']}"
        )
        tokens = tokenize(combined_text, expand_synonyms=False)
        tf = Counter(tokens)
        lengths.append(len(tokens))
        for term in tf:
            doc_freq[term] += 1
        indexed_entries.append(
            {
                "chunk_id": ch["chunk_id"],
                "doc_code": ch["doc_code"],
                "title": ch["title"],
                "department": ch["department"],
                "section_title": ch["section_title"],
                "content": ch["content"],
                "keywords": ch.get("keywords", []),
                "source_file": ch["source_file"],
                "version": ch.get("version", "1.0"),
                "doc_len": len(tokens),
                "term_freqs": dict(tf),
            }
        )

    avg_doc_len = sum(lengths) / n_docs if n_docs > 0 else 1.0
    idf: dict[str, float] = {}
    for term, df in doc_freq.items():
        idf[term] = round(math.log(((n_docs - df + 0.5) / (df + 0.5)) + 1.0), 6)

    # Pré-calcula norma L2 TF-IDF por chunk para similaridade de cosseno
    for entry in indexed_entries:
        tf_idf_norm_sq = 0.0
        for term, freq in entry["term_freqs"].items():
            w = (1.0 + math.log(freq)) * idf.get(term, 0.0)
            tf_idf_norm_sq += w * w
        entry["tfidf_norm"] = round(math.sqrt(tf_idf_norm_sq), 6)

    index_payload = {
        "index_version": "1.0",
        "algorithm": "Hybrid BM25 + TF-IDF Cosine + Metadata Boost",
        "built_at": datetime.now(timezone.utc).isoformat(),
        "total_chunks": n_docs,
        "vocabulary_size": len(idf),
        "avg_doc_len": round(avg_doc_len, 2),
        "idf": idf,
        "entries": indexed_entries,
    }

    index_output_path.write_text(
        json.dumps(index_payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return index_payload
