const KEYS = {
  KeyW: [0, 1], ArrowUp: [0, 1], KeyS: [0, -1], ArrowDown: [0, -1],
  KeyA: [-1, 0], ArrowLeft: [-1, 0], KeyD: [1, 0], ArrowRight: [1, 0],
};
const RADIUS = 52; // px from the middle of the stick to its rim
const HOLD = 240; // ms after which an attack becomes a heavy one

/** Keyboard, mouse and touch as one thing. `on`: attack, heavy, release, dodge, target, ride, change, pause, thrust, backcut,
    shield, armour, look(dx, dy), and the bare `press`, `lift` and `drop` of the attack button for the bow. */
export function createControls(canvas, { stick, attack, guard, dodge, ride, weapon, shield, armour }, on) {
  const held = new Set();
  const guards = new Set(); // everything that holds the shield up
  const knob = stick.firstElementChild;
  let enabled = false;
  let vector = null;
  let stickId = null;
  let origin;
  let look = null;
  let pressed = null; // when the attack button went down
  let heavy = false;
  let touched = false; // the attack button is under a finger

  const down = () => {
    if (!enabled || pressed !== null) return;
    pressed = performance.now();
    heavy = false;
    on.press();
  };
  const up = () => {
    if (pressed === null) return;
    pressed = null;
    on.lift();
    if (heavy) on.release();
    else if (enabled) on.attack();
  };
  const dropStick = () => {
    stickId = vector = null;
    stick.classList.remove('live');
    stick.style.left = stick.style.top = knob.style.transform = '';
  };
  const letGo = () => {
    held.clear();
    guards.clear();
    if (pressed !== null && heavy) on.release();
    pressed = null;
    on.drop();
    dropStick();
  };

  addEventListener('keydown', (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.code === 'Escape' || e.code === 'KeyP') {
      if (!e.repeat) on.pause();
      return;
    }
    if (!enabled) return;
    if (KEYS[e.code] || e.code === 'Space' || e.code === 'Tab') e.preventDefault();
    if (e.repeat) return;
    held.add(e.code);
    if (e.code === 'KeyJ') down();
    if (e.code === 'KeyK') guards.add('key');
    if (e.code === 'Space') on.dodge();
    if (e.code === 'KeyE') on.ride();
    if (e.code === 'KeyF') on.change();
    if (e.code === 'KeyG') on.shield?.();
    if (e.code === 'KeyH') on.armour?.();
    if (e.code === 'KeyT') on.thrust?.();
    if (e.code === 'KeyV') on.backcut?.();
    if (e.code === 'KeyC') on.feint?.(); // Shift is for running, so the feint is C
    if (e.code === 'Tab' || e.code === 'KeyQ') on.target();
  });
  addEventListener('keyup', (e) => {
    held.delete(e.code);
    if (e.code === 'KeyJ') up();
    if (e.code === 'KeyK') guards.delete('key');
  });
  addEventListener('blur', letGo);
  addEventListener('contextmenu', (e) => e.preventDefault());

  canvas.addEventListener('mousedown', (e) => {
    if (!enabled) return;
    if (document.pointerLockElement !== canvas) {
      try {
        // may not be allowed in a frame: the camera follows by itself anyway
        canvas.requestPointerLock()?.catch?.(() => {});
      } catch {}
    }
    if (e.button === 0) down();
    if (e.button === 1) on.thrust?.();
    if (e.button === 2) guards.add('mouse');
  });
  addEventListener('mouseup', (e) => {
    if (e.button === 0) up();
    if (e.button === 2) guards.delete('mouse');
  });
  addEventListener('mousemove', (e) => (document.pointerLockElement === canvas || (pressed !== null && enabled && !touched)) && on.look(e.movementX, e.movementY));

  canvas.addEventListener('pointerdown', (e) => {
    if (!enabled || e.pointerType === 'mouse') return;
    e.preventDefault();
    canvas.setPointerCapture(e.pointerId);
    if (stickId === null && e.clientX < innerWidth / 2) {
      stickId = e.pointerId;
      origin = [e.clientX, e.clientY];
      stick.style.left = `${e.clientX}px`;
      stick.style.top = `${e.clientY}px`;
      stick.classList.add('live');
    } else look = { id: e.pointerId, x: e.clientX, y: e.clientY };
  });
  canvas.addEventListener('pointermove', (e) => {
    if (e.pointerId === stickId) {
      const dx = e.clientX - origin[0];
      const dy = e.clientY - origin[1];
      const d = Math.hypot(dx, dy);
      const k = d > RADIUS ? RADIUS / d : 1;
      knob.style.transform = `translate(${dx * k}px, ${dy * k}px)`;
      vector = d < 8 ? null : { x: dx / d, y: -dy / d, pace: Math.min(1, d / RADIUS) };
    } else if (look?.id === e.pointerId) {
      on.look((e.clientX - look.x) * 1.6, (e.clientY - look.y) * 1.6);
      look.x = e.clientX;
      look.y = e.clientY;
    }
  });
  const end = (e) => {
    if (e.pointerId === stickId) dropStick();
    if (look?.id === e.pointerId) look = null;
  };
  canvas.addEventListener('pointerup', end);
  canvas.addEventListener('pointercancel', end);
  // a touch also sends mouse events afterwards, which would strike a blow
  canvas.addEventListener('touchstart', (e) => e.preventDefault(), { passive: false });

  const button = (el, press, lift) => {
    el.addEventListener('pointerdown', (e) => {
      e.preventDefault();
      el.setPointerCapture(e.pointerId);
      el.classList.add('down');
      if (enabled) press();
    });
    for (const name of ['pointerup', 'pointercancel']) {
      el.addEventListener(name, () => {
        el.classList.remove('down');
        lift?.();
      });
    }
  };
  button(attack, down, up);
  // the thumb that holds the string also aims
  let drag = null;
  attack.addEventListener('pointerdown', (e) => (touched = true, drag = [e.clientX, e.clientY]));
  attack.addEventListener('pointermove', (e) => {
    if (!drag || pressed === null) return;
    on.aim((e.clientX - drag[0]) * 1.3, (e.clientY - drag[1]) * 1.3);
    drag = [e.clientX, e.clientY];
  });
  button(weapon, on.change);
  if (shield) button(shield, () => on.shield?.());
  if (armour) button(armour, () => on.armour?.());
  button(guard, () => guards.add('touch'), () => guards.delete('touch'));
  button(dodge, on.dodge);
  button(ride, on.ride);

  return {
    enable(yes) {
      enabled = yes;
      if (yes) return;
      letGo();
      if (document.pointerLockElement) document.exitPointerLock();
    },
    get guarding() {
      return guards.size > 0;
    },
    update() {
      if (pressed !== null && !heavy && performance.now() - pressed > HOLD) heavy = on.heavy() === true;
    },
    /** x to the right, y forward, and `pace` from 0 to 1 (above 0.7 is a run). */
    move() {
      if (vector) return vector;
      let x = 0;
      let y = 0;
      for (const code of held) {
        if (!KEYS[code]) continue;
        x += KEYS[code][0];
        y += KEYS[code][1];
      }
      const d = Math.hypot(x, y);
      return d ? { x: x / d, y: y / d, pace: held.has('ShiftLeft') || held.has('ShiftRight') ? 1 : 0.62 } : { x: 0, y: 0, pace: 0 };
    },
  };
}
