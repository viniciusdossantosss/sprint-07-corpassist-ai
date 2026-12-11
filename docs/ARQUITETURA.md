# Arquitetura da Solução — Integração com IA e Pipeline de Dados (Ações 1 e 2)

## 1. Visão Geral Arquitetural

O **CorpAssist AI** adota uma arquitetura modular orientada a serviços e eventos, pronta tanto para execução local (FastAPI + SQLite + índice híbrido) quanto para implantação *serverless* em nuvem (API Gateway + AWS Lambda + Amazon Bedrock/Gemini + Step Functions + EventBridge + AWS Glue Data Catalog).

```mermaid
flowchart LR
    U["Colaborador / Interface Web"] -->|HTTP POST + X-API-Key / Bearer| API["FastAPI REST Gateway<br/>Validação Pydantic + Trace ID"]
    API --> WF["Motor de Workflow<br/>CorporateSupportWorkflow"]
    WF --> RAG["Retriever RAG<br/>BM25 + TF-IDF Híbrido"]
    KB[("Base de Conhecimento<br/>8 docs MD/JSON/CSV -> 30 chunks")] --> ETL["Pipeline ETL 5 Estágios<br/>Ingestão, Catálogo, Limpeza, Índice"] --> RAG
    WF --> AI["AIService<br/>Retry Backoff + Fallback"]
    AI -->|REST API| GEM["Google Gemini 2.5 Flash<br/>(ou OpenAI / Amazon Bedrock)"]
    AI -.->|Catch / Fallback| FB["Fallback RAG Grounded Local"]
    WF --> DB[("SQLite + Logs JSONL")]
    WF --> BUS["Event Bus / Regras"]
    BUS -->|P1 / P2| TKT["Tickets Automáticos"]
    BUS -->|Evento| NTF["Notificações / Webhook n8n"]
```

---

## 2. Ação 1 — Seleção do Modelo de IA e Integração via API

### 2.1. Passo 1 — Seleção do Modelo de IA Acessível por API

Para escolher o modelo principal de IA Generativa, foi elaborada uma matriz técnica e funcional considerando requisitos de atendimento corporativo em português (baixa latência, custo controlado, janela de contexto ampla para trechos RAG e aderência a instruções anti-alucinação):

| Critério | Google Gemini 2.5 Flash *(Selecionado)* | OpenAI GPT-4o-mini | Amazon Bedrock (Nova Micro / Claude 3.5 Haiku) | Groq (Llama 3.3 70B) |
| :--- | :--- | :--- | :--- | :--- |
| **Acesso por API** | REST oficial (`generateContent`) + header `x-goog-api-key` | REST oficial (`chat/completions`) + `Authorization: Bearer` | AWS SDK (`bedrock-runtime` Converse API) + IAM SigV4 | REST compatível OpenAI + Bearer |
| **Latência típica** | Muito baixa (< 1,5 s para respostas curtas) | Baixa (~1,5–2,5 s) | Baixa (Nova) a moderada (Claude Haiku) | Ultrabaixa (< 1 s) |
| **Janela de contexto** | Até 1 milhão de tokens | 128 mil tokens | 128 mil – 200 mil tokens | 128 mil tokens |
| **Qualidade em PT-BR corporativo** | Excelente aderência a instruções e citação de fontes | Excelente | Muito boa (Claude Haiku) / Boa (Nova Micro) | Muito boa |
| **Custo-benefício / camada gratuita** | Excelente (possui tier gratuito via Google AI Studio para prototipagem) | Baixo custo por token (exige billing) | Pay-per-use AWS (exige conta/IAM corporativo) | Tier gratuito com rate limits mais restritos |
| **Controle de inferência** | `temperature`, `topP`, `maxOutputTokens`, `systemInstruction` | `temperature`, `top_p`, `max_tokens` | `inferenceConfig` (`temperature`, `topP`, `maxTokens`) | `temperature`, `top_p`, `max_tokens` |

