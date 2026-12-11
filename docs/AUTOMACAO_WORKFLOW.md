# Documentação do Processo de Automação e Workflows (Ação 3 — Passo 9)

## 1. Objetivo da Automação

A camada de automação do **CorpAssist AI** elimina o trabalho manual de triagem, registro e encaminhamento de dúvidas internas. Toda interação submetida à API ou interface web percorre automaticamente uma **máquina de estados determinística**, garantindo:

1. Registro integral de perguntas, respostas, fontes consultadas, métricas e `trace_id` (Passo 7);
2. Detecção automática de incidentes críticos de segurança (prioridade **P1**) e de lacunas da base de conhecimento (prioridade **P2**) com abertura imediata de tickets e disparo de notificações aos departamentos responsáveis (Passo 8);
3. Continuidade operacional por meio de **retentativas automáticas (*exponential backoff*)** e **tratamento de erros (*Catch / Fallback*)**.

---

## 2. Diagrama da Máquina de Estados (`CorporateSupportWorkflow`)

```mermaid
stateDiagram-v2
    [*] --> ValidateAndNormalizeRequest
    ValidateAndNormalizeRequest --> RetrieveKnowledgeContext: Entrada válida
    ValidateAndNormalizeRequest --> [*]: Erro 422 (ValidationError)

    RetrieveKnowledgeContext --> InvokeAIModelWithRetry: Top-K chunks + score RAG

    InvokeAIModelWithRetry --> EvaluatePolicyAndConfidence: Sucesso (HTTP 200)
    InvokeAIModelWithRetry --> InvokeAIModelWithRetry: Retry (429/503/504, até 3x backoff)
    InvokeAIModelWithRetry --> FallbackRAGLocal: Catch (falha persistente ou sem chave)
    FallbackRAGLocal --> EvaluatePolicyAndConfidence

    EvaluatePolicyAndConfidence --> PersistInteractionRecord: Classifica decisão (Choice)

    PersistInteractionRecord --> DispatchEventsAndAutomation: Salva SQLite + JSONL

    DispatchEventsAndAutomation --> EmitObservabilityTelemetry: Dispara regras EventBus<br/>(Ticket P1/P2 + Notificação)
    EmitObservabilityTelemetry --> WorkflowCompleted
    WorkflowCompleted --> [*]
```

---

## 3. Detalhamento dos Estados, Transições e Políticas de Erro

| Ordem | Estado | Tipo | Função Executada | Política de Retry / Tratamento de Erro | Próximo Estado |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 | `ValidateAndNormalizeRequest` | Task | Valida campos, sanitiza espaços/caracteres e impede *prompt injection* | Falha imediata `422 VALIDATION_ERROR` (sem retry) | `RetrieveKnowledgeContext` |
| 2 | `RetrieveKnowledgeContext` | Task | Consulta `KnowledgeBaseRetriever` (BM25 + TF-IDF) e obtém Top-4 chunks + `rag_top_score` | Retry até 2x em falha transitória de índice | `InvokeAIModelWithRetry` |
| 3 | `InvokeAIModelWithRetry` | Task | Monta prompt RAG e invoca modelo de IA (Gemini / OpenAI / Bedrock) | **Retry:** até 3 tentativas (`0.5s`, `1.0s`, `2.0s`) para HTTP `429/502/503/504`. **Catch:** aciona `LocalRAGFallbackProvider` sem interromper atendimento | `EvaluatePolicyAndConfidence` |
| 4 | `EvaluatePolicyAndConfidence` | Choice | Avalia regras de segurança (`SECURITY_INCIDENT_TERMS`) e limiar `rag_top_score < 0.35` | Determinístico; define `AUTO_RESOLVED`, `ESCALATE_SECURITY_P1` ou `ESCALATE_HUMAN_TRIAGE_P2` | `PersistInteractionRecord` |
| 5 | `PersistInteractionRecord` | Task | Persiste interação completa na tabela `interactions` (SQLite) e acrescenta linha em `logs/interactions_audit.jsonl` | Transação atômica SQLite + lock de arquivo thread-safe | `DispatchEventsAndAutomation` |
| 6 | `DispatchEventsAndAutomation` | Task / Event | Avalia regras no `AutomationEventBus`, cria tickets automáticos (`tickets`) e dispara notificações (`notifications`, `outbox` e webhook externo opcional) | Se webhook externo falhar, registra aviso e preserva entrega em `OUTBOX_FALLBACK_AFTER_WEBHOOK_ERROR` | `EmitObservabilityTelemetry` |
| 7 | `EmitObservabilityTelemetry` | Task | Atualiza contadores de disponibilidade, latência média/P50/P95, tokens, retentativas e salva execução em `workflow_executions` | Isolado para não impactar a resposta ao solicitante | `WorkflowCompleted` |

