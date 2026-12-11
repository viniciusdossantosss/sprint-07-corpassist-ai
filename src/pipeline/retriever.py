"""Etapa 5 do Pipeline: Camada de Consulta e Recuperação Semântica/Lexical (RAG)."""

from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path
from typing import Any

from src.config import get_settings
from src.pipeline.transform import strip_accents, tokenize


class KnowledgeBaseRetriever:
    """Consulta o índice da base de conhecimento para alimentar o Assistente Inteligente."""

    def __init__(self, index_path: Path | None = None) -> None:
        settings = get_settings()
        self.index_path = index_path or (settings.processed_dir_path / "search_index.json")
        self._index: dict[str, Any] | None = None

    def load(self, force_reload: bool = False) -> dict[str, Any]:
        if self._index is None or force_reload:
            if not self.index_path.exists():
                raise FileNotFoundError(
                    f"Índice de busca não encontrado em {self.index_path}. Execute o pipeline ETL primeiro."
                )
            self._index = json.loads(self.index_path.read_text(encoding="utf-8"))
        return self._index

    def is_ready(self) -> bool:
        return self.index_path.exists()

    def search(
        self,
        query: str,
        top_k: int = 4,
        department_hint: str | None = None,
    ) -> list[dict[str, Any]]:
        """Retorna os Top-K trechos mais relevantes com pontuação calibrada entre 0 e 1."""
        index = self.load()
        entries = index.get("entries", [])
        idf: dict[str, float] = index.get("idf", {})
        avg_dl: float = max(1.0, float(index.get("avg_doc_len", 1.0)))

        # Tokens originais da consulta (peso principal) e tokens expandidos por sinônimos
        core_tokens = tokenize(query, expand_synonyms=False)
        expanded_tokens = tokenize(query, expand_synonyms=True)
        if not expanded_tokens:
            return []

        unique_core = set(core_tokens)
        q_counts = Counter(expanded_tokens)
        q_weights: dict[str, float] = {}
        q_norm_sq = 0.0
        for term, freq in q_counts.items():
            term_idf = idf.get(term, 0.0)
            if term_idf <= 0:
                continue
            boost = 1.35 if term in unique_core else 0.75
            w = (1.0 + math.log(freq)) * term_idf * boost
            q_weights[term] = w
            q_norm_sq += w * w

        if q_norm_sq <= 0:
            return []
        q_norm = math.sqrt(q_norm_sq)

        # Máximo teórico aproximado de BM25 para normalização estável
        k1 = 1.5
        b = 0.75
        dept_folded = strip_accents(department_hint.lower()) if department_hint else ""

        scored: list[dict[str, Any]] = []
        for entry in entries:
            tf_map: dict[str, int] = entry["term_freqs"]
            doc_len = max(1, int(entry["doc_len"]))

            # 1) BM25 Score
            bm25 = 0.0
            matched_core = 0
            matched_any = 0
            for term, q_w in q_weights.items():
                freq = tf_map.get(term, 0)
                if freq <= 0:
                    continue
                matched_any += 1
                if term in unique_core:
                    matched_core += 1
                term_idf = idf.get(term, 0.0)
                denom = freq + k1 * (1.0 - b + b * (doc_len / avg_dl))
                weight_factor = 1.25 if term in unique_core else 0.65
                bm25 += weight_factor * term_idf * ((freq * (k1 + 1.0)) / denom)

            if matched_any == 0:
                continue

            # 2) TF-IDF Cosine Similarity
            dot = 0.0
            for term, q_w in q_weights.items():
                freq = tf_map.get(term, 0)
                if freq > 0:
                    d_w = (1.0 + math.log(freq)) * idf.get(term, 0.0)
                    dot += q_w * d_w
            doc_norm = float(entry.get("tfidf_norm", 0.0))
            cosine = (dot / (q_norm * doc_norm)) if doc_norm > 0 else 0.0

            # 3) Cobertura dos termos principais da pergunta
            coverage = matched_core / max(1, len(unique_core))

            # 4) Boost leve se o departamento informado coincidir
            dept_boost = 0.0
            if dept_folded and dept_folded in strip_accents(entry["department"].lower()):
                dept_boost = 0.08

            # Normalização híbrida calibrada (0.0 a 1.0)
            bm25_norm = 1.0 - math.exp(-bm25 / 5.5)
            hybrid_score = min(
                0.99,
                round(0.45 * bm25_norm + 0.35 * min(1.0, cosine * 2.1) + 0.20 * coverage + dept_boost, 4),
            )

            scored.append(
                {
                    "chunk_id": entry["chunk_id"],
                    "doc_code": entry["doc_code"],
                    "title": entry["title"],
                    "department": entry["department"],
                    "section_title": entry["section_title"],
                    "content": entry["content"],
                    "source_file": entry["source_file"],
                    "version": entry["version"],
                    "score": hybrid_score,
                    "diagnostics": {
                        "bm25_raw": round(bm25, 4),
                        "cosine": round(cosine, 4),
                        "core_coverage": round(coverage, 4),
                        "matched_terms": matched_any,
                    },
                }
            )

        scored.sort(key=lambda item: item["score"], reverse=True)
        return scored[:top_k]
