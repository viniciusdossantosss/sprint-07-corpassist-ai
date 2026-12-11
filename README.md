# CorpAssist AI — Assistente Inteligente de Procedimentos Corporativos

**Desafio Sprint 07 — Integração de Sistemas e Automação com IA**  
**Autor:** Vinicius Reis  
**Empresa-cenário:** NexusTech Soluções Corporativas Ltda.

---

## 1. Visão Geral da Solução

O **CorpAssist AI** é um protótipo funcional completo de **Assistente Inteligente Corporativo** desenvolvido para automatizar o atendimento de solicitações internas relacionadas a procedimentos organizacionais (RH, Financeiro, TI, Segurança da Informação/LGPD, Compras e Operações).

A solução integra ponta a ponta todas as 5 Ações e 13 Passos da Sprint 07:

- **Ação 1 — Integração com Serviço de IA (Passos 1–3):**
  - Seleção técnica fundamentada do **Google Gemini 2.5 Flash** via API REST oficial, com arquitetura multi-provedor (Strategy Pattern) também compatível com **OpenAI GPT-4o-mini**, **Amazon Bedrock (Amazon Nova / Claude)** e **Fallback RAG Grounded Local** para resiliência operacional.
  - Aplicação web e API REST em **FastAPI** com autenticação (`X-API-Key` e `Authorization: Bearer`), controle de taxa (Rate Limit), validação rigorosa via **Pydantic v2** (incluindo proteção contra *prompt injection* e XSS), parâmetros de inferência configuráveis (`temperature`, `top_p`, `max_output_tokens`), retentativas automáticas (*exponential backoff*) e mapeamento semântico de erros HTTP (`401`, `422`, `429`, `502`, `503`, `504`).
- **Ação 2 — Pipeline de Dados e Base de Conhecimento (Passos 4–6):**
  - Base de conhecimento corporativa realista com **8 documentos** em formatos heterogêneos (**Markdown, JSON e CSV**).
  - Pipeline ETL auditável de 5 estágios: **Ingestão + SHA-256 → Descoberta e Catalogação (padrão AWS Glue Data Catalog) → Limpeza, Normalização PT-BR e Chunking Semântico → Indexação Híbrida BM25 + TF-IDF → Carga Relacional em SQLite + Consulta RAG**.
- **Ação 3 — Automação do Fluxo de Trabalho (Passos 7–9):**
  - Motor executável de máquina de estados (`CorporateSupportWorkflow`) com **7 estados rastreados**, política de *Retry* e *Catch/Fallback*, registro automático em SQLite e auditoria append-only (`logs/interactions_audit.jsonl`).
  - Barramento de eventos baseado em regras declarativas (`AutomationEventBus`) que abre **tickets automáticos** (`P1 - Crítico` para incidentes de segurança e `P2 - Normal` para dúvidas fora da base) e dispara **notificações** (outbox JSONL + suporte a Webhook real).
  - Templates prontos e importáveis para **n8n** (`automation/n8n/corp_assist_workflow.json`), **AWS Step Functions ASL** (`automation/aws/step_functions_workflow.asl.json`), **AWS EventBridge** (`automation/aws/eventbridge_rules.json`) e **AWS Lambda** (`automation/aws/lambda_handler.py`).
- **Ação 4 — Validação, Observabilidade e Melhorias (Passos 10–12):**
  - Suíte automatizada `pytest` com **13 testes unitários e de integração** (100% aprovados).
  - Bateria funcional com **10 perguntas diversificadas** + **6 cenários negativos/falha**, avaliação quantitativa em rubrica 1–5 (**média 4,90/5,00**), gráficos de desempenho/qualidade e análise estruturada de limitações e melhorias.
- **Ação 5 — Entregável Final (Passo 13):**
  - Relatório completo em PDF: [`viniciusreis_desafiosprint07.pdf`](./viniciusreis_desafiosprint07.pdf).

---

## 2. Estrutura do Projeto