**Decisão técnica:** Foi selecionado o **Google Gemini 2.5 Flash** como provedor principal por unir excelente compreensão em português, baixa latência, ampla janela de contexto para injeção de múltiplos trechos RAG, controle explícito de `systemInstruction` e facilidade de prototipagem. Para evitar aprisionamento tecnológico (*vendor lock-in*) e manter alinhamento direto com ecossistemas corporativos AWS, a camada `src/ai/` implementa o padrão **Strategy/Adapter** (`BaseAIProvider`), oferecendo conectores prontos para **Gemini**, **OpenAI**, **Amazon Bedrock Converse API** e **Fallback RAG Grounded Local**.

### 2.2. Impacto dos Parâmetros de Inferência

Na aplicação, os parâmetros de inferência foram calibrados especificamente para consultas normativas corporativas (onde **precisão factual** prevalece sobre criatividade):

- **`temperature = 0.2` (faixa permitida: `0.0` a `1.0`):** reduz a aleatoriedade na seleção dos próximos tokens, produzindo respostas determinísticas, consistentes e fiéis às políticas da empresa.
- **`top_p = 0.85` (faixa permitida: `0.1` a `1.0`):** restringe a amostragem nuclear aos 85% de massa de probabilidade mais relevantes, evitando desvios lexicais improváveis.
- **`max_output_tokens = 700` (faixa permitida: `64` a `2048`):** controla latência e custo operacional, garantindo respostas completas em tópicos sem prolixidade excessiva.

### 2.3. Passo 2 e Passo 3 — Endpoints, Autorização, Validação e Tratamento de Erros

- **Endpoints REST principais:** `GET /api/v1/health`, `POST /api/v1/ask`, `GET /api/v1/kb/documents`, `GET /api/v1/kb/catalog`, `POST /api/v1/kb/search`, `POST /api/v1/kb/reindex`, `GET /api/v1/interactions`, `GET /api/v1/tickets`, `GET /api/v1/notifications`, `GET /api/v1/workflows`, `GET /api/v1/metrics`, `GET /api/v1/logs`.
- **Autorização HTTP (`src/app/security.py`):** validação obrigatória via header `X-API-Key` ou `Authorization: Bearer <token>`, somada a *rate limiting* em janela deslizante (60 req/min por cliente).
- **Validação de entradas (`src/app/schemas.py`):** modelos **Pydantic v2** validam tamanho da pergunta (5–1500 caracteres), removem caracteres de controle, rejeitam strings compostas apenas por pontuação, validam faixas dos parâmetros de inferência e bloqueiam tentativas conhecidas de *prompt injection* e `<script>` antes de atingir o motor de IA.
- **Mapeamento de erros e resiliência (`src/app/errors.py` e `src/ai/service.py`):**
  - `401 Unauthorized` — credencial ausente ou inválida (não dispara retentativa);
  - `422 Unprocessable Entity` — falha de validação de entrada com detalhe por campo e `trace_id`;
  - `429 Too Many Requests` — rate limit da API ou do provedor de IA (no provedor, aciona *retry* automático com *exponential backoff*);
  - `502 / 503 / 504` — indisponibilidade ou timeout externo (executa até 3 tentativas e, persistindo a falha, aciona o fallback grounded local com registro em log estruturado).

---

## 3. Ação 2 — Construção do Pipeline de Dados (Passos 4, 5 e 6)

### 3.1. Passo 4 — Base de Conhecimento Corporativa (`data/raw/`)

Foram produzidos **8 documentos organizacionais** cobrindo 6 áreas críticas da **NexusTech Soluções Corporativas Ltda.** em 3 formatos distintos (simulando fontes corporativas heterogêneas):

