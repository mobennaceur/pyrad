/* ═══════════════════════════════════════════════
   N1 Support Agent – Frontend Application
═══════════════════════════════════════════════ */

const API = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1'
  ? 'http://localhost:8000'
  : window.location.origin;

// ─── State ───────────────────────────────────
let dashboardData = null;
let currentAlertFilter = 'all';
let currentMetric = 'cpu_usage';
let perfChart = null;
let refreshInterval = null;
let isAnalyzing = false;

// ─── Metric labels & colors ──────────────────
const METRIC_CONFIG = {
  cpu_usage:       { label: 'CPU (%)',          color: '#6366f1', unit: '%' },
  memory_usage:    { label: 'Mémoire (%)',       color: '#f59e0b', unit: '%' },
  response_time_ms:{ label: 'Latence (ms)',      color: '#38bdf8', unit: 'ms' },
  error_rate:      { label: "Taux d'erreur (%)", color: '#ef4444', unit: '%' },
};

// ─── Status colors & labels ──────────────────
const STATUS_LABELS = {
  operational:    'OK',
  degraded:       'Dégradé',
  partial_outage: 'Partiel',
  major_outage:   'Critique',
};

// ─── Action type labels ──────────────────────
const ACTION_LABELS = {
  get_service_details:    'Analyse service',
  acknowledge_alert:      'Acquittement',
  resolve_alert:          'Résolution',
  create_incident_ticket: 'Ticket créé',
  escalate_to_n2:         'Escalade N2',
  analyze_trend:          'Analyse tendance',
  check_correlated_alerts:'Corrélation',
  get_runbook:            'Runbook consulté',
};

// ═══════════════════════════════════════════════
// Chart initialization
// ═══════════════════════════════════════════════
function initChart() {
  const ctx = document.getElementById('perf-chart').getContext('2d');
  perfChart = new Chart(ctx, {
    type: 'line',
    data: { labels: [], datasets: [] },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: { duration: 300 },
      interaction: { mode: 'index', intersect: false },
      plugins: {
        legend: {
          position: 'bottom',
          labels: { color: '#64748b', boxWidth: 10, font: { size: 10 } }
        },
        tooltip: {
          backgroundColor: '#161b27',
          borderColor: '#252d3d',
          borderWidth: 1,
          titleColor: '#e2e8f0',
          bodyColor: '#94a3b8',
          callbacks: {
            label: ctx => ` ${ctx.dataset.label}: ${ctx.parsed.y.toFixed(1)}${METRIC_CONFIG[currentMetric]?.unit || ''}`,
          }
        }
      },
      scales: {
        x: {
          grid: { color: '#1e2536' },
          ticks: { color: '#64748b', font: { size: 9 }, maxTicksLimit: 8 }
        },
        y: {
          grid: { color: '#1e2536' },
          ticks: { color: '#64748b', font: { size: 10 } },
          beginAtZero: true,
        }
      }
    }
  });
}

function setChartMetric(metric, btn) {
  currentMetric = metric;
  document.querySelectorAll('.chart-filters .chip').forEach(c => c.classList.remove('chip-active'));
  btn.classList.add('chip-active');
  if (dashboardData) updateChart(dashboardData.services);
}

function updateChart(services) {
  if (!perfChart || !services.length) return;

  const cfg = METRIC_CONFIG[currentMetric];
  const COLORS = ['#6366f1','#f59e0b','#22c55e','#ef4444','#38bdf8','#a78bfa','#fb923c','#34d399'];
  const maxPoints = services[0]?.history?.length || 20;
  const labels = Array.from({ length: maxPoints }, (_, i) => {
    const minutesAgo = (maxPoints - 1 - i) * 3;
    return minutesAgo === 0 ? 'Maintenant' : `-${minutesAgo}min`;
  });

  perfChart.data.labels = labels;
  perfChart.data.datasets = services.map((svc, i) => ({
    label: svc.service_name,
    data: svc.history.map(p => p.value),
    borderColor: COLORS[i % COLORS.length],
    backgroundColor: 'transparent',
    borderWidth: 1.5,
    pointRadius: 0,
    tension: 0.4,
  }));
  perfChart.options.scales.y.title = { display: true, text: cfg.label, color: '#64748b', font: { size: 10 } };
  perfChart.update('none');
}

