(async () => {
  const canvas = document.getElementById('trustnet-globe');
  const host = document.getElementById('hero-visual');
  if (!canvas || !host) return;
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let THREE;
  try {
    THREE = await import('https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js');
  } catch (error) {
    // The CSS globe remains as an intentional offline fallback.
    console.warn('3D library unavailable; showing the animated CSS globe fallback.', error);
    return;
  }

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 100);
  camera.position.set(0, 0, 6.6);
  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.7));
  renderer.setClearColor(0x000000, 0);
  renderer.outputColorSpace = THREE.SRGBColorSpace;

  scene.add(new THREE.AmbientLight(0x6dbed0, 1.15));
  const keyLight = new THREE.PointLight(0x4bddeb, 55, 18); keyLight.position.set(3.2, 2.4, 4); scene.add(keyLight);
  const rimLight = new THREE.PointLight(0x686dff, 42, 18); rimLight.position.set(-3.5, -1.8, -2); scene.add(rimLight);

  const globeGroup = new THREE.Group();
  scene.add(globeGroup);
  const core = new THREE.Mesh(
    new THREE.SphereGeometry(1.42, 64, 64),
    new THREE.MeshPhysicalMaterial({ color: 0x08253a, metalness: 0.46, roughness: 0.48, clearcoat: 0.7, clearcoatRoughness: 0.35, transparent: true, opacity: 0.96 })
  );
  globeGroup.add(core);
  const wire = new THREE.Mesh(new THREE.SphereGeometry(1.435, 34, 34), new THREE.MeshBasicMaterial({ color: 0x3fb6ce, wireframe: true, transparent: true, opacity: 0.12 }));
  globeGroup.add(wire);

  // Latitudinal rings add depth without relying on a downloaded model.
  for (let i = -2; i <= 2; i++) {
    const radius = Math.sqrt(1.42 * 1.42 - (i * 0.43) ** 2);
    const ring = new THREE.Mesh(new THREE.TorusGeometry(radius, 0.0035, 6, 100), new THREE.MeshBasicMaterial({ color: 0x52c9dc, transparent: true, opacity: 0.16 }));
    ring.position.y = i * 0.43;
    ring.rotation.x = Math.PI / 2;
    globeGroup.add(ring);
  }
  for (let i = 0; i < 3; i++) {
    const ring = new THREE.Mesh(new THREE.TorusGeometry(1.72 + i * 0.12, 0.006, 6, 140), new THREE.MeshBasicMaterial({ color: i === 1 ? 0x9a8cff : 0x45d5e4, transparent: true, opacity: 0.32 - i * 0.06 }));
    ring.rotation.x = 1.02 + i * 0.2;
    ring.rotation.y = 0.3 + i * 0.48;
    globeGroup.add(ring);
  }

  const nodePositions = [];
  const nodeMeshes = [];
  const nodeCount = 58;
  const golden = Math.PI * (3 - Math.sqrt(5));
  for (let i = 0; i < nodeCount; i++) {
    const y = 1 - (i / (nodeCount - 1)) * 2;
    const radius = Math.sqrt(1 - y * y);
    const theta = golden * i;
    const p = new THREE.Vector3(Math.cos(theta) * radius * 1.445, y * 1.445, Math.sin(theta) * radius * 1.445);
    nodePositions.push(p);
    const node = new THREE.Mesh(
      new THREE.SphereGeometry(i % 7 === 0 ? 0.034 : 0.022, 12, 12),
      new THREE.MeshBasicMaterial({ color: i % 9 === 0 ? 0xa89cff : (i % 5 === 0 ? 0x5c9fff : 0x67e7ee) })
    );
    node.position.copy(p);
    globeGroup.add(node); nodeMeshes.push(node);
  }
  const edgePositions = [];
  for (let i = 0; i < nodePositions.length; i++) {
    let nearest = [];
    for (let j = i + 1; j < nodePositions.length; j++) nearest.push({ j, d: nodePositions[i].distanceTo(nodePositions[j]) });
    nearest.sort((a, b) => a.d - b.d);
    nearest.slice(0, 2).forEach(({ j }) => { edgePositions.push(...nodePositions[i].toArray(), ...nodePositions[j].toArray()); });
  }
  const edgeGeometry = new THREE.BufferGeometry(); edgeGeometry.setAttribute('position', new THREE.Float32BufferAttribute(edgePositions, 3));
  globeGroup.add(new THREE.LineSegments(edgeGeometry, new THREE.LineBasicMaterial({ color: 0x43bfd4, transparent: true, opacity: 0.17 })));

  // Curved routes across the globe with moving signal points.
  const signalCurves = [];
  const signalColors = [0x52e1e9, 0x779dff, 0xb49bff, 0x62dfcb];
  for (let i = 0; i < 13; i++) {
    const a = nodePositions[(i * 4 + 3) % nodeCount];
    const b = nodePositions[(i * 7 + 19) % nodeCount];
    const mid = a.clone().add(b).multiplyScalar(0.5).normalize().multiplyScalar(1.9 + (i % 3) * 0.12);
    const curve = new THREE.QuadraticBezierCurve3(a, mid, b);
    const route = new THREE.Mesh(new THREE.TubeGeometry(curve, 36, 0.004, 5, false), new THREE.MeshBasicMaterial({ color: signalColors[i % signalColors.length], transparent: true, opacity: 0.5 }));
    globeGroup.add(route);
    const particle = new THREE.Mesh(new THREE.SphereGeometry(0.024, 10, 10), new THREE.MeshBasicMaterial({ color: signalColors[i % signalColors.length] }));
    globeGroup.add(particle);
    signalCurves.push({ curve, particle, offset: i / 13 });
  }

  // Deep-space particles around the globe.
  const starVertices = [];
  for (let i = 0; i < 520; i++) {
    const r = 2.4 + Math.random() * 2.2;
    const u = Math.random() * Math.PI * 2;
    const v = Math.acos(2 * Math.random() - 1);
    starVertices.push(r * Math.sin(v) * Math.cos(u), r * Math.cos(v), r * Math.sin(v) * Math.sin(u));
  }
  const starGeometry = new THREE.BufferGeometry(); starGeometry.setAttribute('position', new THREE.Float32BufferAttribute(starVertices, 3));
  const stars = new THREE.Points(starGeometry, new THREE.PointsMaterial({ color: 0x79c9dc, size: 0.012, transparent: true, opacity: 0.56, sizeAttenuation: true }));
  scene.add(stars);

  let pointerX = 0, pointerY = 0;
  host.addEventListener('pointermove', event => {
    const r = host.getBoundingClientRect();
    pointerX = ((event.clientX - r.left) / r.width - 0.5) * 2;
    pointerY = ((event.clientY - r.top) / r.height - 0.5) * 2;
  }, { passive: true });
  host.addEventListener('pointerleave', () => { pointerX = 0; pointerY = 0; }, { passive: true });

  const resize = () => {
    const width = Math.max(1, host.clientWidth);
    const height = Math.max(1, host.clientHeight);
    camera.aspect = width / height; camera.updateProjectionMatrix(); renderer.setSize(width, height, false);
  };
  const observer = new ResizeObserver(resize); observer.observe(host); resize();
  let frame = 0;
  const animate = () => {
    frame += 1;
    if (!reduceMotion) {
      globeGroup.rotation.y += 0.0018;
      globeGroup.rotation.x += (pointerY * 0.11 - globeGroup.rotation.x) * 0.018;
      globeGroup.rotation.z += (pointerX * 0.08 - globeGroup.rotation.z) * 0.018;
      stars.rotation.y -= 0.00012;
      nodeMeshes.forEach((node, i) => { const s = 1 + Math.sin(frame * 0.035 + i) * 0.14; node.scale.setScalar(s); });
      signalCurves.forEach((signal, i) => {
        const t = (frame * 0.0022 + signal.offset) % 1;
        signal.particle.position.copy(signal.curve.getPoint(t));
      });
    }
    renderer.render(scene, camera);
    requestAnimationFrame(animate);
  };
  animate();
  canvas.addEventListener('webglcontextlost', event => { event.preventDefault(); console.warn('3D globe paused because the WebGL context was lost.'); }, false);
})();
