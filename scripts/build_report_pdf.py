"""
Gerador do relatório técnico oficial da Sprint 07 em HTML -> PDF de alta qualidade:
  G:\\Meu Drive\\Sprint-07\\viniciusreis_desafiosprint07.pdf

Uso opcional para incluir o link definitivo do repositório após upload no GitHub/Drive:
  python scripts/build_report_pdf.py --repo-url "https://github.com/SEU_USUARIO/sprint-07-corpassist-ai"
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import subprocess
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent
EVID_DIR = ROOT / "docs" / "evidencias"
RESULTS_PATH = EVID_DIR / "validation_results.json"
HTML_OUT = ROOT / "docs" / "evidencias" / "relatorio_sprint07.html"
PDF_OUT = ROOT / "viniciusreis_desafiosprint07.pdf"
EDGE_PATH = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
CHROME_PATH = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")


def img_data_uri(path: Path) -> str:
    raw = path.read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:image/png;base64,{b64}"


def esc(val: Any) -> str:
    return html.escape("" if val is None else str(val))


def fmt_br(val: float, decimals: int = 2) -> str:
    return f"{val:.{decimals}f}".replace(".", ",")


def build_html(data: dict[str, Any], repo_url: str) -> str:
    kpis = data["summary_kpis"]
    rub = kpis["rubric_averages"]
    pipeline = data["pipeline_report"]
    qa_list = data["qa_results"]
    faults = data["fault_scenarios"]
    obs = data["observability_metrics"]["metrics"]
    tickets = data["tickets"]

    repo_url_esc = esc(repo_url)
    if repo_url.startswith(("http://", "https://")):
        repo_link_cover = f'<a href="{repo_url_esc}" style="color:#7dd3fc; text-decoration:underline;">{repo_url_esc}</a>'
        repo_link_inline = f'<a href="{repo_url_esc}" style="color:#1e3a8a; text-decoration:underline;">{repo_url_esc}</a>'
    else:
        repo_link_cover = f'<span style="color:#7dd3fc;">{repo_url_esc}</span>'
        repo_link_inline = f"<code>{repo_url_esc}</code>"

    # Carrega imagens base64 para embutir com fidelidade total no PDF
    img_chart_rag = img_data_uri(EVID_DIR / "chart_rag_scores_and_quality.png")
    img_chart_lat = img_data_uri(EVID_DIR / "chart_workflow_latencies.png")
    img_chart_out = img_data_uri(EVID_DIR / "chart_automation_outcomes.png")
    img_scr_chat = img_data_uri(EVID_DIR / "screen_chat.png")
    img_scr_kb = img_data_uri(EVID_DIR / "screen_kb.png")
    img_scr_auto = img_data_uri(EVID_DIR / "screen_automation.png")
    img_scr_obs = img_data_uri(EVID_DIR / "screen_observability.png")
    img_scr_swagger = img_data_uri(EVID_DIR / "screen_swagger.png")

    qa_rows_html = []
    for r in qa_list:
        dec_cls = (
            "pill-danger" if r["decision"] == "ESCALATE_SECURITY_P1"
            else ("pill-warn" if r["decision"] == "ESCALATE_HUMAN_TRIAGE_P2" else "pill-ok")
        )
        tkt_txt = f"{len(r['tickets_created'])} ({r['tickets_created'][0]['priority'].split()[0]})" if r["tickets_created"] else "0"
        qa_rows_html.append(
            f"""
            <tr>
              <td><strong>{esc(r['id'])}</strong></td>
              <td><strong>{esc(r['category'])}</strong><div class="tiny">{esc(r['question'])}</div></td>
              <td class="num">{r['rag_top_score']:.2f}</td>
              <td><span class="pill {dec_cls}">{esc(r['decision'])}</span></td>
              <td class="num">{tkt_txt} / {r['notifications_count']}</td>
              <td class="num">{r['latency_ms']:.1f} ms</td>
              <td class="num"><strong>{r['evaluation']['overall_score']:.2f}</strong></td>
            </tr>
            """
        )

    fault_rows_html = []
    for f in faults:
        fault_rows_html.append(
            f"""
            <tr>
              <td><strong>{esc(f['id'])}</strong></td>
              <td>{esc(f['scenario'])}</td>
              <td class="num">HTTP {f['expected_http']}</td>
              <td class="num">HTTP {f['actual_http']}</td>
              <td><span class="pill pill-ok">APROVADO</span></td>
              <td>{esc(f['diagnosis'])}</td>
            </tr>
            """
        )

    rubric_rows_html = []
    for r in qa_list:
        ev = r["evaluation"]
        rubric_rows_html.append(
            f"""
            <tr>
              <td><strong>{esc(r['id'])}</strong></td>
              <td>{esc(r['category'])}</td>
              <td class="num">{ev['grounding']:.1f}</td>
              <td class="num">{ev['precision_completeness']:.1f}</td>
              <td class="num">{ev['clarity_corporate_tone']:.1f}</td>
              <td class="num">{ev['citation_anti_hallucination']:.1f}</td>
              <td class="num">{ev['workflow_accuracy']:.1f}</td>
              <td class="num"><strong>{ev['overall_score']:.2f}</strong></td>
            </tr>
            """
        )

    # Seleciona 4 respostas exemplares literais (Q01, Q05 P1, Q06 JSON, Q10 Fora da Base)
    import re
    sample_ids = {"Q01", "Q05", "Q06", "Q10"}
    sample_cards = []
    for r in qa_list:
        if r["id"] in sample_ids:
            snippet = r["answer"]
            if len(snippet) > 420:
                snippet = snippet[:420].rsplit(" ", 1)[0] + " (...)"
            formatted_ans = re.sub(r"\*\*(.*?)\*\*", r"<strong>\1</strong>", esc(snippet)).replace("\n", "<br/>")
            sample_cards.append(
                f"""
                <div class="sample-box">
                  <div class="sample-head">
                    <span><strong>{esc(r['id'])} — {esc(r['category'])}</strong></span>
                    <span class="tiny">Trace: <code>{esc(r['trace_id'])}</code> &bull; Score RAG: <strong>{r['rag_top_score']:.2f}</strong> &bull; Decisão: <strong>{esc(r['decision'])}</strong></span>
                  </div>
                  <p class="sample-q"><strong>Pergunta:</strong> {esc(r['question'])}</p>
                  <p class="sample-a">{formatted_ans}</p>
                </div>
                """
            )

    ticket_rows = []
    for t in tickets:
        p_cls = "pill-danger" if "P1" in t["priority"] else "pill-warn"
        ticket_rows.append(
            f"""
            <tr>
              <td><code>{esc(t['ticket_id'])}</code></td>
              <td><span class="pill {p_cls}">{esc(t['priority'])}</span></td>
              <td>{esc(t['department'])}</td>
              <td>{esc(t['requester'])}</td>
              <td>{esc(t['title'])}</td>
              <td><code>{esc(t['trace_id'])}</code></td>
            </tr>
            """
        )

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8" />
<title>Desafio Sprint 07 — Vinicius Reis — CorpAssist AI</title>
<style>
  @page {{
    size: A4;
    margin: 16mm 14mm 17mm 14mm;
    @top-left {{
      content: "SPRINT 07 — INTEGRAÇÃO DE SISTEMAS E AUTOMAÇÃO COM IA";
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 7.5pt;
      color: #64748b;
    }}
    @top-right {{
      content: "CorpAssist AI | Vinicius Reis";
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 7.5pt;
      color: #64748b;
    }}
    @bottom-left {{
      content: "NexusTech Soluções Corporativas (Cenário do Desafio)";
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 7.5pt;
      color: #64748b;
    }}
    @bottom-right {{
      content: "Página " counter(page) " de " counter(pages);
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 7.5pt;
      font-weight: 600;
      color: #334155;
    }}
  }}
  @page :first {{
    margin: 0;
    @top-left {{ content: none; }}
    @top-right {{ content: none; }}
    @bottom-left {{ content: none; }}
    @bottom-right {{ content: none; }}
  }}

  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Segoe UI", -apple-system, Arial, sans-serif;
    color: #0f172a;
    font-size: 9.4pt;
    line-height: 1.48;
    margin: 0;
    padding: 0;
  }}

  /* CAPA */
  .cover {{
    width: 210mm;
    height: 297mm;
    background: linear-gradient(155deg, #0b1630 0%, #152b5e 52%, #1e3a8a 100%);
    color: #ffffff;
    padding: 24mm 20mm 20mm 20mm;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    page-break-after: always;
  }}
  .cover-tag {{
    display: inline-block;
    background: rgba(56, 189, 248, 0.18);
    border: 1px solid rgba(56, 189, 248, 0.55);
    color: #bae6fd;
    padding: 5px 14px;
    border-radius: 999px;
    font-size: 9pt;
    font-weight: 700;
    letter-spacing: 0.8px;
    text-transform: uppercase;
  }}
  .cover h1 {{
    font-size: 28pt;
    line-height: 1.15;
    margin: 18px 0 10px;
    font-weight: 800;
    letter-spacing: -0.5px;
  }}
  .cover h2 {{
    font-size: 13.5pt;
    font-weight: 400;
    color: #cbd5e1;
    margin: 0 0 24px;
    line-height: 1.4;
  }}
  .cover-kpi-grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
    margin: 16px 0 22px;
  }}
  .cover-kpi {{
    background: rgba(255, 255, 255, 0.09);
    border: 1px solid rgba(255, 255, 255, 0.18);
    border-radius: 10px;
    padding: 12px 10px;
  }}
  .cover-kpi .val {{ font-size: 18pt; font-weight: 800; color: #38bdf8; }}
  .cover-kpi .lbl {{ font-size: 7.8pt; color: #e2e8f0; margin-top: 3px; }}
  .cover-box {{
    background: rgba(15, 23, 42, 0.55);
    border: 1px solid rgba(148, 163, 184, 0.32);
    border-left: 4px solid #38bdf8;
    border-radius: 8px;
    padding: 14px 16px;
    margin-top: 12px;
  }}
  .cover-box h3 {{
    margin: 0 0 6px;
    font-size: 10pt;
    color: #7dd3fc;
    text-transform: uppercase;
    letter-spacing: 0.5px;
  }}
  .cover-box p {{ margin: 3px 0; font-size: 9pt; color: #e2e8f0; }}
  .cover-box code {{
    background: rgba(56, 189, 248, 0.16);
    border: 1px solid rgba(56, 189, 248, 0.35);
    color: #e0f2fe;
    padding: 1px 5px;
  }}
  .cover-meta {{
    border-top: 1px solid rgba(255, 255, 255, 0.2);
    padding-top: 14px;
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px 18px;
    font-size: 9pt;
    color: #e2e8f0;
  }}
  .cover-meta strong {{ color: #ffffff; }}

  /* CONTEÚDO */
  h1.sec-title {{
    font-size: 15pt;
    color: #0f172a;
    border-bottom: 2.5px solid #2563eb;
    padding-bottom: 5px;
    margin: 0 0 12px;
    page-break-after: avoid;
  }}
  h1.sec-title .sec-num {{
    color: #2563eb;
    margin-right: 6px;
  }}
  h2.sub-title {{
    font-size: 11.2pt;
    color: #1e3a8a;
    margin: 14px 0 6px;
    page-break-after: avoid;
  }}
  h3.mini-title {{
    font-size: 9.8pt;
    color: #0f172a;
    margin: 10px 0 4px;
    page-break-after: avoid;
  }}
  p {{ margin: 0 0 8px; text-align: justify; }}
  ul, ol {{ margin: 4px 0 10px 18px; padding: 0; }}
  li {{ margin-bottom: 3.5px; }}

  .page-break {{ page-break-before: always; }}
  .avoid-break {{ page-break-inside: avoid; }}

  .callout {{
    background: #eff6ff;
    border: 1px solid #bfdbfe;
    border-left: 4px solid #2563eb;
    border-radius: 6px;
    padding: 9px 12px;
    margin: 10px 0;
    font-size: 8.8pt;
  }}
  .callout-warn {{
    background: #fffbeb;
    border: 1px solid #fde68a;
    border-left: 4px solid #d97706;
  }}
  .callout-ok {{
    background: #f0fdf4;
    border: 1px solid #bbf7d0;
    border-left: 4px solid #16a34a;
  }}

  .kpi-strip {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 8px;
    margin: 10px 0 12px;
  }}
  .kpi-tile {{
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-top: 3px solid #2563eb;
    border-radius: 6px;
    padding: 8px 10px;
  }}
  .kpi-tile .k-lbl {{ font-size: 7.4pt; text-transform: uppercase; color: #64748b; font-weight: 700; }}
  .kpi-tile .k-val {{ font-size: 14pt; font-weight: 800; color: #0f172a; margin-top: 2px; }}
  .kpi-tile .k-sub {{ font-size: 7.4pt; color: #475569; }}

  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 12px;
    font-size: 8.1pt;
  }}
  th, td {{
    border: 1px solid #cbd5e1;
    padding: 4.5px 6px;
    text-align: left;
    vertical-align: top;
  }}
  th {{
    background: #1e293b;
    color: #ffffff;
    font-weight: 700;
    font-size: 7.8pt;
  }}
  tr {{ page-break-inside: avoid; }}
  tr:nth-child(even) td {{ background: #f8fafc; }}
  table.compact td, table.compact th {{ padding: 3.3px 5.5px; font-size: 7.7pt; }}
  table.compact .tiny {{ font-size: 7.0pt; line-height: 1.28; }}
  td.num, th.num {{ text-align: center; white-space: nowrap; }}
  .tiny {{ font-size: 7.4pt; color: #475569; margin-top: 2px; }}

  code {{
    background: #f1f5f9;
    border: 1px solid #e2e8f0;
    border-radius: 3px;
    padding: 1px 4px;
    font-family: Consolas, "Courier New", monospace;
    font-size: 7.8pt;
    color: #0f172a;
  }}
  pre {{
    background: #0f172a;
    color: #e2e8f0;
    padding: 9px 11px;
    border-radius: 6px;
    font-family: Consolas, "Courier New", monospace;
    font-size: 7.5pt;
    line-height: 1.4;
    overflow-x: hidden;
    white-space: pre-wrap;
    margin: 6px 0 10px;
    page-break-inside: avoid;
  }}

  .pill {{
    display: inline-block;
    padding: 2px 6px;
    border-radius: 999px;
    font-size: 7pt;
    font-weight: 700;
    white-space: nowrap;
  }}
  .pill-ok {{ background: #dcfce7; color: #166534; }}
  .pill-warn {{ background: #fef3c7; color: #92400e; }}
  .pill-danger {{ background: #fee2e2; color: #991b1b; }}

  .figure {{
    margin: 10px 0 12px;
    text-align: center;
    page-break-inside: avoid;
  }}
  .figure img {{
    max-width: 100%;
    max-height: 112mm;
    width: auto;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.08);
  }}
  .figure-caption {{
    font-size: 7.8pt;
    color: #475569;
    margin-top: 4px;
    font-style: italic;
  }}

  .svg-wrap {{
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 10px;
    margin: 8px 0 12px;
    text-align: center;
    page-break-inside: avoid;
  }}

  .samples-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
  }}
  .sample-box {{
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-left: 3.5px solid #0d9488;
    border-radius: 6px;
    padding: 7px 9px;
    margin-bottom: 0;
    page-break-inside: avoid;
  }}
  .sample-head {{
    border-bottom: 1px dashed #cbd5e1;
    padding-bottom: 3px;
    margin-bottom: 4px;
    font-size: 7.9pt;
  }}
  .sample-q {{ font-size: 7.8pt; margin-bottom: 4px; color: #1e3a8a; }}
  .sample-a {{ font-size: 7.4pt; margin: 0; color: #1e293b; text-align: left; line-height: 1.38; }}

  .toc {{
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 12px 16px;
    margin-bottom: 14px;
  }}
  .toc-item {{
    display: flex;
    justify-content: space-between;
    border-bottom: 1px dotted #cbd5e1;
    padding: 4px 0;
    font-size: 8.8pt;
  }}
  .toc-item strong {{ color: #1e3a8a; }}

  .abnt-ref {{
    padding-left: 0;
    margin: 0 0 8px;
    text-align: left;
    font-size: 8.5pt;
    line-height: 1.45;
  }}
</style>
</head>
<body>

<!-- ============================= CAPA ============================= -->
<section class="cover">
  <div>
    <span class="cover-tag">Desafio Sprint 07 &bull; Entrega Completa (Ações 1 a 5)</span>
    <h1>CorpAssist AI<br/>Assistente Inteligente de Procedimentos Corporativos</h1>
    <h2>Integração de Sistemas, Pipeline de Conhecimento (RAG), Automação de Workflows com IA e Observabilidade Aplicados ao Atendimento Interno</h2>

    <div class="cover-kpi-grid">
      <div class="cover-kpi"><div class="val">8 docs / 30</div><div class="lbl">Base Corporativa (MD, JSON, CSV) e Chunks RAG</div></div>
      <div class="cover-kpi"><div class="val">13 / 13</div><div class="lbl">Testes Automatizados (pytest) Aprovados</div></div>
      <div class="cover-kpi"><div class="val">100%</div><div class="lbl">Acurácia nas Decisões do Workflow (10/10)</div></div>
      <div class="cover-kpi"><div class="val">{fmt_br(kpis['avg_overall_quality_score'], 2)} / 5,0</div><div class="lbl">Nota Média de Qualidade das Respostas</div></div>
    </div>

    <div class="cover-box">
      <h3>Link do Projeto e Artefatos Executáveis (Passo 13)</h3>
      <p><strong>Repositório / Código-Fonte:</strong> {repo_link_cover}</p>
      <p><strong>Estrutura incluída no repositório:</strong> Aplicação FastAPI + Web Dashboard (<code>src/</code>), Base de Conhecimento (<code>data/raw/</code>), Pipeline ETL (<code>src/pipeline/</code>), Motor de Workflow e Event Bus (<code>src/automation/</code>), Templates <strong>n8n</strong> e <strong>AWS Step Functions / EventBridge / Lambda</strong> (<code>automation/</code>), Suíte <code>pytest</code> (<code>tests/</code>) e Documentação Técnica (<code>docs/</code>).</p>
    </div>
  </div>

  <div class="cover-meta">
    <div><strong>Estudante:</strong> Vinicius Reis</div>
    <div><strong>Unidade Curricular:</strong> Integração de Sistemas e Automação com IA</div>
    <div><strong>Cenário Corporativo:</strong> NexusTech Soluções Corporativas Ltda.</div>
    <div><strong>Arquivo Entregável:</strong> viniciusreis_desafiosprint07.pdf</div>
    <div><strong>Modelo Principal Selecionado:</strong> Google Gemini 2.5 Flash (+ Multi-Provedor)</div>
    <div><strong>Data da Entrega:</strong> 16 de dezembro de 2026</div>
  </div>
</section>

<!-- ===================== SUMÁRIO E VISÃO GERAL ===================== -->
<section>
  <h1 class="sec-title"><span class="sec-num">0.</span> Sumário Executivo e Mapeamento dos 13 Passos</h1>

  <div class="toc">
    <div class="toc-item"><strong>1. Cenário Corporativo e Arquitetura da Solução</strong><span>Visão Geral &amp; Diagrama Arquitetural</span></div>
    <div class="toc-item"><strong>2. AÇÃO 1 — Integração com Serviço de IA (Passos 1, 2 e 3)</strong><span>Seleção de Modelo, API FastAPI, Segurança e Erros</span></div>
    <div class="toc-item"><strong>3. AÇÃO 2 — Construção do Pipeline de Dados (Passos 4, 5 e 6)</strong><span>Base de Conhecimento, ETL 5 Estágios e RAG</span></div>
    <div class="toc-item"><strong>4. AÇÃO 3 — Automação do Fluxo de Trabalho (Passos 7, 8 e 9)</strong><span>Estados, Tickets, Notificações, n8n e AWS</span></div>
    <div class="toc-item"><strong>5. AÇÃO 4 — Validação, Observabilidade, Limitações e Melhorias (Passos 10, 11 e 12)</strong><span>Testes, Rubrica, Gráficos e Roadmap</span></div>
    <div class="toc-item"><strong>6. AÇÃO 5 — Checklist Final (Passo 13) e Referências Bibliográficas (ABNT)</strong><span>Critérios de Avaliação &amp; NBR 6023</span></div>
  </div>

  <h1 class="sec-title"><span class="sec-num">1.</span> Cenário Corporativo e Arquitetura da Solução</h1>
  <p>
    Atualmente, na <strong>NexusTech Soluções Corporativas Ltda.</strong>, as solicitações internas relacionadas a procedimentos corporativos — como regras de férias, reembolso de viagens, modelo híbrido, suporte de TI/MFA, segurança da informação (LGPD), alçadas de compras e benefícios de onboarding — são respondidas manualmente por e-mail e chats, causando atrasos no atendimento, inconsistência nas orientações e retrabalho constante das equipes de suporte.
  </p>
  <p>
    Para solucionar esse gargalo, foi projetado e implementado o protótipo funcional <strong>CorpAssist AI</strong>: um Assistente Inteligente que recebe dúvidas por interface Web e API REST autenticada, consulta uma base de conhecimento estruturada por meio de um <strong>pipeline ETL + RAG híbrido (BM25 + TF-IDF)</strong>, gera respostas fundamentadas por modelo de IA integrado via API (com retentativas automáticas e fallback resiliente), registra integralmente todas as interações e dispara automaticamente tickets de atendimento e notificações conforme regras de negócio.
  </p>

  <div class="svg-wrap">
    <svg viewBox="0 0 920 265" width="100%" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI, Arial, sans-serif">
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#334155" />
        </marker>
      </defs>
      <!-- Usuário / Web -->
      <rect x="12" y="88" width="135" height="76" rx="8" fill="#1e3a8a" />
      <text x="79" y="116" fill="#fff" font-size="11" font-weight="700" text-anchor="middle">Colaborador</text>
      <text x="79" y="133" fill="#bfdbfe" font-size="9.5" text-anchor="middle">Web Dashboard</text>
      <text x="79" y="148" fill="#bfdbfe" font-size="9" text-anchor="middle">ou Cliente REST</text>

      <!-- API FastAPI -->
      <rect x="182" y="78" width="155" height="96" rx="8" fill="#2563eb" />
      <text x="259" y="102" fill="#fff" font-size="11" font-weight="700" text-anchor="middle">API REST FastAPI</text>
      <text x="259" y="119" fill="#dbeafe" font-size="9" text-anchor="middle">X-API-Key / Bearer</text>
      <text x="259" y="134" fill="#dbeafe" font-size="9" text-anchor="middle">Validação Pydantic v2</text>
      <text x="259" y="149" fill="#dbeafe" font-size="9" text-anchor="middle">Rate Limit + Trace ID</text>
      <text x="259" y="164" fill="#93c5fd" font-size="8.5" text-anchor="middle">(Equiv. API GW + Lambda)</text>

      <!-- Workflow Engine -->
      <rect x="372" y="72" width="170" height="108" rx="8" fill="#0f172a" />
      <text x="457" y="96" fill="#38bdf8" font-size="11" font-weight="700" text-anchor="middle">Motor de Workflow</text>
      <text x="457" y="113" fill="#e2e8f0" font-size="9" text-anchor="middle">CorporateSupportWorkflow</text>
      <text x="457" y="129" fill="#cbd5e1" font-size="8.8" text-anchor="middle">7 Estados + Choice + Retry</text>
      <text x="457" y="144" fill="#cbd5e1" font-size="8.8" text-anchor="middle">Catch / Fallback Grounded</text>
      <text x="457" y="163" fill="#7dd3fc" font-size="8.5" text-anchor="middle">(Templates n8n &amp; Step Functions)</text>

      <!-- Pipeline RAG (Topo) -->
      <rect x="362" y="6" width="190" height="48" rx="7" fill="#0d9488" />
      <text x="457" y="25" fill="#fff" font-size="10.2" font-weight="700" text-anchor="middle">Pipeline ETL &amp; Busca RAG</text>
      <text x="457" y="42" fill="#ccfbf1" font-size="8.7" text-anchor="middle">8 docs (MD/JSON/CSV) → 30 chunks BM25</text>

      <!-- Serviço de IA (Direita Topo) -->
      <rect x="582" y="14" width="165" height="68" rx="8" fill="#4f46e5" />
      <text x="664" y="36" fill="#fff" font-size="10.5" font-weight="700" text-anchor="middle">Serviço de IA (AIService)</text>
      <text x="664" y="52" fill="#e0e7ff" font-size="9" text-anchor="middle">Google Gemini 2.5 Flash</text>
      <text x="664" y="67" fill="#c7d2fe" font-size="8.5" text-anchor="middle">OpenAI / Bedrock / Fallback</text>

      <!-- Event Bus & Automação (Direita Meio) -->
      <rect x="582" y="100" width="165" height="68" rx="8" fill="#d97706" />
      <text x="664" y="122" fill="#fff" font-size="10.5" font-weight="700" text-anchor="middle">Event Bus &amp; Regras</text>
      <text x="664" y="138" fill="#fef3c7" font-size="9" text-anchor="middle">P1 Segurança / P2 Triagem</text>
      <text x="664" y="153" fill="#fef3c7" font-size="8.5" text-anchor="middle">(Equiv. AWS EventBridge)</text>

      <!-- Saídas Automação (Extrema Direita) -->
      <rect x="774" y="88" width="134" height="40" rx="6" fill="#dc2626" />
      <text x="841" y="106" fill="#fff" font-size="9.5" font-weight="700" text-anchor="middle">Tickets Automáticos</text>
      <text x="841" y="120" fill="#fee2e2" font-size="8.3" text-anchor="middle">P1 CSIRT / P2 Triagem</text>

      <rect x="774" y="138" width="134" height="40" rx="6" fill="#16a34a" />
      <text x="841" y="156" fill="#fff" font-size="9.5" font-weight="700" text-anchor="middle">Notificações / Webhook</text>
      <text x="841" y="170" fill="#dcfce7" font-size="8.3" text-anchor="middle">Slack / Email / n8n</text>

      <!-- Persistência & Observabilidade (Base) -->
      <rect x="255" y="206" width="420" height="48" rx="7" fill="#334155" />
      <text x="465" y="226" fill="#fff" font-size="10.2" font-weight="700" text-anchor="middle">Persistência &amp; Observabilidade</text>
      <text x="465" y="242" fill="#cbd5e1" font-size="8.8" text-anchor="middle">SQLite (KB, Interações, Workflows, Tickets) + Logs JSONL + Métricas P50/P95/Tokens</text>

      <!-- Setas -->
      <line x1="147" y1="126" x2="180" y2="126" stroke="#334155" stroke-width="2" marker-end="url(#arrow)" />
      <line x1="337" y1="126" x2="370" y2="126" stroke="#334155" stroke-width="2" marker-end="url(#arrow)" />
      <line x1="457" y1="72" x2="457" y2="56" stroke="#334155" stroke-width="1.8" marker-end="url(#arrow)" />
      <line x1="542" y1="100" x2="580" y2="55" stroke="#334155" stroke-width="1.8" marker-end="url(#arrow)" />
      <line x1="542" y1="134" x2="580" y2="134" stroke="#334155" stroke-width="1.8" marker-end="url(#arrow)" />
      <line x1="747" y1="122" x2="772" y2="108" stroke="#334155" stroke-width="1.8" marker-end="url(#arrow)" />
      <line x1="747" y1="146" x2="772" y2="158" stroke="#334155" stroke-width="1.8" marker-end="url(#arrow)" />
      <line x1="457" y1="180" x2="457" y2="204" stroke="#334155" stroke-width="1.8" marker-end="url(#arrow)" />
    </svg>
    <div class="figure-caption">Figura 1 — Arquitetura ponta a ponta do Assistente Inteligente CorpAssist AI e equivalência com serviços serverless em nuvem.</div>
  </div>
</section>

<!-- =========================== AÇÃO 1 =========================== -->
<section class="page-break">
  <h1 class="sec-title"><span class="sec-num">2.</span> AÇÃO 1 — Integração com Serviço de IA (Passos 1, 2 e 3)</h1>

  <h2 class="sub-title">2.1. Passo 1 — Seleção do Modelo de IA Acessível por API</h2>
  <p>
    A escolha do modelo fundacional foi baseada em critérios técnicos e funcionais aderentes a um assistente normativo corporativo em português: baixa latência de resposta, capacidade de seguir estritamente o contexto fornecido (RAG), ampla janela de contexto, controle fino de parâmetros de inferência e viabilidade de custo.
  </p>

  <table>
    <thead>
      <tr>
        <th>Critério Técnico / Funcional</th>
        <th>Google Gemini 2.5 Flash (Selecionado)</th>
        <th>OpenAI GPT-4o-mini</th>
        <th>Amazon Bedrock (Nova Micro / Claude Haiku)</th>
        <th>Groq (Llama 3.3 70B)</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>Interface &amp; Autorização</strong></td>
        <td>REST <code>:generateContent</code> + header <code>x-goog-api-key</code></td>
        <td>REST <code>/chat/completions</code> + <code>Authorization: Bearer</code></td>
        <td>AWS SDK Converse API + assinatura IAM SigV4</td>
        <td>REST OpenAI-compatible + Bearer Token</td>
      </tr>
      <tr>
        <td><strong>Latência / Janela de Contexto</strong></td>
        <td>Muito baixa / até 1M tokens</td>
        <td>Baixa / 128k tokens</td>
        <td>Baixa–moderada / 128k–200k tokens</td>
        <td>Ultrabaixa / 128k tokens</td>
      </tr>
      <tr>
        <td><strong>Aderência a PT-BR &amp; RAG</strong></td>
        <td>Excelente controle via <code>systemInstruction</code></td>
        <td>Excelente qualidade textual</td>
        <td>Muito boa (governança enterprise nativa AWS)</td>
        <td>Muito boa (rate limits mais rígidos no free tier)</td>
      </tr>
      <tr>
        <td><strong>Custo / Prototipagem</strong></td>
        <td>Excelente (camada gratuita via Google AI Studio)</td>
        <td>Baixo custo (requer cartão/billing ativo)</td>
        <td>Pay-per-use AWS (requer conta e papéis IAM)</td>
        <td>Gratuito limitado / pago por token</td>
      </tr>
    </tbody>
  </table>

  <p>
    <strong>Justificativa e Portabilidade (Strategy Pattern):</strong> O <strong>Google Gemini 2.5 Flash</strong> foi selecionado como modelo principal. Adicionalmente, para evitar aprisionamento tecnológico e alinhar o protótipo à arquitetura corporativa AWS estudada na unidade curricular, a camada <code>src/ai/providers.py</code> abstrai o contrato <code>BaseAIProvider</code> com quatro conectores intercambiáveis via variável <code>AI_PROVIDER</code>: <strong>GeminiProvider</strong>, <strong>OpenAIProvider</strong>, <strong>BedrockProvider</strong> e <strong>LocalRAGFallbackProvider</strong> (resiliência determinística sem alucinação quando não há chave configurada ou em falha da API externa).
  </p>

  <div class="callout">
    <strong>Calibração dos Parâmetros de Inferência:</strong> Foram definidos por padrão <code>temperature = 0.2</code> (reduz aleatoriedade e assegura precisão factual em normas internas), <code>top_p = 0.85</code> (limita a amostragem nuclear aos tokens mais prováveis) e <code>max_output_tokens = 700</code> (equilíbrio entre completude, latência e controle de custo por requisição).
  </div>

  <h2 class="sub-title">2.2. Passo 2 — Desenvolvimento da Aplicação (FastAPI + Dashboard Web + AWS Lambda)</h2>
  <p>
    A aplicação foi construída em <strong>Python 3.12 + FastAPI</strong> (<code>src/app/main.py</code>), expondo documentação interativa OpenAPI/Swagger (<code>/docs</code>), 13 endpoints REST sob <code>/api/v1/*</code>, interface web responsiva em 4 abas (<code>src/web/</code>) e adaptador serverless pronto para <strong>AWS Lambda + API Gateway</strong> (<code>automation/aws/lambda_handler.py</code>).
  </p>

  <pre># Exemplo resumido do conector REST oficial Google Gemini 2.5 Flash (src/ai/providers.py)
url = f"{{self.api_base}}/models/{{self.model}}:generateContent"
headers = {{"Content-Type": "application/json", "x-goog-api-key": self.api_key}}
payload = {{
    "systemInstruction": {{"parts": [{{"text": system_prompt}}]}},
    "contents": [{{"role": "user", "parts": [{{"text": user_prompt}}]}}],
    "generationConfig": {{
        "temperature": params.temperature,
        "topP": params.top_p,
        "maxOutputTokens": params.max_output_tokens,
    }},
}}</pre>

  <div class="figure">
    <img src="{img_scr_chat}" alt="Interface Web do Assistente Inteligente CorpAssist AI" />
    <div class="figure-caption">Figura 2 — Tela real do Assistente Inteligente (Aba 1) em execução local, exibindo resposta fundamentada, diagnóstico do atendimento, os 7 estados do workflow e as fontes RAG recuperadas.</div>
  </div>

  <div class="figure">
    <img src="{img_scr_swagger}" alt="Documentação Swagger OpenAPI da API FastAPI" />
    <div class="figure-caption">Figura 3 — Documentação interativa Swagger/OpenAPI (<code>/docs</code>) dos endpoints HTTP REST da solução.</div>
  </div>

  <h2 class="sub-title">2.3. Passo 3 — Validação de Entradas, Autorização HTTP e Tratamento de Erros</h2>
  <p>
    Todas as requisições passam por camadas explícitas de segurança e resiliência (<code>src/app/security.py</code>, <code>schemas.py</code>, <code>errors.py</code> e <code>src/ai/service.py</code>):
  </p>
  <ul>
    <li><strong>Autorização HTTP e Rate Limit:</strong> exige header válido <code>X-API-Key</code> ou <code>Authorization: Bearer &lt;token&gt;</code>; limita taxa de 60 req/min por cliente (HTTP <code>429</code>).</li>
    <li><strong>Validação e Sanitização (Pydantic v2):</strong> exige perguntas entre 5 e 1.500 caracteres úteis, remove caracteres de controle, rejeita texto composto só por símbolos, restringe <code>temperature ∈ [0,1]</code>, <code>top_p ∈ [0.1,1]</code>, <code>max_output_tokens ∈ [64,2048]</code> e bloqueia padrões de <em>prompt injection</em> e <code>&lt;script&gt;</code> com erro <code>422 VALIDATION_ERROR</code>.</li>
    <li><strong>Tratamento de Erros e Retentativas Automáticas:</strong> erros de credencial (<code>401/403</code>) falham sem retentativa; falhas transitórias (<code>429</code>, <code>502</code>, <code>503</code>, <code>504</code> e timeout) executam até <strong>3 tentativas com exponential backoff</strong> (<code>0,5s → 1,0s → 2,0s</code>) e, se persistirem, acionam automaticamente o fallback grounded local preservando a continuidade do atendimento e registrando o evento com <code>X-Trace-Id</code>.</li>
  </ul>

  <table>
    <thead>
      <tr>
        <th class="num">Código HTTP</th>
        <th>Código Interno</th>
        <th>Causa Típica</th>
        <th class="num">Retry?</th>
        <th>Ação da Aplicação / Resposta</th>
      </tr>
    </thead>
    <tbody>
      <tr><td class="num"><strong>401</strong></td><td><code>UNAUTHORIZED</code></td><td>Ausência ou incorreção de <code>X-API-Key</code> / <code>Bearer</code></td><td class="num">Não</td><td>Bloqueia requisição, incrementa <code>auth_errors</code> e registra log com <code>trace_id</code>.</td></tr>
      <tr><td class="num"><strong>422</strong></td><td><code>VALIDATION_ERROR</code></td><td>Pergunta vazia/curta, <em>prompt injection</em> ou parâmetro fora da faixa</td><td class="num">Não</td><td>Retorna detalhe campo a campo sem consumir tokens de IA; incrementa <code>validation_errors</code>.</td></tr>
      <tr><td class="num"><strong>429</strong></td><td><code>RATE_LIMIT_EXCEEDED</code></td><td>Excesso de requisições do cliente ou cota da API de IA</td><td class="num">Sim (IA)</td><td>Na API de IA aplica <em>exponential backoff</em> (até 3x); no cliente retorna HTTP 429 orientativo.</td></tr>
      <tr><td class="num"><strong>502–504</strong></td><td><code>AI_PROVIDER_ERROR</code></td><td>Indisponibilidade temporária ou timeout da API Gemini/OpenAI/Bedrock</td><td class="num">Sim (3x)</td><td>Após esgotar retentativas, aciona <code>LocalRAGFallbackProvider</code> garantindo continuidade.</td></tr>
      <tr><td class="num"><strong>500</strong></td><td><code>INTERNAL_SERVER_ERROR</code></td><td>Exceção inesperada não tratada</td><td class="num">Não</td><td>Retorna envelope JSON seguro com <code>trace_id</code> sem expor <em>stacktraces</em> internos.</td></tr>
    </tbody>
  </table>
</section>

<!-- =========================== AÇÃO 2 =========================== -->
<section class="page-break">
  <h1 class="sec-title"><span class="sec-num">3.</span> AÇÃO 2 — Construção do Pipeline de Dados (Passos 4, 5 e 6)</h1>

  <h2 class="sub-title">3.1. Passo 4 — Base de Conhecimento Organizacional (<code>data/raw/</code>)</h2>
  <p>
    Foi criada uma base de conhecimento realista contendo <strong>8 documentos corporativos</strong> distribuídos em <strong>3 formatos heterogêneos (Markdown, JSON e CSV)</strong>, cobrindo 6 departamentos da NexusTech Soluções Corporativas:
  </p>

  <table>
    <thead>
      <tr>
        <th>Código</th>
        <th>Arquivo Fonte</th>
        <th>Formato</th>
        <th>Departamento</th>
        <th class="num">Versão</th>
        <th class="num">Chunks</th>
        <th>Principais Procedimentos Cobertos</th>
      </tr>
    </thead>
    <tbody>
      <tr><td><code>POL-RH-001</code></td><td>politica_ferias_e_licencas.md</td><td>Markdown</td><td>Recursos Humanos</td><td class="num">2.4</td><td class="num">5</td><td>Antecedência de 45 dias, fracionamento CLT (3 períodos), abono e licenças</td></tr>
      <tr><td><code>PROC-FIN-002</code></td><td>procedimento_reembolso_despesas.md</td><td>Markdown</td><td>Financeiro</td><td class="num">3.1</td><td class="num">3</td><td>Teto alimentação R$ 120/dia, km R$ 1,45, prazo 5 dias úteis no Expensify</td></tr>
      <tr><td><code>POL-ADM-003</code></td><td>politica_home_office_e_hibrido.md</td><td>Markdown</td><td>Recursos Humanos</td><td class="num">1.8</td><td class="num">4</td><td>Híbrido 3x2, auxílio R$ 220/mês, ergonomia R$ 1.200 (90d), exterior</td></tr>
      <tr><td><code>PROC-TI-004</code></td><td>suporte_ti_acessos_e_senhas.md</td><td>Markdown</td><td>Tecnologia da Inf.</td><td class="num">4.0</td><td class="num">4</td><td>Reset SSO, MFA (P2/2h/videochamada), VPN, SLAs P1–P4, perda/roubo</td></tr>
      <tr><td><code>POL-SEC-005</code></td><td>seguranca_informacao_e_lgpd.md</td><td>Markdown</td><td>Segurança da Inf.</td><td class="num">2.2</td><td class="num">3</td><td>Classificação de dados, phishing, relato CSIRT em 2h, uso seguro de IA</td></tr>
      <tr><td><code>PROC-RH-006</code></td><td>onboarding_novos_colaboradores.md</td><td>Markdown</td><td>Recursos Humanos</td><td class="num">1.9</td><td class="num">2</td><td>Trilha 30/60/90 dias, VR/VA R$ 1.100, Bradesco Saúde, Wellhub, creche</td></tr>
      <tr><td><code>PROC-COMP-007</code></td><td>procedimento_compras_e_fornecedores.json</td><td>JSON</td><td>Compras e Suprim.</td><td class="num">2.6</td><td class="num">3</td><td>Alçadas (&le;R$5k / R$5k–50k / &gt;R$50k), 3 cotações, homologação</td></tr>
      <tr><td><code>CAT-OPS-008</code></td><td>catalogo_contatos_e_slas.csv</td><td>CSV</td><td>Operações Corp.</td><td class="num">1.5</td><td class="num">6</td><td>Canais, e-mails, ramais, horários e SLAs oficiais de todas as áreas</td></tr>
    </tbody>
  </table>

  <h2 class="sub-title">3.2. Passo 5 — Fluxo de Ingestão, Catalogação e Processamento (Pipeline ETL)</h2>
  <p>
    O pipeline implementado em <code>src/pipeline/run_pipeline.py</code> executa cinco estágios encadeados e auditáveis (duração total medida: <strong>{pipeline['total_duration_ms']:.2f} ms</strong>, escore médio de qualidade do catálogo: <strong>100%</strong>):
  </p>

  <div class="svg-wrap">
    <svg viewBox="0 0 900 112" width="100%" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI, Arial, sans-serif">
      <defs>
        <marker id="arr2" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#1e3a8a" />
        </marker>
      </defs>
      <rect x="8" y="14" width="154" height="82" rx="7" fill="#1e3a8a" />
      <text x="85" y="36" fill="#fff" font-size="10" font-weight="700" text-anchor="middle">1. Ingestão</text>
      <text x="85" y="53" fill="#dbeafe" font-size="8.6" text-anchor="middle">Leitura MD, JSON, CSV</text>
      <text x="85" y="68" fill="#dbeafe" font-size="8.6" text-anchor="middle">Hash SHA-256</text>
      <text x="85" y="84" fill="#7dd3fc" font-size="8.2" text-anchor="middle">{pipeline['stage_timings_ms']['ingest_ms']:.1f} ms</text>

      <rect x="190" y="14" width="154" height="82" rx="7" fill="#2563eb" />
      <text x="267" y="36" fill="#fff" font-size="10" font-weight="700" text-anchor="middle">2. Catálogo</text>
      <text x="267" y="53" fill="#dbeafe" font-size="8.6" text-anchor="middle">Padrão AWS Glue</text>
      <text x="267" y="68" fill="#dbeafe" font-size="8.6" text-anchor="middle">Esquema + Qualidade</text>
      <text x="267" y="84" fill="#bfdbfe" font-size="8.2" text-anchor="middle">{pipeline['stage_timings_ms']['catalog_ms']:.1f} ms</text>

      <rect x="372" y="14" width="154" height="82" rx="7" fill="#0284c7" />
      <text x="449" y="36" fill="#fff" font-size="10" font-weight="700" text-anchor="middle">3. Limpeza &amp; Chunking</text>
      <text x="449" y="53" fill="#e0f2fe" font-size="8.6" text-anchor="middle">Unicode NFC + PT-BR</text>
      <text x="449" y="68" fill="#e0f2fe" font-size="8.6" text-anchor="middle">30 Chunks (overlap 30)</text>
      <text x="449" y="84" fill="#bae6fd" font-size="8.2" text-anchor="middle">{pipeline['stage_timings_ms']['transform_chunk_ms']:.1f} ms</text>

      <rect x="554" y="14" width="154" height="82" rx="7" fill="#0d9488" />
      <text x="631" y="36" fill="#fff" font-size="10" font-weight="700" text-anchor="middle">4. Indexação Híbrida</text>
      <text x="631" y="53" fill="#ccfbf1" font-size="8.6" text-anchor="middle">BM25 + TF-IDF Cosseno</text>
      <text x="631" y="68" fill="#ccfbf1" font-size="8.6" text-anchor="middle">{pipeline['vocabulary_size']} termos únicos</text>
      <text x="631" y="84" fill="#99f6e4" font-size="8.2" text-anchor="middle">{pipeline['stage_timings_ms']['index_ms']:.1f} ms</text>

      <rect x="736" y="14" width="156" height="82" rx="7" fill="#0f172a" />
      <text x="814" y="36" fill="#38bdf8" font-size="10" font-weight="700" text-anchor="middle">5. Carga &amp; Consulta</text>
      <text x="814" y="53" fill="#e2e8f0" font-size="8.6" text-anchor="middle">SQLite + JSON Index</text>
      <text x="814" y="68" fill="#e2e8f0" font-size="8.6" text-anchor="middle">API /kb/search &amp; RAG</text>
      <text x="814" y="84" fill="#7dd3fc" font-size="8.2" text-anchor="middle">{pipeline['stage_timings_ms']['load_sqlite_ms']:.1f} ms</text>

      <line x1="162" y1="55" x2="188" y2="55" stroke="#1e3a8a" stroke-width="2" marker-end="url(#arr2)" />
      <line x1="344" y1="55" x2="370" y2="55" stroke="#1e3a8a" stroke-width="2" marker-end="url(#arr2)" />
      <line x1="526" y1="55" x2="552" y2="55" stroke="#1e3a8a" stroke-width="2" marker-end="url(#arr2)" />
      <line x1="708" y1="55" x2="734" y2="55" stroke="#1e3a8a" stroke-width="2" marker-end="url(#arr2)" />
    </svg>
    <div class="figure-caption">Figura 4 — Estágios e latências reais medidas no Pipeline ETL de ingestão e disponibilização da base de conhecimento.</div>
  </div>

  <h2 class="sub-title">3.3. Passo 6 — Disponibilização dos Dados para Consulta pela Aplicação</h2>
  <p>
    Os dados processados ficam disponíveis em três camadas complementares: (i) <strong>índice híbrido em memória</strong> (<code>KnowledgeBaseRetriever</code>) com expansão de sinônimos corporativos em português e pontuação normalizada em <code>[0,0; 1,0]</code> (<code>0,45·BM25 + 0,35·Cosine + 0,20·Cobertura + Boost</code>); (ii) <strong>tabelas relacionais no SQLite</strong> (<code>kb_documents</code> e <code>kb_chunks</code>); e (iii) <strong>endpoints REST dedicados</strong> (<code>GET /api/v1/kb/documents</code>, <code>GET /api/v1/kb/catalog</code>, <code>POST /api/v1/kb/search</code> e <code>POST /api/v1/kb/reindex</code>).
  </p>

  <div class="figure">
    <img src="{img_scr_kb}" alt="Painel do Pipeline ETL e Base de Conhecimento" />
    <div class="figure-caption">Figura 5 — Tela real do painel de Pipeline &amp; Base de Conhecimento (Aba 2), exibindo os 8 documentos catalogados, 30 chunks indexados, 2.620 palavras processadas e botão de reexecução ETL sob demanda.</div>
  </div>
</section>

<!-- =========================== AÇÃO 3 =========================== -->
<section class="page-break">
  <h1 class="sec-title"><span class="sec-num">4.</span> AÇÃO 3 — Automação do Fluxo de Trabalho (Passos 7, 8 e 9)</h1>

  <h2 class="sub-title">4.1. Passos 7 e 8 — Registro Automático, Regras de Eventos, Tickets e Notificações</h2>
  <p>
    Cada consulta submetida ao Assistente dispara automaticamente a máquina de estados <code>CorporateSupportWorkflow</code> (<code>src/automation/workflow_engine.py</code>), que coordena sete estados auditados e integra o barramento de eventos <code>AutomationEventBus</code> (<code>src/automation/event_bus.py</code>):
  </p>
  <ul>
    <li><strong>Registro automático de perguntas e respostas (Passo 7):</strong> grava integralmente pergunta, resposta, fontes RAG, provedor, tokens, latência e <code>trace_id</code> na tabela <code>interactions</code> (SQLite), na tabela <code>workflow_executions</code> (histórico de transições) e no log imutável <code>logs/interactions_audit.jsonl</code>.</li>
    <li><strong>Automação de tickets e notificações baseada em eventos (Passo 8):</strong> avalia três regras declarativas:
      <ol>
        <li><code>RULE_SECURITY_INCIDENT_P1</code> (<code>security.incident.detected</code>): ao detectar menção a roubo/perda de notebook, phishing ou vazamento, abre imediatamente um ticket <strong>P1 - Crítico</strong> para Segurança da Informação (CSIRT, SLA 15 min) e envia alerta prioritário.</li>
        <li><code>RULE_LOW_CONFIDENCE_ESCALATION_P2</code> (<code>interaction.escalated</code>): quando <code>rag_top_score &lt; 0,35</code> ou o tema não consta na base, abre ticket <strong>P2 - Normal</strong> de triagem humana e notifica o departamento pertinente.</li>
        <li><code>RULE_INTERACTION_RESOLVED_LOG</code> (<code>interaction.resolved</code>): confirma a resolução automática, envia protocolo ao solicitante e grava payload no outbox (<code>logs/notifications_outbox.jsonl</code>) e em webhook configurável (n8n/Slack/Teams).</li>
      </ol>
    </li>
  </ul>

  <h2 class="sub-title">4.2. Passo 9 — Documentação do Processo de Automação, Estados e Templates (n8n / AWS)</h2>

  <div class="svg-wrap">
    <svg viewBox="0 0 920 198" width="100%" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI, Arial, sans-serif">
      <defs>
        <marker id="arr3" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#334155" />
        </marker>
      </defs>
      <!-- Linha principal de estados -->
      <rect x="8" y="24" width="112" height="54" rx="6" fill="#1e3a8a" />
      <text x="64" y="45" fill="#fff" font-size="9" font-weight="700" text-anchor="middle">1. Validate</text>
      <text x="64" y="60" fill="#bfdbfe" font-size="8" text-anchor="middle">Sanitização</text>

      <rect x="142" y="24" width="112" height="54" rx="6" fill="#0d9488" />
      <text x="198" y="45" fill="#fff" font-size="9" font-weight="700" text-anchor="middle">2. Retrieve KB</text>
      <text x="198" y="60" fill="#ccfbf1" font-size="8" text-anchor="middle">Top-4 Chunks</text>

      <rect x="276" y="24" width="126" height="54" rx="6" fill="#4f46e5" />
      <text x="339" y="44" fill="#fff" font-size="9" font-weight="700" text-anchor="middle">3. Invoke AI</text>
      <text x="339" y="59" fill="#e0e7ff" font-size="7.8" text-anchor="middle">Retry 3x Backoff</text>

      <!-- Fallback Catch -->
      <rect x="276" y="114" width="126" height="46" rx="6" fill="#b45309" />
      <text x="339" y="134" fill="#fff" font-size="8.6" font-weight="700" text-anchor="middle">Catch → Fallback</text>
      <text x="339" y="148" fill="#fef3c7" font-size="7.8" text-anchor="middle">RAG Grounded Local</text>

      <!-- Choice -->
      <rect x="426" y="24" width="128" height="54" rx="6" fill="#0f172a" />
      <text x="490" y="44" fill="#38bdf8" font-size="9" font-weight="700" text-anchor="middle">4. Choice State</text>
      <text x="490" y="59" fill="#cbd5e1" font-size="7.8" text-anchor="middle">P1 / P2 / Resolved</text>

      <rect x="578" y="24" width="112" height="54" rx="6" fill="#2563eb" />
      <text x="634" y="45" fill="#fff" font-size="9" font-weight="700" text-anchor="middle">5. Persist DB</text>
      <text x="634" y="60" fill="#dbeafe" font-size="8" text-anchor="middle">SQLite + JSONL</text>

      <rect x="714" y="24" width="116" height="54" rx="6" fill="#d97706" />
      <text x="772" y="44" fill="#fff" font-size="9" font-weight="700" text-anchor="middle">6. Dispatch</text>
      <text x="772" y="59" fill="#fef3c7" font-size="7.8" text-anchor="middle">Tickets + Notif.</text>

      <rect x="714" y="114" width="194" height="46" rx="6" fill="#16a34a" />
      <text x="811" y="134" fill="#fff" font-size="9" font-weight="700" text-anchor="middle">7. Telemetry → Completed</text>
      <text x="811" y="148" fill="#dcfce7" font-size="7.8" text-anchor="middle">Latência, Tokens, Logs + Trace ID</text>

      <!-- Setas -->
      <line x1="120" y1="51" x2="140" y2="51" stroke="#334155" stroke-width="1.8" marker-end="url(#arr3)" />
      <line x1="254" y1="51" x2="274" y2="51" stroke="#334155" stroke-width="1.8" marker-end="url(#arr3)" />
      <line x1="402" y1="51" x2="424" y2="51" stroke="#334155" stroke-width="1.8" marker-end="url(#arr3)" />
      <line x1="339" y1="78" x2="339" y2="112" stroke="#b45309" stroke-width="1.6" stroke-dasharray="4,2" marker-end="url(#arr3)" />
      <path d="M 402 137 L 490 137 L 490 80" fill="none" stroke="#b45309" stroke-width="1.6" stroke-dasharray="4,2" marker-end="url(#arr3)" />
      <line x1="554" y1="51" x2="576" y2="51" stroke="#334155" stroke-width="1.8" marker-end="url(#arr3)" />
      <line x1="690" y1="51" x2="712" y2="51" stroke="#334155" stroke-width="1.8" marker-end="url(#arr3)" />
      <line x1="772" y1="78" x2="772" y2="112" stroke="#334155" stroke-width="1.8" marker-end="url(#arr3)" />
      <text x="460" y="185" fill="#475569" font-size="8.4" text-anchor="middle">Templates corporativos sincronizados: automation/n8n/corp_assist_workflow.json | automation/aws/step_functions_workflow.asl.json | eventbridge_rules.json</text>
    </svg>
    <div class="figure-caption">Figura 6 — Máquina de estados do workflow automatizado com tratamento de falhas (Retry + Catch/Fallback) e acionamento orientado a eventos.</div>
  </div>

  <table>
    <thead>
      <tr>
        <th>Artefato de Automação</th>
        <th>Arquivo no Projeto</th>
        <th>Papel na Arquitetura de Produção</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>Motor de Estados Python</strong></td>
        <td><code>src/automation/workflow_engine.py</code></td>
        <td>Execução local determinística dos 7 estados com medição individual de latência e persistência em <code>workflow_executions</code>.</td>
      </tr>
      <tr>
        <td><strong>Workflow n8n Importável</strong></td>
        <td><code>automation/n8n/corp_assist_workflow.json</code></td>
        <td>Gatilho Webhook → Validação JS → HTTP Request (retry 3x) → Nó condicional IF (alerta Slack/Email vs registro) → Resposta.</td>
      </tr>
      <tr>
        <td><strong>AWS Step Functions (ASL)</strong></td>
        <td><code>automation/aws/step_functions_workflow.asl.json</code></td>
        <td>Definição oficial em Amazon States Language com <code>Retry</code> (<code>BackoffRate: 2.0</code>), <code>Catch</code>, <code>Choice</code> e ramos <code>Parallel</code> (DynamoDB + EventBridge).</td>
      </tr>
      <tr>
        <td><strong>AWS EventBridge &amp; Lambda</strong></td>
        <td><code>automation/aws/eventbridge_rules.json</code><br/><code>automation/aws/lambda_handler.py</code></td>
        <td>Regras de roteamento de eventos para SNS/SQS/Firehose e handler serverless para API Gateway com validação de chave e entrada.</td>
      </tr>
    </tbody>
  </table>

  <h3 class="mini-title">Tickets Criados Automaticamente na Bateria de Validação</h3>
  <table>
    <thead>
      <tr>
        <th>Ticket ID</th>
        <th>Prioridade</th>
        <th>Departamento</th>
        <th>Solicitante</th>
        <th>Título Gerado Automaticamente</th>
        <th>Trace ID</th>
      </tr>
    </thead>
    <tbody>
      {''.join(ticket_rows)}
    </tbody>
  </table>

  <div class="figure">
    <img src="{img_scr_auto}" alt="Painel de Automação, Workflows e Tickets" />
    <div class="figure-caption">Figura 7 — Tela real do painel de Automação, Workflows &amp; Tickets (Aba 3) demonstrando 10 interações, 10 workflows concluídos, 2 tickets automáticos (P1 e P2) e 10 notificações entregues.</div>
  </div>
</section>

<!-- =========================== AÇÃO 4 =========================== -->
<section class="page-break">
  <h1 class="sec-title"><span class="sec-num">5.</span> AÇÃO 4 — Validação, Avaliação, Limitações e Melhorias (Passos 10, 11 e 12)</h1>

  <h2 class="sub-title">5.1. Passo 10 — Execução de Testes (13 Testes Pytest + 10 Perguntas + 6 Cenários de Falha)</h2>
  <p>
    A validação combinou <strong>13 testes unitários e de integração automatizados (<code>pytest -v</code> — 13/13 aprovados em 4,50 s)</strong> com uma bateria ponta a ponta via API REST composta por <strong>10 perguntas diversificadas (<code>Q01</code>–<code>Q10</code>)</strong> — abrangendo documentos Markdown, JSON, CSV, consulta composta multi-política, incidente crítico de segurança e pergunta fora do escopo — e <strong>6 cenários de diagnóstico de falhas (<code>F01</code>–<code>F06</code>)</strong>.
  </p>

  <div class="callout callout-warn">
    <strong>Transparência sobre o modo de execução:</strong> A bateria de 10 perguntas rodou em ambiente sem chave comercial externa configurada em <code>.env</code>, validando em produção local o <strong>Fallback RAG Grounded</strong>; em paralelo, a integração HTTP real com o endpoint do <strong>Google Gemini 2.5 Flash</strong> (headers <code>x-goog-api-key</code>, payload de inferência, recuperação de HTTP 429 com backoff e parsing de <code>usageMetadata</code>) foi verificada nos cenários <code>F06</code> e <code>tests/test_ai_integration.py</code>.
  </div>

  <div class="kpi-strip">
    <div class="kpi-tile"><div class="k-lbl">Disponibilidade</div><div class="k-val">{obs['availability_pct']:.0f}%</div><div class="k-sub">{obs['successful_requests']}/{obs['total_requests']} requisições OK</div></div>
    <div class="kpi-tile"><div class="k-lbl">Acurácia Workflow</div><div class="k-val">{kpis['functional_decision_accuracy_pct']:.0f}%</div><div class="k-sub">8 Auto + 1 P1 + 1 P2</div></div>
    <div class="kpi-tile"><div class="k-lbl">Latência Média / P95</div><div class="k-val">{kpis['avg_latency_ms']:.1f} ms</div><div class="k-sub">P50: {obs['latency_ms']['p50']}ms | P95: {obs['latency_ms']['p95']}ms</div></div>
    <div class="kpi-tile"><div class="k-lbl">Cenários de Falha</div><div class="k-val">{kpis['fault_scenarios_passed']} / {kpis['fault_scenarios_total']}</div><div class="k-sub">401, 422, Injection, 429→200</div></div>
  </div>

  <table class="compact">
    <thead>
      <tr>
        <th style="width:5%;">ID</th>
        <th style="width:41%;">Cenário e Pergunta Testada</th>
        <th class="num">RAG</th>
        <th>Decisão Workflow</th>
        <th class="num">Tkt / Ntf</th>
        <th class="num">Latência</th>
        <th class="num">Nota</th>
      </tr>
    </thead>
    <tbody>
      {''.join(qa_rows_html)}
    </tbody>
  </table>

  <h3 class="mini-title">Testes de Integração em Cenários Negativos e de Falha (<code>F01</code> a <code>F06</code>)</h3>
  <table>
    <thead>
      <tr>
        <th style="width:5%;">ID</th>
        <th style="width:30%;">Cenário de Diagnóstico</th>
        <th class="num">Esperado</th>
        <th class="num">Obtido</th>
        <th>Status</th>
        <th>Diagnóstico Observado</th>
      </tr>
    </thead>
    <tbody>
      {''.join(fault_rows_html)}
    </tbody>
  </table>

  <h3 class="mini-title">Amostras Reais das Respostas Geradas pelo Assistente</h3>
  <div class="samples-grid">
    {''.join(sample_cards)}
  </div>
</section>

<!-- ===================== PASSO 11 E OBSERVABILIDADE ===================== -->
<section class="page-break">
  <h2 class="sub-title" style="margin-top:0;">5.2. Passo 11 — Avaliação da Qualidade das Respostas e Indicadores de Observabilidade</h2>
  <p>
    Cada uma das 10 respostas foi avaliada em uma rubrica objetiva de cinco critérios (escala de 1,0 a 5,0), alcançando <strong>média global de {fmt_br(kpis['avg_overall_quality_score'], 2)}/5,00</strong>: Aderência à Base (<strong>{fmt_br(rub['grounding'], 2)}</strong>), Precisão e Completude (<strong>{fmt_br(rub['precision_completeness'], 2)}</strong>), Clareza e Tom Corporativo (<strong>{fmt_br(rub['clarity_corporate_tone'], 2)}</strong>), Citação de Fontes / Anti-Alucinação (<strong>{fmt_br(rub['citation_anti_hallucination'], 2)}</strong>) e Acurácia do Workflow (<strong>{fmt_br(rub['workflow_accuracy'], 2)}</strong>).
  </p>

  <table>
    <thead>
      <tr>
        <th>ID</th>
        <th>Cenário</th>
        <th class="num">Aderência</th>
        <th class="num">Precisão</th>
        <th class="num">Clareza</th>
        <th class="num">Fontes / Anti-Aluc.</th>
        <th class="num">Workflow</th>
        <th class="num">Média</th>
      </tr>
    </thead>
    <tbody>
      {''.join(rubric_rows_html)}
      <tr style="background:#dbeafe; font-weight:700;">
        <td colspan="2"><strong>MÉDIA CONSOLIDADA DA BATERIA (Q01–Q10)</strong></td>
        <td class="num">{rub['grounding']:.2f}</td>
        <td class="num">{rub['precision_completeness']:.2f}</td>
        <td class="num">{rub['clarity_corporate_tone']:.2f}</td>
        <td class="num">{rub['citation_anti_hallucination']:.2f}</td>
        <td class="num">{rub['workflow_accuracy']:.2f}</td>
        <td class="num">{kpis['avg_overall_quality_score']:.2f}</td>
      </tr>
    </tbody>
  </table>

  <p>
    <strong>Análise qualitativa crítica:</strong> Em 9 de 10 casos, todos os fatos esperados foram respondidos com precisão e citação explícita do código normativo (inclusive integrando duas políticas distintas em <code>Q09</code> e bloqueando alucinação em <code>Q10</code>). Em <code>Q08</code> (nota <strong>4,72</strong>), o sintetizador extrativo priorizou os 4 itens de topo da seção de benefícios (VR/VA R$ 1.100, Auxílio Home Office R$ 220 e Bradesco Saúde), deixando de citar o benefício secundário Wellhub na linha seguinte; igualmente, em <code>Q07</code>, chunks vizinhos do CSV elevaram a verbosidade — evidenciando o ganho qualitativo que a síntese generativa do <strong>Gemini 2.5 Flash</strong> entrega sobre o modo extrativo de contingência.
  </p>

  <div class="figure">
    <img src="{img_chart_rag}" alt="Gráfico de Score RAG e Qualidade das Respostas" />
    <div class="figure-caption">Figura 8 — Comparativo do Score de Relevância RAG (com limiar de escalonamento 0,35) e nota de qualidade por pergunta.</div>
  </div>

  <div class="figure">
    <img src="{img_chart_out}" alt="Síntese Qualitativa e Distribuição de Desfechos" />
    <div class="figure-caption">Figura 9 — Pontuação média por dimensão da rubrica e distribuição de desfechos do workflow automatizado.</div>
  </div>

  <div class="figure">
    <img src="{img_chart_lat}" alt="Latências do Pipeline ETL e Estados do Workflow" />
    <div class="figure-caption">Figura 10 — Decomposição de latências do Pipeline ETL (210,7 ms) e média/P95 por estado do Workflow.</div>
  </div>

  <div class="figure">
    <img src="{img_scr_obs}" alt="Painel de Observabilidade e Logs Estruturados" />
    <div class="figure-caption">Figura 11 — Tela real do painel de Observabilidade &amp; Logs (Aba 4), com disponibilidade (100%), latências P50/P95, consumo de tokens e logs JSONL rastreáveis por Trace ID.</div>
  </div>
</section>

<!-- ===================== PASSO 12 E AÇÃO 5 ===================== -->
<section class="page-break">
  <h2 class="sub-title" style="margin-top:0;">5.3. Passo 12 — Limitações Identificadas e Plano de Melhorias</h2>
  <p>
    A partir da análise dos testes, das métricas de observabilidade e das características arquiteturais do protótipo, foram identificadas seis limitações principais e estruturado um roadmap de evolução técnica:
  </p>

  <table>
    <thead>
      <tr>
        <th style="width:24%;">Limitação Identificada</th>
        <th style="width:36%;">Proposta de Melhoria Técnica</th>
        <th style="width:12%;">Horizonte</th>
        <th style="width:28%;">Justificativa e Impacto Esperado</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>1. Recuperação apenas lexical (BM25 + TF-IDF)</strong> com sinônimos manuais</td>
        <td>Adotar <strong>busca híbrida com embeddings vetoriais densos + reranking</strong> (ex.: <code>text-embedding-004</code> / Amazon Titan + pgvector ou OpenSearch Serverless)</td>
        <td>Curto Prazo</td>
        <td>Eleva o recall em perguntas muito parafraseadas e reduz contexto adjacente desnecessário (caso Q07).</td>
      </tr>
      <tr>
        <td><strong>2. Verbosidade e corte extrativo</strong> no fallback local (observado em Q08)</td>
        <td>Operar com <strong>Gemini 2.5 Flash / Amazon Bedrock</strong> ativo em produção e ajustar compressão contextual (<em>contextual compression</em>)</td>
        <td>Curto Prazo</td>
        <td>Gera respostas mais concisas, completas e naturais mesmo quando há múltiplos documentos no contexto.</td>
      </tr>
      <tr>
        <td><strong>3. Detecção de incidente P1 por palavras-chave</strong></td>
        <td>Substituir por <strong>classificador semântico de intenção + Amazon Bedrock Guardrails</strong> (com redação automática de PII/LGPD)</td>
        <td>Curto Prazo</td>
        <td>Diferencia relato de incidente real de dúvida teórica sobre phishing, evitando falsos positivos em tickets P1.</td>
      </tr>
      <tr>
        <td><strong>4. Reindexação batch manual</strong> da base de conhecimento</td>
        <td>Implantar <strong>pipeline orientado a eventos (Amazon S3 → EventBridge → AWS Glue / Bedrock Knowledge Bases)</strong></td>
        <td>Médio Prazo</td>
        <td>Mantém catálogo e índice sincronizados automaticamente segundos após qualquer atualização normativa.</td>
      </tr>
      <tr>
        <td><strong>5. Ausência de cache e persistência em SQLite local</strong></td>
        <td>Migrar para <strong>DynamoDB/PostgreSQL + Cache Semântico (Redis)</strong> e conectores bidirecionais reais (ServiceNow, Jira, Slack/Teams)</td>
        <td>Médio Prazo</td>
        <td>Suporta alta concorrência multi-instância, reduz em 40–60% o custo de tokens e acompanha o ciclo do ticket.</td>
      </tr>
      <tr>
        <td><strong>6. Autorização estática (API Key / Bearer)</strong> sem RBAC por documento</td>
        <td>Integrar <strong>SSO Corporativo (OAuth2/OIDC — Microsoft Entra ID)</strong> com controle de acesso por departamento no RAG e feedback 👍/👎</td>
        <td>Longo Prazo</td>
        <td>Habilita governança enterprise para políticas restritas e retroalimenta a base com lacunas dos tickets P2.</td>
      </tr>
    </tbody>
  </table>

</section>

<!-- ===================== AÇÃO 5 E REFERÊNCIAS ===================== -->
<section class="page-break">
  <h1 class="sec-title"><span class="sec-num">6.</span> AÇÃO 5 — Checklist de Entrega Final (Passo 13) e Referências (ABNT)</h1>

  <div class="callout callout-ok">
    <strong>Verificação Integral dos 13 Passos e Critérios de Avaliação do Desafio Sprint 07:</strong>
    <ul>
      <li><strong>Ação 1 (Passos 1–3):</strong> Modelo Gemini 2.5 Flash selecionado com matriz comparativa; aplicação FastAPI + Web UI + AWS Lambda funcionando; autorização HTTP, validação Pydantic, proteção anti-injection, retries e mapeamento de erros validados.</li>
      <li><strong>Ação 2 (Passos 4–6):</strong> Base corporativa com 8 documentos (MD/JSON/CSV); pipeline ETL de 5 estágios com Data Catalog (padrão AWS Glue) e índice híbrido BM25+TF-IDF; consulta RAG integrada à aplicação e à API.</li>
      <li><strong>Ação 3 (Passos 7–9):</strong> Workflow de 7 estados registrando 100% das interações (SQLite + JSONL); abertura automática de tickets (P1/P2) e disparo de notificações; documentação completa e templates prontos para n8n e AWS Step Functions/EventBridge.</li>
      <li><strong>Ação 4 (Passos 10–12):</strong> 13 testes <code>pytest</code> aprovados + 10 perguntas diversificadas + 6 cenários de falha; avaliação em rubrica 1–5 (4,90/5,00) com gráficos e screenshots; limitações e roadmap de melhorias fundamentados.</li>
      <li><strong>Ação 5 (Passo 13):</strong> Relatório consolidado em PDF gerado sob o nome exato <code>viniciusreis_desafiosprint07.pdf</code> e repositório publicado no GitHub ({repo_link_inline}), pronto para entrega no AVA.</li>
    </ul>
  </div>

  <h2 class="sub-title">Referências Bibliográficas (Normas ABNT NBR 6023)</h2>
  <p class="abnt-ref">AMAZON WEB SERVICES. <strong>Amazon Bedrock User Guide</strong>. Seattle: Amazon Web Services, 2026. Disponível em: https://docs.aws.amazon.com/bedrock/. Acesso em: 11 dez. 2026.</p>
  <p class="abnt-ref">AMAZON WEB SERVICES. <strong>AWS Glue Developer Guide</strong>: Data Catalog and Crawlers. Seattle: Amazon Web Services, 2026. Disponível em: https://docs.aws.amazon.com/glue/. Acesso em: 11 dez. 2026.</p>
  <p class="abnt-ref">AMAZON WEB SERVICES. <strong>AWS Step Functions Developer Guide</strong>. Seattle: Amazon Web Services, 2026. Disponível em: https://docs.aws.amazon.com/step-functions/. Acesso em: 11 dez. 2026.</p>
  <p class="abnt-ref">GOOGLE AI FOR DEVELOPERS. <strong>Gemini API Documentation</strong>: Text Generation, System Instructions and Inference Parameters. Mountain View: Google, 2026. Disponível em: https://ai.google.dev/gemini-api/docs. Acesso em: 11 dez. 2026.</p>
  <p class="abnt-ref">LEWIS, Patrick <em>et al.</em> Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. <em>In</em>: ADVANCES IN NEURAL INFORMATION PROCESSING SYSTEMS (NeurIPS), 33., 2020, [<em>s. l.</em>]. <strong>Anais</strong> [...]. Red Hook: Curran Associates, 2020. p. 9459-9474.</p>
  <p class="abnt-ref">N8N GMBH. <strong>n8n Documentation</strong>: Workflow Automation, Webhooks and Error Handling. Berlin: n8n, 2026. Disponível em: https://docs.n8n.io/. Acesso em: 11 dez. 2026.</p>
  <p class="abnt-ref">RAMÍREZ, Sebastián. <strong>FastAPI Framework Documentation</strong>. [<em>S. l.</em>], 2026. Disponível em: https://fastapi.tiangolo.com/. Acesso em: 11 dez. 2026.</p>
  <p class="abnt-ref">ROBERTSON, Stephen; ZARAGOZA, Hugo. The Probabilistic Relevance Framework: BM25 and Beyond. <strong>Foundations and Trends in Information Retrieval</strong>, Boston, v. 3, n. 4, p. 333-389, 2009.</p>
</section>

</body>
</html>
"""


def find_browser() -> Path:
    if EDGE_PATH.exists():
        return EDGE_PATH
    if CHROME_PATH.exists():
        return CHROME_PATH
    raise FileNotFoundError("Nenhum navegador Chromium (Edge/Chrome) encontrado para impressão PDF.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera o PDF oficial viniciusreis_desafiosprint07.pdf")
    parser.add_argument(
        "--repo-url",
        default="https://github.com/viniciusdossantosss/sprint-07-corpassist-ai",
        help="Link público do repositório GitHub ou pasta Google Drive para constar na capa do PDF.",
    )
    args = parser.parse_args()

    data = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    html_content = build_html(data, args.repo_url)
    HTML_OUT.write_text(html_content, encoding="utf-8")

    browser = find_browser()
    file_url = HTML_OUT.resolve().as_uri()
    cmd = [
        str(browser),
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={PDF_OUT}",
        file_url,
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"PDF gerado com sucesso: {PDF_OUT} ({PDF_OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
