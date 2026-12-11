"""Testes do Workflow Automatizado, Barramento de Eventos, Tickets, Notificações e AWS Lambda Handler."""

from __future__ import annotations

import json
from pathlib import Path

from automation.aws.lambda_handler import lambda_handler
from src.ai.service import AIService
from src.automation.event_bus import AutomationEventBus
from src.automation.workflow_engine import CorporateSupportWorkflow
from src.config import BASE_DIR, Settings
from src.pipeline.retriever import KnowledgeBaseRetriever
from src.pipeline.run_pipeline import run_data_pipeline
from src.storage.database import Database


def _build_isolated_workflow(tmp_path: Path) -> tuple[CorporateSupportWorkflow, Database]:
    proc_dir = tmp_path / "processed"
    logs_dir = tmp_path / "logs"
    db = Database(tmp_path / "workflow.db")
    run_data_pipeline(raw_dir=BASE_DIR / "data" / "raw", processed_dir=proc_dir, db=db)

    cfg = Settings(
        ai_provider="local_fallback",
        data_processed_dir=str(proc_dir),
        database_path=str(tmp_path / "workflow.db"),
        logs_dir=str(logs_dir),
        escalation_confidence_threshold=0.35,
    )
    retriever = KnowledgeBaseRetriever(proc_dir / "search_index.json")
    ai_svc = AIService(settings=cfg)
    event_bus = AutomationEventBus(db=db, settings=cfg)
    wf = CorporateSupportWorkflow(retriever=retriever, ai_service=ai_svc, event_bus=event_bus, db=db, settings=cfg)
    return wf, db


def test_workflow_auto_resolved_interaction(tmp_path: Path) -> None:
    wf, db = _build_isolated_workflow(tmp_path)
    result = wf.execute(
        question="Qual o limite diário de alimentação no reembolso de viagem e qual o prazo de envio?",
        user_id="ana.souza",
        department_hint="Financeiro",
    )

    assert result["status"] == "RESOLVED"
    assert result["decision"] == "AUTO_RESOLVED"
    assert result["automation"]["escalated"] is False
    assert len(result["automation"]["tickets_created"]) == 0
    assert len(result["automation"]["notifications_sent"]) == 1
    assert len(result["workflow"]["steps"]) == 7
    assert "PROC-FIN-002" in result["answer"]
    assert db.get_counts()["interactions"] == 1
    assert db.get_counts()["workflow_executions"] == 1
    assert db.get_counts()["notifications"] == 1


def test_workflow_security_incident_triggers_p1_ticket(tmp_path: Path) -> None:
    wf, db = _build_isolated_workflow(tmp_path)
    result = wf.execute(
        question="Roubaram meu notebook corporativo no aeroporto, o que preciso fazer agora?",
        user_id="carlos.lima",
    )

    assert result["status"] == "ESCALATED"
    assert result["decision"] == "ESCALATE_SECURITY_P1"
    assert result["automation"]["event_type"] == "security.incident.detected"
    assert "RULE_SECURITY_INCIDENT_P1" in result["automation"]["triggered_rules"]
    assert len(result["automation"]["tickets_created"]) == 1
    ticket = result["automation"]["tickets_created"][0]
    assert ticket["priority"] == "P1 - Crítico"
    assert ticket["department"] == "Segurança da Informação"
    assert db.get_counts()["tickets"] == 1


def test_workflow_out_of_scope_triggers_p2_escalation(tmp_path: Path) -> None:
    wf, db = _build_isolated_workflow(tmp_path)
    result = wf.execute(
        question="Como configurar um cluster Kubernetes multi-região com Istio em produção?",
        user_id="dev.ops",
    )

    assert result["status"] == "ESCALATED"
    assert result["decision"] == "ESCALATE_HUMAN_TRIAGE_P2"
    assert result["automation"]["event_type"] == "interaction.escalated"
    assert len(result["automation"]["tickets_created"]) == 1
    assert result["automation"]["tickets_created"][0]["priority"] == "P2 - Normal"
    assert "Não encontrei informações oficiais suficientes" in result["answer"]


def test_aws_lambda_handler_auth_and_validation() -> None:
    # Sem API key -> 401
    unauth = lambda_handler({"headers": {}, "body": json.dumps({"question": "Como pedir férias?"})})
    assert unauth["statusCode"] == 401

    # Com API key válida e pergunta curta -> 422
    invalid = lambda_handler(
        {"headers": {"X-API-Key": "corpassist-dev-key-2026"}, "body": json.dumps({"question": "oi"})}
    )
    assert invalid["statusCode"] == 422
