// If the Three.js module CDN cannot be reached, keep the graph usable with the bundled SVG renderer.
window.setTimeout(() => {
  if (window.TRUSTNET_GRAPH_3D_READY) return;
  const script = document.createElement('script');
  script.src = '/static/js/graph.js';
  script.onerror = () => {
    const host = document.getElementById('graph-canvas');
    if (host) host.innerHTML = '<div class="empty-state"><strong>3D graph could not be loaded</strong><span>Check your internet connection and refresh the page. The other TRUSTNET AI tools remain available.</span></div>';
  };
  document.body.appendChild(script);
}, 6500);