```text
Sprint-07/
├── data/
│   ├── raw/                        # 8 documentos corporativos (.md, .json, .csv)
│   ├── processed/                  # Catálogo de dados, chunks, índice BM25/TF-IDF e relatório ETL
│   └── corp_assist.db              # Banco SQLite (KB, interações, workflows, tickets, notificações)
├── src/
│   ├── config.py                   # Configurações via .env / Pydantic Settings
│   ├── ai/                         # Conectores Gemini, OpenAI, Bedrock, Fallback RAG e serviço com retry
│   ├── pipeline/                   # ETL: ingest.py, catalog.py, transform.py, indexer.py, retriever.py
│   ├── automation/                 # Motor de workflow (estados) + barramento de eventos/notificações
│   ├── observability/              # Logs estruturados JSONL com trace_id + coletor de métricas
│   ├── storage/                    # Persistência relacional SQLite
│   ├── app/                        # API REST FastAPI, schemas Pydantic, segurança e handlers de erro
│   └── web/                        # Dashboard interativo (Chat, KB/ETL, Automação e Observabilidade)
├── automation/
│   ├── n8n/corp_assist_workflow.json
│   └── aws/                        # step_functions_workflow.asl.json, eventbridge_rules.json, lambda_handler.py
├── tests/                          # Testes automatizados pytest (pipeline, IA HTTP, workflow e API)
├── scripts/                        # Validação (10 perguntas + 6 falhas), gráficos, screenshots e gerador PDF
├── docs/                           # ARQUITETURA.md, AUTOMACAO_WORKFLOW.md, RELATORIO_VALIDACAO.md e evidencias/
├── logs/                           # Logs estruturados JSONL, auditoria de interações e outbox de notificações
└── viniciusreis_desafiosprint07.pdf
```

---

## 3. Como Executar Localmente

### Pré-requisitos
- Python 3.11+ (validado em Python 3.12.10 no Windows)

### 3.1. Instalação das dependências
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3.2. Configuração de credenciais (opcional para IA em nuvem)
Copie `.env.example` para `.env`.
- Para executar com **Google Gemini 2.5 Flash ao vivo**, preencha `GEMINI_API_KEY`.
- Sem chave externa configurada, a aplicação aciona automaticamente o modo **Fallback RAG Grounded Local**, mantendo o fluxo completo operacional com transparência total nos logs e metadados.

```powershell
Copy-Item .env.example .env
```

### 3.3. Executar o Pipeline ETL da Base de Conhecimento
```powershell
python -m src.pipeline.run_pipeline
```

### 3.4. Iniciar a Aplicação (API REST + Interface Web)
```powershell
python -m uvicorn src.app.main:app --reload --port 8000
```
Acesse no navegador:
- **Dashboard Interativo:** `http://localhost:8000`
- **Documentação Swagger / OpenAPI:** `http://localhost:8000/docs`
- **Health Check:** `http://localhost:8000/api/v1/health`

### 3.5. Exemplo de Chamada via API REST (PowerShell / curl)
```powershell
$headers = @{ "X-API-Key" = "corpassist-dev-key-2026"; "Content-Type" = "application/json" }
$body = '{"question":"Como funciona o fracionamento de férias e qual o prazo mínimo para solicitar?","user_id":"vinicius.reis"}'
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/ask" -Method Post -Headers $headers -Body $body
```

### 3.6. Executar Testes Automatizados e Validação Completa
```powershell
python -m pytest -v
python scripts/run_validation_suite.py
python scripts/generate_charts.py
```

---

## 4. Documentação Complementar

- [Arquitetura e Integração de IA + Pipeline ETL](docs/ARQUITETURA.md)
- [Documentação do Processo de Automação e Workflows (Passo 9)](docs/AUTOMACAO_WORKFLOW.md)
- [Relatório de Validação, Avaliação, Limitações e Melhorias (Passos 10–12)](docs/RELATORIO_VALIDACAO.md)
- [Relatório Final da Sprint 07 (PDF)](viniciusreis_desafiosprint07.pdf)