// ═══════════════════════════════════════════════
// Services rendering
// ═══════════════════════════════════════════════
function renderServices(services) {
  const grid = document.getElementById('services-grid');
  document.getElementById('services-count').textContent = services.length;

  grid.innerHTML = services.map(svc => {
    const cpuClass = svc.cpu_usage > 90 ? 'critical' : svc.cpu_usage > 80 ? 'danger' : svc.cpu_usage > 70 ? 'warn' : 'ok';
    const memClass = svc.memory_usage > 90 ? 'critical' : svc.memory_usage > 80 ? 'danger' : svc.memory_usage > 70 ? 'warn' : 'ok';
    const rtClass  = svc.response_time_ms > 1000 ? 'critical' : svc.response_time_ms > 500 ? 'danger' : svc.response_time_ms > 200 ? 'warn' : 'ok';
    const errClass = svc.error_rate > 10 ? 'critical' : svc.error_rate > 5 ? 'danger' : svc.error_rate > 2 ? 'warn' : 'ok';

    return `
    <div class="service-card status-${svc.status}">
      <div class="svc-header">
        <span class="svc-name">${svc.service_name}</span>
        <span class="svc-status status-${svc.status}">${STATUS_LABELS[svc.status] || svc.status}</span>
      </div>
      <div class="svc-metrics">
        <div class="svc-metric">
          <span class="svc-metric-lbl">CPU</span>
          <span class="svc-metric-val ${cpuClass}">${svc.cpu_usage}%</span>
          <div class="metric-bar"><div class="metric-bar-fill ${cpuClass}" style="width:${svc.cpu_usage}%"></div></div>
        </div>
        <div class="svc-metric">
          <span class="svc-metric-lbl">Mémoire</span>
          <span class="svc-metric-val ${memClass}">${svc.memory_usage}%</span>
          <div class="metric-bar"><div class="metric-bar-fill ${memClass}" style="width:${svc.memory_usage}%"></div></div>
        </div>
        <div class="svc-metric">
          <span class="svc-metric-lbl">Latence</span>
          <span class="svc-metric-val ${rtClass}">${svc.response_time_ms}ms</span>
        </div>
        <div class="svc-metric">
          <span class="svc-metric-lbl">Erreurs</span>
          <span class="svc-metric-val ${errClass}">${svc.error_rate}%</span>
        </div>
      </div>
    </div>`;
  }).join('');
}

// ═══════════════════════════════════════════════
// Alerts rendering
// ═══════════════════════════════════════════════
function filterAlerts(filter, btn) {
  currentAlertFilter = filter;
  document.querySelectorAll('.alert-filters .chip').forEach(c => c.classList.remove('chip-active'));
  btn.classList.add('chip-active');
  if (dashboardData) renderAlerts(dashboardData.alerts);
}

function renderAlerts(alerts) {
  const list = document.getElementById('alerts-list');
  let filtered = alerts;

  if (currentAlertFilter === 'open') {
    filtered = alerts.filter(a => a.status === 'open');
  } else if (currentAlertFilter === 'critical') {
    filtered = alerts.filter(a => a.severity === 'critical' || a.severity === 'high');
  }

  const openCount = alerts.filter(a => a.status === 'open').length;
  document.getElementById('hstat-alerts').textContent = openCount;

  if (!filtered.length) {
    list.innerHTML = `<div class="empty-state"><p>Aucune alerte pour ce filtre</p></div>`;
    return;
  }

  // Sort by severity
  const sevOrder = { critical: 0, high: 1, medium: 2, low: 3, info: 4 };
  const sorted = [...filtered].sort((a, b) =>
    (sevOrder[a.severity] ?? 5) - (sevOrder[b.severity] ?? 5)
  );

  list.innerHTML = sorted.map(alert => `
    <div class="alert-item sev-${alert.severity} status-${alert.status}">
      <div class="alert-top">
        <span class="alert-sev-badge">${alert.severity}</span>
        <span class="alert-id">${alert.id}</span>
        <span class="alert-title">${alert.title}</span>
      </div>
      <div class="alert-meta">
        <span class="alert-service">${alert.service} ${alert.metric_value != null ? `· ${alert.metric_value}/${alert.threshold}` : ''}</span>
        <span class="alert-status-badge">${alert.status}</span>
      </div>
      ${alert.status === 'open' ? `
      <div class="alert-actions">
        <button class="btn btn-sm btn-warning" onclick="quickAck('${alert.id}')">Acquitter</button>
        <button class="btn btn-sm btn-success" onclick="quickResolve('${alert.id}')">Résoudre</button>
        <button class="btn btn-sm btn-ghost" onclick="quickEscalate('${alert.id}')">Escalader</button>
      </div>` : ''}
    </div>
  `).join('');
}

