(() => {
  const menu = document.getElementById('mobile-menu');
  const sidebar = document.getElementById('sidebar');
  menu?.addEventListener('click', () => sidebar?.classList.toggle('open'));

  function toast(message, type = 'success') {
    const region = document.getElementById('toast-region');
    if (!region) return;
    const el = document.createElement('div');
    el.className = `toast ${type}`;
    el.textContent = message;
    region.appendChild(el);
    window.setTimeout(() => el.remove(), 4200);
  }
  function escapeHTML(value) {
    return String(value ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
  }
  async function api(url, options = {}) {
    const headers = new Headers(options.headers || {});
    const token = document.querySelector('meta[name="csrf-token"]')?.content;
    if (token) headers.set('X-CSRFToken', token);
    const response = await fetch(url, {...options, headers});
    const contentType = response.headers.get('content-type') || '';
    const body = contentType.includes('application/json') ? await response.json() : {error: await response.text()};
    if (!response.ok) throw new Error(body.error || `Request failed (${response.status}).`);
    return body;
  }
  function riskMarkup(data) {
    const level = (data.risk_level || 'Low').toLowerCase().replaceAll(' ', '-');
    const score = Math.max(0, Math.min(100, Number(data.score || 0)));
    const reasons = (data.reasons || []).map(x => `<li>${escapeHTML(x)}</li>`).join('') || '<li>No additional indicators detected.</li>';
    const matches = (data.matching_records || []).map(x => `<div class="match-row"><strong>#${escapeHTML(x.incident_id)} · ${escapeHTML(x.incident_title)}</strong><br><span>${escapeHTML(x.source_type)} · ${escapeHTML(x.verification_status)} · ${escapeHTML(x.created_at || 'Timestamp unavailable')}</span></div>`).join('') || '<div class="result-muted">No historical matching records.</div>';
    const limitations = (data.limitations || []).slice(0, 3).map(x => `<li>${escapeHTML(x)}</li>`).join('');
    return `<div class="result-card"><div class="result-top"><strong>Assessment · ${escapeHTML(data.identifier || '')}</strong><span class="risk-pill risk-${level}">${escapeHTML(data.risk_level || 'Low')} RISK</span></div><div class="risk-score-line"><strong>${score}</strong><span>/ 100 · Prototype score, not a probability</span></div><div class="risk-meter"><span style="width:${score}%"></span></div><div class="result-subtitle">WHY THIS RESULT</div><ul class="result-list">${reasons}</ul><div class="result-subtitle">MATCHING INCIDENTS · ${Number(data.report_count || (data.matching_records || []).length)}</div>${matches}<div class="warning-note">${escapeHTML(data.report_count ? 'A historical report is an allegation unless independently verified.' : 'No matching reports found in the available sources checked. This does not guarantee that the identifier is safe.')}</div>${limitations ? `<div class="result-subtitle">LIMITATIONS</div><ul class="result-list">${limitations}</ul>` : ''}</div>`;
  }
  window.Trustnet = {toast, escapeHTML, api, riskMarkup};
})();