---

## 4. Eventos, Regras e Gatilhos (`src/automation/event_bus.py`)

Inspirado na arquitetura de eventos do **Amazon EventBridge** e nos gatilhos do **n8n**, o barramento de eventos implementa três regras declarativas:

| Regra | Evento Disparado | Condição (Gatilho) | Ações Automatizadas | Destino / SLA |
| :--- | :--- | :--- | :--- | :--- |
| `RULE_SECURITY_INCIDENT_P1` | `security.incident.detected` | Menção a roubo/perda de notebook, phishing, vazamento de dados, malware ou invasão | 1) Abre ticket **`P1 - Crítico`**;<br/>2) Envia notificação urgente para canal CSIRT e e-mail de Segurança | `seguranca@nexustech.com.br` / `#seguranca-csirt` (SLA 15 min) |
| `RULE_LOW_CONFIDENCE_ESCALATION_P2` | `interaction.escalated` | `rag_top_score < 0.35` ou resposta indica ausência de cobertura na base | 1) Abre ticket **`P2 - Normal`** de triagem humana;<br/>2) Notifica o departamento inferido ou Operações | E-mail e canal do departamento responsável |
| `RULE_INTERACTION_RESOLVED_LOG` | `interaction.resolved` | Dúvida respondida com alta confiança (`>= 0.35`) sem incidente crítico | 1) Registra auditoria completa;<br/>2) Dispara notificação/protocolo de conclusão ao solicitante e webhook | Solicitante + auditoria JSONL / Webhook n8n |

---

## 5. Integração com Ferramentas de Automação de Mercado

Além da execução nativa integrada na aplicação Python, o projeto entrega artefatos prontos para importação direta em plataformas de orquestração corporativa:

### 5.1. Workflow n8n (`automation/n8n/corp_assist_workflow.json`)
- **Fluxo:** `Webhook (POST /corpassist-intake)` → `Code (Validar e Normalizar Entrada)` → `HTTP Request (POST /api/v1/ask com retry 3x e X-API-Key)` → `IF (automation.escalated == true)` →
  - **Ramo Verdadeiro:** `Formatar Alerta de Escalonamento (Slack/Email)` → `Responder ao Solicitante`;
  - **Ramo Falso:** `Registrar Interação Resolvida (Planilha/DB)` → `Responder ao Solicitante`.
- **Como importar:** No painel do n8n, acessar *Workflows → Import from File* e selecionar `automation/n8n/corp_assist_workflow.json`. Configurar a variável `CORPASSIST_API_KEY` apontando para a API em execução.

### 5.2. AWS Step Functions, EventBridge e AWS Lambda (`automation/aws/`)
- **`step_functions_workflow.asl.json`:** definição oficial em *Amazon States Language (ASL)* contendo estados `Task`, `Choice`, `Parallel`, `Retry` com `BackoffRate: 2.0` e `Catch` para fallback, integrando Lambda, DynamoDB e EventBridge.
- **`eventbridge_rules.json`:** padrões de eventos (`EventPattern`) para roteamento desacoplado de alertas críticos para **Amazon SNS**, filas **Amazon SQS** e streaming de auditoria via **Amazon Data Firehose**.
- **`lambda_handler.py`:** função AWS Lambda compatível com **Amazon API Gateway (HTTP API v2 / REST API v1)** validando `X-API-Key`, sanitizando o JSON de entrada, executando o `CorporateSupportWorkflow` e devolvendo resposta HTTP com header `X-Trace-Id`.

---

## 6. Observabilidade e Rastreabilidade do Fluxo

Cada requisição recebe um identificador único `X-Trace-Id` (ex.: `trc-740d23555b89`) propagado por todos os componentes:
- **Logs estruturados (`logs/app_structured.jsonl`):** cada evento contém `timestamp`, `level`, `trace_id`, `component`, `event`, `message` e `details`.
- **Auditoria de interações (`logs/interactions_audit.jsonl`):** trilha imutável de cada atendimento.
- **Outbox de notificações (`logs/notifications_outbox.jsonl`):** payloads completos de alertas disparados.
- **Endpoints de diagnóstico:** `GET /api/v1/workflows/{execution_id}`, `GET /api/v1/metrics` e `GET /api/v1/logs?trace_id=...`.
