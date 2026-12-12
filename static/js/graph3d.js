import * as THREE from 'https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js';
import { OrbitControls } from 'https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/controls/OrbitControls.js';

window.TRUSTNET_GRAPH_3D_READY = true;
const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const { api, escapeHTML, toast } = window.Trustnet;
const host = document.getElementById('graph-canvas');
const summary = document.getElementById('graph-summary');
const inspectorTitle = document.getElementById('inspector-title');
const inspectorHint = document.getElementById('inspector-hint');
const inspectorContent = document.getElementById('inspector-content');
const searchInput = document.getElementById('graph-search');
const typeFilter = document.getElementById('graph-type-filter');
let graphData = null, selectedId = null, nodeObjects = [], particles = [], renderer, scene, camera, controls, raycaster, pointer;
let animationFrame = 0;
const colorFor = kind => kind === 'incident' ? 0x5c9eff : kind === 'upi' ? 0x55e0eb : kind === 'phone' ? 0xa695ff : kind === 'url' ? 0xffb66b : 0x75d6c9;
const kindName = kind => kind === 'incident' ? 'Incident' : `${String(kind || 'other').toUpperCase()} identifier`;

function stableDepth(id) {
  let h = 0; for (let i = 0; i < id.length; i++) h = ((h << 5) - h + id.charCodeAt(i)) | 0;
  return ((Math.abs(h) % 1000) / 1000 - 0.5) * 4.5;
}
function escapeNode(value) { return escapeHTML(value); }

function showInspector(node) {
  selectedId = node.id;
  const relatedEdgeNodes = graphData.edges
    .filter(edge => edge.from === node.id || edge.to === node.id)
    .map(edge => edge.from === node.id ? edge.to : edge.from);
  const relatedIncidentNodes = node.kind === 'incident'
    ? [node]
    : relatedEdgeNodes.map(id => graphData.nodes.find(item => item.id === id)).filter(item => item?.kind === 'incident');
  const relatedIdentifiers = node.kind === 'incident'
    ? relatedEdgeNodes.map(id => graphData.nodes.find(item => item.id === id)).filter(item => item && item.kind !== 'incident')
    : [];
  inspectorTitle.textContent = node.kind === 'incident' ? `Incident node · ${node.label}` : `${kindName(node.kind)} · ${node.value || node.label}`;
  inspectorHint.textContent = 'The following connections are derived from matching values in the available local records.';
  const incidentsHtml = relatedIncidentNodes.map(item => {
    const id = Number(String(item.id).split('-')[1]);
    return `<div class="inspector-row"><small>${escapeNode(item.label)}</small><strong>${escapeNode(item.title || 'Untitled incident')}</strong><small>Created: ${escapeNode(item.timestamp || 'Unavailable')} · Incident date: ${escapeNode(item.incident_date || 'Not supplied')}</small><a class="inspector-link" href="/incidents/${id}">Open incident ↗</a></div>`;
  }).join('');
  const identifiersHtml = relatedIdentifiers.map(item => `<div class="inspector-row"><small>${escapeNode(kindName(item.kind))}</small><strong>${escapeNode(item.value || item.label)}</strong></div>`).join('');
  inspectorContent.innerHTML = `<div class="inspector-row"><small>NODE TYPE</small><strong>${escapeNode(kindName(node.kind))}</strong></div><div class="inspector-row"><small>NODE LABEL</small><strong>${escapeNode(node.label)}</strong></div><div class="inspector-row"><small>CONNECTED INCIDENTS</small><strong>${relatedIncidentNodes.length}</strong></div>${incidentsHtml}${identifiersHtml || ''}`;
  nodeObjects.forEach(item => {
    const active = item.userData.nodeId === selectedId;
    item.scale.setScalar(active ? 1.38 : 1);
    item.userData.selected = active;
  });
}

function makeLabel(text, color) {
  const canvas = document.createElement('canvas');
  const ctx = canvas.getContext('2d');
  canvas.width = 512; canvas.height = 100;
  ctx.font = '600 30px Manrope, Arial';
  const label = text.length > 28 ? `${text.slice(0, 25)}…` : text;
  ctx.fillStyle = '#d9eff9'; ctx.shadowColor = color; ctx.shadowBlur = 16;
  ctx.fillText(label, 12, 62);
  const texture = new THREE.CanvasTexture(canvas);
  const material = new THREE.SpriteMaterial({ map: texture, transparent: true, depthWrite: false });
  const sprite = new THREE.Sprite(material); sprite.scale.set(2.0, 0.39, 1);
  return sprite;
}

