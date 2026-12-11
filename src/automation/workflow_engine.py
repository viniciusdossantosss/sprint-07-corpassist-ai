"""Motor de Workflow baseado em Estados, Transições, Tarefas, Eventos e Tratamento de Erros (Ação 3)."""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import Any

from src.ai.base import InferenceParams
from src.ai.service import AIService
from src.automation.event_bus import AutomationEventBus
from src.config import Settings, get_settings
from src.observability.logger import get_logger, new_trace_id
from src.observability.metrics import get_metrics
from src.pipeline.retriever import KnowledgeBaseRetriever
from src.pipeline.transform import strip_accents
from src.storage.database import Database, get_database


SECURITY_INCIDENT_TERMS = (
    "roubaram",
    "roubado",
    "roubo",
    "furto",
    "furtado",
    "perdi meu notebook",
    "perda de notebook",
    "perdi o notebook",
    "vazamento",
    "vazar dados",
    "ransomware",
    "malware",
    "hackeado",
    "invasao",
    "phishing",
)


class CorporateSupportWorkflow:
    """
    Orquestrador de estados que executa automaticamente o atendimento corporativo ponta a ponta:
    1. ValidateAndNormalizeRequest
    2. RetrieveKnowledgeContext
    3. InvokeAIModelWithRetry
    4. EvaluatePolicyAndConfidence (Choice State)
    5. PersistInteractionRecord
    6. DispatchEventsAndAutomation (Tickets + Notificações)
    7. EmitObservabilityTelemetry
    """

    workflow_name = "CorporateSupportWorkflow"

    def __init__(
        self,
        retriever: KnowledgeBaseRetriever | None = None,
        ai_service: AIService | None = None,
        event_bus: AutomationEventBus | None = None,
        db: Database | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.db = db or get_database()
        self.retriever = retriever or KnowledgeBaseRetriever()
        self.ai_service = ai_service or AIService(settings=self.settings)
        self.event_bus = event_bus or AutomationEventBus(db=self.db, settings=self.settings)
        self.logger = get_logger()
        self.metrics = get_metrics()

    @staticmethod
    def _detect_security_incident(question: str) -> bool:
        folded = strip_accents(question.lower())
        return any(term in folded for term in SECURITY_INCIDENT_TERMS)

    @staticmethod
    def _infer_department(chunks: list[dict[str, Any]], department_hint: str | None) -> str:
        if chunks and chunks[0]["score"] >= 0.35:
            return chunks[0]["department"]
        return department_hint or "Operações Corporativas"

    def execute(
        self,
        question: str,
        user_id: str = "colaborador.padrao",
        department_hint: str | None = None,
        inference_params: InferenceParams | None = None,
        top_k: int = 4,
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        """Executa todas as transições de estado do fluxo automatizado e retorna o resultado completo."""
        tid = trace_id or new_trace_id()
        execution_id = f"WFX-{uuid.uuid4().hex[:10].upper()}"
        interaction_id = f"INT-{uuid.uuid4().hex[:10].upper()}"
        started_at = datetime.now(timezone.utc).isoformat()
        wf_t0 = time.perf_counter()

        steps_log: list[dict[str, Any]] = []
        current_state = "ValidateAndNormalizeRequest"

        def record_step(state: str, status: str, duration_ms: float, output_summary: dict[str, Any]) -> None:
            steps_log.append(
                {
                    "state": state,
                    "status": status,
                    "duration_ms": round(duration_ms, 2),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "output_summary": output_summary,
                }
            )
            self.metrics.record_stage_latency(state, duration_ms)

        self.logger.info(
            "workflow",
            "workflow_started",
            f"Iniciando workflow {self.workflow_name} ({execution_id}).",
            tid,
            {"execution_id": execution_id, "user_id": user_id},
        )

        # Estado 1: ValidateAndNormalizeRequest
        t0 = time.perf_counter()
        normalized_question = " ".join(question.strip().split())
        record_step(
            "ValidateAndNormalizeRequest",
            "SUCCEEDED",
            (time.perf_counter() - t0) * 1000,
            {"question_length": len(normalized_question), "department_hint": department_hint},
        )

        # Estado 2: RetrieveKnowledgeContext
        current_state = "RetrieveKnowledgeContext"
        t0 = time.perf_counter()
        retrieved_chunks = self.retriever.search(
            normalized_question, top_k=top_k, department_hint=department_hint
        )
        rag_top_score = retrieved_chunks[0]["score"] if retrieved_chunks else 0.0
        record_step(
            "RetrieveKnowledgeContext",
            "SUCCEEDED",
            (time.perf_counter() - t0) * 1000,
            {
                "chunks_retrieved": len(retrieved_chunks),
                "rag_top_score": rag_top_score,
                "top_doc": retrieved_chunks[0]["doc_code"] if retrieved_chunks else None,
            },
        )

        # Estado 3: InvokeAIModelWithRetry
        current_state = "InvokeAIModelWithRetry"
        t0 = time.perf_counter()
        ai_resp = self.ai_service.generate_answer(
            question=normalized_question,
            context_chunks=retrieved_chunks,
            department_hint=department_hint,
            params=inference_params,
            trace_id=tid,
            allow_fallback=True,
        )
        record_step(
            "InvokeAIModelWithRetry",
            "SUCCEEDED_WITH_FALLBACK" if ai_resp.fallback_used else "SUCCEEDED",
            (time.perf_counter() - t0) * 1000,
            {
                "provider": ai_resp.provider,
                "model": ai_resp.model,
                "retries": ai_resp.retries,
                "fallback_used": ai_resp.fallback_used,
                "tokens_in": ai_resp.tokens_in,
                "tokens_out": ai_resp.tokens_out,
            },
        )

        # Estado 4: EvaluatePolicyAndConfidence (Choice State)
        current_state = "EvaluatePolicyAndConfidence"
        t0 = time.perf_counter()
        is_security_incident = self._detect_security_incident(normalized_question)
        threshold = self.settings.escalation_confidence_threshold
        low_confidence = rag_top_score < threshold
        answer_declares_missing = "não encontrei informações oficiais suficientes" in ai_resp.text.lower()

        if is_security_incident:
            decision = "ESCALATE_SECURITY_P1"
            event_type = "security.incident.detected"
            escalated = True
            escalation_reason = "Possível incidente crítico de segurança da informação / perda de equipamento detectado."
            target_department = "Segurança da Informação"
        elif low_confidence or answer_declares_missing:
            decision = "ESCALATE_HUMAN_TRIAGE_P2"
            event_type = "interaction.escalated"
            escalated = True
            escalation_reason = (
                f"Score de relevância RAG ({rag_top_score:.2f}) abaixo do limiar configurado ({threshold:.2f}) "
                "ou ausência de cobertura na base de conhecimento."
            )
            target_department = self._infer_department(retrieved_chunks, department_hint)
        else:
            decision = "AUTO_RESOLVED"
            event_type = "interaction.resolved"
            escalated = False
            escalation_reason = None
            target_department = self._infer_department(retrieved_chunks, department_hint)

        confidence_score = round(rag_top_score, 4)
        record_step(
            "EvaluatePolicyAndConfidence",
            "SUCCEEDED",
            (time.perf_counter() - t0) * 1000,
            {
                "decision": decision,
                "event_type": event_type,
                "escalated": escalated,
                "confidence_score": confidence_score,
                "target_department": target_department,
            },
        )

        # Estado 5: PersistInteractionRecord
        current_state = "PersistInteractionRecord"
        t0 = time.perf_counter()
        sources_summary = [
            {
                "chunk_id": ch["chunk_id"],
                "doc_code": ch["doc_code"],
                "title": ch["title"],
                "department": ch["department"],
                "section_title": ch["section_title"],
                "score": ch["score"],
            }
            for ch in retrieved_chunks
            if ch["score"] >= 0.25
        ]
        preliminary_latency_ms = round((time.perf_counter() - wf_t0) * 1000, 2)
        interaction_record = {
            "interaction_id": interaction_id,
            "trace_id": tid,
            "workflow_execution_id": execution_id,
            "user_id": user_id,
            "department_hint": target_department,
            "question": normalized_question,
            "answer": ai_resp.text,
            "provider_used": ai_resp.provider,
            "model_used": ai_resp.model,
            "confidence_score": confidence_score,
            "rag_top_score": rag_top_score,
            "sources": sources_summary,
            "status": "ESCALATED" if escalated else "RESOLVED",
            "escalated": escalated,
            "latency_ms": preliminary_latency_ms,
            "tokens_in": ai_resp.tokens_in,
            "tokens_out": ai_resp.tokens_out,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        self.db.save_interaction(interaction_record)
        self.event_bus.append_interaction_audit(interaction_record)
        record_step(
            "PersistInteractionRecord",
            "SUCCEEDED",
            (time.perf_counter() - t0) * 1000,
            {"interaction_id": interaction_id, "storage": "sqlite + jsonl_audit"},
        )

        # Estado 6: DispatchEventsAndAutomation
        current_state = "DispatchEventsAndAutomation"
        t0 = time.perf_counter()
        automation_result = self.event_bus.dispatch(
            event_type=event_type,
            interaction=interaction_record,
            escalation_reason=escalation_reason,
            target_department=target_department,
        )
        record_step(
            "DispatchEventsAndAutomation",
            "SUCCEEDED",
            (time.perf_counter() - t0) * 1000,
            {
                "event_type": event_type,
                "triggered_rules": automation_result["triggered_rules"],
                "tickets_count": len(automation_result["tickets_created"]),
                "notifications_count": len(automation_result["notifications_sent"]),
            },
        )

        # Estado 7: EmitObservabilityTelemetry
        current_state = "EmitObservabilityTelemetry"
        total_duration_ms = round((time.perf_counter() - wf_t0) * 1000, 2)
        interaction_record["latency_ms"] = total_duration_ms
        self.metrics.record_request(
            success=True,
            latency_ms=total_duration_ms,
            provider=ai_resp.provider,
            retries=ai_resp.retries,
            fallback_used=ai_resp.fallback_used,
            escalated=escalated,
            tokens_in=ai_resp.tokens_in,
            tokens_out=ai_resp.tokens_out,
        )
        record_step(
            "EmitObservabilityTelemetry",
            "SUCCEEDED",
            0.2,
            {"total_duration_ms": total_duration_ms, "trace_id": tid},
        )

        final_status = "COMPLETED_WITH_FALLBACK" if ai_resp.fallback_used else "COMPLETED"
        execution_record = {
            "execution_id": execution_id,
            "trace_id": tid,
            "workflow_name": self.workflow_name,
            "status": final_status,
            "current_state": "WorkflowCompleted",
            "started_at": started_at,
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "duration_ms": total_duration_ms,
            "retry_count": ai_resp.retries,
            "fallback_used": ai_resp.fallback_used,
            "error_message": ai_resp.metadata.get("fallback_reason"),
            "steps": steps_log,
        }
        self.db.save_workflow_execution(execution_record)

        self.logger.info(
            "workflow",
            "workflow_completed",
            f"Workflow {execution_id} concluído com status {final_status}.",
            tid,
            {
                "interaction_id": interaction_id,
                "decision": decision,
                "duration_ms": total_duration_ms,
                "escalated": escalated,
            },
        )

        return {
            "interaction_id": interaction_id,
            "trace_id": tid,
            "workflow_execution_id": execution_id,
            "status": interaction_record["status"],
            "decision": decision,
            "department": target_department,
            "question": normalized_question,
            "answer": ai_resp.text,
            "confidence_score": confidence_score,
            "rag_top_score": rag_top_score,
            "sources": sources_summary,
            "ai_metadata": {
                "provider": ai_resp.provider,
                "model": ai_resp.model,
                "latency_ms": ai_resp.latency_ms,
                "retries": ai_resp.retries,
                "fallback_used": ai_resp.fallback_used,
                "fallback_reason": ai_resp.metadata.get("fallback_reason"),
                "tokens_in": ai_resp.tokens_in,
                "tokens_out": ai_resp.tokens_out,
            },
            "automation": {
                "event_type": automation_result["event_type"],
                "triggered_rules": automation_result["triggered_rules"],
                "escalated": escalated,
                "escalation_reason": escalation_reason,
                "tickets_created": automation_result["tickets_created"],
                "notifications_sent": automation_result["notifications_sent"],
            },
            "workflow": {
                "execution_id": execution_id,
                "status": final_status,
                "duration_ms": total_duration_ms,
                "steps": steps_log,
            },
        }