// ═══════════════════════════════════════════════
// Tickets rendering
// ═══════════════════════════════════════════════
function renderTickets(tickets) {
  const list = document.getElementById('tickets-list');
  document.getElementById('tickets-count').textContent = tickets.length;

  if (!tickets.length) {
    list.innerHTML = `<div class="empty-state"><p>Aucun ticket</p></div>`;
    return;
  }

  const sorted = [...tickets].sort((a, b) => {
    const po = { P1: 0, P2: 1, P3: 2, P4: 3 };
    return (po[a.priority] ?? 4) - (po[b.priority] ?? 4);
  });

  list.innerHTML = sorted.map(t => `
    <div class="ticket-item">
      <span class="ticket-priority prio-${t.priority}">${t.priority}</span>
      <div class="ticket-info">
        <div class="ticket-id">${t.id}</div>
        <div class="ticket-title" title="${t.title}">${t.title}</div>
        <div class="ticket-service">${t.service}</div>
      </div>
    </div>
  `).join('');
}

// ═══════════════════════════════════════════════
// Header / health pill update
// ═══════════════════════════════════════════════
function updateHeader(data) {
  const score = data.global_health_score;
  const pill = document.getElementById('health-pill');
  const label = document.getElementById('health-label');
  const scoreEl = document.getElementById('hstat-score');
  const incEl = document.getElementById('hstat-incidents');

  scoreEl.textContent = `${score}/100`;
  incEl.textContent = data.active_incidents;

  pill.className = 'health-pill';
  if (score >= 85) { label.textContent = 'Système Opérationnel'; }
  else if (score >= 60) { pill.classList.add('degraded'); label.textContent = 'Système Dégradé'; }
  else { pill.classList.add('critical'); label.textContent = 'État Critique'; }
}

