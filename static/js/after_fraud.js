(() => {
  const {api, toast, escapeHTML} = window.Trustnet;
  const previewForm = document.getElementById('evidence-preview-form');
  const previewInput = document.getElementById('preview-files');
  const previewSelected = document.getElementById('preview-selected');
  previewInput?.addEventListener('change', () => {
    previewSelected.textContent = [...previewInput.files].map(f => `${f.name} (${(f.size/1024).toFixed(0)} KB)`).join(' · ');
  });
  previewForm?.addEventListener('submit', async event => {
    event.preventDefault();
    const button = previewForm.querySelector('button[type="submit"]');
    const target = document.getElementById('evidence-preview-result');
    if (!previewInput.files.length) { toast('Choose evidence files first.', 'error'); return; }
    button.disabled = true; button.textContent = 'Extracting text…'; target.innerHTML = '';
    try {
      const data = await api('/api/evidence/preview', {method:'POST', body:new FormData(previewForm)});
      const suggestions = data.suggestions || {};
      for (const [name, value] of Object.entries(suggestions)) {
        const field = document.querySelector(`#incident-form [name="${CSS.escape(name)}"]`);
        if (field && value && !field.value.trim()) field.value = value;
      }
      const counts = data.extracted || {};
      const summary = Object.entries(counts).filter(([,v]) => Array.isArray(v) && v.length).map(([k,v]) => `${k}: ${v.length}`).join(' · ') || 'No identifiers or amounts confidently recognised';
      target.innerHTML = `<div class="result-card"><strong>Evidence preview processed</strong><p class="result-muted">${escapeHTML(summary)}</p><p class="result-muted">Suggested fields have been filled only where blank. Check and correct every field before creating the incident.</p><p class="micro-note">${escapeHTML(data.privacy || '')}</p>${(data.warnings||[]).map(w=>`<p class="micro-note">${escapeHTML(w)}</p>`).join('')}</div>`;
      toast('Suggested details added. Please review them.', 'success');
    } catch(error) { target.innerHTML = `<div class="error-note">${escapeHTML(error.message)}</div>`; toast(error.message,'error'); }
    finally { button.disabled = false; button.textContent = 'Extract details & prefill form →'; }
  });
  const incidentForm = document.getElementById('incident-form');
  incidentForm?.addEventListener('submit', async event => {
    event.preventDefault();
    const button = incidentForm.querySelector('button[type="submit"]');
    const original = button.innerText;
    const result = document.getElementById('incident-create-result');
    result.innerHTML = '';
    button.disabled = true; button.textContent = 'Saving incident…';
    try {
      const body = Object.fromEntries(new FormData(incidentForm).entries());
      const data = await api(incidentForm.action, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
      result.innerHTML = `<div class="result-card"><strong>Incident #${data.incident_id} created.</strong><p class="result-muted">Your incident record has been saved. Continue to upload evidence or download the assistance report.</p><a class="btn btn-primary btn-small" href="${escapeHTML(data.next_url)}">Open incident record →</a></div>`;
      toast('Incident record created.', 'success');
    } catch(error) { result.innerHTML = `<div class="error-note">${escapeHTML(error.message)}</div>`; toast(error.message,'error'); }
    finally { button.disabled = false; button.innerText = original; }
  });

  const evidenceForm = document.getElementById('evidence-form');
  const fileInput = document.getElementById('files');
  const selected = document.getElementById('selected-files');
  fileInput?.addEventListener('change', () => {
    selected.innerHTML = [...fileInput.files].map(file => `<span>• ${escapeHTML(file.name)} (${(file.size/1024).toFixed(0)} KB)</span>`).join('');
  });
  evidenceForm?.addEventListener('submit', async event => {
    event.preventDefault();
    const button = evidenceForm.querySelector('button[type="submit"]');
    const original = button.innerText;
    const target = document.getElementById('evidence-upload-result');
    target.innerHTML = '';
    button.disabled = true; button.textContent = 'Uploading & processing…';
    try {
      const data = await api(`/api/incidents/${evidenceForm.dataset.incidentId}/evidence`, {method:'POST',body:new FormData(evidenceForm)});
      const rows = (data.files || []).map(file => `<div class="result-kv"><span>${escapeHTML(file.filename)}</span><span>${escapeHTML(file.status)} · ${file.extracted_identifier_count} identifier(s) extracted</span></div>`).join('');
      target.innerHTML = `<div class="result-card"><strong>Evidence processing finished</strong>${rows}<p class="result-muted">Refresh this page to view the updated evidence index and timeline.</p><button class="btn btn-secondary btn-small" onclick="location.reload()" type="button">Refresh record ↻</button></div>`;
      toast('Evidence uploaded and processed.', 'success');
    } catch(error) { target.innerHTML = `<div class="error-note">${escapeHTML(error.message)}</div>`; toast(error.message,'error'); }
    finally { button.disabled = false; button.innerText = original; }
  });

  const analyseButton = document.getElementById('analyse-incident');
  analyseButton?.addEventListener('click', async () => {
    const result = document.getElementById('incident-action-result');
    analyseButton.disabled = true; analyseButton.textContent = 'Analysing…';
    try {
      const data = await api(`/api/incidents/${analyseButton.dataset.id}/analyze`, {method:'POST'});
      result.innerHTML = `<div class="result-card"><strong>Incident analysis completed</strong><p class="result-muted">${data.identifiers.length} identifier(s) · ${data.matches.length} possible historical overlap(s) · ${data.timeline.length} timeline event(s).</p><button class="btn btn-secondary btn-small" onclick="location.reload()" type="button">Refresh analysis ↻</button></div>`;
      toast('Incident analysis completed.','success');
    } catch(error) { result.innerHTML = `<div class="error-note">${escapeHTML(error.message)}</div>`; toast(error.message,'error'); }
    finally { analyseButton.disabled = false; analyseButton.textContent = '↻ Re-analyse'; }
  });

  const deleteButton = document.getElementById('delete-incident');
  deleteButton?.addEventListener('click', async () => {
    if (!window.confirm('Delete this incident and all of its associated evidence files? This cannot be undone.')) return;
    deleteButton.disabled = true; deleteButton.textContent = 'Deleting…';
    try {
      await api(`/api/incidents/${deleteButton.dataset.id}`, {method:'DELETE'});
      toast('Incident and evidence deleted.','success');
      window.location.assign('/history');
    } catch(error) { toast(error.message,'error'); deleteButton.disabled = false; deleteButton.textContent = 'Delete incident and evidence'; }
  });
})();
