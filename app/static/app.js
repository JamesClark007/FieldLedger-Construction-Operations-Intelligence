const $ = (selector) => document.querySelector(selector);
const money = (value) => {
  const n = Number(value || 0);
  if (Math.abs(n) >= 1_000_000) return `$${(n / 1_000_000).toFixed(2)}M`;
  if (Math.abs(n) >= 10_000) return `$${Math.round(n / 1_000)}k`;
  return `$${n.toLocaleString('en-US', { maximumFractionDigits: 0 })}`;
};
const fullMoney = (value) => `$${Number(value || 0).toLocaleString('en-US', { maximumFractionDigits: 0 })}`;
const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (ch) => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
}[ch]));
const healthClass = (health) => ({ 'On Track': 'on-track', Watch: 'watch', 'At Risk': 'at-risk' }[health] || 'watch');
let dashboardCache = null;
let toastTimer = null;

async function request(url, options = {}) {
  const response = await fetch(url, options);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.detail || `Request failed (${response.status})`);
  return payload;
}

function showToast(message, error = false) {
  const toast = $('#toast');
  toast.textContent = message;
  toast.style.background = error ? '#9d4d43' : '#294a4d';
  toast.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove('show'), 3200);
}

function renderKpis(data) {
  const k = data.kpis;
  $('#kpi-active').textContent = k.active_projects;
  $('#kpi-contract').textContent = money(k.contract_value);
  $('#kpi-margin').textContent = `${k.forecast_margin_pct.toFixed(1)}%`;
  $('#kpi-critical').textContent = k.critical_risks;
  $('#kpi-overdue').textContent = `${k.overdue_tasks} overdue tasks`;
  $('#nav-project-count').textContent = data.projects.length;
  $('#project-count').textContent = data.projects.length;
  $('#risk-count').textContent = data.risks.length;
  const day = new Date(`${data.as_of}T12:00:00`);
  $('#as-of-date').textContent = day.toLocaleDateString('en-US', { month: 'short', day: '2-digit', year: 'numeric' }).toUpperCase();
}

function renderBusinessUnits(units) {
  const container = $('#business-unit-chart');
  if (!units.length) {
    container.innerHTML = '<div class="risk-empty">No business unit data available.</div>';
    return;
  }
  const max = Math.max(...units.map((u) => Math.max(u.contract_value, u.forecast_cost)), 1);
  container.innerHTML = units.map((unit) => {
    const contractWidth = Math.max(0, Math.min(100, unit.contract_value / max * 100));
    const forecastWidth = Math.max(0, Math.min(100, unit.forecast_cost / max * 100));
    return `<div class="unit-row">
      <div class="unit-name" title="${esc(unit.business_unit)}">${esc(unit.business_unit)}</div>
      <div class="unit-track" title="Contract ${fullMoney(unit.contract_value)} · Forecast ${fullMoney(unit.forecast_cost)}">
        <span class="unit-contract" style="width:${contractWidth}%"></span>
        <span class="unit-forecast" style="width:${forecastWidth}%"></span>
      </div>
      <div class="unit-value">${money(unit.contract_value)}</div>
    </div>`;
  }).join('');
}

function renderRisks(risks) {
  const container = $('#risk-list');
  if (!risks.length) {
    container.innerHTML = '<div class="risk-empty">No risks detected by the current screening rules. Keep validating the data with project teams.</div>';
    return;
  }
  container.innerHTML = risks.slice(0, 8).map((risk) => {
    const cls = risk.severity.toLowerCase();
    return `<div class="risk-row">
      <span class="risk-severity-bar ${cls}"></span>
      <div><div class="risk-project">${esc(risk.project)}</div><div class="risk-title">${esc(risk.title)}</div></div>
      <div class="risk-detail">${esc(risk.detail)}</div>
      <div class="risk-action">${esc(risk.action)}</div>
      <span class="risk-badge ${cls}">${esc(risk.severity.toUpperCase())}</span>
    </div>`;
  }).join('');
}

