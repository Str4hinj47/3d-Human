/* input.js — keyboard (WASD/arrows), mouse-hold steering, touch joystick (appears where you touch) */
(function () {
  const OMR = window.OMR;
  const I = (OMR.Input = {
    dx: 0, dy: 0,
    keys: Object.create(null),
    mouse: { down: false, x: 0, y: 0 },
    touch: null, // { id, bx, by, x, y }
    isTouch: false,
    canvas: null,
    _unlock: null,

    init(canvas, onFirstGesture) {
      this.canvas = canvas;
      this._unlock = onFirstGesture;
      const kdown = (e) => {
        if (["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", " "].includes(e.key)) e.preventDefault();
        this.keys[e.code] = true;
        // P pauses; Space pauses/resumes while playing (Poki asks for Esc or Space); Escape too, but not on CrazyGames (they reserve it)
        const st = OMR.Game.state, pauseKey = e.code === "KeyP" || (e.code === "Escape" && (!OMR.SDK || OMR.SDK.kind !== "crazygames")) || (e.code === "Space" && (st === "playing" || st === "paused"));
        if (pauseKey && !e.repeat && !(OMR.SDK && OMR.SDK.adBusy)) OMR.UI.togglePause();
        if (["Digit1", "Digit2", "Digit3"].includes(e.code)) OMR.UI.pickByKey(parseInt(e.code.slice(5)) - 1);
        this.gesture();
      };
      const kup = (e) => { this.keys[e.code] = false; };
      window.addEventListener("keydown", kdown);
      window.addEventListener("keyup", kup);

      // Pointer events cover mouse + touch uniformly
      canvas.addEventListener("pointerdown", (e) => {
        e.preventDefault();
        this.gesture();
        if (e.pointerType === "touch" || e.pointerType === "pen") {
          this.isTouch = true;
          if (!this.touch) this.touch = { id: e.pointerId, bx: e.clientX, by: e.clientY, x: e.clientX, y: e.clientY };
          try { canvas.setPointerCapture(e.pointerId); } catch (_) {}
        } else {
          this.mouse.down = true; this.mouse.x = e.clientX; this.mouse.y = e.clientY;
        }
      });
      canvas.addEventListener("pointermove", (e) => {
        if (this.touch && e.pointerId === this.touch.id) { this.touch.x = e.clientX; this.touch.y = e.clientY; }
        else if (e.pointerType !== "touch") { this.mouse.x = e.clientX; this.mouse.y = e.clientY; }
      });
      const up = (e) => {
        if (this.touch && e.pointerId === this.touch.id) this.touch = null;
        if (e.pointerType !== "touch") this.mouse.down = false;
      };
      canvas.addEventListener("pointerup", up);
      canvas.addEventListener("pointercancel", up);
      canvas.addEventListener("pointerleave", (e) => { if (e.pointerType !== "touch" && e.buttons === 0) this.mouse.down = false; });
      canvas.addEventListener("contextmenu", (e) => e.preventDefault());
      window.addEventListener("blur", () => { this.keys = Object.create(null); this.mouse.down = false; this.touch = null; });
    },

    gesture() { if (this._unlock) { const f = this._unlock; this._unlock = null; f(); } },

    // Screen-center is the player (camera follows), so mouse steering is relative to center.
    update() {
      const k = this.keys;
      let dx = 0, dy = 0;
      if (k.KeyW || k.ArrowUp) dy -= 1;
      if (k.KeyS || k.ArrowDown) dy += 1;
      if (k.KeyA || k.ArrowLeft) dx -= 1;
      if (k.KeyD || k.ArrowRight) dx += 1;
      if (dx === 0 && dy === 0 && this.touch) {
        const R = 52, dead = 6;
        let vx = this.touch.x - this.touch.bx, vy = this.touch.y - this.touch.by;
        const len = Math.hypot(vx, vy);
        if (len > dead) {
          const m = Math.min(1, (len - dead) / (R - dead));
          dx = (vx / len) * m; dy = (vy / len) * m;
        }
      } else if (dx === 0 && dy === 0 && this.mouse.down && this.canvas) {
        const cx = window.innerWidth / 2, cy = window.innerHeight / 2;
        const vx = this.mouse.x - cx, vy = this.mouse.y - cy;
        const len = Math.hypot(vx, vy);
        if (len > 14) { dx = vx / len; dy = vy / len; }
      }
      const l = Math.hypot(dx, dy);
      if (l > 1) { dx /= l; dy /= l; }
      this.dx = dx; this.dy = dy;
    },
  });
})();