function initScene() {
  scene = new THREE.Scene();
  scene.background = new THREE.Color(0x071321);
  scene.fog = new THREE.FogExp2(0x071321, 0.035);
  camera = new THREE.PerspectiveCamera(48, host.clientWidth / host.clientHeight, 0.1, 100);
  camera.position.set(0, 0, 15);
  renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.6));
  renderer.setSize(host.clientWidth, host.clientHeight);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.domElement.setAttribute('aria-label', 'Interactive 3D incident and identifier relationship graph');
  renderer.domElement.style.display = 'block';
  host.innerHTML = ''; host.appendChild(renderer.domElement);
  scene.add(new THREE.AmbientLight(0x8ab9d3, 1.35));
  const light = new THREE.PointLight(0x42dbe7, 65, 60); light.position.set(1, 5, 8); scene.add(light);
  const violet = new THREE.PointLight(0x7768ff, 40, 50); violet.position.set(-8, -4, -4); scene.add(violet);
  const grid = new THREE.GridHelper(30, 30, 0x16465d, 0x123249); grid.position.y = -5.4; grid.material.transparent = true; grid.material.opacity = 0.24; scene.add(grid);
  const starsGeometry = new THREE.BufferGeometry();
  const stars = [];
  for (let i = 0; i < 650; i++) stars.push((Math.random() - .5) * 40, (Math.random() - .5) * 25, (Math.random() - .5) * 28);
  starsGeometry.setAttribute('position', new THREE.Float32BufferAttribute(stars, 3));
  scene.add(new THREE.Points(starsGeometry, new THREE.PointsMaterial({ color: 0x70adc9, size: .035, transparent: true, opacity: .5 })));
  controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true; controls.dampingFactor = .055; controls.minDistance = 6; controls.maxDistance = 28;
  controls.autoRotate = !reduceMotion; controls.autoRotateSpeed = .25;
  raycaster = new THREE.Raycaster(); pointer = new THREE.Vector2();
  renderer.domElement.addEventListener('pointermove', onPointerMove);
  renderer.domElement.addEventListener('click', onCanvasClick);
  const resize = () => {
    const w = Math.max(1, host.clientWidth), h = Math.max(1, host.clientHeight);
    camera.aspect = w / h; camera.updateProjectionMatrix(); renderer.setSize(w, h);
  };
  new ResizeObserver(resize).observe(host);
  animate();
}

function onPointerMove(event) {
  const rect = renderer.domElement.getBoundingClientRect();
  pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
  pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);
  const found = raycaster.intersectObjects(nodeObjects, false)[0];
  renderer.domElement.style.cursor = found ? 'pointer' : 'grab';
}
function onCanvasClick() {
  raycaster.setFromCamera(pointer, camera);
  const found = raycaster.intersectObjects(nodeObjects, false)[0];
  if (found) {
    const node = graphData.nodes.find(item => item.id === found.object.userData.nodeId);
    if (node) showInspector(node);
  }
}

