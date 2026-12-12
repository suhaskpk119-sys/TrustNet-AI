(() => {
  const {api, escapeHTML, toast} = window.Trustnet;
  const canvas = document.getElementById('graph-canvas');
  const summary = document.getElementById('graph-summary');
  const inspectorTitle = document.getElementById('inspector-title');
  const inspectorHint = document.getElementById('inspector-hint');
  const inspectorContent = document.getElementById('inspector-content');
  let graphData = null;
  let selected = null;

  function inspect(node, incidentIds) {
    selected = node.id;
    inspectorTitle.textContent = node.kind === 'incident' ? `Incident node · ${node.label}` : `${node.kind} identifier`;
    inspectorHint.textContent = node.kind === 'incident' ? 'Incident record connected to these available identifier values.' : 'Identifier value found in the following incident records.';
    const neighbours = graphData.edges.filter(e => e.from === node.id || e.to === node.id).map(e => e.from === node.id ? e.to : e.from);
    const incidentNodes = node.kind === 'incident' ? [node] : incidentIds.map(id => graphData.nodes.find(n => n.id === id)).filter(Boolean);
    const identifierNodes = node.kind === 'incident' ? neighbours.map(id => graphData.nodes.find(n => n.id === id)).filter(n => n && n.kind !== 'incident') : [];
    const relatedIncidents = incidentNodes.map(incidentNode => `<div class="inspector-row"><small>${escapeHTML(incidentNode.label)}</small><strong>${escapeHTML(incidentNode.title || '')}</strong><small>Created: ${escapeHTML(incidentNode.timestamp || 'Unavailable')} · Incident date: ${escapeHTML(incidentNode.incident_date || 'Not supplied')}</small><a class="inspector-link" href="/incidents/${Number(incidentNode.id.split('-')[1])}">Open incident ↗</a></div>`).join('');
    const relatedIdentifiers = identifierNodes.map(identifierNode => `<div class="inspector-row"><small>${escapeHTML(identifierNode.kind)} identifier</small><strong>${escapeHTML(identifierNode.value || identifierNode.label)}</strong></div>`).join('');
    inspectorContent.innerHTML = `<div class="inspector-row"><small>NODE LABEL</small><strong>${escapeHTML(node.label)}</strong></div><div class="inspector-row"><small>NODE TYPE</small><strong>${escapeHTML(node.kind)}</strong></div><div class="inspector-row"><small>CONNECTED INCIDENTS</small><strong>${node.kind === 'incident' ? 1 : incidentNodes.length}</strong></div>${relatedIncidents}${relatedIdentifiers}${(!relatedIncidents && !relatedIdentifiers) ? '<div class="result-muted">No incident connection available.</div>' : ''}`;
    canvas.querySelectorAll('.graph-node').forEach(el => el.classList.toggle('selected', el.dataset.nodeId === selected));
  }

  function draw(data) {
    graphData = data;
    summary.innerHTML = `<span><strong>${data.incident_count}</strong> incidents</span><span><strong>${data.node_count}</strong> nodes</span><span><strong>${data.edge_count}</strong> connections</span>`;
    if (!data.nodes.length) {
      canvas.innerHTML = '<div class="empty-state"><div class="empty-icon">⌘</div><strong>No relationship data yet</strong><span>Add incident records with shared identifiers to build the graph.</span></div>';
      return;
    }
    const width = 1000, height = 660, pad = 75;
    const xs = data.nodes.map(n => n.x), ys = data.nodes.map(n => n.y);
    const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
    const px = x => pad + (maxX === minX ? .5 : (x-minX)/(maxX-minX))*(width-pad*2);
    const py = y => pad + (maxY === minY ? .5 : (y-minY)/(maxY-minY))*(height-pad*2);
    const byId = Object.fromEntries(data.nodes.map(n => [n.id,n]));
    const edges = data.edges.map(e => {
      const a = byId[e.from], b = byId[e.to];
      return `<line class="graph-edge" x1="${px(a.x)}" y1="${py(a.y)}" x2="${px(b.x)}" y2="${py(b.y)}"><title>${escapeHTML(e.label)} · ${escapeHTML(e.timestamp || 'timestamp unavailable')}</title></line>`;
    }).join('');
    const nodes = data.nodes.map(n => {
      const x = px(n.x), y = py(n.y), incident = n.kind === 'incident';
      const radius = incident ? 22 : Math.min(16 + n.degree*2, 24);
      const label = n.label.length > 29 ? n.label.slice(0,26)+'…' : n.label;
      return `<g class="graph-node ${incident?'incident':'identifier'}" data-node-id="${escapeHTML(n.id)}" tabindex="0" role="button" aria-label="${escapeHTML(n.label)}"><circle cx="${x}" cy="${y}" r="${radius}"></circle><text x="${x}" y="${y+radius+15}" text-anchor="middle">${escapeHTML(label)}</text><title>${escapeHTML(n.label)}</title></g>`;
    }).join('');
    canvas.innerHTML = `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Incident and identifier relationship network">${edges}${nodes}</svg>`;
    canvas.querySelectorAll('.graph-node').forEach(el => {
      const handle = () => {
        const node = byId[el.dataset.nodeId];
        const incidentIds = node.kind === 'incident' ? data.edges.filter(e => e.from === node.id || e.to === node.id).map(e => e.from === node.id ? e.to : e.from).filter(id=>id.startsWith('incident-')) : data.edges.filter(e => e.from === node.id || e.to === node.id).map(e => e.from === node.id ? e.to : e.from).filter(id=>id.startsWith('incident-'));
        inspect(node, [...new Set(incidentIds)]);
      };
      el.addEventListener('click', handle);
      el.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') {e.preventDefault();handle();} });
    });
    if (selected && byId[selected]) {
      const node = byId[selected];
      const incidentIds = data.edges.filter(e => e.from === node.id || e.to === node.id).map(e => e.from === node.id ? e.to : e.from).filter(id=>id.startsWith('incident-'));
      inspect(node, [...new Set(incidentIds)]);
    }
  }
  async function load() {
    canvas.innerHTML = '<div class="graph-loading">Building relationship map…</div>';
    try { draw(await api('/api/graph/data')); }
    catch(error) { canvas.innerHTML = `<div class="error-note">${escapeHTML(error.message)}</div>`; toast(error.message,'error'); }
  }
  document.getElementById('refresh-graph')?.addEventListener('click', load);
  load();
})();