// ═══════════════════════════════════════════════
// Dashboard refresh
// ═══════════════════════════════════════════════
async function refreshDashboard() {
  try {
    const res = await fetch(`${API}/api/dashboard`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    dashboardData = await res.json();

    updateHeader(dashboardData);
    renderServices(dashboardData.services);
    renderAlerts(dashboardData.alerts);
    renderTickets(dashboardData.tickets);
    updateChart(dashboardData.services);
  } catch (err) {
    console.error('Dashboard refresh failed:', err);
    showToast('Erreur de connexion au serveur', 'error');
  }
}

// ═══════════════════════════════════════════════
// AI Analysis
// ═══════════════════════════════════════════════
async function runAnalysis() {
  if (isAnalyzing) return;
  isAnalyzing = true;

  const btn = document.getElementById('btn-analyze');
  btn.disabled = true;
  btn.innerHTML = `<span class="ai-loading-spinner" style="width:14px;height:14px;border-width:2px;margin:0;"></span> Analyse...`;

  setAiStatus('running', 'Agent en cours...');
  showAiLoading();

  const question = document.getElementById('ai-question').value.trim();

  try {
    const res = await fetch(`${API}/api/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question: question || null }),
    });

    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || `HTTP ${res.status}`);
    }

    const result = await res.json();
    renderAnalysisResult(result);
    renderTimeline(result.actions_taken || []);

    // Refresh dashboard to show updated alerts/tickets
    await refreshDashboard();

    setAiStatus('done', 'Analyse terminée');
    showToast(`Analyse terminée – ${result.actions_taken?.length || 0} actions effectuées`, 'success');

  } catch (err) {
    setAiStatus('error', 'Erreur');
    showAiError(err.message);
    showToast(`Erreur d'analyse: ${err.message}`, 'error');
  } finally {
    isAnalyzing = false;
    btn.disabled = false;
    btn.innerHTML = `<svg width="16" height="16" viewBox="0 0 16 16" fill="none">
      <circle cx="8" cy="8" r="7" stroke="currentColor" stroke-width="1.5"/>
      <path d="M8 5v3l2 2" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
    </svg> Analyser`;
  }
}

function showAiLoading() {
  const steps = [
    'Analyse des métriques de performance...',
    'Identification des anomalies...',
    'Consultation des runbooks...',
    'Prise des actions correctives...',
    'Génération des recommandations...',
  ];

  let stepIdx = 0;
  const content = document.getElementById('ai-content');
  content.innerHTML = `
    <div class="ai-loading">
      <div class="ai-loading-spinner"></div>
      <div class="ai-loading-steps">
        ${steps.map((s, i) => `<div class="ai-step${i === 0 ? ' active' : ''}" id="step-${i}">
          <span class="ai-step-dot"></span>${s}
        </div>`).join('')}
      </div>
    </div>
  `;

  const interval = setInterval(() => {
    const prev = document.getElementById(`step-${stepIdx}`);
    if (prev) { prev.classList.remove('active'); prev.classList.add('done'); }
    stepIdx++;
    if (stepIdx < steps.length) {
      const next = document.getElementById(`step-${stepIdx}`);
      if (next) next.classList.add('active');
    } else {
      clearInterval(interval);
    }
  }, 1800);
}

function showAiError(message) {
  document.getElementById('ai-content').innerHTML = `
    <div class="ai-placeholder">
      <svg width="40" height="40" viewBox="0 0 40 40" fill="none">
        <circle cx="20" cy="20" r="18" stroke="#ef4444" stroke-width="1.5" opacity="0.5"/>
        <path d="M20 12v10M20 26v2" stroke="#ef4444" stroke-width="2" stroke-linecap="round"/>
      </svg>
      <p style="color:#ef4444">Erreur lors de l'analyse</p>
      <p class="ai-hint">${message}</p>
    </div>
  `;
}

function renderAnalysisResult(result) {
  const content = document.getElementById('ai-content');

  const healthClass = result.health_assessment.includes('bonne') ? 'good'
    : result.health_assessment.includes('critique') ? 'critical' : 'warn';

  const issuesHtml = result.critical_issues?.length
    ? `<div class="analysis-section">
        <div class="analysis-section-title">Problèmes Critiques</div>
        <ul class="issue-list">${result.critical_issues.map(i => `<li>${i}</li>`).join('')}</ul>
       </div>`
    : '';

  const recsHtml = result.recommendations?.length
    ? `<div class="analysis-section">
        <div class="analysis-section-title">Recommandations</div>
        <ul class="rec-list">${result.recommendations.map(r => `<li>${r}</li>`).join('')}</ul>
       </div>`
    : '';

  const escalHtml = result.escalation_needed
    ? `<div class="escalation-banner">
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" flex-shrink="0">
          <path d="M8 1L15 14H1L8 1z" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>
          <path d="M8 6v4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
        </svg>
        <div><strong>Escalade N2 déclenchée</strong><br>${result.escalation_reason || ''}</div>
       </div>`
    : '';

  content.innerHTML = `
    <div class="analysis-result">
      <div class="health-banner ${healthClass}">${result.health_assessment}</div>
      ${escalHtml}
      ${issuesHtml}
      <div class="analysis-section">
        <div class="analysis-section-title">Analyse de Tendance</div>
        <div class="trend-text">${result.trend_analysis}</div>
      </div>
      ${recsHtml}
      <div class="analysis-section">
        <div class="analysis-section-title">Synthèse de l'Agent</div>
        <div class="summary-text">${result.summary}</div>
      </div>
    </div>
  `;
}

function renderTimeline(actions) {
  const timeline = document.getElementById('actions-timeline');
  document.getElementById('actions-count').textContent = actions.length;

  if (!actions.length) {
    timeline.innerHTML = `<div class="empty-state"><p>Aucune action effectuée</p></div>`;
    return;
  }

  timeline.innerHTML = actions.map(action => {
    const time = action.timestamp
      ? new Date(action.timestamp).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
      : '';
    let resultPreview = '';
    try {
      const parsed = JSON.parse(action.result);
      if (parsed.success !== undefined) {
        resultPreview = parsed.success ? '✓ Succès' : '✗ Échec';
      } else if (parsed.ticket_id) {
        resultPreview = `Ticket ${parsed.ticket_id}`;
      } else if (parsed.trend_direction) {
        resultPreview = `Tendance: ${parsed.trend_direction}`;
      }
    } catch { resultPreview = action.result.substring(0, 40); }

    return `
      <div class="timeline-item">
        <div class="timeline-dot action-${action.action_type}"></div>
        <div class="timeline-content">
          <div class="timeline-action">${ACTION_LABELS[action.action_type] || action.action_type}</div>
          <div class="timeline-desc">${action.description}</div>
          ${resultPreview ? `<div class="timeline-desc" style="color:#6366f1">${resultPreview}</div>` : ''}
        </div>
        <div class="timeline-time">${time}</div>
      </div>
    `;
  }).join('');
}

function setAiStatus(state, text) {
  const el = document.getElementById('ai-status');
  el.className = `ai-status ${state}`;
  document.getElementById('ai-status-text').textContent = text;
}

// ═══════════════════════════════════════════════
// Quick alert actions
// ═══════════════════════════════════════════════
async function quickAction(alertId, action) {
  try {
    const res = await fetch(`${API}/api/alerts/${alertId}/${action}`, { method: 'POST' });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const actionLabels = { acknowledge: 'acquittée', resolve: 'résolue', escalate: 'escaladée' };
    showToast(`Alerte ${alertId} ${actionLabels[action] || action}`, 'success');
    await refreshDashboard();
  } catch (err) {
    showToast(`Erreur: ${err.message}`, 'error');
  }
}

const quickAck = (id) => quickAction(id, 'acknowledge');
const quickResolve = (id) => quickAction(id, 'resolve');
const quickEscalate = (id) => quickAction(id, 'escalate');

// ═══════════════════════════════════════════════
// Toast notifications
// ═══════════════════════════════════════════════
function showToast(message, type = 'info') {
  const container = document.getElementById('toast-container');
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  const icons = { success: '✓', error: '✗', warning: '⚠', info: 'ℹ' };
  toast.innerHTML = `<span style="font-size:14px;flex-shrink:0">${icons[type] || 'ℹ'}</span><span>${message}</span>`;
  container.appendChild(toast);
  setTimeout(() => {
    toast.style.animation = 'slide-in 0.3s ease reverse';
    setTimeout(() => toast.remove(), 300);
  }, 4000);
}

// ═══════════════════════════════════════════════
// Auto-refresh
// ═══════════════════════════════════════════════
function setupAutoRefresh() {
  const toggle = document.getElementById('auto-refresh');

  function startRefresh() {
    refreshInterval = setInterval(refreshDashboard, 10000);
  }

  function stopRefresh() {
    if (refreshInterval) { clearInterval(refreshInterval); refreshInterval = null; }
  }

  toggle.addEventListener('change', () => {
    if (toggle.checked) { startRefresh(); showToast('Actualisation automatique activée', 'info'); }
    else { stopRefresh(); showToast('Actualisation automatique désactivée', 'info'); }
  });

  if (toggle.checked) startRefresh();
}

// ─── Enter key on question input ─────────────
document.addEventListener('DOMContentLoaded', () => {
  const input = document.getElementById('ai-question');
  if (input) {
    input.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') runAnalysis();
    });
  }
});

// ═══════════════════════════════════════════════
// Init
// ═══════════════════════════════════════════════
async function init() {
  initChart();
  await refreshDashboard();
  setupAutoRefresh();
}

init();
