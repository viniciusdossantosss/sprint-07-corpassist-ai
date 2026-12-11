const apiKeyInput = document.getElementById("api-key-input");

function authHeaders() {
  return {
    "Content-Type": "application/json",
    "X-API-Key": apiKeyInput ? apiKeyInput.value.trim() : "corpassist-dev-key-2026",
  };
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function formatMarkdownLight(text) {
  return escapeHtml(text).replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");
}

function switchTab(tabName) {
  document.querySelectorAll(".tab-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === tabName);
  });
  document.querySelectorAll(".tab-panel").forEach((p) => {
    p.classList.toggle("active", p.id === `tab-${tabName}`);
  });
  if (tabName === "kb") loadKnowledgeBase();
  if (tabName === "automation") loadAutomation();
  if (tabName === "observability") loadObservability();
}

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    document.getElementById("question-input").value = chip.dataset.q;
    document.getElementById("ask-form").dispatchEvent(new Event("submit"));
  });
});

async function loadHealth() {
  try {
    const res = await fetch("/api/v1/health");
    const data = await res.json();
    const prov = data.ai_provider || {};
    const modeLabel = prov.primary_credentials_present
      ? `${prov.configured_primary} (${prov.primary_model})`
      : `${prov.configured_primary} -> Fallback RAG Local`;
    document.getElementById("badge-provider").textContent = `IA: ${modeLabel}`;
    document.getElementById("badge-health").textContent = `API Saudável (${data.storage_counts.kb_documents} docs / ${data.storage_counts.kb_chunks} chunks)`;
  } catch (err) {
    document.getElementById("badge-health").textContent = "Erro de conexão";
    document.getElementById("badge-health").className = "badge badge-danger";
  }
}

function appendChatMessage(role, metaHtml, bodyHtml) {
  const container = document.getElementById("chat-messages");
  const div = document.createElement("div");
  div.className = `msg msg-${role}`;
  div.innerHTML = `<div class="msg-meta">${metaHtml}</div><div class="msg-body">${bodyHtml}</div>`;
  container.appendChild(div);
  container.scrollTop = container.scrollHeight;
}

function renderExecutionSidebar(result) {
  const summaryEl = document.getElementById("exec-summary");
  const statusBadge =
    result.status === "ESCALATED"
      ? `<span class="badge badge-warn">ESCALONADO (${escapeHtml(result.decision)})</span>`
      : `<span class="badge badge-success">RESOLVIDO</span>`;

  const ticketsCount = (result.automation?.tickets_created || []).length;
  const notifsCount = (result.automation?.notifications_sent || []).length;

  summaryEl.innerHTML = `
    <div class="kv-row"><span class="kv-key">Status</span><span class="kv-val">${statusBadge}</span></div>
    <div class="kv-row"><span class="kv-key">Interaction ID</span><span class="kv-val">${escapeHtml(result.interaction_id)}</span></div>
    <div class="kv-row"><span class="kv-key">Trace ID</span><span class="kv-val">${escapeHtml(result.trace_id)}</span></div>
    <div class="kv-row"><span class="kv-key">Departamento</span><span class="kv-val">${escapeHtml(result.department)}</span></div>
    <div class="kv-row"><span class="kv-key">Provedor / Modelo</span><span class="kv-val">${escapeHtml(result.ai_metadata.provider)} / ${escapeHtml(result.ai_metadata.model)}</span></div>
    <div class="kv-row"><span class="kv-key">Score RAG</span><span class="kv-val">${Number(result.rag_top_score).toFixed(3)}</span></div>
    <div class="kv-row"><span class="kv-key">Latência Total</span><span class="kv-val">${Number(result.workflow.duration_ms).toFixed(2)} ms</span></div>
    <div class="kv-row"><span class="kv-key">Tickets / Notificações</span><span class="kv-val">${ticketsCount} ticket(s) / ${notifsCount} notif.</span></div>
  `;

  const stepsEl = document.getElementById("workflow-steps-list");
  stepsEl.innerHTML = (result.workflow?.steps || [])
    .map(
      (s, idx) => `
      <li class="step-item ${s.status.includes("FALLBACK") ? "warn" : ""}">
        <span><strong>${idx + 1}. ${escapeHtml(s.state)}</strong></span>
        <span>${escapeHtml(s.status)} &bull; ${Number(s.duration_ms).toFixed(2)}ms</span>
      </li>`
    )
    .join("");

  const sourcesEl = document.getElementById("rag-sources-list");
  const sources = result.sources || [];
  if (!sources.length) {
    sourcesEl.innerHTML = `<p class="muted">Nenhuma fonte acima do limiar mínimo de relevância. Escalonamento automático acionado.</p>`;
  } else {
    sourcesEl.innerHTML = sources
      .map(
        (src) => `
        <div class="source-card">
          <div class="source-head">
            <span>${escapeHtml(src.doc_code)} &bull; ${escapeHtml(src.department)}</span>
            <span class="badge badge-info">Score ${Number(src.score).toFixed(2)}</span>
          </div>
          <div><strong>${escapeHtml(src.section_title)}</strong></div>
          <div class="muted">${escapeHtml(src.title)} (${escapeHtml(src.chunk_id)})</div>
        </div>`
      )
      .join("");
  }
}

