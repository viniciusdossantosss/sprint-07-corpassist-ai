"""Gera gráficos profissionais de validação e observabilidade a partir de validation_results.json."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parent.parent
EVID_DIR = ROOT / "docs" / "evidencias"
RESULTS_PATH = EVID_DIR / "validation_results.json"


def generate_all_charts() -> None:
    data = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    qa = data["qa_results"]
    metrics = data["observability_metrics"]["metrics"]
    pipeline = data["pipeline_report"]

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "axes.edgecolor": "#cbd5e1",
        "axes.linewidth": 0.9,
        "figure.facecolor": "white",
        "axes.facecolor": "#f8fafc",
    })

    # -------------------------------------------------------------------------
    # Gráfico 1: Score RAG vs Nota Global de Qualidade por Pergunta (Q01-Q10)
    # -------------------------------------------------------------------------
    ids = [r["id"] for r in qa]
    rag_scores = [r["rag_top_score"] for r in qa]
    quality_scores = [r["evaluation"]["overall_score"] for r in qa]
    decisions = [r["decision"] for r in qa]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.6), dpi=180)
    bar_colors = [
        "#dc2626" if d == "ESCALATE_SECURITY_P1"
        else ("#d97706" if d == "ESCALATE_HUMAN_TRIAGE_P2" else "#2563eb")
        for d in decisions
    ]

    bars1 = ax1.bar(ids, rag_scores, color=bar_colors, width=0.62, edgecolor="#0f172a", linewidth=0.5)
    ax1.axhline(0.35, color="#dc2626", linestyle="--", linewidth=1.4, label="Limiar Escalonamento (0.35)")
    ax1.set_ylim(0, 1.18)
    ax1.set_title("Score de Relevância RAG por Pergunta (Q01–Q10)", fontsize=11, fontweight="bold", color="#0f172a")
    ax1.set_ylabel("Score Híbrido BM25 + TF-IDF (0 a 1)")
    ax1.grid(axis="y", linestyle=":", alpha=0.6)
    ax1.legend(loc="upper right", fontsize=8.5, framealpha=0.95)
    for bar, val in zip(bars1, rag_scores):
        ax1.text(bar.get_x() + bar.get_width() / 2, val + 0.025, f"{val:.2f}", ha="center", va="bottom", fontsize=8, fontweight="bold")

    bars2 = ax2.bar(ids, quality_scores, color="#0d9488", width=0.62, edgecolor="#0f172a", linewidth=0.5)
    avg_q = data["summary_kpis"]["avg_overall_quality_score"]
    ax2.axhline(avg_q, color="#1e3a8a", linestyle="--", linewidth=1.4, label=f"Média Global ({avg_q:.2f}/5.0)")
    ax2.set_ylim(0, 5.8)
    ax2.set_title("Avaliação de Qualidade das Respostas (Rubrica 1–5)", fontsize=11, fontweight="bold", color="#0f172a")
    ax2.set_ylabel("Nota Consolidada (1.0 a 5.0)")
    ax2.grid(axis="y", linestyle=":", alpha=0.6)
    ax2.legend(loc="lower right", fontsize=8.5, framealpha=0.95)
    for bar, val in zip(bars2, quality_scores):
        ax2.text(bar.get_x() + bar.get_width() / 2, val + 0.14, f"{val:.2f}", ha="center", va="bottom", fontsize=8, fontweight="bold")

    fig.suptitle("Validação Funcional — Recuperação RAG e Qualidade das Respostas (Ação 4)", fontsize=12.5, fontweight="bold", color="#0f172a", y=0.99)
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(EVID_DIR / "chart_rag_scores_and_quality.png", dpi=180)
    plt.close(fig)

    # -------------------------------------------------------------------------
    # Gráfico 2: Latência por Estágio (Pipeline ETL + Estados do Workflow)
    # -------------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.6), dpi=180)

    p_labels = ["Ingestão\n(MD/JSON/CSV)", "Catálogo\n(Glue-like)", "Limpeza &\nChunking", "Indexação\nBM25/TF-IDF", "Carga\nSQLite"]
    p_vals = [
        pipeline["stage_timings_ms"]["ingest_ms"],
        pipeline["stage_timings_ms"]["catalog_ms"],
        pipeline["stage_timings_ms"]["transform_chunk_ms"],
        pipeline["stage_timings_ms"]["index_ms"],
        pipeline["stage_timings_ms"]["load_sqlite_ms"],
    ]
    b1 = ax1.barh(p_labels[::-1], p_vals[::-1], color="#1d4ed8", height=0.55)
    ax1.set_title(f"Pipeline ETL — Latência por Etapa (Total: {pipeline['total_duration_ms']:.1f} ms)", fontsize=10.5, fontweight="bold", color="#0f172a")
    ax1.set_xlabel("Tempo de Execução (ms)")
    ax1.grid(axis="x", linestyle=":", alpha=0.6)
    for bar, val in zip(b1, p_vals[::-1]):
        ax1.text(val + max(p_vals) * 0.02, bar.get_y() + bar.get_height() / 2, f"{val:.2f} ms", va="center", fontsize=8.5, fontweight="bold")
    ax1.set_xlim(0, max(p_vals) * 1.25)

    wf_stages = [
        ("ValidateAndNormalizeRequest", "1. Validação"),
        ("RetrieveKnowledgeContext", "2. Busca RAG"),
        ("InvokeAIModelWithRetry", "3. Inferência IA"),
        ("EvaluatePolicyAndConfidence", "4. Decisão/Choice"),
        ("PersistInteractionRecord", "5. Persistência"),
        ("DispatchEventsAndAutomation", "6. Eventos/Tickets"),
    ]
    s_metrics = metrics.get("stage_latency_ms", {})
    w_labels = [lbl for _, lbl in wf_stages]
    w_avg = [s_metrics.get(k, {}).get("avg_ms", 0.0) for k, _ in wf_stages]
    w_p95 = [s_metrics.get(k, {}).get("p95_ms", 0.0) for k, _ in wf_stages]

    y = np.arange(len(w_labels))
    h = 0.36
    ax2.barh(y + h / 2, w_avg[::-1], height=h, color="#0d9488", label="Média (ms)")
    ax2.barh(y - h / 2, w_p95[::-1], height=h, color="#f59e0b", label="P95 (ms)")
    ax2.set_yticks(y)
    ax2.set_yticklabels(w_labels[::-1], fontsize=8.5)
    ax2.set_title("Workflow Automatizado — Latência Média e P95 por Estado", fontsize=10.5, fontweight="bold", color="#0f172a")
    ax2.set_xlabel("Tempo (ms)")
    ax2.grid(axis="x", linestyle=":", alpha=0.6)
    ax2.legend(loc="upper right", fontsize=8.5, framealpha=0.95)

    fig.suptitle("Observabilidade e Desempenho — Pipeline de Dados e Máquina de Estados", fontsize=12.5, fontweight="bold", color="#0f172a", y=0.99)
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(EVID_DIR / "chart_workflow_latencies.png", dpi=180)
    plt.close(fig)

    # -------------------------------------------------------------------------
    # Gráfico 3: Médias da Rubrica (5 Critérios) + Desfechos de Automação
    # -------------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.4), dpi=180)

    rub = data["summary_kpis"]["rubric_averages"]
    r_labels = [
        "Aderência à Base\n(Grounding)",
        "Precisão e\nCompletude",
        "Clareza e Tom\nCorporativo",
        "Citação / Anti-\nAlucinação",
        "Acurácia do\nWorkflow",
    ]
    r_vals = [
        rub["grounding"],
        rub["precision_completeness"],
        rub["clarity_corporate_tone"],
        rub["citation_anti_hallucination"],
        rub["workflow_accuracy"],
    ]
    bars_r = ax1.bar(r_labels, r_vals, color=["#2563eb", "#0284c7", "#0d9488", "#16a34a", "#4f46e5"], width=0.58)
    ax1.set_ylim(0, 5.6)
    ax1.set_title("Média por Dimensão de Qualidade (Escala 1 a 5)", fontsize=10.5, fontweight="bold", color="#0f172a")
    ax1.set_ylabel("Pontuação Média")
    ax1.grid(axis="y", linestyle=":", alpha=0.6)
    ax1.tick_params(axis="x", labelsize=8)
    for bar, val in zip(bars_r, r_vals):
        ax1.text(bar.get_x() + bar.get_width() / 2, val + 0.1, f"{val:.2f}", ha="center", va="bottom", fontsize=9, fontweight="bold")

    resolved_cnt = sum(1 for r in qa if r["decision"] == "AUTO_RESOLVED")
    p1_cnt = sum(1 for r in qa if r["decision"] == "ESCALATE_SECURITY_P1")
    p2_cnt = sum(1 for r in qa if r["decision"] == "ESCALATE_HUMAN_TRIAGE_P2")
    pie_vals = [resolved_cnt, p1_cnt, p2_cnt]
    pie_labels = [
        f"Resolvido Automaticamente ({resolved_cnt})",
        f"Escalonado P1 Segurança ({p1_cnt})",
        f"Escalonado P2 Triagem ({p2_cnt})",
    ]
    ax2.pie(
        pie_vals,
        labels=pie_labels,
        colors=["#16a34a", "#dc2626", "#f59e0b"],
        autopct="%1.0f%%",
        startangle=130,
        textprops={"fontsize": 8.5, "color": "#0f172a"},
        wedgeprops={"edgecolor": "white", "linewidth": 1.8},
    )
    ax2.set_title("Distribuição de Desfechos do Workflow (10 Consultas)", fontsize=10.5, fontweight="bold", color="#0f172a")

    fig.suptitle("Síntese de Avaliação Qualitativa e Eficácia da Automação", fontsize=12.5, fontweight="bold", color="#0f172a", y=0.99)
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(EVID_DIR / "chart_automation_outcomes.png", dpi=180)
    plt.close(fig)
    print("Gráficos gerados com sucesso em:", EVID_DIR)


if __name__ == "__main__":
    generate_all_charts()
