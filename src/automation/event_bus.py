"""Barramento de eventos, regras declarativas e automação de tickets/notificações (estilo EventBridge/n8n)."""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from src.config import Settings, get_settings
from src.observability.logger import get_logger
from src.observability.metrics import get_metrics
from src.storage.database import Database, get_database


_FILE_LOCK = threading.Lock()

DEPARTMENT_ROUTING: dict[str, dict[str, str]] = {
    "Segurança da Informação": {
        "email": "seguranca@nexustech.com.br",
        "channel": "#seguranca-csirt",
    },
    "Recursos Humanos": {
        "email": "rh@nexustech.com.br",
        "channel": "#gente-gestao",
    },
    "Financeiro": {
        "email": "financeiro@nexustech.com.br",
        "channel": "#financeiro",
    },
    "Tecnologia da Informação": {
        "email": "servicedesk@nexustech.com.br",
        "channel": "#suporte-ti",
    },
    "Compras e Suprimentos": {
        "email": "compras@nexustech.com.br",
        "channel": "#compras-suprimentos",
    },
    "Operações Corporativas": {
        "email": "operacoes@nexustech.com.br",
        "channel": "#central-operacoes",
    },
}


class AutomationEventBus:
    """Avalia regras de eventos e executa ações automáticas de registro, abertura de tickets e notificações."""

    def __init__(
        self,
        db: Database | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.db = db or get_database()
        self.settings = settings or get_settings()
        self.logger = get_logger()
        self.metrics = get_metrics()
        self.logs_dir = self.settings.logs_dir_path
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.interactions_audit_file = self.logs_dir / "interactions_audit.jsonl"
        self.notifications_outbox_file = self.logs_dir / "notifications_outbox.jsonl"

    def append_interaction_audit(self, interaction: dict[str, Any]) -> None:
        """Grava log imutável (JSONL) de auditoria para toda interação concluída."""
        line = json.dumps(interaction, ensure_ascii=False)
        with _FILE_LOCK:
            with self.interactions_audit_file.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")

    def _deliver_notification(
        self,
        trace_id: str,
        event_type: str,
        channel: str,
        recipient: str,
        subject: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        notif_id = f"NTF-{uuid.uuid4().hex[:8].upper()}"
        created_at = datetime.now(timezone.utc).isoformat()
        delivery_status = "DELIVERED_OUTBOX"

        # Se houver webhook externo configurado (n8n / Slack / Teams), realiza disparo HTTP real
        webhook_url = self.settings.automation_webhook_url.strip()
        if webhook_url:
            try:
                with httpx.Client(timeout=5.0) as client:
                    resp = client.post(
                        webhook_url,
                        json={
                            "notification_id": notif_id,
                            "trace_id": trace_id,
                            "event_type": event_type,
                            "channel": channel,
                            "recipient": recipient,
                            "subject": subject,
                            "payload": payload,
                            "created_at": created_at,
                        },
                    )
                delivery_status = "DELIVERED_WEBHOOK" if resp.status_code < 400 else f"WEBHOOK_HTTP_{resp.status_code}"
            except Exception as exc:
                delivery_status = "OUTBOX_FALLBACK_AFTER_WEBHOOK_ERROR"
                self.logger.warning(
                    "event_bus",
                    "webhook_delivery_failed",
                    f"Falha ao enviar webhook para {webhook_url}; mantido em outbox local.",
                    trace_id,
                    {"error": str(exc)},
                )

        record = {
            "notification_id": notif_id,
            "trace_id": trace_id,
            "event_type": event_type,
            "channel": channel,
            "recipient": recipient,
            "subject": subject,
            "payload": payload,
            "delivery_status": delivery_status,
            "created_at": created_at,
        }

        self.db.save_notification(record)
        self.metrics.record_notification()

        with _FILE_LOCK:
            with self.notifications_outbox_file.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")

        self.logger.info(
            "event_bus",
            "notification_dispatched",
            f"Notificação {notif_id} disparada para {recipient} ({channel}).",
            trace_id,
            {"event_type": event_type, "delivery_status": delivery_status},
        )
        return record

    def _create_ticket(
        self,
        interaction_id: str,
        trace_id: str,
        priority: str,
        department: str,
        category: str,
        title: str,
        description: str,
        requester: str,
    ) -> dict[str, Any]:
        ticket_id = f"TKT-{uuid.uuid4().hex[:8].upper()}"
        ticket = {
            "ticket_id": ticket_id,
            "interaction_id": interaction_id,
            "trace_id": trace_id,
            "priority": priority,
            "department": department,
            "category": category,
            "title": title,
            "description": description,
            "requester": requester,
            "status": "OPEN",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        self.db.save_ticket(ticket)
        self.metrics.record_ticket()
        self.logger.info(
            "event_bus",
            "ticket_created",
            f"Ticket automático {ticket_id} ({priority}) aberto para {department}.",
            trace_id,
            {"ticket_id": ticket_id, "priority": priority, "department": department, "category": category},
        )
        return ticket

    def dispatch(
        self,
        event_type: str,
        interaction: dict[str, Any],
        escalation_reason: str | None = None,
        target_department: str | None = None,
    ) -> dict[str, Any]:
        """Executa as regras associadas ao evento disparado pelo workflow."""
        trace_id = interaction["trace_id"]
        dept = target_department or interaction.get("department_hint") or "Operações Corporativas"
        route = DEPARTMENT_ROUTING.get(dept, DEPARTMENT_ROUTING["Operações Corporativas"])

        created_tickets: list[dict[str, Any]] = []
        sent_notifications: list[dict[str, Any]] = []
        triggered_rules: list[str] = []

        # Regra 1: Incidente Crítico de Segurança (P1)
        if event_type == "security.incident.detected":
            triggered_rules.append("RULE_SECURITY_INCIDENT_P1")
            sec_route = DEPARTMENT_ROUTING["Segurança da Informação"]
            ticket = self._create_ticket(
                interaction_id=interaction["interaction_id"],
                trace_id=trace_id,
                priority="P1 - Crítico",
                department="Segurança da Informação",
                category="Incidente de Segurança / CSIRT",
                title=f"[ALERTA P1] Possível incidente reportado por {interaction['user_id']}",
                description=(
                    f"Pergunta original: {interaction['question']}\n"
                    f"Motivo do acionamento: {escalation_reason or 'Palavra-chave crítica de segurança detectada'}.\n"
                    f"Ação recomendada: contato imediato (SLA 15 min) e contenção preventiva."
                ),
                requester=interaction["user_id"],
            )
            created_tickets.append(ticket)
            sent_notifications.append(
                self._deliver_notification(
                    trace_id=trace_id,
                    event_type=event_type,
                    channel=f"Email + Slack ({sec_route['channel']})",
                    recipient=sec_route["email"],
                    subject=f"[URGENTE P1] Ticket {ticket['ticket_id']} - Alerta de Segurança Corporativa",
                    payload={
                        "ticket_id": ticket["ticket_id"],
                        "interaction_id": interaction["interaction_id"],
                        "requester": interaction["user_id"],
                        "question": interaction["question"],
                        "sla_minutes": 15,
                    },
                )
            )

        # Regra 2: Escalonamento por baixa confiança / fora da base de conhecimento (P2)
        elif event_type == "interaction.escalated":
            triggered_rules.append("RULE_LOW_CONFIDENCE_ESCALATION_P2")
            ticket = self._create_ticket(
                interaction_id=interaction["interaction_id"],
                trace_id=trace_id,
                priority="P2 - Normal",
                department=dept,
                category="Triagem Humana / Assunto Não Coberto",
                title=f"[Triagem] Dúvida sem cobertura completa na KB ({dept})",
                description=(
                    f"Colaborador: {interaction['user_id']}\n"
                    f"Pergunta: {interaction['question']}\n"
                    f"Score RAG: {interaction['rag_top_score']} | Motivo: {escalation_reason or 'Baixa confiança'}"
                ),
                requester=interaction["user_id"],
            )
            created_tickets.append(ticket)
            sent_notifications.append(
                self._deliver_notification(
                    trace_id=trace_id,
                    event_type=event_type,
                    channel=f"Portal + Canal {route['channel']}",
                    recipient=route["email"],
                    subject=f"[Escalonamento] Ticket {ticket['ticket_id']} aberto para triagem em {dept}",
                    payload={
                        "ticket_id": ticket["ticket_id"],
                        "interaction_id": interaction["interaction_id"],
                        "rag_top_score": interaction["rag_top_score"],
                        "question": interaction["question"],
                    },
                )
            )

        # Regra 3: Interação resolvida com sucesso pelo assistente -> notificação de registro/resumo
        else:
            triggered_rules.append("RULE_INTERACTION_RESOLVED_LOG")
            sent_notifications.append(
                self._deliver_notification(
                    trace_id=trace_id,
                    event_type="interaction.resolved",
                    channel=f"Webhook / Registro Interno ({route['channel']})",
                    recipient=f"{interaction['user_id']}@nexustech.com.br",
                    subject=f"Protocolo {interaction['interaction_id']} - Atendimento concluído pelo CorpAssist AI",
                    payload={
                        "interaction_id": interaction["interaction_id"],
                        "department": dept,
                        "confidence_score": interaction["confidence_score"],
                        "sources": [s["doc_code"] for s in interaction.get("sources", [])],
                    },
                )
            )

        return {
            "event_type": event_type,
            "triggered_rules": triggered_rules,
            "tickets_created": created_tickets,
            "notifications_sent": sent_notifications,
        }
