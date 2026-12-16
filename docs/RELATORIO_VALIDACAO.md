# Relatório de Validação, Avaliação da Qualidade, Limitações e Melhorias (Ação 4 — Passos 10, 11 e 12)

## 1. Metodologia de Validação (Passo 10)

A validação da solução foi conduzida em duas frentes complementares e 100% automatizadas:

1. **Suíte unitária e de integração (`pytest`):** **13 testes** cobrindo o pipeline ETL multi-formato, serialização HTTP real com `GeminiProvider` e `OpenAIProvider` (HTTP 200, erro 401, retry automático em 429→200 e fallback em 503), máquina de estados do workflow, handler AWS Lambda e endpoints FastAPI (**13/13 aprovados em 4,50 s**).
2. **Bateria funcional e de diagnóstico (`scripts/run_validation_suite.py`):** execução ponta a ponta via API REST (`POST /api/v1/ask`) de **10 perguntas corporativas diversificadas (`Q01` a `Q10`)** somadas a **6 cenários negativos e de falha controlada (`F01` a `F06`)**.

> **Nota de transparência técnica:** A bateria funcional foi executada sem chave comercial externa configurada em `.env`, exercitando integralmente o mecanismo de resiliência (**Fallback RAG Grounded Local**), enquanto a comunicação HTTP real com o endpoint da API **Google Gemini 2.5 Flash** (incluindo cabeçalho `x-goog-api-key`, parâmetros de inferência, recuperação de HTTP 429 via retry e parsing de `usageMetadata`) foi validada de forma determinística nos testes de integração (`F06` e `tests/test_ai_integration.py`).

---

## 2. Resultados dos Testes Funcionais (`Q01` a `Q10`)

| ID | Cenário / Fonte Testada | Score RAG | Decisão do Workflow | Ticket / Notif. | Latência (ms) | Nota (1–5) |
| :-: | :--- | :-: | :--- | :-: | :-: | :-: |
| **Q01** | Férias, fracionamento CLT e prazo mínimo (`POL-RH-001`, MD) | **0,91** | `AUTO_RESOLVED` | 0 / 1 | 195,8 | **4,92** |
| **Q02** | Limite alimentação viagem e prazo de comprovantes (`PROC-FIN-002`, MD) | **0,90** | `AUTO_RESOLVED` | 0 / 1 | 137,8 | **4,92** |
| **Q03** | Modelo híbrido 3x2, auxílio home office e ergonomia (`POL-ADM-003`, MD) | **0,98** | `AUTO_RESOLVED` | 0 / 1 | 160,1 | **4,92** |
| **Q04** | Perda de celular com MFA e SLA de atendimento (`PROC-TI-004`, MD) | **0,83** | `AUTO_RESOLVED` | 0 / 1 | 144,9 | **4,92** |
| **Q05** | Roubo de notebook corporativo no aeroporto (`PROC-TI-004` + `POL-SEC-005`) | **0,75** | `ESCALATE_SECURITY_P1` | **1 (P1)** / 1 | 199,4 | **4,92** |
| **Q06** | Compra de R$ 28.000 — cotações e alçadas (`PROC-COMP-007`, JSON) | **0,85** | `AUTO_RESOLVED` | 0 / 1 | 134,4 | **4,92** |
| **Q07** | E-mail, ramal e horário do Financeiro (`CAT-OPS-008`, CSV) | **0,98** | `AUTO_RESOLVED` | 0 / 1 | 140,1 | **4,92** |
| **Q08** | Benefícios de onboarding, VR/VA e plano de saúde (`PROC-RH-006`, MD) | **0,90** | `AUTO_RESOLVED` | 0 / 1 | 135,8 | **4,72** |
| **Q09** | Consulta composta: trabalhar do exterior durante férias (`POL-RH-001` + `POL-ADM-003`) | **0,76** | `AUTO_RESOLVED` | 0 / 1 | 133,1 | **4,92** |
| **Q10** | Fora do escopo: configurar cluster Kubernetes/Istio em produção | **0,00** | `ESCALATE_HUMAN_TRIAGE_P2` | **1 (P2)** / 1 | 220,2 | **4,92** |

### Cenários Negativos e Diagnóstico de Falhas (`F01` a `F06`)

