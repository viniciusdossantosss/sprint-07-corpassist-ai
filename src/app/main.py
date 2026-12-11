"""Aplicação principal FastAPI do Assistente Inteligente Corporativo (CorpAssist AI)."""

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.ai.base import InferenceParams
from src.ai.service import AIService
from src.app.errors import register_exception_handlers
from src.app.schemas import AskRequest, KBSearchRequest
from src.app.security import verify_authorization
from src.automation.event_bus import AutomationEventBus
from src.automation.workflow_engine import CorporateSupportWorkflow
from src.config import Settings, get_settings
from src.observability.logger import get_logger, new_trace_id
from src.observability.metrics import get_metrics
from src.pipeline.retriever import KnowledgeBaseRetriever
from src.pipeline.run_pipeline import run_data_pipeline
from src.storage.database import Database, get_database


WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def create_app(
    settings: Settings | None = None,
    db: Database | None = None,
    ai_service: AIService | None = None,
    retriever: KnowledgeBaseRetriever | None = None,
) -> FastAPI:
    """Factory da aplicação FastAPI para facilitar execução local, serverless e testes de integração."""
    cfg = settings or get_settings()
    database = db or get_database()
    kb_retriever = retriever or KnowledgeBaseRetriever(cfg.processed_dir_path / "search_index.json")
    ai_svc = ai_service or AIService(settings=cfg)
    event_bus = AutomationEventBus(db=database, settings=cfg)
    workflow = CorporateSupportWorkflow(
        retriever=kb_retriever,
        ai_service=ai_svc,
        event_bus=event_bus,
        db=database,
        settings=cfg,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if not kb_retriever.is_ready():
            run_data_pipeline(
                raw_dir=cfg.raw_dir_path,
                processed_dir=cfg.processed_dir_path,
                db=database,
            )
            kb_retriever.load(force_reload=True)
        get_metrics().hydrate_from_database(database)
        get_logger().info("api", "app_started", f"{cfg.app_name} v{cfg.app_version} inicializado.")
        yield

    app = FastAPI(
        title="CorpAssist AI — Assistente Inteligente de Procedimentos Corporativos",
        description=(
            "Protótipo completo desenvolvido para a Sprint 07 (Integração de Sistemas e Automação com IA). "
            "Combina API REST com autorização, integração com modelo de IA (Google Gemini / OpenAI / Bedrock + Fallback RAG), "
            "pipeline ETL de conhecimento corporativo, motor de workflows automatizados e observabilidade."
        ),
        version=cfg.app_version,
        lifespan=lifespan,
    )

    app.state.settings = cfg
    app.state.db = database
    app.state.retriever = kb_retriever
    app.state.ai_service = ai_svc
    app.state.workflow = workflow

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def attach_trace_id(request: Request, call_next):
        trace_id = request.headers.get("X-Trace-Id") or new_trace_id()
        request.state.trace_id = trace_id
        response = await call_next(request)
        response.headers["X-Trace-Id"] = trace_id
        return response

    register_exception_handlers(app)

    if WEB_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    def serve_dashboard() -> FileResponse:
        return FileResponse(WEB_DIR / "index.html")

    @app.get("/api/v1/health", tags=["Saúde e Status"])
    def health_check() -> dict[str, Any]:
        """Verifica a saúde dos componentes da arquitetura (API, IA, Pipeline KB e Banco)."""
        counts = database.get_counts()
        return {
            "status": "healthy",
            "app": cfg.app_name,
            "version": cfg.app_version,
            "company": cfg.company_name,
            "kb_index_ready": kb_retriever.is_ready(),
            "ai_provider": ai_svc.get_provider_status(),
            "storage_counts": counts,
        }

    @app.post("/api/v1/ask", tags=["Assistente Inteligente (Ação 1 + 2 + 3)"])
    def ask_assistant(
        payload: AskRequest,
        request: Request,
        auth_method: str = Depends(verify_authorization),
    ) -> dict[str, Any]:
        """
        Recebe uma pergunta interna, consulta a base de conhecimento (RAG),
        invoca o modelo de IA com retentativas automáticas e executa todo o workflow
        de registro, abertura de tickets e disparo de notificações.
        """
        trace_id = getattr(request.state, "trace_id", new_trace_id())
        params = InferenceParams(
            temperature=payload.temperature,
            top_p=payload.top_p,
            max_output_tokens=payload.max_output_tokens,
        )
        result = workflow.execute(
            question=payload.question,
            user_id=payload.user_id,
            department_hint=payload.department_hint,
            inference_params=params,
            top_k=payload.top_k,
            trace_id=trace_id,
        )
        result["auth_method"] = auth_method
        return result

    @app.get("/api/v1/kb/documents", tags=["Pipeline de Dados (Ação 2)"])
    def list_kb_documents(_auth: str = Depends(verify_authorization)) -> dict[str, Any]:
        """Lista todos os documentos corporativos ingeridos e catalogados no pipeline."""
        docs = database.list_kb_documents()
        return {"total": len(docs), "documents": docs}

    @app.get("/api/v1/kb/catalog", tags=["Pipeline de Dados (Ação 2)"])
    def get_data_catalog(_auth: str = Depends(verify_authorization)) -> dict[str, Any]:
        """Retorna o catálogo de metadados gerado pelo pipeline (formato compatível com AWS Glue Data Catalog)."""
        catalog_path = cfg.processed_dir_path / "data_catalog.json"
        if not catalog_path.exists():
            raise HTTPException(status_code=404, detail="Catálogo ainda não gerado. Execute /api/v1/kb/reindex.")
        return json.loads(catalog_path.read_text(encoding="utf-8"))

    @app.post("/api/v1/kb/search", tags=["Pipeline de Dados (Ação 2)"])
    def search_knowledge_base(
        payload: KBSearchRequest,
        _auth: str = Depends(verify_authorization),
    ) -> dict[str, Any]:
        """Consulta diretamente os trechos indexados da base de conhecimento."""
        matches = kb_retriever.search(
            query=payload.query,
            top_k=payload.top_k,
            department_hint=payload.department_hint,
        )
        return {"query": payload.query, "total_matches": len(matches), "results": matches}

    @app.post("/api/v1/kb/reindex", tags=["Pipeline de Dados (Ação 2)"])
    def reindex_knowledge_base(
        request: Request,
        _auth: str = Depends(verify_authorization),
    ) -> dict[str, Any]:
        """Reexecuta sob demanda todas as etapas do pipeline ETL e recarrega o índice em memória."""
        trace_id = getattr(request.state, "trace_id", new_trace_id())
        report = run_data_pipeline(
            raw_dir=cfg.raw_dir_path,
            processed_dir=cfg.processed_dir_path,
            db=database,
            trace_id=trace_id,
        )
        kb_retriever.load(force_reload=True)
        return report

    @app.get("/api/v1/interactions", tags=["Automação e Registros (Ação 3)"])
    def list_interactions(
        limit: int = Query(default=50, ge=1, le=200),
        _auth: str = Depends(verify_authorization),
    ) -> dict[str, Any]:
        """Retorna o histórico automático de perguntas e respostas registradas."""
        items = database.list_interactions(limit=limit)
        return {"total": len(items), "interactions": items}

    @app.get("/api/v1/tickets", tags=["Automação e Registros (Ação 3)"])
    def list_tickets(
        limit: int = Query(default=50, ge=1, le=200),
        _auth: str = Depends(verify_authorization),
    ) -> dict[str, Any]:
        """Retorna os tickets de atendimento abertos automaticamente pelo motor de eventos."""
        items = database.list_tickets(limit=limit)
        return {"total": len(items), "tickets": items}

    @app.get("/api/v1/notifications", tags=["Automação e Registros (Ação 3)"])
    def list_notifications(
        limit: int = Query(default=50, ge=1, le=200),
        _auth: str = Depends(verify_authorization),
    ) -> dict[str, Any]:
        """Retorna as notificações disparadas automaticamente pelo barramento de eventos."""
        items = database.list_notifications(limit=limit)
        return {"total": len(items), "notifications": items}

    @app.get("/api/v1/workflows", tags=["Automação e Registros (Ação 3)"])
    def list_workflows(
        limit: int = Query(default=50, ge=1, le=200),
        _auth: str = Depends(verify_authorization),
    ) -> dict[str, Any]:
        """Lista as execuções de workflows com histórico de estados, tempos e retentativas."""
        items = database.list_workflow_executions(limit=limit)
        return {"total": len(items), "workflows": items}

    @app.get("/api/v1/workflows/{execution_id}", tags=["Automação e Registros (Ação 3)"])
    def get_workflow_detail(
        execution_id: str,
        _auth: str = Depends(verify_authorization),
    ) -> dict[str, Any]:
        """Consulta os detalhes e transições de estado de uma execução específica do workflow."""
        item = database.get_workflow_execution(execution_id)
        if not item:
            raise HTTPException(status_code=404, detail=f"Execução de workflow '{execution_id}' não encontrada.")
        return item

    @app.get("/api/v1/metrics", tags=["Observabilidade e Monitoramento"])
    def get_observability_metrics(_auth: str = Depends(verify_authorization)) -> dict[str, Any]:
        """Expõe métricas de desempenho, disponibilidade, confiabilidade, tokens e uso por provedor."""
        return {
            "metrics": get_metrics().snapshot(),
            "storage_counts": database.get_counts(),
            "ai_provider": ai_svc.get_provider_status(),
        }

    @app.get("/api/v1/logs", tags=["Observabilidade e Monitoramento"])
    def get_observability_logs(
        limit: int = Query(default=60, ge=1, le=200),
        trace_id: str | None = Query(default=None),
        level: str | None = Query(default=None),
        _auth: str = Depends(verify_authorization),
    ) -> dict[str, Any]:
        """Retorna os logs estruturados (JSONL) com suporte a filtragem por trace_id e severidade."""
        entries = get_logger().read_recent(limit=limit, trace_id=trace_id, level=level)
        return {"total": len(entries), "logs": entries}

    return app


app = create_app()
