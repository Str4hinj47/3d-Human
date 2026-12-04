/* =====================================================================
   ONE MORE RUN — main.js
   Boot sequence, fixed-step loop, resize, visibility pause, SDK wiring.
   ===================================================================== */
(function () {
  const OMR = window.OMR, C = OMR.CONFIG;
  const canvas = document.getElementById("game");

  async function boot() {
    OMR.UI.init();
    OMR.Render.init(canvas);
    OMR.Save.load();
    if (OMR.Dev) OMR.Dev.init(); // no-op unless the page was opened with ?dev=1
    OMR.Audio.sfxOn = !!OMR.Save.data.settings.sfx;
    OMR.Audio.musicOn = !!OMR.Save.data.settings.music;
    OMR.Input.init(canvas, () => OMR.Audio.unlock());

    OMR.SDK.loadingStart();
    await OMR.SDK.init(4000);
    OMR.SDK.loadingStop();

    if (OMR.SDK.kind === "crazygames") {
      const cloud = await OMR.SDK.dataGet("omr_save_v1");
      if (cloud) { OMR.Save.mergeRemote(cloud); OMR.Save.save(); }
      if (OMR.SDK.portalMuted()) { OMR.Save.data.settings.sfx = false; OMR.Save.data.settings.music = false; }
    }
    OMR.UI.refreshSettings();
    OMR.UI.showTitle();
    OMR.UI.hideLoading();

    window.addEventListener("resize", () => OMR.Render.resize());
    window.addEventListener("orientationchange", () => setTimeout(() => OMR.Render.resize(), 120));
    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("blur", onVisibility);
    document.addEventListener("contextmenu", (e) => e.preventDefault());
    document.addEventListener("touchmove", (e) => { if (e.target === canvas) e.preventDefault(); }, { passive: false });
    window.addEventListener("keydown", onShortcuts);

    requestAnimationFrame(frame);
  }

  function onVisibility() {
    const G = OMR.Game;
    if (document.hidden || !document.hasFocus()) { if (G.state === "playing" || G.state === "levelup") OMR.UI.pause(); }
  }
  function onShortcuts(e) {
    const G = OMR.Game;
    const onButton = document.activeElement && document.activeElement.tagName === "BUTTON";
    if ((e.code === "Space" || e.code === "Enter") && !onButton && !e.repeat) {
      if (G.state === "results") { e.preventDefault(); OMR.UI.startRunFlow(G.lastResult.mode); }
      else if (G.state === "dawn") { e.preventDefault(); G.finishRun(true); }
      else if (G.state === "idle" && document.activeElement === document.body && !OMR.UI.el["screen-title"].classList.contains("hidden")) { e.preventDefault(); OMR.UI.startRunFlow("normal"); }
    }
  }

  let last = 0, acc = 0;
  let _pt = 0, _errCount = 0, _errLast = "";
  function frame(now) {
    // A throwing frame must never kill the loop (requestAnimationFrame would not be re-scheduled).
    try { step(now); } catch (e) {
      _errCount++; const m = String((e && e.stack) || e).split("\n").slice(0, 2).join(" | ");
      if (m !== _errLast || _errCount % 60 === 1) { _errLast = m; console.error("[frame]", e); }
    }
    requestAnimationFrame(frame);
  }
  function step(now) {
    const dt = last ? Math.min(0.1, (now - last) / 1000) : 0; last = now;
    const G = OMR.Game;
    OMR.Input.update();
    if (G.state === "playing" || G.state === "dying") {
      acc += dt; let n = 0;
      while (acc >= C.STEP && n < 6) {
        G.step(C.STEP); acc -= C.STEP; n++;
        if (G.state !== "playing" && G.state !== "dying") { acc = 0; break; }
      }
      if (n >= 6) acc = 0;
    } else acc = 0;
    OMR.Render.draw();
    OMR.UI.tick();
    // Idle-animated hero portrait on the title screen (~12 fps is plenty; skips when hidden)
    if (OMR.UI._titleLook && G.state === "idle" && !OMR.UI.el["screen-title"].classList.contains("hidden")) {
      _pt += dt; if (_pt > 0.08) { _pt = 0; OMR.Render.drawPortrait(OMR.UI.el["t-portrait"], OMR.UI._titleLook, performance.now() / 1000); }
    }
  }

  // If boot fails, show the real error (first lines of the stack) and a Reload that bypasses any cache.
  boot().catch((err) => {
    console.error("[boot] failed", err);
    const l = document.getElementById("loading"); if (!l) return;
    const msg = String((err && (err.stack || err.message)) || err).split("\n").slice(0, 4).join("\n");
    l.innerHTML = `<div id="loading-msg"><div class="label">Couldn't start</div><pre id="loading-err"></pre><button id="btn-reload" class="btn btn-primary">${OMR.icon ? OMR.icon("rotate-ccw") : ""}<span>Reload</span></button></div>`;
    l.querySelector("pre").textContent = msg;
    l.querySelector("button").addEventListener("click", () => { const u = new URL(location.href); u.searchParams.set("r", String(Date.now())); location.replace(u.toString()); });
  });
})();
