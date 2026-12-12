(() => {
  const {api, toast, escapeHTML, riskMarkup} = window.Trustnet;
  const I4C_IDENTIFIER_URL = 'https://cybercrime.gov.in/webform/suspect_search_repository.aspx';
  const I4C_WEBSITE_URL = 'https://cybercrime.gov.in/Webform/suspect_search_websites.aspx';
  function externalCheckMarkup(value, type='upi') {
    const safeValue = String(value || '');
    if (!safeValue) return '';
    const encoded = escapeHTML(safeValue);
    const govUrl = type === 'url' ? I4C_WEBSITE_URL : I4C_IDENTIFIER_URL;
    return `<div class="result-card"><div class="result-subtitle">LEVEL 2 · OFFICIAL GOVERNMENT CHECK</div><p>Open the I4C Suspect Repository, enter the identifier and complete its CAPTCHA yourself. TRUSTNET AI cannot submit the CAPTCHA or read the government's result.</p><div class="result-kv"><span>Identifier to search</span><span>${encoded}</span></div><div class="pattern-actions"><button class="btn btn-secondary copy-identifier" type="button" data-copy="${encoded}">Copy identifier</button><a class="btn btn-primary" href="${govUrl}" target="_blank" rel="noopener noreferrer">Open I4C Suspect Search ↗</a></div><label class="level2-confirm"><input type="checkbox" class="level2-no-match"> I completed the official search and it showed no matching suspect record.</label><div class="warning-note">I4C says its repository is based on public complaints, may be incomplete and may contain errors. A no-match result is not proof of safety. If a match appears, do not proceed to payment.</div><div class="level3-gated" hidden><div class="result-subtitle">LEVEL 3 · BEHAVIOURAL PATTERN CHECK</div><p>Continue to review the offer, message or payment context for scam patterns.</p><a class="btn btn-secondary" href="/patterns">Open Scam Pattern Intelligence ↗</a></div></div>`;
  }
  function bindLevel2Gates(container) {
    container.querySelectorAll('.level2-no-match').forEach(check => check.addEventListener('change', () => {
      const card = check.closest('.result-card');
      const next = card?.querySelector('.level3-gated');
      if (next) next.hidden = !check.checked;
      const payment = container.querySelector('.payment-handoff-gated');
      if (payment) payment.hidden = !check.checked;
    }));
  }
  document.addEventListener('click', async event => {
    const button = event.target.closest('.copy-identifier');
    if (!button) return;
    try { await navigator.clipboard.writeText(button.dataset.copy || ''); toast('Identifier copied.', 'success'); } catch (_) { toast('Clipboard access unavailable. Copy the identifier manually.', 'error'); }
  });
  function setLoading(button, active, original) {
    if (!button) return;
    button.disabled = active;
    button.textContent = active ? 'Analysing…' : original;
  }
  document.querySelectorAll('form[data-api-form]').forEach(form => {
    form.addEventListener('submit', async event => {
      event.preventDefault();
      const button = form.querySelector('button[type="submit"]');
      const original = button?.innerText || 'Analyse';
      const target = document.getElementById(form.dataset.result);
      if (target) target.innerHTML = '';
      setLoading(button, true, original);
      try {
        const body = Object.fromEntries(new FormData(form).entries());
        const data = await api(form.action, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
        if (form.action.endsWith('/predict-transaction')) {
          const flagged = Boolean(data.flagged_for_review);
          const state = flagged ? 'FLAG FOR REVIEW' : 'NOT FLAGGED';
          const stateClass = flagged ? 'risk-high' : 'risk-low';
          const limitationRows = (data.limitations || []).map(item => `<li>${escapeHTML(item)}</li>`).join('');
          target.innerHTML = `<div class="result-card"><div class="result-top"><strong>${escapeHTML(data.model_name || 'PaySim transaction model')}</strong><span class="risk-pill ${stateClass}">${state}</span></div><div class="risk-score-line"><strong>${Number(data.model_score).toFixed(2)}%</strong><span>model output score · review threshold ${Number(data.decision_threshold).toFixed(2)}%</span></div><div class="risk-meter"><span style="width:${Math.max(0, Math.min(100, Number(data.model_score)))}%"></span></div><div class="result-subtitle">MODEL ASSESSMENT</div><p>${flagged ? 'The model output crossed the validation-selected threshold. Review the transaction and verify through trusted channels.' : 'The model output did not cross the selected threshold. This is not a guarantee that the transaction is safe.'}</p><div class="result-subtitle">IMPORTANT LIMITATIONS</div><ul class="result-list">${limitationRows}</ul></div>`;
        } else if (form.action.endsWith('/analyze-message')) {
          const indicators = (data.indicators || []).map(item => `<li><b>${escapeHTML(item.label)}</b>: ${escapeHTML((item.phrases || []).join(', '))} (+${item.points})</li>`).join('') || '<li>No configured wording indicators detected.</li>';
          const extracted = data.extracted_identifiers || {};
          const extractedRows = Object.entries(extracted).filter(([k,v]) => Array.isArray(v) && v.length).map(([k,v]) => `<div class="result-kv"><span>${escapeHTML(k)}</span><span>${escapeHTML(v.join(', '))}</span></div>`).join('');
          const matchRows = (data.matching_records || []).map(row => `<div class="match-row"><b>#${escapeHTML(row.incident_id)} · ${escapeHTML(row.incident_title)}</b><br><span>${escapeHTML(row.identifier_type)}: ${escapeHTML(row.identifier)} · ${escapeHTML(row.source_type)} · ${escapeHTML(row.verification_status)}</span></div>`).join('') || '<div class="result-muted">No historical matching records for extracted identifiers.</div>';
          const reasons = (data.reasons || []).map(reason => `<li>${escapeHTML(reason)}</li>`).join('');
          target.innerHTML = `<div class="result-card"><div class="result-top"><strong>Message indicator review</strong><span class="risk-pill risk-${String(data.risk_level).toLowerCase().replaceAll(' ','-')}">${escapeHTML(data.risk_level)} RISK</span></div><div class="risk-score-line"><strong>${data.score}</strong><span>/ 100 · rule-based signal score</span></div><div class="risk-meter"><span style="width:${data.score}%"></span></div><div class="result-subtitle">DETECTED PATTERNS</div><ul class="result-list">${indicators}</ul><div class="result-subtitle">ASSESSMENT REASONS</div><ul class="result-list">${reasons}</ul><div class="result-subtitle">EXTRACTED IDENTIFIERS</div>${extractedRows || '<div class="result-muted">No identifiers extracted.</div>'}<div class="result-subtitle">HISTORICAL MATCHES</div>${matchRows}<div class="warning-note">${escapeHTML(data.source_information || data.explanation)} ${escapeHTML((data.limitations || []).join(' '))}</div></div>`;
        } else if (form.action.endsWith('/check-url')) {
          const dataRows = `<div class="result-kv"><span>Normalised URL</span><span>${escapeHTML(data.url_analysis?.normalized_url)}</span></div><div class="result-kv"><span>Host</span><span>${escapeHTML(data.url_analysis?.host)}</span></div>`;
          const flags = (data.url_analysis?.indicators || []).map(x => `<li>${escapeHTML(x.label)} (+${x.points})</li>`).join('') || '<li>No configured structural indicators detected.</li>';
          target.innerHTML = riskMarkup(data) + `<div class="result-card">${dataRows}<div class="result-subtitle">URL STRUCTURE INDICATORS</div><ul class="result-list">${flags}</ul><div class="warning-note">The URL was inspected as text only; it was not opened.</div></div>` + externalCheckMarkup(body.url, 'url');
          bindLevel2Gates(target);
        } else {
          const isUpi = form.action.endsWith('/check-upi');
          const isPhone = form.action.endsWith('/check-phone');
          const isUrl = form.action.endsWith('/check-url');
          const identifier = isUpi ? body.upi_id : isPhone ? body.phone : isUrl ? body.url : '';
          target.innerHTML = riskMarkup(data) + (identifier ? externalCheckMarkup(identifier, isUrl ? 'url' : 'upi') : '');
          bindLevel2Gates(target);
        }
        toast('Analysis completed.', 'success');
      } catch (error) {
        if (target) target.innerHTML = `<div class="error-note">${escapeHTML(error.message)}</div>`;
        toast(error.message, 'error');
      } finally { setLoading(button, false, original); }
    });
  });

  const qrForm = document.getElementById('qr-form');
  qrForm?.addEventListener('submit', async event => {
    event.preventDefault();
    const button = qrForm.querySelector('button[type="submit"]');
    const original = button.innerText;
    const target = document.getElementById(qrForm.dataset.result);
    target.innerHTML = '';
    setLoading(button, true, original);
    try {
      const data = await api(qrForm.action, {method:'POST', body:new FormData(qrForm)});
      const fields = Object.entries(data.fields || {}).map(([key,value]) => `<div class="result-kv"><span>${escapeHTML(key.replaceAll('_',' '))}</span><span>${escapeHTML(value)}</span></div>`).join('');
      const payee = data.fields?.payee_upi_id || '';
      const level2 = payee ? externalCheckMarkup(payee, 'upi') : '';
      const paymentLink = data.is_upi && payee && String(data.raw_payload || '').startsWith('upi://pay?') ? data.raw_payload : '';
      const localIdentifierHit = Number(data.upi_assessment?.report_count || 0) > 0;
      const paymentMarkup = paymentLink && !localIdentifierHit ? `<div class="result-card payment-handoff-gated" hidden><div class="result-subtitle">PAYMENT APP HANDOFF · OPTIONAL</div><p>Only continue if you independently verified the payee details and want to pay. On supported Android phones this opens the UPI app chooser; the payment app must show the details and ask you to confirm. TRUSTNET AI never initiates or confirms payment.</p><label class="checkbox-line"><input type="checkbox" id="payment-handoff-consent"> I have checked the payee name, UPI ID and amount in the payment app, and I choose to continue.</label><div class="pattern-actions"><a class="btn btn-primary disabled-payment-link" id="payment-handoff-link" href="${escapeHTML(paymentLink)}" aria-disabled="true" tabindex="-1">Open installed UPI app ↗</a></div><div class="warning-note">A decoded QR or clean local/I4C search does not mean a QR is genuine. Never pay if the payee or amount is unexpected. Payment handoff may not work in desktop browsers.</div></div>` : '';
      target.innerHTML = `<div class="result-card"><div class="result-top"><strong>${data.is_upi ? 'UPI payment QR decoded' : 'QR content decoded'}</strong><span class="risk-pill risk-moderate">${data.is_upi ? 'UNVERIFIED' : 'NON-UPI / UNKNOWN'}</span></div><p class="result-muted">${escapeHTML(data.message)}</p>${fields || '<div class="result-muted">No supported UPI fields were available.</div>'}<div class="result-subtitle">RAW PAYLOAD</div><div class="result-muted">${escapeHTML(data.raw_payload || '')}</div>${data.upi_assessment && !data.upi_assessment.error ? riskMarkup(data.upi_assessment) : data.upi_assessment?.error ? `<div class="warning-note">${escapeHTML(data.upi_assessment.error)}</div>` : ''}</div>${level2}${payee ? '' : '<div class="result-card"><div class="result-subtitle">LEVEL 3 · SCAM PATTERN REVIEW</div><p>Describe what the sender promised or asked you to do, and check for pressure tactics, unrealistic returns or withdrawal barriers.</p><a class="btn btn-secondary" href="/patterns">Open Scam Pattern Intelligence ↗</a></div>'}${paymentMarkup}`;
      bindLevel2Gates(target);
      const consent = target.querySelector('#payment-handoff-consent');
      const paymentAnchor = target.querySelector('#payment-handoff-link');
      const level3Reviewed = target.querySelector('#level3-reviewed');
      const updatePaymentPermission = () => {
        const allowed = Boolean(consent?.checked && level3Reviewed?.checked);
        paymentAnchor?.classList.toggle('disabled-payment-link', !allowed);
        if (paymentAnchor) { paymentAnchor.setAttribute('aria-disabled', String(!allowed)); paymentAnchor.tabIndex = allowed ? 0 : -1; }
      };
      consent?.addEventListener('change', updatePaymentPermission);
      level3Reviewed?.addEventListener('change', updatePaymentPermission);
      paymentAnchor?.addEventListener('click', event => { if (!consent?.checked || !level3Reviewed?.checked) event.preventDefault(); });
      toast('QR decoding completed.', 'success');
    } catch (error) {
      target.innerHTML = `<div class="error-note">${escapeHTML(error.message)}</div>`;
      toast(error.message, 'error');
    } finally { setLoading(button, false, original); }
  });
})();
