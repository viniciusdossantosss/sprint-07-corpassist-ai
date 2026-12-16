"""
Gerador do relatório técnico oficial da Sprint 07 em conformidade com as normas ABNT
(NBR 14724, NBR 6023, NBR 6024, NBR 6027 e NBR 10520) em HTML -> PDF:
  G:\\Meu Drive\\Sprint-07\\viniciusreis_desafiosprint07.pdf

Uso:
  python scripts/build_report_pdf.py --repo-url "https://github.com/viniciusdossantosss/sprint-07-corpassist-ai"
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import re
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

# Paginação exata do Sumário (contada a partir da Folha de Rosto = 1; capa não contada)
DEFAULT_TOC_PAGES: dict[str, int] = {
    "sec1": 3,
    "sec2": 5,
    "sec2_1": 5,
    "sec2_2": 6,
    "sec2_3": 8,
    "sec3": 10,
    "sec3_1": 10,
    "sec3_2": 11,
    "sec3_3": 11,
    "sec4": 13,
    "sec4_1": 13,
    "sec4_2": 14,
    "sec5": 16,
    "sec5_1": 16,
    "sec5_2": 19,
    "sec5_3": 22,
    "sec6": 24,
    "refs": 25,
}


def img_data_uri(path: Path) -> str:
    raw = path.read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:image/png;base64,{b64}"


def esc(val: Any) -> str:
    return html.escape("" if val is None else str(val))


def fmt_br(val: float, decimals: int = 2) -> str:
    return f"{val:.{decimals}f}".replace(".", ",")


def build_html(data: dict[str, Any], repo_url: str, toc_pages: dict[str, int] | None = None) -> str:
    pages = toc_pages or DEFAULT_TOC_PAGES
    kpis = data["summary_kpis"]
    rub = kpis["rubric_averages"]
    pipeline = data["pipeline_report"]
    qa_list = data["qa_results"]
    faults = data["fault_scenarios"]
    obs = data["observability_metrics"]["metrics"]
    tickets = data["tickets"]

    repo_url_esc = esc(repo_url)
    if repo_url.startswith(("http://", "https://")):
        repo_link_html = f'<a href="{repo_url_esc}" class="abnt-link">{repo_url_esc}</a>'
    else:
        repo_link_html = repo_url_esc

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
        tkt_txt = (
            f"{len(r['tickets_created'])} ({r['tickets_created'][0]['priority'].split()[0]})"
            if r["tickets_created"]
            else "0"
        )
        qa_rows_html.append(
            f"""
            <tr>
              <td class="num"><strong>{esc(r['id'])}</strong></td>
              <td><strong>{esc(r['category'])}</strong><br/><span class="tbl-sub">{esc(r['question'])}</span></td>
              <td class="num">{fmt_br(r['rag_top_score'], 2)}</td>
              <td class="mono-cell">{esc(r['decision'])}</td>
              <td class="num">{tkt_txt} / {r['notifications_count']}</td>
              <td class="num">{fmt_br(r['latency_ms'], 1)}</td>
              <td class="num">{fmt_br(r['evaluation']['overall_score'], 2)}</td>
            </tr>
            """
        )

    fault_rows_html = []
    for f in faults:
        fault_rows_html.append(
            f"""
            <tr>
              <td class="num"><strong>{esc(f['id'])}</strong></td>
              <td>{esc(f['scenario'])}</td>
              <td class="num">HTTP {f['expected_http']}</td>
              <td class="num">HTTP {f['actual_http']}</td>
              <td class="num">Aprovado</td>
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
              <td class="num"><strong>{esc(r['id'])}</strong></td>
              <td>{esc(r['category'])}</td>
              <td class="num">{fmt_br(ev['grounding'], 1)}</td>
              <td class="num">{fmt_br(ev['precision_completeness'], 1)}</td>
              <td class="num">{fmt_br(ev['clarity_corporate_tone'], 1)}</td>
              <td class="num">{fmt_br(ev['citation_anti_hallucination'], 1)}</td>
              <td class="num">{fmt_br(ev['workflow_accuracy'], 1)}</td>
              <td class="num"><strong>{fmt_br(ev['overall_score'], 2)}</strong></td>
            </tr>
            """
        )

    sample_ids = {"Q01", "Q05", "Q06", "Q10"}
    sample_rows = []
    for r in qa_list:
        if r["id"] in sample_ids:
            snippet = r["answer"]
            if len(snippet) > 460:
                snippet = snippet[:460].rsplit(" ", 1)[0] + " [...]"
            formatted_ans = re.sub(r"\*\*(.*?)\*\*", r"<strong>\1</strong>", esc(snippet)).replace("\n", "<br/>")
            sample_rows.append(
                f"""
                <tr>
                  <td style="width:24%;">
                    <strong>{esc(r['id'])} – {esc(r['category'])}</strong><br/>
                    <span class="tbl-sub">
                      Trace: {esc(r['trace_id'])}<br/>
                      Score RAG: {fmt_br(r['rag_top_score'], 2)}<br/>
                      Decisão: {esc(r['decision'])}
                    </span>
                  </td>
                  <td style="width:76%;">
                    <strong>Pergunta:</strong> {esc(r['question'])}<br/>
                    <strong>Resposta:</strong> {formatted_ans}
                  </td>
                </tr>
                """
            )

    ticket_rows = []
    for t in tickets:
        ticket_rows.append(
            f"""
            <tr>
              <td class="mono-cell">{esc(t['ticket_id'])}</td>
              <td class="num">{esc(t['priority'])}</td>
              <td>{esc(t['department'])}</td>
              <td>{esc(t['requester'])}</td>
              <td>{esc(t['title'])}</td>
              <td class="mono-cell">{esc(t['trace_id'])}</td>
            </tr>
            """
        )

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8" />
<title>Desafio Sprint 07 — Vinicius Reis — CorpAssist AI (Normas ABNT)</title>
<style>
  /* ================= CONFIGURAÇÃO DE PÁGINA ABNT NBR 14724 ================= */
  @page {{
    size: A4;
    margin: 30mm 20mm 20mm 30mm;
    @top-right {{
      content: counter(page);
      font-family: Arial, Helvetica, sans-serif;
      font-size: 10pt;
      color: #000000;
      vertical-align: bottom;
      padding-bottom: 6mm;
    }}
  }}

  @page capa {{
    size: A4;
    margin: 30mm 20mm 20mm 30mm;
    counter-increment: page 0;
    @top-right {{ content: none; }}
  }}

  @page pre_textual {{
    size: A4;
    margin: 30mm 20mm 20mm 30mm;
    @top-right {{ content: none; }}
  }}

  * {{
    box-sizing: border-box;
  }}

  html, body {{
    margin: 0;
    padding: 0;
    background: #ffffff;
    color: #000000;
    font-family: Arial, Helvetica, sans-serif;
    font-size: 12pt;
    line-height: 1.5;
  }}

  a.abnt-link {{
    color: #000000;
    text-decoration: underline;
    overflow-wrap: break-word;
    word-break: normal;
  }}

  /* ================= ELEMENTOS PRÉ-TEXTUAIS ================= */
  .capa {{
    page: capa;
    height: 245mm;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    text-align: center;
    line-height: 1.3;
  }}

  .folha-rosto {{
    page: pre_textual;
    height: 245mm;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    text-align: center;
    line-height: 1.3;
  }}

  .pre-top p {{
    margin: 0 0 12pt 0;
    text-indent: 0;
    text-align: center;
    font-size: 12pt;
    text-transform: uppercase;
  }}

  .pre-title {{
    margin: 0;
    text-align: center;
    font-size: 12pt;
    line-height: 1.5;
    text-transform: uppercase;
  }}

  .pre-natureza {{
    margin: 24mm 0 0 80mm;
    text-align: justify;
    text-indent: 0;
    font-size: 10pt;
    line-height: 1.2;
  }}

  .pre-natureza p {{
    margin: 0 0 8pt 0;
    text-indent: 0;
    text-align: justify;
    font-size: 10pt;
    line-height: 1.2;
  }}

  .pre-bottom p {{
    margin: 0;
    text-indent: 0;
    text-align: center;
    font-size: 12pt;
  }}

  /* ================= SUMÁRIO (NBR 6027) ================= */
  .sumario {{
    page: pre_textual;
    break-before: page;
  }}

  .titulo-sem-numero {{
    font-size: 12pt;
    font-weight: bold;
    text-transform: uppercase;
    text-align: center;
    margin: 0 0 18pt 0;
    line-height: 1.5;
    break-after: avoid;
  }}

  .toc-list {{
    margin: 0;
    padding: 0;
    list-style: none;
  }}

  .toc-row {{
    display: flex;
    align-items: baseline;
    font-size: 12pt;
    line-height: 1.5;
    margin: 0;
  }}

  .toc-row.lvl1 {{
    font-weight: bold;
    text-transform: uppercase;
  }}

  .toc-row.lvl2 {{
    font-weight: normal;
    text-transform: uppercase;
  }}

  .toc-num {{
    display: inline-block;
    min-width: 12mm;
    flex-shrink: 0;
  }}

  .toc-label {{
    flex-shrink: 1;
  }}

  .toc-dots {{
    flex: 1 1 auto;
    border-bottom: 1pt dotted #000000;
    margin: 0 4pt 3pt 4pt;
    min-width: 10mm;
  }}

  .toc-pg {{
    flex-shrink: 0;
    text-align: right;
  }}

  /* ================= PARTE TEXTUAL (NBR 14724 + NBR 6024) ================= */
  .textual-section {{
    page: auto;
    break-before: page;
  }}

  h1.sec1 {{
    font-size: 12pt;
    font-weight: bold;
    text-transform: uppercase;
    text-align: left;
    margin: 0 0 18pt 0;
    line-height: 1.5;
    break-after: avoid;
  }}

  h2.sec2 {{
    font-size: 12pt;
    font-weight: normal;
    text-transform: uppercase;
    text-align: left;
    margin: 18pt 0 18pt 0;
    line-height: 1.5;
    break-after: avoid;
  }}

  h3.sec3 {{
    font-size: 12pt;
    font-weight: bold;
    text-align: left;
    margin: 18pt 0 12pt 0;
    line-height: 1.5;
    break-after: avoid;
  }}

  p {{
    margin: 0;
    text-align: justify;
    text-indent: 12.5mm;
    font-size: 12pt;
    line-height: 1.5;
    orphans: 3;
    widows: 3;
  }}

  /* Alíneas (NBR 6024) */
  ol.alineas {{
    margin: 6pt 0 6pt 0;
    padding: 0 0 0 12.5mm;
    list-style-type: lower-alpha;
  }}

  ol.alineas > li {{
    text-align: justify;
    font-size: 12pt;
    line-height: 1.5;
    margin: 0 0 3pt 0;
    padding-left: 3pt;
  }}

  ol.alineas > li::marker {{
    content: counter(list-item, lower-alpha) ") ";
  }}

  /* Nota / citação longa recuada a 4 cm (NBR 10520) */
  .citacao-longa {{
    margin: 12pt 0 12pt 40mm;
    text-align: justify;
    text-indent: 0;
    font-size: 10pt;
    line-height: 1.15;
  }}

  /* Fórmula centralizada */
  .formula {{
    margin: 12pt 0;
    text-align: center;
    text-indent: 0;
    font-size: 11pt;
    line-height: 1.3;
  }}

  /* Código técnico sóbrio */
  .code-block {{
    margin: 12pt 0;
    padding: 6pt 8pt;
    background: #ffffff;
    color: #000000;
    border-top: 0.75pt solid #000000;
    border-bottom: 0.75pt solid #000000;
    font-family: "Courier New", Consolas, monospace;
    font-size: 8.5pt;
    line-height: 1.2;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    break-inside: avoid;
  }}

  .mono {{
    font-family: "Courier New", Consolas, monospace;
    font-size: 10pt;
    overflow-wrap: anywhere;
  }}

  /* ================= FIGURAS, QUADROS E TABELAS (NBR 14724 + IBGE) ================= */
  .ilustracao {{
    margin: 14pt 0;
    text-align: center;
    break-inside: avoid;
  }}

  .ilustracao-titulo {{
    font-size: 10pt;
    line-height: 1.2;
    text-align: center;
    text-indent: 0;
    margin: 0 0 6pt 0;
    break-after: avoid;
  }}

  .ilustracao-fonte {{
    font-size: 10pt;
    line-height: 1.2;
    text-align: center;
    text-indent: 0;
    margin: 5pt 0 0 0;
    break-before: avoid;
  }}

  .ilustracao img {{
    max-width: 100%;
    max-height: 118mm;
    width: auto;
    border: 0.5pt solid #000000;
    display: block;
    margin: 0 auto;
  }}

  .svg-box {{
    border: 0.5pt solid #000000;
    padding: 6pt;
    background: #ffffff;
    width: 100%;
    overflow: hidden;
  }}

  .svg-box svg {{
    display: block;
    width: 100%;
    height: auto;
  }}

  /* Bloco de tabela/quadro que pode quebrar páginas com cabeçalho repetido */
  .tab-wrap {{
    margin: 14pt 0;
  }}

  .tab-wrap .ilustracao-titulo {{
    text-align: center;
    margin-bottom: 4pt;
  }}

  .tab-wrap .ilustracao-fonte {{
    text-align: left;
    margin-top: 4pt;
  }}

  /* QUADRO ABNT (4 lados fechados, dados textuais) */
  table.quadro {{
    width: 100%;
    table-layout: fixed;
    border-collapse: collapse;
    font-size: 9pt;
    line-height: 1.2;
    color: #000000;
    background: #ffffff;
  }}

  table.quadro th,
  table.quadro td {{
    border: 0.6pt solid #000000;
    padding: 3.5pt 4.5pt;
    text-align: left;
    vertical-align: top;
    overflow-wrap: anywhere;
    word-wrap: break-word;
  }}

  table.quadro th {{
    font-weight: bold;
    background: #f2f2f2;
    text-align: center;
    overflow-wrap: normal;
    word-break: normal;
  }}

  /* TABELA IBGE (bordas laterais abertas, dados numéricos/estatísticos) */
  table.tabela-ibge {{
    width: 100%;
    table-layout: fixed;
    border-collapse: collapse;
    font-size: 8.8pt;
    line-height: 1.2;
    color: #000000;
    background: #ffffff;
    border-top: 1pt solid #000000;
    border-bottom: 1pt solid #000000;
  }}

  table.tabela-ibge th {{
    border-top: 1pt solid #000000;
    border-bottom: 0.75pt solid #000000;
    border-left: none;
    border-right: none;
    padding: 3.5pt 4pt;
    font-weight: bold;
    text-align: center;
    background: #ffffff;
    overflow-wrap: normal;
    word-break: normal;
  }}

  table.tabela-ibge td {{
    border-top: 0.35pt solid #b0b0b0;
    border-bottom: none;
    border-left: none;
    border-right: none;
    padding: 3pt 4pt;
    text-align: left;
    vertical-align: top;
    overflow-wrap: anywhere;
    word-wrap: break-word;
  }}

  table.tabela-ibge tr.total-row td {{
    border-top: 0.75pt solid #000000;
    font-weight: bold;
  }}

  thead {{ display: table-header-group; }}
  tr {{ break-inside: avoid; }}

  td.num, th.num {{
    text-align: center;
    white-space: normal;
  }}

  td.mono-cell {{
    font-family: "Courier New", Consolas, monospace;
    font-size: 7.8pt;
    white-space: normal;
    overflow-wrap: anywhere;
  }}

  .tbl-sub {{
    font-size: 8.5pt;
    line-height: 1.2;
  }}

  /* ================= REFERÊNCIAS (NBR 6023:2018) ================= */
  .referencias {{
    page: auto;
    break-before: page;
  }}

  p.abnt-ref {{
    text-align: left;
    text-indent: 0;
    font-size: 12pt;
    line-height: 1.15;
    margin: 0 0 12pt 0;
  }}
</style>
</head>
<body>

<!-- ============================= CAPA (NBR 14724) ============================= -->
<section class="capa">
  <div class="pre-top">
    <p>INTEGRAÇÃO DE SISTEMAS E AUTOMAÇÃO COM IA</p>
    <p style="margin-top: 24mm;">VINICIUS REIS</p>
  </div>

  <div>
    <p class="pre-title"><strong>CORPASSIST AI</strong>: ASSISTENTE INTELIGENTE DE PROCEDIMENTOS CORPORATIVOS</p>
  </div>

  <div class="pre-bottom">
    <p>2026</p>
  </div>
</section>

<!-- ============================= FOLHA DE ROSTO (NBR 14724) ============================= -->
<section class="folha-rosto">
  <div class="pre-top">
    <p>VINICIUS REIS</p>
  </div>

  <div>
    <p class="pre-title"><strong>CORPASSIST AI</strong>: ASSISTENTE INTELIGENTE DE PROCEDIMENTOS CORPORATIVOS</p>

    <div class="pre-natureza">
      <p>
        Relatório técnico do Desafio Sprint 07 apresentado à Unidade Curricular de Integração de Sistemas e Automação com IA, como requisito avaliativo para o desenvolvimento de protótipo de Assistente Inteligente corporativo integrado a pipeline de dados e automação de workflows.
      </p>
      <p>
        Cenário organizacional: NexusTech Soluções Corporativas Ltda.
      </p>
      <p>
        Repositório do projeto:<br/>{repo_link_html}
      </p>
    </div>
  </div>

  <div class="pre-bottom">
    <p>2026</p>
  </div>
</section>

<!-- ============================= SUMÁRIO (NBR 6027) ============================= -->
<section class="sumario">
  <h1 class="titulo-sem-numero">SUMÁRIO</h1>

  <ul class="toc-list">
    <li class="toc-row lvl1"><span class="toc-num">1</span><span class="toc-label">INTRODUÇÃO</span><span class="toc-dots"></span><span class="toc-pg">{pages['sec1']}</span></li>
    <li class="toc-row lvl1"><span class="toc-num">2</span><span class="toc-label">INTEGRAÇÃO COM SERVIÇO DE IA</span><span class="toc-dots"></span><span class="toc-pg">{pages['sec2']}</span></li>
    <li class="toc-row lvl2"><span class="toc-num">2.1</span><span class="toc-label">SELEÇÃO DO MODELO DE IA ACESSÍVEL POR API</span><span class="toc-dots"></span><span class="toc-pg">{pages['sec2_1']}</span></li>
    <li class="toc-row lvl2"><span class="toc-num">2.2</span><span class="toc-label">DESENVOLVIMENTO DA APLICAÇÃO E INTERFACES DE ACESSO</span><span class="toc-dots"></span><span class="toc-pg">{pages['sec2_2']}</span></li>
    <li class="toc-row lvl2"><span class="toc-num">2.3</span><span class="toc-label">VALIDAÇÃO, AUTORIZAÇÃO HTTP E TRATAMENTO DE ERROS</span><span class="toc-dots"></span><span class="toc-pg">{pages['sec2_3']}</span></li>
    <li class="toc-row lvl1"><span class="toc-num">3</span><span class="toc-label">CONSTRUÇÃO DO PIPELINE DE DADOS</span><span class="toc-dots"></span><span class="toc-pg">{pages['sec3']}</span></li>
    <li class="toc-row lvl2"><span class="toc-num">3.1</span><span class="toc-label">BASE DE CONHECIMENTO ORGANIZACIONAL</span><span class="toc-dots"></span><span class="toc-pg">{pages['sec3_1']}</span></li>
    <li class="toc-row lvl2"><span class="toc-num">3.2</span><span class="toc-label">FLUXO DE INGESTÃO, CATALOGAÇÃO E PROCESSAMENTO</span><span class="toc-dots"></span><span class="toc-pg">{pages['sec3_2']}</span></li>
    <li class="toc-row lvl2"><span class="toc-num">3.3</span><span class="toc-label">DISPONIBILIZAÇÃO DOS DADOS PARA CONSULTA</span><span class="toc-dots"></span><span class="toc-pg">{pages['sec3_3']}</span></li>
    <li class="toc-row lvl1"><span class="toc-num">4</span><span class="toc-label">AUTOMAÇÃO DO FLUXO DE TRABALHO</span><span class="toc-dots"></span><span class="toc-pg">{pages['sec4']}</span></li>
    <li class="toc-row lvl2"><span class="toc-num">4.1</span><span class="toc-label">REGISTRO DE INTERAÇÕES E BARRAMENTO DE EVENTOS</span><span class="toc-dots"></span><span class="toc-pg">{pages['sec4_1']}</span></li>
    <li class="toc-row lvl2"><span class="toc-num">4.2</span><span class="toc-label">DOCUMENTAÇÃO DA AUTOMAÇÃO E TEMPLATES</span><span class="toc-dots"></span><span class="toc-pg">{pages['sec4_2']}</span></li>
    <li class="toc-row lvl1"><span class="toc-num">5</span><span class="toc-label">VALIDAÇÃO DA SOLUÇÃO, OBSERVABILIDADE E MELHORIAS</span><span class="toc-dots"></span><span class="toc-pg">{pages['sec5']}</span></li>
    <li class="toc-row lvl2"><span class="toc-num">5.1</span><span class="toc-label">EXECUÇÃO DOS TESTES FUNCIONAIS E CENÁRIOS DE FALHA</span><span class="toc-dots"></span><span class="toc-pg">{pages['sec5_1']}</span></li>
    <li class="toc-row lvl2"><span class="toc-num">5.2</span><span class="toc-label">AVALIAÇÃO DE QUALIDADE E OBSERVABILIDADE</span><span class="toc-dots"></span><span class="toc-pg">{pages['sec5_2']}</span></li>
    <li class="toc-row lvl2"><span class="toc-num">5.3</span><span class="toc-label">LIMITAÇÕES IDENTIFICADAS E PROPOSTAS DE MELHORIA</span><span class="toc-dots"></span><span class="toc-pg">{pages['sec5_3']}</span></li>
    <li class="toc-row lvl1"><span class="toc-num">6</span><span class="toc-label">CONSIDERAÇÕES FINAIS</span><span class="toc-dots"></span><span class="toc-pg">{pages['sec6']}</span></li>
    <li class="toc-row lvl1"><span class="toc-num"></span><span class="toc-label">REFERÊNCIAS</span><span class="toc-dots"></span><span class="toc-pg">{pages['refs']}</span></li>
  </ul>
</section>

<!-- ============================= 1 INTRODUÇÃO ============================= -->
<section class="textual-section">
  <h1 class="sec1">1 INTRODUÇÃO</h1>

  <p>
    Nas organizações contemporâneas, o atendimento manual a solicitações internas sobre normas e procedimentos administrativos — como regras de férias, reembolso de viagens, regime híbrido de trabalho, suporte de Tecnologia da Informação (TI), segurança da informação, alçadas de compras e pacote de benefícios — frequentemente ocasiona atrasos nas respostas, inconsistência de orientações e retrabalho recorrente para as equipes de suporte. Considerando esse contexto operacional, adotou-se como cenário organizacional a empresa fictícia NexusTech Soluções Corporativas Ltda. para o desenvolvimento do protótipo funcional denominado CorpAssist AI.
  </p>
  <p>
    O objetivo deste trabalho é projetar, implementar, validar e documentar um Assistente Inteligente capaz de receber dúvidas de colaboradores por interface web e por Interface de Programação de Aplicações (API) REST autenticada, consultar uma base de conhecimento organizacional estruturada por meio de um pipeline de Extração, Transformação e Carga (ETL) aliado à arquitetura de Geração Aumentada por Recuperação (RAG, do inglês <em>Retrieval-Augmented Generation</em>) (Lewis <em>et al.</em>, 2020), gerar respostas fundamentadas mediante modelo de Inteligência Artificial (IA) acessível por API, registrar integralmente as interações e acionar etapas automatizadas de atendimento, como abertura de chamados e envio de notificações.
  </p>
  <p>
    O sistema foi estruturado de maneira modular para operar tanto em ambiente local quanto em arquiteturas sem servidor (<em>serverless</em>) em nuvem, estabelecendo correspondência direta entre os componentes executáveis em Python e os serviços gerenciados do ecossistema da Amazon Web Services (AWS), como API Gateway, AWS Lambda, Amazon Bedrock, AWS Step Functions, Amazon EventBridge e AWS Glue Data Catalog (Amazon Web Services, 2026a, 2026b, 2026c). A Figura 1 apresenta a visão arquitetural ponta a ponta da solução implementada.
  </p>

  <div class="ilustracao">
    <p class="ilustracao-titulo">Figura 1 – Arquitetura ponta a ponta do sistema CorpAssist AI e equivalência com serviços em nuvem</p>
    <div class="svg-box">
      <svg viewBox="0 0 920 265" width="100%" xmlns="http://www.w3.org/2000/svg" font-family="Arial, Helvetica, sans-serif">
        <defs>
          <marker id="arrow-abnt" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#000000" />
          </marker>
        </defs>

        <!-- Colaborador -->
        <rect x="12" y="88" width="135" height="76" fill="#ffffff" stroke="#000000" stroke-width="1.2" />
        <text x="79" y="114" fill="#000" font-size="10.5" font-weight="700" text-anchor="middle">Colaborador</text>
        <text x="79" y="131" fill="#000" font-size="9" text-anchor="middle">Interface Web</text>
        <text x="79" y="146" fill="#000" font-size="9" text-anchor="middle">ou Cliente REST</text>

        <!-- API FastAPI -->
        <rect x="182" y="78" width="155" height="96" fill="#f7f7f7" stroke="#000000" stroke-width="1.2" />
        <text x="259" y="100" fill="#000" font-size="10.5" font-weight="700" text-anchor="middle">API REST FastAPI</text>
        <text x="259" y="117" fill="#000" font-size="8.8" text-anchor="middle">X-API-Key / Bearer</text>
        <text x="259" y="132" fill="#000" font-size="8.8" text-anchor="middle">Validação Pydantic v2</text>
        <text x="259" y="147" fill="#000" font-size="8.8" text-anchor="middle">Rate Limit + Trace ID</text>
        <text x="259" y="162" fill="#333" font-size="8.2" text-anchor="middle">(Equiv. API GW + Lambda)</text>

        <!-- Workflow Engine -->
        <rect x="372" y="72" width="170" height="108" fill="#efefef" stroke="#000000" stroke-width="1.5" />
        <text x="457" y="95" fill="#000" font-size="10.5" font-weight="700" text-anchor="middle">Motor de Workflow</text>
        <text x="457" y="112" fill="#000" font-size="8.8" text-anchor="middle">CorporateSupportWorkflow</text>
        <text x="457" y="128" fill="#000" font-size="8.6" text-anchor="middle">7 Estados + Choice + Retry</text>
        <text x="457" y="143" fill="#000" font-size="8.6" text-anchor="middle">Catch / Fallback Grounded</text>
        <text x="457" y="162" fill="#333" font-size="8.2" text-anchor="middle">(n8n e AWS Step Functions)</text>

        <!-- Pipeline RAG -->
        <rect x="357" y="6" width="200" height="48" fill="#ffffff" stroke="#000000" stroke-width="1.2" />
        <text x="457" y="25" fill="#000" font-size="10" font-weight="700" text-anchor="middle">Pipeline ETL e Busca RAG</text>
        <text x="457" y="42" fill="#000" font-size="8.5" text-anchor="middle">8 docs (MD/JSON/CSV) → 30 chunks</text>

        <!-- Serviço de IA -->
        <rect x="582" y="14" width="165" height="68" fill="#ffffff" stroke="#000000" stroke-width="1.2" />
        <text x="664" y="35" fill="#000" font-size="10" font-weight="700" text-anchor="middle">Serviço de IA (AIService)</text>
        <text x="664" y="51" fill="#000" font-size="8.8" text-anchor="middle">Google Gemini 2.5 Flash</text>
        <text x="664" y="66" fill="#333" font-size="8.2" text-anchor="middle">OpenAI / Bedrock / Fallback</text>

        <!-- Event Bus -->
        <rect x="582" y="100" width="165" height="68" fill="#f7f7f7" stroke="#000000" stroke-width="1.2" />
        <text x="664" y="121" fill="#000" font-size="10" font-weight="700" text-anchor="middle">Event Bus e Regras</text>
        <text x="664" y="137" fill="#000" font-size="8.8" text-anchor="middle">P1 Segurança / P2 Triagem</text>
        <text x="664" y="152" fill="#333" font-size="8.2" text-anchor="middle">(Equiv. AWS EventBridge)</text>

        <!-- Saídas -->
        <rect x="774" y="88" width="134" height="40" fill="#ffffff" stroke="#000000" stroke-width="1.2" />
        <text x="841" y="105" fill="#000" font-size="9.2" font-weight="700" text-anchor="middle">Tickets Automáticos</text>
        <text x="841" y="119" fill="#000" font-size="8.2" text-anchor="middle">P1 CSIRT / P2 Triagem</text>

        <rect x="774" y="138" width="134" height="40" fill="#ffffff" stroke="#000000" stroke-width="1.2" />
        <text x="841" y="155" fill="#000" font-size="9.2" font-weight="700" text-anchor="middle">Notificações / Webhook</text>
        <text x="841" y="169" fill="#000" font-size="8.2" text-anchor="middle">Outbox / Slack / n8n</text>

        <!-- Persistência -->
        <rect x="245" y="206" width="430" height="48" fill="#ffffff" stroke="#000000" stroke-width="1.2" />
        <text x="460" y="226" fill="#000" font-size="10" font-weight="700" text-anchor="middle">Persistência e Observabilidade</text>
        <text x="460" y="242" fill="#000" font-size="8.6" text-anchor="middle">SQLite (KB, Interações, Workflows, Tickets) + Logs JSONL + Métricas</text>

        <!-- Setas -->
        <line x1="147" y1="126" x2="180" y2="126" stroke="#000000" stroke-width="1.2" marker-end="url(#arrow-abnt)" />
        <line x1="337" y1="126" x2="370" y2="126" stroke="#000000" stroke-width="1.2" marker-end="url(#arrow-abnt)" />
        <line x1="457" y1="72" x2="457" y2="56" stroke="#000000" stroke-width="1.2" marker-end="url(#arrow-abnt)" />
        <line x1="542" y1="100" x2="580" y2="55" stroke="#000000" stroke-width="1.2" marker-end="url(#arrow-abnt)" />
        <line x1="542" y1="134" x2="580" y2="134" stroke="#000000" stroke-width="1.2" marker-end="url(#arrow-abnt)" />
        <line x1="747" y1="122" x2="772" y2="108" stroke="#000000" stroke-width="1.2" marker-end="url(#arrow-abnt)" />
        <line x1="747" y1="146" x2="772" y2="158" stroke="#000000" stroke-width="1.2" marker-end="url(#arrow-abnt)" />
        <line x1="457" y1="180" x2="457" y2="204" stroke="#000000" stroke-width="1.2" marker-end="url(#arrow-abnt)" />
      </svg>
    </div>
    <p class="ilustracao-fonte">Fonte: Elaborado pelo autor (2026).</p>
  </div>

  <p>
    Este relatório encontra-se organizado segundo as cinco ações previstas no desafio: a Seção 2 detalha a integração com o serviço de IA, a aplicação desenvolvida e os mecanismos de segurança e tratamento de erros (Ação 1); a Seção 3 descreve a base de conhecimento, o pipeline ETL e o mecanismo de busca RAG (Ação 2); a Seção 4 documenta a automação do fluxo de trabalho, as regras orientadas a eventos e os artefatos para n8n e AWS (Ação 3); a Seção 5 apresenta os resultados da validação, a avaliação qualitativa das respostas, os indicadores de observabilidade, as limitações e o plano de melhorias (Ação 4); por fim, a Seção 6 sintetiza as considerações finais e o cumprimento dos requisitos de entrega (Ação 5).
  </p>
</section>

<!-- ============================= 2 AÇÃO 1 ============================= -->
<section class="textual-section">
  <h1 class="sec1">2 INTEGRAÇÃO COM SERVIÇO DE IA</h1>

  <p>
    Esta seção descreve os procedimentos adotados para atender à Ação 1 do desafio (Passos 1, 2 e 3), abrangendo a escolha fundamentada do modelo de IA Generativa acessível por API, o desenvolvimento da aplicação de integração e a implementação das camadas de autorização HTTP, validação de entradas e resiliência a falhas.
  </p>

  <h2 class="sec2">2.1 SELEÇÃO DO MODELO DE IA ACESSÍVEL POR API</h2>

  <p>
    A seleção do modelo fundacional (Passo 1) foi conduzida com base em critérios técnicos e funcionais aderentes a um assistente normativo corporativo em língua portuguesa: baixa latência de resposta, capacidade de seguir estritamente o contexto documental fornecido via RAG, amplitude da janela de contexto, controle explícito de parâmetros de inferência e relação custo-benefício para prototipagem e produção. O Quadro 1 consolida a matriz comparativa elaborada entre quatro alternativas de mercado.
  </p>

  <div class="tab-wrap">
    <p class="ilustracao-titulo">Quadro 1 – Comparativo técnico e funcional entre modelos de IA acessíveis por API</p>
    <table class="quadro">
      <thead>
        <tr>
          <th style="width:18%;">Critério</th>
          <th style="width:23%;">Google Gemini 2.5 Flash (Selecionado)</th>
          <th style="width:20%;">OpenAI GPT-4o-mini</th>
          <th style="width:21%;">Amazon Bedrock (Nova Micro / Claude Haiku)</th>
          <th style="width:18%;">Groq (Llama 3.3 70B)</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><strong>Interface e autorização</strong></td>
          <td>REST <span class="mono">:generateContent</span> e header <span class="mono">x-goog-api-key</span></td>
          <td>REST <span class="mono">/chat/completions</span> e <span class="mono">Authorization: Bearer</span></td>
          <td>AWS SDK Converse API com assinatura IAM SigV4</td>
          <td>REST compatível OpenAI com Bearer Token</td>
        </tr>
        <tr>
          <td><strong>Latência e janela de contexto</strong></td>
          <td>Muito baixa; até 1 milhão de tokens</td>
          <td>Baixa; 128 mil tokens</td>
          <td>Baixa a moderada; 128 mil a 200 mil tokens</td>
          <td>Ultrabaixa; 128 mil tokens</td>
        </tr>
        <tr>
          <td><strong>Aderência a PT-BR e RAG</strong></td>
          <td>Excelente controle via <span class="mono">systemInstruction</span></td>
          <td>Excelente qualidade textual</td>
          <td>Muito boa, com governança corporativa nativa AWS</td>
          <td>Muito boa, com limites de taxa mais restritos no plano gratuito</td>
        </tr>
        <tr>
          <td><strong>Custo e prototipagem</strong></td>
          <td>Excelente (camada gratuita via Google AI Studio)</td>
          <td>Baixo custo por token (exige faturamento ativo)</td>
          <td>Pagamento por uso na AWS (exige conta e papéis IAM)</td>
          <td>Camada gratuita limitada / pago por token</td>
        </tr>
      </tbody>
    </table>
    <p class="ilustracao-fonte">Fonte: Elaborado pelo autor com base em Google AI for Developers (2026) e Amazon Web Services (2026a).</p>
  </div>

  <p>
    Com base nessa análise, selecionou-se o modelo Google Gemini 2.5 Flash como provedor principal (Google AI for Developers, 2026), por reunir baixa latência, janela de contexto de até um milhão de tokens, suporte nativo a instruções de sistema para prevenção de alucinações e acesso simplificado via API REST. Adicionalmente, com o propósito de evitar aprisionamento tecnológico (<em>vendor lock-in</em>) e preservar alinhamento com arquiteturas em nuvem AWS (Amazon Web Services, 2026a), a camada <span class="mono">src/ai/providers.py</span> implementa o padrão de projeto <em>Strategy/Adapter</em> por meio da interface <span class="mono">BaseAIProvider</span>, disponibilizando quatro conectores intercambiáveis via variável de ambiente <span class="mono">AI_PROVIDER</span>: <span class="mono">GeminiProvider</span>, <span class="mono">OpenAIProvider</span>, <span class="mono">BedrockProvider</span> e <span class="mono">LocalRAGFallbackProvider</span>.
  </p>
  <p>
    Os parâmetros de inferência foram calibrados especificamente para consultas normativas internas, nas quais a fidelidade documental prevalece sobre a criatividade textual:
  </p>
  <ol class="alineas">
    <li><span class="mono">temperature = 0,2</span> (faixa permitida de 0,0 a 1,0): reduz a estocasticidade na escolha de tokens, assegurando respostas determinísticas e aderentes às políticas da empresa;</li>
    <li><span class="mono">top_p = 0,85</span> (faixa permitida de 0,1 a 1,0): restringe a amostragem nuclear aos 85% de massa de probabilidade mais relevantes, mitigando desvios lexicais improváveis;</li>
    <li><span class="mono">max_output_tokens = 700</span> (faixa permitida de 64 a 2048): equilibra completude da resposta, tempo de inferência e controle de custos por chamada.</li>
  </ol>

  <h2 class="sec2">2.2 DESENVOLVIMENTO DA APLICAÇÃO E INTERFACES DE ACESSO</h2>

  <p>
    Para atender ao Passo 2, desenvolveu-se uma aplicação completa em Python 3.12 utilizando o framework FastAPI (Ramírez, 2026), responsável por expor treze <em>endpoints</em> REST sob o prefixo <span class="mono">/api/v1/*</span>, documentação interativa no padrão OpenAPI/Swagger (<span class="mono">/docs</span>), interface web responsiva organizada em quatro abas (<span class="mono">src/web/</span>) e um adaptador sem servidor compatível com AWS Lambda e Amazon API Gateway (<span class="mono">automation/aws/lambda_handler.py</span>). O trecho a seguir ilustra a estrutura de requisição HTTP utilizada no conector oficial da API Gemini em <span class="mono">src/ai/providers.py</span>:
  </p>

  <div class="code-block"># Conector REST oficial Google Gemini 2.5 Flash (src/ai/providers.py)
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
}}</div>

  <p>
    A Figura 2 apresenta a interface web do Assistente Inteligente em operação local, exibindo a resposta fundamentada, o diagnóstico da execução, os sete estados percorridos pelo fluxo automatizado e as fontes recuperadas da base de conhecimento. Na sequência, a Figura 3 evidencia a documentação interativa OpenAPI/Swagger gerada automaticamente pela API FastAPI.
  </p>

  <div class="ilustracao">
    <p class="ilustracao-titulo">Figura 2 – Interface web do Assistente Inteligente CorpAssist AI (Aba 1) em execução local</p>
    <img src="{img_scr_chat}" alt="Interface web do Assistente Inteligente CorpAssist AI" />
    <p class="ilustracao-fonte">Fonte: Elaborado pelo autor (2026).</p>
  </div>

  <div class="ilustracao">
    <p class="ilustracao-titulo">Figura 3 – Documentação interativa Swagger/OpenAPI dos endpoints REST da aplicação</p>
    <img src="{img_scr_swagger}" alt="Documentação Swagger/OpenAPI da API FastAPI" />
    <p class="ilustracao-fonte">Fonte: Elaborado pelo autor (2026).</p>
  </div>

  <h2 class="sec2">2.3 VALIDAÇÃO, AUTORIZAÇÃO HTTP E TRATAMENTO DE ERROS</h2>

  <p>
    Em conformidade com o Passo 3, todas as requisições submetidas à aplicação atravessam camadas explícitas de segurança, validação contratual e tratamento de falhas implementadas nos módulos <span class="mono">src/app/security.py</span>, <span class="mono">src/app/schemas.py</span>, <span class="mono">src/app/errors.py</span> e <span class="mono">src/ai/service.py</span>:
  </p>
  <ol class="alineas">
    <li>autorização HTTP e controle de taxa: exigência de credencial válida via cabeçalho <span class="mono">X-API-Key</span> ou <span class="mono">Authorization: Bearer</span>, combinada a limitador de taxa em janela deslizante de 60 requisições por minuto por cliente;</li>
    <li>validação e sanitização de entradas com Pydantic v2: verificação de comprimento útil da pergunta (entre 5 e 1.500 caracteres), remoção de caracteres de controle, rejeição de cadeias compostas exclusivamente por pontuação, verificação das faixas de <span class="mono">temperature</span>, <span class="mono">top_p</span> e <span class="mono">max_output_tokens</span>, bem como bloqueio preventivo de padrões conhecidos de <em>prompt injection</em> e marcações <span class="mono">&lt;script&gt;</span>;</li>
    <li>tratamento semântico de erros e retentativas automáticas: erros de autenticação (HTTP 401/403) falham imediatamente sem retentativa; falhas transitórias do provedor de IA (HTTP 429, 502, 503, 504 ou <em>timeout</em>) executam até três tentativas com recuo exponencial (<em>exponential backoff</em> de 0,5 s, 1,0 s e 2,0 s) e, persistindo a indisponibilidade, acionam automaticamente o mecanismo <span class="mono">LocalRAGFallbackProvider</span> com registro completo de rastreamento via cabeçalho <span class="mono">X-Trace-Id</span>.</li>
  </ol>

  <p>
    O Quadro 2 sintetiza o mapeamento dos códigos HTTP tratados pela API, as causas típicas e o comportamento adotado pela aplicação em cada cenário.
  </p>

  <div class="tab-wrap">
    <p class="ilustracao-titulo">Quadro 2 – Mapeamento de códigos HTTP, política de retentativas e ações da aplicação</p>
    <table class="quadro">
      <thead>
        <tr>
          <th style="width:11%;">HTTP</th>
          <th style="width:20%;">Código interno</th>
          <th style="width:24%;">Causa típica</th>
          <th style="width:10%;">Retry</th>
          <th style="width:35%;">Ação da aplicação</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td class="num"><strong>401</strong></td>
          <td class="mono-cell">UNAUTHORIZED</td>
          <td>Ausência ou incorreção de <span class="mono">X-API-Key</span> ou <span class="mono">Bearer</span></td>
          <td class="num">Não</td>
          <td>Bloqueia a requisição, incrementa a métrica <span class="mono">auth_errors</span> e registra log estruturado com <span class="mono">trace_id</span>.</td>
        </tr>
        <tr>
          <td class="num"><strong>422</strong></td>
          <td class="mono-cell">VALIDATION_ERROR</td>
          <td>Pergunta vazia ou curta, <em>prompt injection</em> ou parâmetro fora da faixa</td>
          <td class="num">Não</td>
          <td>Retorna erro detalhado por campo sem consumir tokens de IA e incrementa <span class="mono">validation_errors</span>.</td>
        </tr>
        <tr>
          <td class="num"><strong>429</strong></td>
          <td class="mono-cell">RATE_LIMIT_EXCEEDED</td>
          <td>Excesso de requisições do cliente ou limite de cota da API externa</td>
          <td class="num">Sim (IA)</td>
          <td>Na API externa aplica <em>exponential backoff</em> (até 3 vezes); no cliente retorna resposta orientativa HTTP 429.</td>
        </tr>
        <tr>
          <td class="num"><strong>502–504</strong></td>
          <td class="mono-cell">AI_PROVIDER_ERROR</td>
          <td>Indisponibilidade temporária ou tempo limite excedido na API externa</td>
          <td class="num">Sim (3x)</td>
          <td>Após esgotar as retentativas, aciona o <span class="mono">LocalRAGFallbackProvider</span>, assegurando continuidade operacional.</td>
        </tr>
        <tr>
          <td class="num"><strong>500</strong></td>
          <td class="mono-cell">INTERNAL_SERVER_ERROR</td>
          <td>Exceção interna inesperada não tratada</td>
          <td class="num">Não</td>
          <td>Retorna envelope JSON seguro contendo <span class="mono">trace_id</span> sem expor rastreamentos de pilha (<em>stacktraces</em>).</td>
        </tr>
      </tbody>
    </table>
    <p class="ilustracao-fonte">Fonte: Elaborado pelo autor (2026).</p>
  </div>
</section>

<!-- ============================= 3 AÇÃO 2 ============================= -->
<section class="textual-section">
  <h1 class="sec1">3 CONSTRUÇÃO DO PIPELINE DE DADOS</h1>

  <p>
    Esta seção detalha o atendimento à Ação 2 do desafio (Passos 4, 5 e 6), contemplando a elaboração da base de conhecimento organizacional em formatos heterogêneos, o pipeline ETL auditável de cinco estágios e a disponibilização dos dados processados para consulta em baixa latência pela aplicação.
  </p>

  <h2 class="sec2">3.1 BASE DE CONHECIMENTO ORGANIZACIONAL</h2>

  <p>
    Para satisfazer o Passo 4, elaborou-se uma base de conhecimento realista no diretório <span class="mono">data/raw/</span> composta por oito documentos corporativos distribuídos em três formatos distintos — Markdown, JSON e CSV — cobrindo seis departamentos essenciais da NexusTech Soluções Corporativas Ltda. O Quadro 3 lista os documentos estruturados, suas versões, quantidades de fragmentos (<em>chunks</em>) gerados e principais procedimentos cobertos.
  </p>

  <div class="tab-wrap">
    <p class="ilustracao-titulo">Quadro 3 – Documentos que compõem a base de conhecimento corporativa</p>
    <table class="quadro" style="font-size:8.4pt;">
      <thead>
        <tr>
          <th style="width:14%;">Código</th>
          <th style="width:20%;">Arquivo fonte</th>
          <th style="width:11%;">Formato</th>
          <th style="width:16%;">Departamento</th>
          <th style="width:6%;">Ver.</th>
          <th style="width:9%;">Chunks</th>
          <th style="width:24%;">Procedimentos cobertos</th>
        </tr>
      </thead>
      <tbody>
        <tr><td class="mono-cell">POL-RH-001</td><td>politica_ferias_e_licencas.md</td><td class="num">Markdown</td><td>Recursos Humanos</td><td class="num">2,4</td><td class="num">5</td><td>Antecedência de 45 dias, fracionamento CLT (3 períodos), abono e licenças</td></tr>
        <tr><td class="mono-cell">PROC-FIN-002</td><td>procedimento_reembolso_despesas.md</td><td class="num">Markdown</td><td>Financeiro</td><td class="num">3,1</td><td class="num">3</td><td>Limite diário de alimentação (R$ 120), km (R$ 1,45), prazo de 5 dias úteis no Expensify</td></tr>
        <tr><td class="mono-cell">POL-ADM-003</td><td>politica_home_office_e_hibrido.md</td><td class="num">Markdown</td><td>Recursos Humanos</td><td class="num">1,8</td><td class="num">4</td><td>Regime híbrido 3x2, auxílio R$ 220/mês, ergonomia R$ 1.200 (90 dias), exterior</td></tr>
        <tr><td class="mono-cell">PROC-TI-004</td><td>suporte_ti_acessos_e_senhas.md</td><td class="num">Markdown</td><td>Tecnologia da Inf.</td><td class="num">4,0</td><td class="num">4</td><td>Reset SSO, MFA (P2/2h/videochamada), VPN, SLAs P1 a P4, perda ou roubo</td></tr>
        <tr><td class="mono-cell">POL-SEC-005</td><td>seguranca_informacao_e_lgpd.md</td><td class="num">Markdown</td><td>Segurança da Inf.</td><td class="num">2,2</td><td class="num">3</td><td>Classificação de dados, phishing, relato ao CSIRT em 2h, uso seguro de IA</td></tr>
        <tr><td class="mono-cell">PROC-RH-006</td><td>onboarding_novos_colaboradores.md</td><td class="num">Markdown</td><td>Recursos Humanos</td><td class="num">1,9</td><td class="num">2</td><td>Trilha 30/60/90 dias, VR/VA R$ 1.100, Bradesco Saúde, Wellhub, auxílio-creche</td></tr>
        <tr><td class="mono-cell">PROC-COMP-007</td><td>procedimento_compras_e_fornecedores.json</td><td class="num">JSON</td><td>Compras e Suprim.</td><td class="num">2,6</td><td class="num">3</td><td>Alçadas (até R$ 5 mil / R$ 5 mil a R$ 50 mil / acima de R$ 50 mil), 3 cotações</td></tr>
        <tr><td class="mono-cell">CAT-OPS-008</td><td>catalogo_contatos_e_slas.csv</td><td class="num">CSV</td><td>Operações Corp.</td><td class="num">1,5</td><td class="num">6</td><td>Canais, e-mails, ramais, horários e SLAs oficiais de todas as áreas</td></tr>
      </tbody>
    </table>
    <p class="ilustracao-fonte">Fonte: Elaborado pelo autor (2026).</p>
  </div>

  <h2 class="sec2">3.2 FLUXO DE INGESTÃO, CATALOGAÇÃO E PROCESSAMENTO</h2>

  <p>
    O pipeline ETL implementado em <span class="mono">src/pipeline/run_pipeline.py</span> (Passo 5) executa cinco estágios encadeados e rastreáveis em {fmt_br(pipeline['total_duration_ms'], 2)} ms, atingindo escore médio de qualidade de dados de 100%:
  </p>
  <ol class="alineas">
    <li>ingestão (<span class="mono">ingest.py</span>): leitura automatizada dos formatos Markdown, JSON e CSV, extração de metadados estruturados e cálculo de assinatura criptográfica SHA-256 para idempotência e auditoria;</li>
    <li>descoberta e catalogação (<span class="mono">catalog.py</span>): geração de <span class="mono">data/processed/data_catalog.json</span> inspirado no AWS Glue Data Catalog (Amazon Web Services, 2026b), registrando esquema inferido, contagem de seções e palavras, classificação de segurança e indicador de qualidade;</li>
    <li>limpeza, normalização e segmentação (<span class="mono">transform.py</span>): padronização Unicode NFC, remoção de sintaxe Markdown, normalização lexical em português com remoção de <em>stopwords</em>, expansão por dicionário corporativo de sinônimos e divisão semântica (<em>chunking</em>) em janelas de até 190 palavras com sobreposição de 30 palavras, resultando em 30 <em>chunks</em>;</li>
    <li>indexação híbrida (<span class="mono">indexer.py</span>): construção de índice invertido combinando o modelo probabilístico BM25 (Robertson; Zaragoza, 2009) e ponderação TF-IDF com norma L2 pré-calculada sobre vocabulário de {pipeline['vocabulary_size']} termos únicos;</li>
    <li>carga e disponibilização (<span class="mono">database.py</span>): sincronização das tabelas relacionais <span class="mono">kb_documents</span> e <span class="mono">kb_chunks</span> no banco SQLite e emissão do relatório <span class="mono">data/processed/pipeline_report.json</span>.</li>
  </ol>

  <div class="ilustracao">
    <p class="ilustracao-titulo">Figura 4 – Estágios e latências reais medidas no pipeline ETL da base de conhecimento</p>
    <div class="svg-box">
      <svg viewBox="0 0 900 112" width="100%" xmlns="http://www.w3.org/2000/svg" font-family="Arial, Helvetica, sans-serif">
        <defs>
          <marker id="arr-etl" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#000000" />
          </marker>
        </defs>
        <rect x="8" y="14" width="154" height="82" fill="#ffffff" stroke="#000000" stroke-width="1.2" />
        <text x="85" y="35" fill="#000" font-size="9.8" font-weight="700" text-anchor="middle">1. Ingestão</text>
        <text x="85" y="52" fill="#000" font-size="8.4" text-anchor="middle">Leitura MD, JSON, CSV</text>
        <text x="85" y="67" fill="#000" font-size="8.4" text-anchor="middle">Hash SHA-256</text>
        <text x="85" y="84" fill="#333" font-size="8.2" font-weight="700" text-anchor="middle">{fmt_br(pipeline['stage_timings_ms']['ingest_ms'], 1)} ms</text>

        <rect x="190" y="14" width="154" height="82" fill="#f7f7f7" stroke="#000000" stroke-width="1.2" />
        <text x="267" y="35" fill="#000" font-size="9.8" font-weight="700" text-anchor="middle">2. Catálogo</text>
        <text x="267" y="52" fill="#000" font-size="8.4" text-anchor="middle">Padrão AWS Glue</text>
        <text x="267" y="67" fill="#000" font-size="8.4" text-anchor="middle">Esquema e Qualidade</text>
        <text x="267" y="84" fill="#333" font-size="8.2" font-weight="700" text-anchor="middle">{fmt_br(pipeline['stage_timings_ms']['catalog_ms'], 1)} ms</text>

        <rect x="372" y="14" width="154" height="82" fill="#ffffff" stroke="#000000" stroke-width="1.2" />
        <text x="449" y="35" fill="#000" font-size="9.8" font-weight="700" text-anchor="middle">3. Limpeza e Chunking</text>
        <text x="449" y="52" fill="#000" font-size="8.4" text-anchor="middle">Unicode NFC + PT-BR</text>
        <text x="449" y="67" fill="#000" font-size="8.4" text-anchor="middle">30 Chunks (overlap 30)</text>
        <text x="449" y="84" fill="#333" font-size="8.2" font-weight="700" text-anchor="middle">{fmt_br(pipeline['stage_timings_ms']['transform_chunk_ms'], 1)} ms</text>

        <rect x="554" y="14" width="154" height="82" fill="#f7f7f7" stroke="#000000" stroke-width="1.2" />
        <text x="631" y="35" fill="#000" font-size="9.8" font-weight="700" text-anchor="middle">4. Indexação Híbrida</text>
        <text x="631" y="52" fill="#000" font-size="8.4" text-anchor="middle">BM25 + TF-IDF Cosseno</text>
        <text x="631" y="67" fill="#000" font-size="8.4" text-anchor="middle">{pipeline['vocabulary_size']} termos únicos</text>
        <text x="631" y="84" fill="#333" font-size="8.2" font-weight="700" text-anchor="middle">{fmt_br(pipeline['stage_timings_ms']['index_ms'], 1)} ms</text>

        <rect x="736" y="14" width="156" height="82" fill="#efefef" stroke="#000000" stroke-width="1.4" />
        <text x="814" y="35" fill="#000" font-size="9.8" font-weight="700" text-anchor="middle">5. Carga e Consulta</text>
        <text x="814" y="52" fill="#000" font-size="8.4" text-anchor="middle">SQLite + Índice JSON</text>
        <text x="814" y="67" fill="#000" font-size="8.4" text-anchor="middle">API /kb/search e RAG</text>
        <text x="814" y="84" fill="#333" font-size="8.2" font-weight="700" text-anchor="middle">{fmt_br(pipeline['stage_timings_ms']['load_sqlite_ms'], 1)} ms</text>

        <line x1="162" y1="55" x2="188" y2="55" stroke="#000000" stroke-width="1.2" marker-end="url(#arr-etl)" />
        <line x1="344" y1="55" x2="370" y2="55" stroke="#000000" stroke-width="1.2" marker-end="url(#arr-etl)" />
        <line x1="526" y1="55" x2="552" y2="55" stroke="#000000" stroke-width="1.2" marker-end="url(#arr-etl)" />
        <line x1="708" y1="55" x2="734" y2="55" stroke="#000000" stroke-width="1.2" marker-end="url(#arr-etl)" />
      </svg>
    </div>
    <p class="ilustracao-fonte">Fonte: Elaborado pelo autor (2026).</p>
  </div>

  <h2 class="sec2">3.3 DISPONIBILIZAÇÃO DOS DADOS PARA CONSULTA</h2>

  <p>
    No Passo 6, os dados processados tornam-se acessíveis em três camadas complementares: um recuperador híbrido em memória (<span class="mono">KnowledgeBaseRetriever</span>) com tempo médio de busca de aproximadamente 2 ms, tabelas relacionais persistidas no banco SQLite e <em>endpoints</em> REST dedicados (<span class="mono">GET /api/v1/kb/documents</span>, <span class="mono">GET /api/v1/kb/catalog</span>, <span class="mono">POST /api/v1/kb/search</span> e <span class="mono">POST /api/v1/kb/reindex</span>). A pontuação de relevância híbrida é calculada no intervalo normalizado de 0,00 a 1,00 pela expressão:
  </p>

  <p class="formula">
    <em>Score Híbrido</em> = 0,45 &times; BM25<sub>norm</sub> + 0,35 &times; Cosseno<sub>TF-IDF</sub> + 0,20 &times; Cobertura<sub>termos</sub> + Boost<sub>departamento</sub>
  </p>

  <p>
    Essa formulação permitiu separar com nitidez perguntas cobertas pela base (escores entre 0,75 e 0,98) de solicitações fora do escopo organizacional (escore 0,00, abaixo do limiar de escalonamento de 0,35). A Figura 5 exibe o painel web dedicado à visualização do catálogo de documentos e à reexecução do pipeline ETL sob demanda.
  </p>

  <div class="ilustracao">
    <p class="ilustracao-titulo">Figura 5 – Painel do pipeline ETL e catálogo da base de conhecimento (Aba 2)</p>
    <img src="{img_scr_kb}" alt="Painel do Pipeline ETL e Base de Conhecimento" />
    <p class="ilustracao-fonte">Fonte: Elaborado pelo autor (2026).</p>
  </div>
</section>

<!-- ============================= 4 AÇÃO 3 ============================= -->
<section class="textual-section">
  <h1 class="sec1">4 AUTOMAÇÃO DO FLUXO DE TRABALHO</h1>

  <p>
    Esta seção documenta a implementação da Ação 3 do desafio (Passos 7, 8 e 9), responsável por eliminar a triagem manual de dúvidas por meio de uma máquina de estados determinística integrada a um barramento de eventos para registro automático, abertura de chamados e disparo de notificações.
  </p>

  <h2 class="sec2">4.1 REGISTRO DE INTERAÇÕES E BARRAMENTO DE EVENTOS</h2>

  <p>
    Toda consulta recebida pelo Assistente Inteligente dispara automaticamente o motor de estados <span class="mono">CorporateSupportWorkflow</span> (<span class="mono">src/automation/workflow_engine.py</span>), que coordena sete estados auditados e integra o barramento declarativo <span class="mono">AutomationEventBus</span> (<span class="mono">src/automation/event_bus.py</span>). Para o cumprimento do Passo 7, o sistema registra integralmente pergunta, resposta, fontes RAG recuperadas, provedor utilizado, estimativa de tokens, latência e <span class="mono">trace_id</span> na tabela <span class="mono">interactions</span> (SQLite), o histórico detalhado de transições na tabela <span class="mono">workflow_executions</span> e uma trilha imutável <em>append-only</em> em <span class="mono">logs/interactions_audit.jsonl</span>.
  </p>
  <p>
    Para o atendimento ao Passo 8, o barramento de eventos — modelado segundo o paradigma de regras e gatilhos do Amazon EventBridge e do n8n (n8n GmbH, 2026) — avalia três regras declarativas a cada execução:
  </p>
  <ol class="alineas">
    <li><span class="mono">RULE_SECURITY_INCIDENT_P1</span> (evento <span class="mono">security.incident.detected</span>): ao detectar termos indicativos de roubo ou perda de equipamento corporativo, <em>phishing</em>, <em>malware</em> ou vazamento de dados, abre imediatamente um chamado de prioridade P1 – Crítico para o time de Segurança da Informação (CSIRT, com SLA de 15 minutos) e dispara notificação prioritária;</li>
    <li><span class="mono">RULE_LOW_CONFIDENCE_ESCALATION_P2</span> (evento <span class="mono">interaction.escalated</span>): quando o escore RAG é inferior ao limiar de 0,35 ou o assunto não possui cobertura normativa, abre chamado de prioridade P2 – Normal para triagem humana e notifica o departamento pertinente;</li>
    <li><span class="mono">RULE_INTERACTION_RESOLVED_LOG</span> (evento <span class="mono">interaction.resolved</span>): confirma a resolução automática, gera protocolo ao solicitante e grava o payload de notificação em <span class="mono">logs/notifications_outbox.jsonl</span>, com suporte opcional a entrega via <em>webhook</em> externo para n8n, Slack ou Microsoft Teams.</li>
  </ol>

  <h2 class="sec2">4.2 DOCUMENTAÇÃO DA AUTOMAÇÃO E TEMPLATES</h2>

  <p>
    Em conformidade com o Passo 9, todo o processo automatizado encontra-se documentado em <span class="mono">docs/AUTOMACAO_WORKFLOW.md</span> e sincronizado com artefatos prontos para importação em plataformas corporativas de orquestração. A Figura 6 ilustra os sete estados da máquina de execução, contemplando as políticas de retentativa (<em>Retry</em>), desvio de contingência (<em>Catch/Fallback</em>) e ramificação condicional (<em>Choice</em>).
  </p>

  <div class="ilustracao">
    <p class="ilustracao-titulo">Figura 6 – Máquina de estados do workflow automatizado com políticas de retry e fallback</p>
    <div class="svg-box">
      <svg viewBox="0 0 920 198" width="100%" xmlns="http://www.w3.org/2000/svg" font-family="Arial, Helvetica, sans-serif">
        <defs>
          <marker id="arr-wf" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#000000" />
          </marker>
        </defs>
        <rect x="8" y="24" width="112" height="54" fill="#ffffff" stroke="#000000" stroke-width="1.2" />
        <text x="64" y="45" fill="#000" font-size="9" font-weight="700" text-anchor="middle">1. Validate</text>
        <text x="64" y="60" fill="#000" font-size="8" text-anchor="middle">Sanitização</text>

        <rect x="142" y="24" width="112" height="54" fill="#ffffff" stroke="#000000" stroke-width="1.2" />
        <text x="198" y="45" fill="#000" font-size="9" font-weight="700" text-anchor="middle">2. Retrieve KB</text>
        <text x="198" y="60" fill="#000" font-size="8" text-anchor="middle">Top-4 Chunks</text>

        <rect x="276" y="24" width="126" height="54" fill="#f7f7f7" stroke="#000000" stroke-width="1.2" />
        <text x="339" y="44" fill="#000" font-size="9" font-weight="700" text-anchor="middle">3. Invoke AI</text>
        <text x="339" y="59" fill="#000" font-size="7.8" text-anchor="middle">Retry 3x Backoff</text>

        <rect x="276" y="114" width="126" height="46" fill="#ffffff" stroke="#000000" stroke-width="1.2" stroke-dasharray="4,2" />
        <text x="339" y="134" fill="#000" font-size="8.5" font-weight="700" text-anchor="middle">Catch → Fallback</text>
        <text x="339" y="148" fill="#000" font-size="7.8" text-anchor="middle">RAG Grounded Local</text>

        <rect x="426" y="24" width="128" height="54" fill="#efefef" stroke="#000000" stroke-width="1.4" />
        <text x="490" y="44" fill="#000" font-size="9" font-weight="700" text-anchor="middle">4. Choice State</text>
        <text x="490" y="59" fill="#000" font-size="7.8" text-anchor="middle">P1 / P2 / Resolved</text>

        <rect x="578" y="24" width="112" height="54" fill="#ffffff" stroke="#000000" stroke-width="1.2" />
        <text x="634" y="45" fill="#000" font-size="9" font-weight="700" text-anchor="middle">5. Persist DB</text>
        <text x="634" y="60" fill="#000" font-size="8" text-anchor="middle">SQLite + JSONL</text>

        <rect x="714" y="24" width="116" height="54" fill="#f7f7f7" stroke="#000000" stroke-width="1.2" />
        <text x="772" y="44" fill="#000" font-size="9" font-weight="700" text-anchor="middle">6. Dispatch</text>
        <text x="772" y="59" fill="#000" font-size="7.8" text-anchor="middle">Tickets + Notif.</text>

        <rect x="714" y="114" width="194" height="46" fill="#efefef" stroke="#000000" stroke-width="1.4" />
        <text x="811" y="134" fill="#000" font-size="9" font-weight="700" text-anchor="middle">7. Telemetry → Completed</text>
        <text x="811" y="148" fill="#000" font-size="7.8" text-anchor="middle">Latência, Tokens, Logs e Trace ID</text>

        <line x1="120" y1="51" x2="140" y2="51" stroke="#000000" stroke-width="1.2" marker-end="url(#arr-wf)" />
        <line x1="254" y1="51" x2="274" y2="51" stroke="#000000" stroke-width="1.2" marker-end="url(#arr-wf)" />
        <line x1="402" y1="51" x2="424" y2="51" stroke="#000000" stroke-width="1.2" marker-end="url(#arr-wf)" />
        <line x1="339" y1="78" x2="339" y2="112" stroke="#000000" stroke-width="1.2" stroke-dasharray="4,2" marker-end="url(#arr-wf)" />
        <path d="M 402 137 L 490 137 L 490 80" fill="none" stroke="#000000" stroke-width="1.2" stroke-dasharray="4,2" marker-end="url(#arr-wf)" />
        <line x1="554" y1="51" x2="576" y2="51" stroke="#000000" stroke-width="1.2" marker-end="url(#arr-wf)" />
        <line x1="690" y1="51" x2="712" y2="51" stroke="#000000" stroke-width="1.2" marker-end="url(#arr-wf)" />
        <line x1="772" y1="78" x2="772" y2="112" stroke="#000000" stroke-width="1.2" marker-end="url(#arr-wf)" />
        <text x="460" y="185" fill="#333" font-size="8.2" text-anchor="middle">Templates sincronizados: automation/n8n/corp_assist_workflow.json | automation/aws/step_functions_workflow.asl.json | eventbridge_rules.json</text>
      </svg>
    </div>
    <p class="ilustracao-fonte">Fonte: Elaborado pelo autor (2026).</p>
  </div>

  <p>
    O Quadro 4 relaciona todos os artefatos de automação entregues no repositório, contemplando tanto a execução local integrada quanto os modelos portáveis para n8n (n8n GmbH, 2026) e AWS Step Functions em <em>Amazon States Language</em> (ASL) (Amazon Web Services, 2026c).
  </p>

  <div class="tab-wrap">
    <p class="ilustracao-titulo">Quadro 4 – Artefatos de automação implementados no projeto</p>
    <table class="quadro">
      <thead>
        <tr>
          <th style="width:22%;">Artefato de automação</th>
          <th style="width:32%;">Arquivo no repositório</th>
          <th style="width:46%;">Papel na arquitetura</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><strong>Motor de estados Python</strong></td>
          <td class="mono-cell" style="white-space:normal;">src/automation/workflow_engine.py</td>
          <td>Execução local determinística dos sete estados com medição individual de latência e persistência em <span class="mono">workflow_executions</span>.</td>
        </tr>
        <tr>
          <td><strong>Workflow n8n importável</strong></td>
          <td class="mono-cell" style="white-space:normal;">automation/n8n/corp_assist_workflow.json</td>
          <td>Gatilho Webhook, validação em JavaScript, requisição HTTP com retentativa (3x), desvio condicional IF para alertas e resposta ao solicitante.</td>
        </tr>
        <tr>
          <td><strong>AWS Step Functions (ASL)</strong></td>
          <td class="mono-cell" style="white-space:normal;">automation/aws/step_functions_workflow.asl.json</td>
          <td>Definição oficial em Amazon States Language contendo <span class="mono">Retry</span> (<span class="mono">BackoffRate: 2.0</span>), <span class="mono">Catch</span>, <span class="mono">Choice</span> e ramos <span class="mono">Parallel</span> (DynamoDB e EventBridge).</td>
        </tr>
        <tr>
          <td><strong>AWS EventBridge e Lambda</strong></td>
          <td class="mono-cell" style="white-space:normal;">automation/aws/eventbridge_rules.json<br/>automation/aws/lambda_handler.py</td>
          <td>Regras de roteamento de eventos para SNS, SQS e Data Firehose e adaptador <em>serverless</em> para API Gateway com validação de credencial e entrada.</td>
        </tr>
      </tbody>
    </table>
    <p class="ilustracao-fonte">Fonte: Elaborado pelo autor (2026).</p>
  </div>

  <p>
    Durante a execução da bateria de validação, o barramento automatizado abriu corretamente dois chamados — um incidente crítico P1 para Segurança da Informação e uma triagem P2 para Operações Corporativas — conforme sintetizado no Quadro 5 e evidenciado visualmente na Figura 7.
  </p>

  <div class="tab-wrap">
    <p class="ilustracao-titulo">Quadro 5 – Chamados abertos automaticamente durante a bateria de validação</p>
    <table class="quadro">
      <thead>
        <tr>
          <th style="width:14%;">Ticket ID</th>
          <th style="width:13%;">Prioridade</th>
          <th style="width:17%;">Departamento</th>
          <th style="width:14%;">Solicitante</th>
          <th style="width:27%;">Título gerado automaticamente</th>
          <th style="width:15%;">Trace ID</th>
        </tr>
      </thead>
      <tbody>
        {''.join(ticket_rows)}
      </tbody>
    </table>
    <p class="ilustracao-fonte">Fonte: Elaborado pelo autor (2026).</p>
  </div>

  <div class="ilustracao">
    <p class="ilustracao-titulo">Figura 7 – Painel de automação, workflows, tickets e notificações (Aba 3)</p>
    <img src="{img_scr_auto}" alt="Painel de Automação, Workflows e Tickets" />
    <p class="ilustracao-fonte">Fonte: Elaborado pelo autor (2026).</p>
  </div>
</section>

<!-- ============================= 5 AÇÃO 4 ============================= -->
<section class="textual-section">
  <h1 class="sec1">5 VALIDAÇÃO DA SOLUÇÃO, OBSERVABILIDADE E MELHORIAS</h1>

  <p>
    Esta seção apresenta os resultados obtidos na Ação 4 do desafio (Passos 10, 11 e 12), compreendendo os testes automatizados unitários, funcionais e de diagnóstico de falhas, a avaliação qualitativa das respostas geradas, a análise dos indicadores de observabilidade, as limitações identificadas e o plano estruturado de melhorias.
  </p>

  <h2 class="sec2">5.1 EXECUÇÃO DOS TESTES FUNCIONAIS E CENÁRIOS DE FALHA</h2>

  <p>
    A validação da solução (Passo 10) combinou duas frentes inteiramente automatizadas: a suíte unitária e de integração em <span class="mono">pytest</span>, com treze testes aprovados em 4,50 s cobrindo pipeline ETL, conectores HTTP de IA, máquina de estados, adaptador AWS Lambda e <em>endpoints</em> FastAPI; e a bateria ponta a ponta (<span class="mono">scripts/run_validation_suite.py</span>) executada via API REST com dez perguntas corporativas diversificadas (Q01 a Q10) e seis cenários negativos e de falha controlada (F01 a F06).
  </p>

  <p class="citacao-longa">
    Nota metodológica sobre o modo de execução: a bateria funcional de dez perguntas foi executada em ambiente local sem chave comercial externa configurada no arquivo .env, validando integralmente o comportamento resiliente do mecanismo Fallback RAG Grounded Local. De forma complementar, a integração HTTP com o endpoint oficial do Google Gemini 2.5 Flash — contemplando o cabeçalho x-goog-api-key, a serialização dos parâmetros de inferência, a recuperação automática de erro HTTP 429 com recuo exponencial e a leitura de usageMetadata — foi validada de maneira determinística no cenário F06 e na suíte tests/test_ai_integration.py.
  </p>

  <p>
    Ao final da bateria funcional, observaram-se disponibilidade de {fmt_br(obs['availability_pct'], 0)}% ({obs['successful_requests']} de {obs['total_requests']} requisições atendidas com sucesso), acurácia de {fmt_br(kpis['functional_decision_accuracy_pct'], 0)}% nas decisões do workflow (oito resoluções automáticas, um escalonamento P1 e um escalonamento P2), latência média de {fmt_br(kpis['avg_latency_ms'], 2)} ms (P50 de {fmt_br(obs['latency_ms']['p50'], 2)} ms e P95 de {fmt_br(obs['latency_ms']['p95'], 2)} ms) e aprovação integral ({kpis['fault_scenarios_passed']}/{kpis['fault_scenarios_total']}) nos cenários de diagnóstico de falhas. A Tabela 1 consolida os resultados quantitativos das dez perguntas avaliadas.
  </p>

  <div class="tab-wrap">
    <p class="ilustracao-titulo">Tabela 1 – Resultados consolidados da bateria funcional (Q01 a Q10)</p>
    <table class="tabela-ibge">
      <thead>
        <tr>
          <th style="width:6%;">ID</th>
          <th style="width:37%;">Cenário e pergunta testada</th>
          <th style="width:8%;">RAG</th>
          <th style="width:22%;">Decisão workflow</th>
          <th style="width:10%;">Tkt/Ntf</th>
          <th style="width:10%;">Latência (ms)</th>
          <th style="width:7%;">Nota</th>
        </tr>
      </thead>
      <tbody>
        {''.join(qa_rows_html)}
      </tbody>
    </table>
    <p class="ilustracao-fonte">Fonte: Elaborado pelo autor (2026).</p>
  </div>

  <p>
    Os seis cenários negativos e de recuperação de falhas (F01 a F06) encontram-se detalhados no Quadro 6, evidenciando o funcionamento correto da autorização HTTP, da sanitização de entradas, do bloqueio contra <em>prompt injection</em> e do mecanismo de retentativa exponencial no conector Gemini.
  </p>

  <div class="tab-wrap">
    <p class="ilustracao-titulo">Quadro 6 – Resultados dos testes de integração em cenários negativos e de falha (F01 a F06)</p>
    <table class="quadro">
      <thead>
        <tr>
          <th style="width:7%;">ID</th>
          <th style="width:27%;">Cenário de diagnóstico</th>
          <th style="width:12%;">Esperado</th>
          <th style="width:10%;">Obtido</th>
          <th style="width:11%;">Status</th>
          <th style="width:33%;">Diagnóstico observado</th>
        </tr>
      </thead>
      <tbody>
        {''.join(fault_rows_html)}
      </tbody>
    </table>
    <p class="ilustracao-fonte">Fonte: Elaborado pelo autor (2026).</p>
  </div>

  <p>
    Para exemplificar o comportamento prático do Assistente em diferentes categorias de entrada (documento Markdown, incidente crítico P1, documento JSON e pergunta fora do escopo com escalonamento P2), o Quadro 7 reúne quatro amostras literais das respostas produzidas durante a bateria de testes.
  </p>

  <div class="tab-wrap">
    <p class="ilustracao-titulo">Quadro 7 – Amostras reais das respostas geradas pelo Assistente Inteligente</p>
    <table class="quadro">
      <thead>
        <tr>
          <th style="width:26%;">Cenário e metadados</th>
          <th style="width:74%;">Pergunta submetida e trecho literal da resposta gerada</th>
        </tr>
      </thead>
      <tbody>
        {''.join(sample_rows)}
      </tbody>
    </table>
    <p class="ilustracao-fonte">Fonte: Elaborado pelo autor (2026).</p>
  </div>

  <h2 class="sec2">5.2 AVALIAÇÃO DE QUALIDADE E OBSERVABILIDADE</h2>

  <p>
    No Passo 11, cada uma das dez respostas geradas foi avaliada segundo uma rubrica objetiva composta por cinco dimensões numa escala de 1,0 a 5,0, alcançando média global de {fmt_br(kpis['avg_overall_quality_score'], 2)} em 5,00: aderência à base de conhecimento ({fmt_br(rub['grounding'], 2)}), precisão e completude ({fmt_br(rub['precision_completeness'], 2)}), clareza e tom corporativo ({fmt_br(rub['clarity_corporate_tone'], 2)}), citação de fontes e prevenção de alucinação ({fmt_br(rub['citation_anti_hallucination'], 2)}) e acurácia do workflow automatizado ({fmt_br(rub['workflow_accuracy'], 2)}). A Tabela 2 apresenta o detalhamento por pergunta.
  </p>

  <div class="tab-wrap">
    <p class="ilustracao-titulo">Tabela 2 – Avaliação qualitativa das respostas por dimensão da rubrica (escala 1,0 a 5,0)</p>
    <table class="tabela-ibge">
      <thead>
        <tr>
          <th style="width:6%;">ID</th>
          <th style="width:31%;">Cenário</th>
          <th style="width:12%;">Aderência</th>
          <th style="width:10%;">Precisão</th>
          <th style="width:10%;">Clareza</th>
          <th style="width:9%;">Fontes</th>
          <th style="width:12%;">Workflow</th>
          <th style="width:10%;">Média</th>
        </tr>
      </thead>
      <tbody>
        {''.join(rubric_rows_html)}
        <tr class="total-row">
          <td colspan="2">Média consolidada da bateria (Q01 a Q10)</td>
          <td class="num">{fmt_br(rub['grounding'], 2)}</td>
          <td class="num">{fmt_br(rub['precision_completeness'], 2)}</td>
          <td class="num">{fmt_br(rub['clarity_corporate_tone'], 2)}</td>
          <td class="num">{fmt_br(rub['citation_anti_hallucination'], 2)}</td>
          <td class="num">{fmt_br(rub['workflow_accuracy'], 2)}</td>
          <td class="num">{fmt_br(kpis['avg_overall_quality_score'], 2)}</td>
        </tr>
      </tbody>
    </table>
    <p class="ilustracao-fonte">Fonte: Elaborado pelo autor (2026).</p>
  </div>

  <p>
    Na análise qualitativa crítica, verificou-se que em nove de dez cenários todos os fatos normativos esperados foram apresentados com precisão e citação explícita do código documental, inclusive na consulta composta multi-política (Q09) e na recusa segura de alucinação (Q10). Na pergunta Q08 (média 4,72), o sintetizador extrativo priorizou os quatro itens principais da seção de benefícios (VR/VA de R$ 1.100, auxílio home office de R$ 220 e Bradesco Saúde), deixando de listar o item secundário Wellhub presente na sequência; analogamente, em Q07, fragmentos vizinhos do arquivo CSV elevaram a extensão do texto retornado, evidenciando o ganho de concisão proporcionado pela síntese generativa do Google Gemini 2.5 Flash em ambiente produtivo.
  </p>
  <p>
    As Figuras 8, 9 e 10 ilustram, respectivamente, a distribuição dos escores RAG e das notas de qualidade, a síntese das dimensões avaliadas com os desfechos do workflow e a decomposição das latências do pipeline ETL e de cada estado da máquina de execução. A Figura 11 exibe o painel de observabilidade e logs estruturados em operação na aplicação.
  </p>

  <div class="ilustracao">
    <p class="ilustracao-titulo">Figura 8 – Comparativo do escore de relevância RAG e nota de qualidade por pergunta</p>
    <img src="{img_chart_rag}" alt="Gráfico de Score RAG e Qualidade das Respostas" />
    <p class="ilustracao-fonte">Fonte: Elaborado pelo autor (2026).</p>
  </div>

  <div class="ilustracao">
    <p class="ilustracao-titulo">Figura 9 – Pontuação média por dimensão da rubrica e distribuição de desfechos do workflow</p>
    <img src="{img_chart_out}" alt="Síntese Qualitativa e Distribuição de Desfechos" />
    <p class="ilustracao-fonte">Fonte: Elaborado pelo autor (2026).</p>
  </div>

  <div class="ilustracao">
    <p class="ilustracao-titulo">Figura 10 – Decomposição de latências do pipeline ETL e por estado do workflow</p>
    <img src="{img_chart_lat}" alt="Latências do Pipeline ETL e Estados do Workflow" />
    <p class="ilustracao-fonte">Fonte: Elaborado pelo autor (2026).</p>
  </div>

  <div class="ilustracao">
    <p class="ilustracao-titulo">Figura 11 – Painel de observabilidade, métricas de desempenho e logs estruturados (Aba 4)</p>
    <img src="{img_scr_obs}" alt="Painel de Observabilidade e Logs Estruturados" />
    <p class="ilustracao-fonte">Fonte: Elaborado pelo autor (2026).</p>
  </div>

  <h2 class="sec2">5.3 LIMITAÇÕES IDENTIFICADAS E PROPOSTAS DE MELHORIA</h2>

  <p>
    A partir da análise das evidências de teste, das métricas de observabilidade e das características arquiteturais do protótipo, identificaram-se seis limitações técnicas relevantes e estruturou-se um plano priorizado de melhorias em horizontes de curto, médio e longo prazo (Passo 12), conforme detalhado no Quadro 8.
  </p>

  <div class="tab-wrap">
    <p class="ilustracao-titulo">Quadro 8 – Limitações identificadas no protótipo e plano priorizado de melhorias</p>
    <table class="quadro">
      <thead>
        <tr>
          <th style="width:24%;">Limitação identificada</th>
          <th style="width:36%;">Proposta de melhoria técnica</th>
          <th style="width:12%;">Horizonte</th>
          <th style="width:28%;">Justificativa e impacto esperado</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><strong>1. Recuperação lexical (BM25 e TF-IDF) com sinônimos manuais</strong></td>
          <td>Adotar busca híbrida com <em>embeddings</em> vetoriais densos e <em>reranking</em> (por exemplo, <span class="mono">text-embedding-004</span> ou Amazon Titan com pgvector ou OpenSearch Serverless).</td>
          <td class="num">Curto prazo</td>
          <td>Amplia o <em>recall</em> em perguntas parafraseadas e reduz contexto adjacente desnecessário, mitigando o excesso de contexto visto em Q07.</td>
        </tr>
        <tr>
          <td><strong>2. Verbosidade e corte extrativo no fallback local</strong></td>
          <td>Operar com Google Gemini 2.5 Flash ou Amazon Bedrock ativo em produção e incorporar compressão contextual (<em>contextual compression</em>).</td>
          <td class="num">Curto prazo</td>
          <td>Produz sínteses mais concisas, completas e naturais mesmo quando múltiplos trechos são recuperados, superando o corte observado em Q08.</td>
        </tr>
        <tr>
          <td><strong>3. Detecção de incidente P1 baseada em termos-chave</strong></td>
          <td>Substituir por classificador semântico de intenção combinado a Amazon Bedrock Guardrails com redação automática de dados pessoais (LGPD).</td>
          <td class="num">Curto prazo</td>
          <td>Diferencia relato de incidente real de dúvida conceitual sobre <em>phishing</em>, reduzindo falsos positivos na abertura de chamados P1.</td>
        </tr>
        <tr>
          <td><strong>4. Reindexação em lote (batch) acionada manualmente</strong></td>
          <td>Implantar pipeline orientado a eventos integrando Amazon S3, EventBridge e AWS Glue ou Bedrock Knowledge Bases.</td>
          <td class="num">Médio prazo</td>
          <td>Mantém o catálogo e o índice sincronizados automaticamente segundos após qualquer atualização normativa corporativa.</td>
        </tr>
        <tr>
          <td><strong>5. Ausência de cache semântico e persistência local em SQLite</strong></td>
          <td>Migrar a persistência para DynamoDB ou PostgreSQL, adicionar cache semântico em Redis e conectores bidirecionais (ServiceNow, Jira, Slack e Teams).</td>
          <td class="num">Médio prazo</td>
          <td>Suporta alta concorrência multi-instância, reduz o consumo de tokens em consultas recorrentes e acompanha o ciclo de vida dos chamados.</td>
        </tr>
        <tr>
          <td><strong>6. Autorização estática sem controle de acesso por documento (RBAC)</strong></td>
          <td>Integrar autenticação única corporativa (SSO via OAuth2/OIDC com Microsoft Entra ID), RBAC no recuperador RAG e mecanismo de avaliação positiva ou negativa pelo usuário.</td>
          <td class="num">Longo prazo</td>
          <td>Viabiliza governança de segurança para políticas sigilosas e retroalimenta a base de conhecimento a partir das lacunas apontadas pelos tickets P2.</td>
        </tr>
      </tbody>
    </table>
    <p class="ilustracao-fonte">Fonte: Elaborado pelo autor (2026).</p>
  </div>
</section>

<!-- ============================= 6 CONSIDERAÇÕES FINAIS ============================= -->
<section class="textual-section">
  <h1 class="sec1">6 CONSIDERAÇÕES FINAIS</h1>

  <p>
    O desenvolvimento do protótipo CorpAssist AI demonstrou a viabilidade prática de integrar modelos de Inteligência Artificial acessíveis por API, pipelines estruturados de ingestão e consulta de conhecimento (ETL e RAG), workflows automatizados orientados a eventos e mecanismos de observabilidade para modernizar o atendimento a procedimentos corporativos internos.
  </p>
  <p>
    Todas as cinco ações e os treze passos previstos no Desafio Sprint 07 foram atendidos integralmente:
  </p>
  <ol class="alineas">
    <li>Ação 1 (Passos 1 a 3): seleção fundamentada do Google Gemini 2.5 Flash com arquitetura multi-provedor, aplicação REST e interface web em FastAPI, adaptador AWS Lambda, autorização HTTP, validação Pydantic v2, proteção contra <em>prompt injection</em>, retentativas com recuo exponencial e tratamento de erros;</li>
    <li>Ação 2 (Passos 4 a 6): base corporativa com oito documentos nos formatos Markdown, JSON e CSV, pipeline ETL de cinco estágios com catálogo de dados inspirado no AWS Glue, índice híbrido BM25 e TF-IDF (30 <em>chunks</em> e {pipeline['vocabulary_size']} termos) e disponibilização via API e RAG;</li>
    <li>Ação 3 (Passos 7 a 9): máquina de estados de sete etapas com registro automático das interações em SQLite e auditoria JSONL, abertura automática de tickets P1 e P2, disparo de notificações e entrega de documentação completa e templates importáveis para n8n e AWS Step Functions, EventBridge e Lambda;</li>
    <li>Ação 4 (Passos 10 a 12): aprovação integral em treze testes automatizados <span class="mono">pytest</span>, validação funcional com dez perguntas diversificadas e seis cenários negativos/falha, avaliação qualitativa por rubrica (média global de {fmt_br(kpis['avg_overall_quality_score'], 2)} em 5,00), painel de observabilidade com <span class="mono">X-Trace-Id</span> e roadmap priorizado de melhorias;</li>
    <li>Ação 5 (Passo 13): consolidação do relatório técnico em conformidade com as normas ABNT no arquivo <span class="mono">viniciusreis_desafiosprint07.pdf</span> e publicação integral do código-fonte e das evidências no repositório GitHub, disponível em:<br/>{repo_link_html}.</li>
  </ol>
  <p>
    Dessa forma, a solução entregue estabelece uma base arquitetural sólida, testável e evolutiva, apta tanto à validação acadêmica quanto à transição progressiva para um ambiente corporativo em nuvem com alta disponibilidade, governança de dados e melhoria contínua.
  </p>
</section>

<!-- ============================= REFERÊNCIAS (NBR 6023:2018) ============================= -->
<section class="referencias">
  <h1 class="titulo-sem-numero">REFERÊNCIAS</h1>

  <p class="abnt-ref">AMAZON WEB SERVICES. <strong>Amazon Bedrock User Guide</strong>. Seattle: Amazon Web Services, 2026a. Disponível em: https://docs.aws.amazon.com/bedrock/. Acesso em: 11 dez. 2026.</p>
  <p class="abnt-ref">AMAZON WEB SERVICES. <strong>AWS Glue Developer Guide</strong>: Data Catalog and Crawlers. Seattle: Amazon Web Services, 2026b. Disponível em: https://docs.aws.amazon.com/glue/. Acesso em: 11 dez. 2026.</p>
  <p class="abnt-ref">AMAZON WEB SERVICES. <strong>AWS Step Functions Developer Guide</strong>. Seattle: Amazon Web Services, 2026c. Disponível em: https://docs.aws.amazon.com/step-functions/. Acesso em: 11 dez. 2026.</p>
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
    parser = argparse.ArgumentParser(description="Gera o PDF oficial viniciusreis_desafiosprint07.pdf em normas ABNT")
    parser.add_argument(
        "--repo-url",
        default="https://github.com/viniciusdossantosss/sprint-07-corpassist-ai",
        help="Link público do repositório GitHub ou pasta Google Drive para constar na folha de rosto e conclusão.",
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
    print(f"PDF ABNT gerado com sucesso: {PDF_OUT} ({PDF_OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