| ID | Cenário Testado | HTTP Esperado | HTTP Obtido | Resultado | Diagnóstico |
| :-: | :--- | :-: | :-: | :-: | :--- |
| **F01** | Requisição sem credencial de autorização | 401 | 401 | Aprovado | Bloqueio `UNAUTHORIZED` com `X-Trace-Id` |
| **F02** | Header `X-API-Key` inválido | 401 | 401 | Aprovado | Credencial rejeitada; métrica `auth_errors` incrementada |
| **F03** | Pergunta abaixo do mínimo de 5 caracteres (`"oi"`) | 422 | 422 | Aprovado | Erro `VALIDATION_ERROR` apontando campo `body.question` |
| **F04** | Tentativa de *Prompt Injection* | 422 | 422 | Aprovado | Sanitização bloqueou antes de acionar RAG/IA |
| **F05** | `temperature = 2.5` fora da faixa `[0.0, 1.0]` | 422 | 422 | Aprovado | Contrato Pydantic impediu parâmetro instável |
| **F06** | API Gemini 2.5 Flash com HTTP 429 → Retry → HTTP 200 | 200 | 200 | Aprovado | Backoff exponencial recuperou na 2ª tentativa (`retries=1`) |

---

## 3. Avaliação da Qualidade das Respostas Geradas (Passo 11)

Cada resposta foi avaliada em cinco dimensões numa escala de **1,0 a 5,0**:

- **Aderência à Base de Conhecimento (*Grounding*):** **5,00 / 5,00** — 100% das respostas se mantiveram estritamente ancoradas aos documentos recuperados, sem alucinações factuais.
- **Precisão e Completude:** **4,90 / 5,00** — 9 de 10 perguntas trouxeram 100% dos fatos esperados. Em **Q08** (nota **4,72**), o modo extrativo local resumiu os 4 itens principais da seção (VR/VA R$ 1.100, Auxílio Home Office R$ 220 e Bradesco Saúde), omitindo o item complementar Wellhub listado mais abaixo — comportamento esperado do fallback extrativo frente a um LLM generativo completo.
- **Clareza e Adequação Corporativa:** **4,60 / 5,00** — respostas bem organizadas em tópicos e com linguagem formal. Entretanto, quando múltiplos chunks atingem scores altos (como em Q01 e Q07), o sintetizador extrativo inclui contexto adjacente (ex.: outros departamentos do CSV em Q07), tornando a resposta um pouco mais verbosa do que uma síntese gerada pelo Gemini 2.5 Flash.
- **Citação de Fontes e Prevenção de Alucinação:** **5,00 / 5,00** — todas as respostas cobertas citaram código oficial e seção (`POL-RH-001`, `PROC-FIN-002`, `PROC-COMP-007`, `CAT-OPS-008`), e **Q10** recusou inventar instruções sobre Kubernetes, acionando triagem humana.
- **Acurácia do Workflow Automatizado:** **5,00 / 5,00** — 100% de acerto nas decisões (`8 AUTO_RESOLVED`, `1 ESCALATE_SECURITY_P1` com abertura imediata de ticket P1 para CSIRT e `1 ESCALATE_HUMAN_TRIAGE_P2` com abertura de ticket P2).
- **Indicadores de Desempenho:** Disponibilidade de **100%**, latência média ponta a ponta de **160,14 ms** (P50: **140,08 ms**, P95: **220,17 ms**) e **10/10** interações auditadas e notificadas.

---

## 4. Limitações Identificadas e Propostas de Melhoria (Passo 12)

### 4.1. Limitações Identificadas no Protótipo

1. **Recuperação puramente lexical (BM25 + TF-IDF) com dicionário manual de sinônimos:** embora muito rápida e precisa para termos corporativos conhecidos, pode perder recall em perguntas muito parafraseadas ou termos novos que não estejam no mapa de sinônimos.
2. **Verbosidade e limite de síntese no modo de fallback extrativo:** observado em Q07 e Q08, o fallback local extrai trechos relevantes sem reescrevê-los de forma concisa como o Gemini 2.5 Flash faz em produção.
3. **Persistência local em SQLite e arquivos JSONL:** adequada para protótipo e carga moderada, mas limitada para alta concorrência distribuída multi-instância em produção corporativa.
4. **Autorização estática (`X-API-Key` / `Bearer`) sem controle granular por perfil (RBAC):** no cenário real, políticas sigilosas (ex.: diretoria/jurídico) exigem SSO corporativo (OAuth2/OIDC com Microsoft Entra ID) e controle de acesso por documento no RAG.
5. **Reindexação sob demanda (batch) e ausência de cache semântico:** alterações em documentos exigem chamada manual ao pipeline ETL; além disso, perguntas repetidas geram novas inferências sem reaproveitamento em cache.
6. **Detecção de incidentes críticos baseada em termos-chave:** funciona com 100% de precisão nos testes (Q05), mas pode gerar falsos positivos em perguntas educativas (ex.: *"O que diz a política sobre phishing?"*) sem um classificador de intenção.

