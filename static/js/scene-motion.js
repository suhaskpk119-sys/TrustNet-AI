/* TRUSTNET AI — lightweight parallax and pointer-driven card depth. */
(() => {
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const finePointer = window.matchMedia('(pointer: fine)').matches;
  const scene = document.querySelector('.scene-field');

  if (!reduceMotion && finePointer && scene) {
    let queued = false;
    let pointerX = 0;
    let pointerY = 0;

    window.addEventListener('pointermove', (event) => {
      pointerX = (event.clientX / Math.max(window.innerWidth, 1) - 0.5) * 2;
      pointerY = (event.clientY / Math.max(window.innerHeight, 1) - 0.5) * 2;
      if (queued) return;
      queued = true;
      window.requestAnimationFrame(() => {
        const planes = scene.querySelectorAll('.scene-plane');
        planes.forEach((plane, index) => {
          const strength = [11, -17, 23][index] || 9;
          plane.style.setProperty('--parallax-x', `${pointerX * strength}px`);
          plane.style.setProperty('--parallax-y', `${pointerY * strength}px`);
        });
        const grid = scene.querySelector('.scene-grid-overlay');
        if (grid) grid.style.transform = `translate3d(${pointerX * -8}px, ${pointerY * -8}px, 0)`;
        queued = false;
      });
    }, { passive: true });
  }

  if (!reduceMotion && finePointer) {
    const targets = document.querySelectorAll(
      '.workspace-body .panel:not(.graph-panel), .workspace-body .stat-card, .workspace-body .dashboard-hero, .auth-body .auth-form-wrap'
    );
    targets.forEach((target) => {
      target.classList.add('tn-depth-target');
      target.addEventListener('pointermove', (event) => {
        const bounds = target.getBoundingClientRect();
        const x = (event.clientX - bounds.left) / Math.max(bounds.width, 1) - 0.5;
        const y = (event.clientY - bounds.top) / Math.max(bounds.height, 1) - 0.5;
        target.style.setProperty('--tn-rx', `${(-y * 3.2).toFixed(2)}deg`);
        target.style.setProperty('--tn-ry', `${(x * 3.8).toFixed(2)}deg`);
        target.classList.add('tn-depth-active');
      }, { passive: true });
      target.addEventListener('pointerleave', () => {
        target.style.setProperty('--tn-rx', '0deg');
        target.style.setProperty('--tn-ry', '0deg');
        target.classList.remove('tn-depth-active');
      });
    });
  }
})();