| Código | Arquivo | Formato | Departamento | Conteúdo Coberto |
| :--- | :--- | :--- | :--- | :--- |
| `POL-RH-001` | `politica_ferias_e_licencas.md` | Markdown | Recursos Humanos | Prazo de 45 dias, fracionamento CLT (até 3 períodos), abono pecuniário, licenças |
| `PROC-FIN-002` | `procedimento_reembolso_despesas.md` | Markdown | Financeiro | Limite diário de alimentação (R$ 120), km (R$ 1,45), prazo de 5 dias úteis no Expensify |
| `POL-ADM-003` | `politica_home_office_e_hibrido.md` | Markdown | Recursos Humanos | Híbrido 3x2, auxílio R$ 220/mês, voucher ergonomia R$ 1.200 (após 90 dias), exterior |
| `PROC-TI-004` | `suporte_ti_acessos_e_senhas.md` | Markdown | Tecnologia da Informação | Reset SSO, re-provisionamento MFA (P2 / 2h), VPN, SLAs P1–P4, roubo de notebook |
| `POL-SEC-005` | `seguranca_informacao_e_lgpd.md` | Markdown | Segurança da Informação | Classificação de dados, phishing, relato ao CSIRT em 2h, política de uso seguro de IA |
| `PROC-RH-006` | `onboarding_novos_colaboradores.md` | Markdown | Recursos Humanos | Trilha 30/60/90 dias, VR/VA R$ 1.100, Bradesco Saúde, OdontoPrev, Wellhub, auxílio-creche |
| `PROC-COMP-007` | `procedimento_compras_e_fornecedores.json` | JSON | Compras e Suprimentos | Alçadas até R$ 5 mil / R$ 50 mil / > R$ 50 mil, mínimo de 3 cotações, homologação |
| `CAT-OPS-008` | `catalogo_contatos_e_slas.csv` | CSV | Operações Corporativas | Canais, e-mails, ramais, horários de atendimento e SLAs de todos os departamentos |

### 3.2. Passo 5 — Estágios do Pipeline ETL (`src/pipeline/`)

1. **Ingestão (`ingest.py`):** leitura automatizada multi-formato (`.md`, `.json`, `.csv`), extração de metadados estruturados e cálculo de hash **SHA-256** para rastreabilidade e idempotência.
2. **Descoberta e Catalogação (`catalog.py`):** gera `data/processed/data_catalog.json` inspirado no **AWS Glue Data Catalog**, registrando esquema inferido, contagem de seções/palavras, classificação de segurança (`Interno`) e escore de qualidade dos dados (`100%`).
3. **Limpeza, Normalização e Chunking (`transform.py`):** normalização Unicode (NFC), limpeza de sintaxe Markdown, remoção de acentos e *stopwords* em português, dicionário de sinônimos corporativos e segmentação semântica por seção (máx. 190 palavras com sobreposição de 30 palavras), originando **30 chunks**.
4. **Indexação Híbrida (`indexer.py`):** constrói índice invertido **BM25 + TF-IDF (norma L2 pré-calculada)** com vocabulário de **895 termos**, persistido em `data/processed/search_index.json` e `knowledge_chunks.json`.
5. **Carga e Disponibilização (`run_pipeline.py` + `database.py`):** sincroniza documentos e chunks no SQLite (`kb_documents` e `kb_chunks`) e emite `data/processed/pipeline_report.json` (execução total em **~210 ms**).

### 3.3. Passo 6 — Disponibilização para Consulta (RAG)

O serviço `KnowledgeBaseRetriever` (`src/pipeline/retriever.py`) expõe busca de baixa latência (~2 ms) consumida tanto pelo workflow do Assistente Inteligente quanto pelo endpoint `POST /api/v1/kb/search`. A pontuação híbrida combina:
$$\text{Score Híbrido} = 0{,}45 \cdot \text{BM25}_{\text{norm}} + 0{,}35 \cdot \text{Cosine}_{\text{TF-IDF}} + 0{,}20 \cdot \text{Cobertura}_{\text{termos}} + \text{Boost}_{\text{departamento}}$$
calibrada no intervalo `[0.0, 1.0]`, permitindo separar com clareza dúvidas cobertas (scores entre `0.75` e `0.98`) de dúvidas fora do escopo (`0.00`, abaixo do limiar de escalonamento `0.35`).