function renderProjects(projects) {
  const body = $('#project-table-body');
  const query = $('#project-search').value.trim().toLowerCase();
  const rows = projects.filter((p) => [p.name, p.project_id, p.business_unit, p.location].some((v) => String(v).toLowerCase().includes(query)));
  if (!rows.length) {
    body.innerHTML = '<tr><td colspan="8" class="table-empty">No matching projects found.</td></tr>';
  } else {
    body.innerHTML = rows.map((p) => {
      const varianceClass = p.budget_variance > 0 ? 'variance-positive' : 'variance-negative';
      const varianceLabel = `${p.budget_variance_pct > 0 ? '+' : ''}${p.budget_variance_pct.toFixed(1)}%`;
      return `<tr class="project-row" data-project-id="${esc(p.project_id)}" tabindex="0" role="button" aria-label="Open ${esc(p.name)}">
        <td><div class="project-name">${esc(p.name)}</div><div class="project-id">${esc(p.project_id)} · ${esc(p.location)}</div></td>
        <td class="business-unit-cell">${esc(p.business_unit)}</td>
        <td><div class="progress-wrap"><span class="progress-track"><span class="progress-fill" style="display:block;width:${Math.max(0, Math.min(100, p.percent_complete))}%"></span></span><span class="progress-value">${Number(p.percent_complete).toFixed(0)}%</span></div></td>
        <td class="money-cell">${money(p.forecast_cost)}</td>
        <td class="money-cell ${varianceClass}">${varianceLabel}</td>
        <td class="open-items">${p.overdue_tasks} late · ${p.blocked_tasks} blocked</td>
        <td><span class="health-pill ${healthClass(p.health)}">${esc(p.health)}</span></td>
        <td class="row-arrow">↗</td>
      </tr>`;
    }).join('');
  }
  $('#table-summary').textContent = `Showing ${rows.length} of ${projects.length} projects`;
  body.querySelectorAll('[data-project-id]').forEach((row) => {
    row.addEventListener('click', () => openProject(row.dataset.projectId));
    row.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); openProject(row.dataset.projectId); }
    });
  });
}

function renderDataHealth(quality) {
  $('#quality-ring').textContent = `${quality.score}%`;
  $('#quality-bar-fill').style.width = `${quality.score}%`;
  $('#quality-copy').textContent = `${quality.projects_with_cost_and_schedule_data} of ${quality.counts.projects} projects have both cost and schedule records.`;
  $('#count-projects').textContent = quality.counts.projects;
  $('#count-tasks').textContent = quality.counts.tasks;
  $('#count-costs').textContent = quality.counts.cost_records;
  if (quality.last_import) {
    const item = quality.last_import;
    $('#latest-import').textContent = `${item.dataset.toUpperCase()} · ${item.row_count} rows · ${item.source_name}`;
  } else {
    $('#latest-import').textContent = 'No imports recorded.';
  }
}

function renderDashboard(data) {
  dashboardCache = data;
  renderKpis(data);
  renderBusinessUnits(data.business_units);
  renderRisks(data.risks);
  renderProjects(data.projects);
  renderDataHealth(data.data_quality);
}

async function loadDashboard() {
  $('#refresh-btn').textContent = '…';
  try {
    const data = await request('/api/dashboard');
    renderDashboard(data);
    const health = await request('/api/health');
    $('#ai-mode-label').textContent = health.ai_mode === 'Azure OpenAI available' ? 'Azure OpenAI configured · data-grounded prompts' : 'Rules engine ready · Azure AI optional';
  } catch (error) {
    showToast(error.message, true);
  } finally {
    $('#refresh-btn').textContent = '↻';
  }
}

function renderBrief(result) {
  const container = $('#brief-content');
  container.innerHTML = `<div class="brief-result">${esc(result.answer)}</div>
    <div class="assistant-input-row"><input id="assistant-question" type="text" maxlength="1000" placeholder="Ask about a project, cost or schedule risk…"><button id="assistant-send" aria-label="Ask question">→</button></div>`;
  $('#ai-mode-label').textContent = result.mode;
  $('#assistant-send').addEventListener('click', askAssistant);
  $('#assistant-question').addEventListener('keydown', (event) => { if (event.key === 'Enter') askAssistant(); });
}

async function generateBrief() {
  const button = $('#brief-btn');
  const original = button.innerHTML;
  button.disabled = true;
  button.innerHTML = '<span class="sparkle">✳</span> Generating…';
  try {
    const result = await request('/api/brief', { method: 'POST' });
    renderBrief(result);
    showToast('Portfolio brief generated.');
  } catch (error) { showToast(error.message, true); }
  finally { button.disabled = false; button.innerHTML = original; }
}

async function askAssistant() {
  const input = $('#assistant-question');
  const question = input?.value.trim();
  if (!question) return;
  const button = $('#assistant-send');
  button.disabled = true;
  button.textContent = '…';
  try {
    const result = await request('/api/assistant', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question })
    });
    renderBrief(result);
  } catch (error) { showToast(error.message, true); }
  finally {
    const nextButton = $('#assistant-send');
    if (nextButton) { nextButton.disabled = false; nextButton.textContent = '→'; }
  }
}

