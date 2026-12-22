/* Open Late — the two things a static page cannot do itself: fullscreen for a cabinet, and the screenshot viewer. */
(() => {
  const screen = document.getElementById("screen");
  const exit = document.getElementById("exit-full"), hint = document.getElementById("fs-hint"), ownTab = document.getElementById("fs-own-tab");
  const buttons = () => [...document.querySelectorAll("[data-fullscreen]")];
  const label = (b, on) => { if (b.lastChild.nodeType === 3) b.lastChild.textContent = on ? " Exit fullscreen" : " Fullscreen"; };
  // Two routes to a full cabinet. The browser's Fullscreen API where the page is allowed to use it (its own tab, most
  // desktops, Android); otherwise the CSS route, which works inside a preview frame and on an iPhone: the screen is
  // pinned over the viewport, the page stops scrolling, and an Exit button takes the place of the Esc key.
  let pinned = false;
  const pin = (on) => {
    pinned = on; if (screen) screen.classList.toggle("is-full", on); document.body.classList.toggle("is-pinned", on);
    if (exit) exit.hidden = !on; buttons().forEach((b) => label(b, on));
  };
  const supported = () => !!(document.fullscreenEnabled && screen && screen.requestFullscreen);
  document.addEventListener("fullscreenchange", () => { pin(false); buttons().forEach((b) => label(b, !!document.fullscreenElement)); });
  buttons().forEach((b) => b.addEventListener("click", () => {
    if (!screen) return;
    if (document.fullscreenElement) { document.exitFullscreen(); return; }
    if (pinned) { pin(false); return; }
    if (supported()) screen.requestFullscreen().catch(() => { pin(true); if (hint) hint.hidden = false; });
    else { pin(true); if (hint) hint.hidden = false; }
  }));
  if (exit) exit.addEventListener("click", () => { if (document.fullscreenElement) document.exitFullscreen(); else pin(false); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && pinned) pin(false); });
  if (ownTab) { ownTab.href = location.href.split("#")[0] + "#play"; if (!supported() && hint) hint.hidden = false; }

  const box = document.getElementById("lightbox"), img = document.getElementById("lightbox-img");
  if (box && img) {
    document.querySelectorAll(".shots a").forEach((a) => a.addEventListener("click", (e) => {
      e.preventDefault(); img.src = a.getAttribute("href"); img.alt = a.dataset.alt || a.querySelector("img").alt;
      if (box.showModal) box.showModal(); else box.setAttribute("open", ""); // showModal where it exists, the open attribute where it does not
    }));
    document.getElementById("lightbox-close").addEventListener("click", () => { if (box.close) box.close(); else box.removeAttribute("open"); });
    box.addEventListener("click", (e) => { if (e.target === box && box.close) box.close(); });
  }
})();