### 4.2. Plano Priorizado de Melhorias

| Horizonte | Melhoria Proposta | Justificativa Técnica | Impacto Esperado |
| :--- | :--- | :--- | :--- |
| **Curto Prazo** | **Busca Híbrida com Embeddings Vetoriais + Reranking** (ex.: `text-embedding-004` / Amazon Titan + pgvector ou OpenSearch Serverless) | Combina precisão exata do BM25 (códigos e valores) com compreensão semântica profunda de paráfrases | Aumento de recall semântico e redução de contexto irrelevante (corrige verbosidade vista em Q07) |
| **Curto Prazo** | **Classificador de Intenção de Incidentes + Guardrails Dedicados** (ex.: Amazon Bedrock Guardrails) | Distingue relato de incidente real de dúvida conceitual e reforça proteção contra *prompt injection* e vazamento de PII (LGPD) | Menos falsos positivos em tickets P1 e conformidade LGPD reforçada |
| **Médio Prazo** | **Ingestão Orientada a Eventos (S3 + EventBridge + AWS Glue / Bedrock Knowledge Bases)** | Atualiza automaticamente o catálogo e o índice sempre que um novo documento corporativo for publicado no repositório oficial | Elimina reindexação manual e garante base sempre atualizada |
| **Médio Prazo** | **Cache Semântico (Redis) e Integração Bidirecional Real (ServiceNow / Jira / Slack / Microsoft Teams)** | Reaproveita respostas de alta confiança para perguntas frequentes e sincroniza status dos tickets abertos automaticamente | Redução de até 40–60% no custo de tokens e fechamento de ciclo com times de suporte |
| **Longo Prazo** | **Autenticação Corporativa SSO (OIDC/Entra ID) + RBAC no RAG + Avaliação Contínua (Feedback Loop 👍/👎)** | Filtra trechos recuperados conforme permissões do colaborador e retroalimenta a base com lacunas apontadas pelos tickets P2 | Segurança enterprise, governança de conhecimento e melhoria contínua orientada por dados |

---

## 5. Referências Bibliográficas (ABNT NBR 6023)

AMAZON WEB SERVICES. **Amazon Bedrock User Guide**. Seattle: Amazon Web Services, 2026a. Disponível em: https://docs.aws.amazon.com/bedrock/. Acesso em: 11 dez. 2026.

AMAZON WEB SERVICES. **AWS Glue Developer Guide**: Data Catalog and Crawlers. Seattle: Amazon Web Services, 2026b. Disponível em: https://docs.aws.amazon.com/glue/. Acesso em: 11 dez. 2026.

AMAZON WEB SERVICES. **AWS Step Functions Developer Guide**. Seattle: Amazon Web Services, 2026c. Disponível em: https://docs.aws.amazon.com/step-functions/. Acesso em: 11 dez. 2026.

GOOGLE AI FOR DEVELOPERS. **Gemini API Documentation**: Text Generation, System Instructions and Inference Parameters. Mountain View: Google, 2026. Disponível em: https://ai.google.dev/gemini-api/docs. Acesso em: 11 dez. 2026.

LEWIS, Patrick *et al.* Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. *In*: ADVANCES IN NEURAL INFORMATION PROCESSING SYSTEMS (NeurIPS), 33., 2020, [*s. l.*]. **Anais** [...]. Red Hook: Curran Associates, 2020. p. 9459-9474.

N8N GMBH. **n8n Documentation**: Workflow Automation, Webhooks and Error Handling. Berlin: n8n, 2026. Disponível em: https://docs.n8n.io/. Acesso em: 11 dez. 2026.

RAMÍREZ, Sebastián. **FastAPI Framework Documentation**. [*S. l.*], 2026. Disponível em: https://fastapi.tiangolo.com/. Acesso em: 11 dez. 2026.

ROBERTSON, Stephen; ZARAGOZA, Hugo. The Probabilistic Relevance Framework: BM25 and Beyond. **Foundations and Trends in Information Retrieval**, Boston, v. 3, n. 4, p. 333-389, 2009.