function buildGraph(data) {
  graphData = data; nodeObjects = []; particles = [];
  // Clear prior graph items but keep lights, grid and background points.
  scene.children.filter(obj => obj.userData.graphItem).forEach(obj => scene.remove(obj));
  const nodeById = new Map();
  const points = new Map();
  const xs = data.nodes.map(n => n.x), ys = data.nodes.map(n => n.y);
  const minX = Math.min(...xs, -1), maxX = Math.max(...xs, 1), minY = Math.min(...ys, -1), maxY = Math.max(...ys, 1);
  data.nodes.forEach(node => {
    const x = ((node.x - (minX + maxX) / 2) / Math.max(1, maxX - minX)) * 10;
    const y = ((node.y - (minY + maxY) / 2) / Math.max(1, maxY - minY)) * 7;
    const z = stableDepth(node.id);
    const position = new THREE.Vector3(x, y, z);
    points.set(node.id, position); nodeById.set(node.id, node);
  });
  // Connection lines and subtle travelling light particles.
  data.edges.forEach((edge, index) => {
    const a = points.get(edge.from), b = points.get(edge.to); if (!a || !b) return;
    const middle = a.clone().add(b).multiplyScalar(.5); middle.z += .45 + (index % 3) * .18;
    const curve = new THREE.QuadraticBezierCurve3(a, middle, b);
    const line = new THREE.Mesh(new THREE.TubeGeometry(curve, 28, .009, 5, false), new THREE.MeshBasicMaterial({ color: 0x3d9db7, transparent: true, opacity: .34 }));
    line.userData.graphItem = true; line.userData.edgeFrom = edge.from; line.userData.edgeTo = edge.to; scene.add(line);
    const particle = new THREE.Mesh(new THREE.SphereGeometry(.035, 8, 8), new THREE.MeshBasicMaterial({ color: 0x83f2f0 }));
    particle.userData.graphItem = true; particle.userData.edgeFrom = edge.from; particle.userData.edgeTo = edge.to; scene.add(particle); particles.push({ mesh: particle, curve, offset: index / Math.max(1, data.edges.length) });
  });
  data.nodes.forEach((node, index) => {
    const color = colorFor(node.kind);
    const radius = node.kind === 'incident' ? .22 : .15 + Math.min(.09, (node.degree || 0) * .025);
    const geometry = new THREE.SphereGeometry(radius, 24, 24);
    const material = new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: .75, metalness: .3, roughness: .25 });
    const mesh = new THREE.Mesh(geometry, material);
    mesh.position.copy(points.get(node.id)); mesh.userData.nodeId = node.id; mesh.userData.graphItem = true;
    scene.add(mesh); nodeObjects.push(mesh);
    const halo = new THREE.Mesh(new THREE.SphereGeometry(radius * 1.7, 18, 18), new THREE.MeshBasicMaterial({ color, transparent: true, opacity: .09, side: THREE.BackSide }));
    halo.position.copy(mesh.position); halo.userData.graphItem = true; mesh.userData.haloObject = halo; scene.add(halo);
    const labelText = node.kind === 'incident' ? node.label : (node.value || node.label);
    const label = makeLabel(labelText, `#${new THREE.Color(color).getHexString()}`);
    label.position.copy(mesh.position).add(new THREE.Vector3(0, radius + .28, 0)); label.userData.graphItem = true; mesh.userData.labelObject = label; scene.add(label);
  });
  summary.innerHTML = `<span><strong>${data.incident_count}</strong> incidents</span><span><strong>${data.node_count}</strong> nodes</span><span><strong>${data.edge_count}</strong> connections</span><span class="graph-depth-pill">3D NETWORK · DRAG TO ORBIT</span>`;
  if (!data.nodes.length) {
    host.innerHTML = '<div class="empty-state"><div class="empty-icon">⌘</div><strong>No relationship data yet</strong><span>Add incident records with shared identifiers to build the graph.</span></div>';
    summary.innerHTML = '<span>0 incidents</span><span>0 nodes</span><span>0 connections</span>';
  }
}

function applyFilters() {
  const q = (searchInput?.value || '').trim().toLowerCase();
  const kind = typeFilter?.value || 'all';
  const visibleById = new Map();
  nodeObjects.forEach(mesh => {
    const node = graphData.nodes.find(item => item.id === mesh.userData.nodeId);
    const matchesKind = kind === 'all' || node.kind === kind;
    const matchesText = !q || `${node.label} ${node.value || ''} ${node.title || ''}`.toLowerCase().includes(q);
    const visible = matchesKind && matchesText;
    mesh.visible = visible; visibleById.set(node.id, visible);
    if (mesh.userData.labelObject) mesh.userData.labelObject.visible = visible;
    if (mesh.userData.haloObject) mesh.userData.haloObject.visible = visible;
  });
  scene.children.forEach(object => {
    if (object.userData.edgeFrom) {
      object.visible = visibleById.get(object.userData.edgeFrom) !== false && visibleById.get(object.userData.edgeTo) !== false;
    }
  });
  if (q) controls.autoRotate = false;
  else controls.autoRotate = !reduceMotion;
}

function animate() {
  animationFrame = requestAnimationFrame(animate);
  controls?.update();
  const t = performance.now() * .001;
  if (!reduceMotion) {
    nodeObjects.forEach(mesh => {
      if (mesh.userData.selected) return;
      const pulse = 1 + Math.sin(t * 1.5 + mesh.position.x) * .035;
      mesh.scale.setScalar(pulse);
    });
    particles.forEach(particle => particle.mesh.position.copy(particle.curve.getPoint((t * .12 + particle.offset) % 1)));
  }
  renderer.render(scene, camera);
}

async function loadGraph() {
  host.innerHTML = '<div class="graph-loading">Building 3D relationship field…</div>';
  try {
    const data = await api('/api/graph/data');
    if (!renderer) initScene();
    else if (renderer.domElement.parentNode !== host) { host.innerHTML = ''; host.appendChild(renderer.domElement); }
    buildGraph(data); applyFilters();
  } catch (error) {
    host.innerHTML = `<div class="error-note">${escapeHTML(error.message)}</div>`;
    toast(error.message, 'error');
  }
}

document.getElementById('refresh-graph')?.addEventListener('click', loadGraph);
document.getElementById('graph-reset')?.addEventListener('click', () => {
  if (!controls) return;
  controls.reset(); camera.position.set(0, 0, 15); controls.target.set(0, 0, 0); controls.autoRotate = !reduceMotion;
});
searchInput?.addEventListener('input', applyFilters);
typeFilter?.addEventListener('change', applyFilters);
loadGraph();
