/* Open Late — the two things a static page cannot do itself: fullscreen for a cabinet, and the screenshot viewer. */
(() => {
  const screen = document.getElementById("screen");
  const label = (b) => { b.lastChild.nodeType === 3 && (b.lastChild.textContent = document.fullscreenElement ? " Windowed" : " Fullscreen"); };
  document.querySelectorAll("[data-fullscreen]").forEach((b) => b.addEventListener("click", () => {
    if (!screen) return;
    if (document.fullscreenElement) document.exitFullscreen(); else screen.requestFullscreen().catch(() => {});
  }));
  document.addEventListener("fullscreenchange", () => {
    if (screen) screen.classList.toggle("is-full", !!document.fullscreenElement);
    document.querySelectorAll("[data-fullscreen]").forEach(label);
  });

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
