const KEYS = {
  KeyW: [0, 1], ArrowUp: [0, 1],
  KeyS: [0, -1], ArrowDown: [0, -1],
  KeyA: [-1, 0], ArrowLeft: [-1, 0],
  KeyD: [1, 0], ArrowRight: [1, 0],
};
const RADIUS = 52; // px from the middle of the stick to its rim

/**
 * Keyboard, mouse and touch as one thing: `move()` gives x (right), y (forward)
 * and `pace` from 0 to 1; drags and zooms go to the callbacks.
 */
export function createInput(canvas, stick, { onLook, onZoom }) {
  const held = new Set();
  const pointers = new Map();
  const knob = stick.firstElementChild;
  let stickId = null;
  let origin = null;
  let vector = { x: 0, y: 0, pace: 0 };

  addEventListener('keydown', (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (KEYS[e.code]) {
      e.preventDefault();
      held.add(e.code);
    }
    if (e.key === 'Shift') held.add('Shift');
  });
  addEventListener('keyup', (e) => {
    held.delete(e.code);
    if (e.key === 'Shift') held.delete('Shift');
  });
  addEventListener('blur', () => held.clear());

  const place = (x, y) => {
    stick.style.left = `${x}px`;
    stick.style.top = `${y}px`;
  };
  const release = () => {
    stickId = null;
    vector = { x: 0, y: 0, pace: 0 };
    stick.classList.remove('live');
    stick.style.left = stick.style.top = '';
    knob.style.transform = '';
  };

  canvas.addEventListener('pointerdown', (e) => {
    canvas.setPointerCapture(e.pointerId);
    document.activeElement?.blur?.();
    if (e.pointerType === 'touch' && stickId === null && e.clientX < innerWidth / 2) {
      stickId = e.pointerId;
      origin = { x: e.clientX, y: e.clientY };
      place(origin.x, origin.y);
      stick.classList.add('live');
      return;
    }
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
  });
  canvas.addEventListener('pointermove', (e) => {
    if (e.pointerId === stickId) {
      const dx = e.clientX - origin.x;
      const dy = e.clientY - origin.y;
      const d = Math.hypot(dx, dy);
      const k = d > RADIUS ? RADIUS / d : 1;
      knob.style.transform = `translate(${dx * k}px, ${dy * k}px)`;
      vector = d < 8 ? { x: 0, y: 0, pace: 0 } : { x: dx / d, y: -dy / d, pace: Math.min(1, d / RADIUS) };
      return;
    }
    const last = pointers.get(e.pointerId);
    if (!last) return;
    if (pointers.size === 2) {
      const other = [...pointers].find(([id]) => id !== e.pointerId)[1];
      const before = Math.hypot(last.x - other.x, last.y - other.y);
      const after = Math.hypot(e.clientX - other.x, e.clientY - other.y);
      if (before > 1 && after > 1) onZoom(before / after);
    } else {
      onLook(e.clientX - last.x, e.clientY - last.y);
    }
    last.x = e.clientX;
    last.y = e.clientY;
  });
  const end = (e) => {
    if (e.pointerId === stickId) release();
    pointers.delete(e.pointerId);
  };
  canvas.addEventListener('pointerup', end);
  canvas.addEventListener('pointercancel', end);
  canvas.addEventListener('wheel', (e) => {
    e.preventDefault();
    onZoom(Math.exp(e.deltaY * 0.0012));
  }, { passive: false });

  return {
    move() {
      if (vector.pace) return vector;
      let x = 0;
      let y = 0;
      for (const code of held) {
        if (!KEYS[code]) continue;
        x += KEYS[code][0];
        y += KEYS[code][1];
      }
      const d = Math.hypot(x, y);
      return d ? { x: x / d, y: y / d, pace: held.has('Shift') ? 1 : 0.4 } : { x: 0, y: 0, pace: 0 };
    },
  };
}