async function openProject(projectId) {
  try {
    const detail = await request(`/api/projects/${encodeURIComponent(projectId)}`);
    const p = detail.project;
    const tasks = detail.tasks.slice(0, 8);
    const costs = detail.costs.slice(0, 7);
    const taskHtml = tasks.length ? tasks.map((task) => {
      const late = new Date(`${task.due_date}T23:59:59`) < new Date() && !['done', 'complete', 'completed', 'closed'].includes(task.status.toLowerCase());
      return `<div class="modal-task"><div>${esc(task.name)}<small>${esc(task.owner)} · Due ${esc(task.due_date)}</small></div><span class="modal-flag" style="color:${late ? '#ad5b4d' : '#7b9686'}">${late ? 'PAST DUE' : esc(task.status.toUpperCase())}</span></div>`;
    }).join('') : '<div class="modal-task">No schedule tasks loaded.</div>';
    const costHtml = costs.length ? costs.map((cost) => `<div class="modal-cost"><div>${esc(cost.description)}<small>${esc(cost.vendor)} · ${esc(cost.record_type.toUpperCase())} · ${esc(cost.transaction_date)}</small></div><strong>${fullMoney(cost.amount)}</strong></div>`).join('') : '<div class="modal-cost">No cost records loaded.</div>';
    const topRisk = p.risks[0];
    $('#modal-content').innerHTML = `
      <div class="modal-eyebrow">${esc(p.project_id)} · ${esc(p.business_unit).toUpperCase()}</div>
      <h2 class="modal-title" id="modal-title">${esc(p.name)}</h2>
      <div class="modal-sub">${esc(p.client)} · ${esc(p.location)} · PM: ${esc(p.project_manager)}</div>
      <div class="modal-metrics">
        <div class="modal-metric"><small>CONTRACT VALUE</small><strong>${money(p.contract_value)}</strong></div>
        <div class="modal-metric"><small>FORECAST COST</small><strong>${money(p.forecast_cost)}</strong></div>
        <div class="modal-metric"><small>PROGRESS</small><strong>${Number(p.percent_complete).toFixed(0)}%</strong></div>
      </div>
      <div class="modal-metrics">
        <div class="modal-metric"><small>ACTUAL COST</small><strong>${money(p.actual_cost)}</strong></div>
        <div class="modal-metric"><small>COMMITTED</small><strong>${money(p.committed_cost)}</strong></div>
        <div class="modal-metric"><small>BUDGET VARIANCE</small><strong>${p.budget_variance_pct > 0 ? '+' : ''}${p.budget_variance_pct.toFixed(1)}%</strong></div>
      </div>
      <div class="modal-section-title">SCHEDULE / ACTION ITEMS</div>${taskHtml}
      <div class="modal-section-title">RECENT COST RECORDS</div>${costHtml}
      ${topRisk ? `<div class="modal-note"><strong>${esc(topRisk.severity)} · ${esc(topRisk.title)}.</strong> ${esc(topRisk.action)}</div>` : '<div class="modal-note">No current risk signals are detected for this project.</div>'}
      <div class="modal-note">Forecast method: earned-value CPI projection, floored by actual plus committed cost. Validate against the PM's latest estimate, change orders and remaining commitments.</div>`;
    $('#project-modal').classList.add('open');
    $('#project-modal').setAttribute('aria-hidden', 'false');
  } catch (error) { showToast(error.message, true); }
}

async function uploadDataset(dataset) {
  const input = $(`#upload-${dataset}`);
  const file = input.files?.[0];
  const feedback = $('#import-feedback');
  if (!file) {
    feedback.textContent = `Choose a ${dataset}.csv file first.`;
    feedback.className = 'feedback error';
    return;
  }
  const form = new FormData();
  form.append('file', file);
  const button = document.querySelector(`[data-upload="${dataset}"]`);
  const label = button.innerHTML;
  button.disabled = true;
  button.textContent = 'Importing…';
  feedback.textContent = `Validating ${file.name}…`;
  feedback.className = 'feedback';
  try {
    const result = await request(`/api/import/${dataset}`, { method: 'POST', body: form });
    feedback.textContent = `${result.rows_imported} ${dataset} rows imported successfully from ${result.source_name}.`;
    feedback.className = 'feedback';
    input.value = '';
    await loadDashboard();
    showToast(`${result.rows_imported} ${dataset} rows imported.`);
  } catch (error) {
    feedback.textContent = error.message;
    feedback.className = 'feedback error';
  } finally {
    button.disabled = false;
    button.innerHTML = label;
  }
}

document.addEventListener('DOMContentLoaded', () => {
  loadDashboard();
  $('#brief-btn').addEventListener('click', generateBrief);
  $('#brief-inline-btn').addEventListener('click', generateBrief);
  $('#refresh-btn').addEventListener('click', loadDashboard);
  $('#project-search').addEventListener('input', () => dashboardCache && renderProjects(dashboardCache.projects));
  document.querySelectorAll('[data-upload]').forEach((button) => button.addEventListener('click', () => uploadDataset(button.dataset.upload)));
  $('#modal-close').addEventListener('click', closeProjectModal);
  $('#project-modal').addEventListener('click', (event) => { if (event.target.id === 'project-modal') closeProjectModal(); });
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape') closeProjectModal(); });
});

function closeProjectModal() {
  $('#project-modal').classList.remove('open');
  $('#project-modal').setAttribute('aria-hidden', 'true');
}