document.getElementById("ask-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const qInput = document.getElementById("question-input");
  const question = qInput.value.trim();
  if (!question) return;

  const userId = document.getElementById("user-id-input").value.trim() || "vinicius.reis";
  const dept = document.getElementById("dept-select").value || null;
  const temperature = parseFloat(document.getElementById("temp-input").value || "0.2");

  appendChatMessage("user", `<strong>${escapeHtml(userId)}</strong>${dept ? " &bull; " + escapeHtml(dept) : ""}`, escapeHtml(question));
  qInput.value = "";

  const btn = document.getElementById("send-btn");
  btn.disabled = true;
  btn.textContent = "Processando...";

  try {
    const res = await fetch("/api/v1/ask", {
      method: "POST",
      headers: authHeaders(),
      body: JSON.stringify({
        question,
        user_id: userId,
        department_hint: dept,
        temperature,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      appendChatMessage(
        "assistant",
        `<span class="badge badge-danger">Erro HTTP ${res.status}</span> <span>${escapeHtml(data.trace_id || "")}</span>`,
        escapeHtml(data.message || "Falha ao processar a solicitação.")
      );
      return;
    }

    const meta = `<strong>CorpAssist AI</strong> <span class="badge ${data.status === "ESCALATED" ? "badge-warn" : "badge-success"}">${escapeHtml(data.status)}</span> <span>${escapeHtml(data.ai_metadata.provider)}</span> <span>${Number(data.workflow.duration_ms).toFixed(1)} ms</span>`;
    let extraAlert = "";
    if (data.automation?.tickets_created?.length) {
      const t = data.automation.tickets_created[0];
      extraAlert = `\n\n[Automação] Ticket ${t.ticket_id} (${t.priority}) aberto automaticamente para ${t.department} e equipe notificada.`;
    }
    appendChatMessage("assistant", meta, formatMarkdownLight(data.answer + extraAlert));
    renderExecutionSidebar(data);
  } catch (err) {
    appendChatMessage("assistant", `<span class="badge badge-danger">Erro de Rede</span>`, escapeHtml(err.message));
  } finally {
    btn.disabled = false;
    btn.textContent = "Enviar Consulta";
  }
});

async function loadLatestConversationForPreview() {
  try {
    const [intRes, wfRes] = await Promise.all([
      fetch("/api/v1/interactions?limit=10", { headers: authHeaders() }),
      fetch("/api/v1/workflows?limit=10", { headers: authHeaders() }),
    ]);
    if (!intRes.ok || !wfRes.ok) return;
    const intData = await intRes.json();
    const wfData = await wfRes.json();
    if (!intData.interactions.length) return;

    const params = new URLSearchParams(window.location.search);
    const focusIdx = parseInt(params.get("focus") || "0", 10);
    const latest = intData.interactions[Math.min(focusIdx, intData.interactions.length - 1)];
    const latestWf =
      wfData.workflows.find((w) => w.execution_id === latest.workflow_execution_id) || wfData.workflows[0];
    const container = document.getElementById("chat-messages");
    container.innerHTML = "";

    const slice = intData.interactions.slice(Math.max(0, focusIdx), Math.min(intData.interactions.length, focusIdx + 2)).reverse();
    for (const item of slice) {
      const wfMatch = wfData.workflows.find((w) => w.execution_id === item.workflow_execution_id);
      const lat = wfMatch ? wfMatch.duration_ms : item.latency_ms;
      appendChatMessage("user", `<strong>${escapeHtml(item.user_id)}</strong> &bull; ${escapeHtml(item.department_hint || "")}`, escapeHtml(item.question));
      const meta = `<strong>CorpAssist AI</strong> <span class="badge ${item.status === "ESCALATED" ? "badge-warn" : "badge-success"}">${escapeHtml(item.status)}</span> <span>${escapeHtml(item.provider_used)}</span> <span>${Number(lat).toFixed(1)} ms</span>`;
      appendChatMessage("assistant", meta, formatMarkdownLight(item.answer));
    }

    if (latestWf) {
      renderExecutionSidebar({
        interaction_id: latest.interaction_id,
        trace_id: latest.trace_id,
        status: latest.status,
        decision: latest.escalated ? "ESCALATED" : "AUTO_RESOLVED",
        department: latest.department_hint || "Corporativo",
        rag_top_score: latest.rag_top_score,
        sources: latest.sources || [],
        ai_metadata: {
          provider: latest.provider_used,
          model: latest.model_used,
        },
        automation: { tickets_created: latest.escalated ? [{}] : [], notifications_sent: [{}] },
        workflow: latestWf,
      });
    }
  } catch (_) {}
}

async function loadKnowledgeBase() {
  const [docsRes, catRes] = await Promise.all([
    fetch("/api/v1/kb/documents", { headers: authHeaders() }),
    fetch("/api/v1/kb/catalog", { headers: authHeaders() }),
  ]);
  if (!docsRes.ok) return;
  const docsData = await docsRes.json();
  const catData = catRes.ok ? await catRes.json() : {};
  const totalChunks = docsData.documents.reduce((acc, d) => acc + (d.chunk_count || 0), 0);
  const totalWords = docsData.documents.reduce((acc, d) => acc + (d.word_count || 0), 0);

  document.getElementById("kb-kpis").innerHTML = `
    <div class="kpi-card"><div class="kpi-label">Documentos Catalogados</div><div class="kpi-value">${docsData.total}</div><div class="kpi-sub">Formatos: ${(catData.formats_discovered || []).join(", ")}</div></div>
    <div class="kpi-card"><div class="kpi-label">Chunks Indexados</div><div class="kpi-value">${totalChunks}</div><div class="kpi-sub">BM25 + TF-IDF Híbrido</div></div>
    <div class="kpi-card"><div class="kpi-label">Palavras Processadas</div><div class="kpi-value">${totalWords}</div><div class="kpi-sub">Limpeza &amp; Normalização PT-BR</div></div>
    <div class="kpi-card"><div class="kpi-label">Qualidade do Catálogo</div><div class="kpi-value">${Math.round((catData.average_quality_score || 1) * 100)}%</div><div class="kpi-sub">Padrão AWS Glue Data Catalog</div></div>
  `;

  const tbody = document.querySelector("#kb-docs-table tbody");
  tbody.innerHTML = docsData.documents
    .map(
      (d) => `
      <tr>
        <td><code>${escapeHtml(d.doc_code)}</code></td>
        <td><strong>${escapeHtml(d.title)}</strong><div class="muted">${escapeHtml(d.source_file)}</div></td>
        <td>${escapeHtml(d.department)}</td>
        <td><span class="badge badge-info">${escapeHtml(d.file_format)}</span></td>
        <td>v${escapeHtml(d.version)}</td>
        <td>${d.word_count}</td>
        <td>${d.chunk_count}</td>
        <td>${escapeHtml(d.owner)}</td>
      </tr>`
    )
    .join("");
}

document.getElementById("reindex-btn").addEventListener("click", async () => {
  const btn = document.getElementById("reindex-btn");
  btn.disabled = true;
  btn.textContent = "Executando Pipeline...";
  try {
    await fetch("/api/v1/kb/reindex", { method: "POST", headers: authHeaders() });
    await loadKnowledgeBase();
    await loadHealth();
  } finally {
    btn.disabled = false;
    btn.textContent = "Reexecutar Pipeline ETL";
  }
});

document.getElementById("kb-search-btn").addEventListener("click", async () => {
  const query = document.getElementById("kb-search-input").value.trim();
  if (query.length < 2) return;
  const res = await fetch("/api/v1/kb/search", {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({ query, top_k: 4 }),
  });
  const data = await res.json();
  const out = document.getElementById("kb-search-results");
  if (!data.results?.length) {
    out.innerHTML = `<p class="muted">Nenhum chunk localizado para "${escapeHtml(query)}".</p>`;
    return;
  }
  out.innerHTML = data.results
    .map(
      (r) => `
      <div class="source-card">
        <div class="source-head">
          <span>${escapeHtml(r.doc_code)} &bull; ${escapeHtml(r.section_title)}</span>
          <span class="badge badge-success">Score ${Number(r.score).toFixed(3)}</span>
        </div>
        <p>${escapeHtml(r.content)}</p>
      </div>`
    )
    .join("");
});

async function loadAutomation() {
  const [intRes, tktRes, ntfRes, wfRes] = await Promise.all([
    fetch("/api/v1/interactions?limit=25", { headers: authHeaders() }),
    fetch("/api/v1/tickets?limit=25", { headers: authHeaders() }),
    fetch("/api/v1/notifications?limit=25", { headers: authHeaders() }),
    fetch("/api/v1/workflows?limit=25", { headers: authHeaders() }),
  ]);
  if (!intRes.ok) return;
  const ints = (await intRes.json()).interactions || [];
  const tkts = (await tktRes.json()).tickets || [];
  const ntfs = (await ntfRes.json()).notifications || [];
  const wfs = (await wfRes.json()).workflows || [];

  document.getElementById("auto-kpis").innerHTML = `
    <div class="kpi-card"><div class="kpi-label">Interações Registradas</div><div class="kpi-value">${ints.length}</div><div class="kpi-sub">SQLite + Auditoria JSONL</div></div>
    <div class="kpi-card"><div class="kpi-label">Workflows Concluídos</div><div class="kpi-value">${wfs.length}</div><div class="kpi-sub">7 estados auditados por execução</div></div>
    <div class="kpi-card"><div class="kpi-label">Tickets Automáticos</div><div class="kpi-value">${tkts.length}</div><div class="kpi-sub">P1 Segurança / P2 Triagem</div></div>
    <div class="kpi-card"><div class="kpi-label">Notificações Enviadas</div><div class="kpi-value">${ntfs.length}</div><div class="kpi-sub">Event Bus &amp; Webhook Outbox</div></div>
  `;

  document.querySelector("#tickets-table tbody").innerHTML =
    tkts.length
      ? tkts
          .map(
            (t) => `
          <tr>
            <td><code>${escapeHtml(t.ticket_id)}</code></td>
            <td><span class="badge ${t.priority.includes("P1") ? "badge-danger" : "badge-warn"}">${escapeHtml(t.priority)}</span></td>
            <td>${escapeHtml(t.department)}</td>
            <td>${escapeHtml(t.requester)}</td>
            <td>${escapeHtml(t.title)}</td>
            <td><span class="badge badge-info">${escapeHtml(t.status)}</span></td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="6" class="muted">Nenhum ticket aberto até o momento.</td></tr>`;

  document.querySelector("#notifications-table tbody").innerHTML =
    ntfs.length
      ? ntfs
          .map(
            (n) => `
          <tr>
            <td><code>${escapeHtml(n.notification_id)}</code></td>
            <td><code>${escapeHtml(n.event_type)}</code></td>
            <td>${escapeHtml(n.channel)}</td>
            <td>${escapeHtml(n.recipient)}</td>
            <td><span class="badge badge-success">${escapeHtml(n.delivery_status)}</span></td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="5" class="muted">Nenhuma notificação disparada.</td></tr>`;

  document.querySelector("#interactions-table tbody").innerHTML =
    ints.length
      ? ints
          .map(
            (i) => `
          <tr>
            <td><code>${escapeHtml(i.interaction_id)}</code></td>
            <td><code>${escapeHtml(i.trace_id)}</code></td>
            <td>${escapeHtml(i.department_hint || "-")}</td>
            <td>${escapeHtml(i.question)}</td>
            <td>${escapeHtml(i.provider_used)}</td>
            <td>${Number(i.rag_top_score).toFixed(2)}</td>
            <td><span class="badge ${i.escalated ? "badge-warn" : "badge-success"}">${escapeHtml(i.status)}</span></td>
            <td>${Number(i.latency_ms).toFixed(1)} ms</td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="8" class="muted">Nenhuma interação registrada.</td></tr>`;
}

async function loadObservability() {
  const [mRes, lRes] = await Promise.all([
    fetch("/api/v1/metrics", { headers: authHeaders() }),
    fetch("/api/v1/logs?limit=40", { headers: authHeaders() }),
  ]);
  if (!mRes.ok) return;
  const mData = await mRes.json();
  const m = mData.metrics;
  const logs = lRes.ok ? (await lRes.json()).logs : [];

  document.getElementById("obs-kpis").innerHTML = `
    <div class="kpi-card"><div class="kpi-label">Disponibilidade</div><div class="kpi-value">${m.availability_pct}%</div><div class="kpi-sub">${m.successful_requests}/${m.total_requests} requisições OK</div></div>
    <div class="kpi-card"><div class="kpi-label">Latência Média / P95</div><div class="kpi-value">${m.latency_ms.avg} ms</div><div class="kpi-sub">P50: ${m.latency_ms.p50}ms | P95: ${m.latency_ms.p95}ms</div></div>
    <div class="kpi-card"><div class="kpi-label">Retentativas / Fallbacks</div><div class="kpi-value">${m.ai_retries} / ${m.fallback_activations}</div><div class="kpi-sub">Resiliência automática ativa</div></div>
    <div class="kpi-card"><div class="kpi-label">Erros Validação / Auth</div><div class="kpi-value">${m.validation_errors} / ${m.auth_errors}</div><div class="kpi-sub">Proteção HTTP 422 / 401</div></div>
  `;

  const stages = Object.entries(m.stage_latency_ms || {});
  document.querySelector("#stages-table tbody").innerHTML = stages.length
    ? stages
        .map(
          ([name, st]) => `
        <tr>
          <td><code>${escapeHtml(name)}</code></td>
          <td>${st.count}</td>
          <td>${st.avg_ms} ms</td>
          <td>${st.p95_ms} ms</td>
        </tr>`
        )
        .join("")
    : `<tr><td colspan="4" class="muted">Aguardando execuções para telemetria de estágios.</td></tr>`;

  const provRows = Object.entries(m.provider_usage || {})
    .map(([p, c]) => `<div class="kv-row"><span class="kv-key">Provedor: ${escapeHtml(p)}</span><span class="kv-val">${c} chamadas</span></div>`)
    .join("");
  document.getElementById("provider-metrics").innerHTML = `
    ${provRows || '<div class="muted">Nenhuma chamada registrada ainda nesta sessão.</div>'}
    <div class="kv-row"><span class="kv-key">Tokens de Entrada (estimado)</span><span class="kv-val">${m.tokens.input_total}</span></div>
    <div class="kv-row"><span class="kv-key">Tokens de Saída (estimado)</span><span class="kv-val">${m.tokens.output_total}</span></div>
    <div class="kv-row"><span class="kv-key">Total Combinado de Tokens</span><span class="kv-val">${m.tokens.combined_total}</span></div>
    <div class="kv-row"><span class="kv-key">Escalonamentos</span><span class="kv-val">${m.escalations}</span></div>
  `;

  document.querySelector("#logs-table tbody").innerHTML = logs
    .map((entry) => {
      const lvlBadge =
        entry.level === "ERROR" ? "badge-danger" : entry.level === "WARNING" ? "badge-warn" : "badge-info";
      return `
        <tr>
          <td><code>${escapeHtml(entry.timestamp.slice(0, 19).replace("T", " "))}</code></td>
          <td><span class="badge ${lvlBadge}">${escapeHtml(entry.level)}</span></td>
          <td><code>${escapeHtml(entry.trace_id)}</code></td>
          <td>${escapeHtml(entry.component)}</td>
          <td><code>${escapeHtml(entry.event)}</code></td>
          <td>${escapeHtml(entry.message)}</td>
        </tr>`;
    })
    .join("");
}

document.getElementById("refresh-obs-btn").addEventListener("click", loadObservability);

(async function init() {
  await loadHealth();
  const params = new URLSearchParams(window.location.search);
  const initialTab = params.get("tab") || "chat";
  if (params.get("preload") === "1") {
    await loadLatestConversationForPreview();
  }
  if (initialTab !== "chat") {
    switchTab(initialTab);
  }
})();
