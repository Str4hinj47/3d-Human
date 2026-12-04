"use strict";
// Developer tools for testing every hero skin / weapon skin. Inactive unless the page is opened with ?dev=1
// (then remembered in settings.dev, so a plain refresh keeps it; ?dev=0 turns it off). Nothing here runs otherwise.
(function () {
  const OMR = window.OMR = window.OMR || {};
  const Dev = (OMR.Dev = {
    enabled: false, god: false, allWeapons: false, panel: null,

    init() {
      const S = OMR.Save.data; S.settings = S.settings || {};
      let q = ""; try { q = String(location.search || "") + String(location.hash || ""); } catch (e) {}
      if (/dev=0/.test(q)) S.settings.dev = false;
      else if (/(?:^|[?&#])dev(?:=1|=true)?(?:&|$)/.test(q)) S.settings.dev = true;
      this.enabled = !!S.settings.dev;
      if (!this.enabled) return;
      this.panel = document.getElementById("dev-panel"); if (!this.panel) return;
      this.panel.addEventListener("click", (e) => { const b = e.target && e.target.closest ? e.target.closest("[data-dev]") : null; if (b) this.action(b.getAttribute("data-dev")); });
      // in-run hotkeys (developer mode only): F7 level up now · F8 add a weapon · F9 god mode
      window.addEventListener("keydown", (e) => {
        if (e.repeat) return;
        if (e.key === "F7") { e.preventDefault(); this.levelUpNow(); }
        else if (e.key === "F8") { e.preventDefault(); this.addWeapon(); }
        else if (e.key === "F9") { e.preventDefault(); this.god = !this.god; this.toast("God mode " + (this.god ? "on" : "off")); this.sync(); }
      });
      this.sync();
      console.info("%cOne More Run · developer mode", "font-weight:bold", "\nOMR.Dev → unlockAll() · giveCoins(n) · maxMeta() · revealCodex() · levelUpNow() · addWeapon() · resetSave()\nHotkeys in a run: F7 level up · F8 +weapon · F9 god mode");
    },

    // show the panel only while the title screen is up (called from UI.showTitle / UI.hideAll)
    sync() {
      if (!this.enabled || !this.panel) return;
      const title = OMR.UI.el["screen-title"], on = title && !title.classList.contains("hidden");
      this.panel.classList.toggle("hidden", !on);
      const st = (k, v) => { const n = this.panel.querySelector(`[data-dev-state="${k}"]`); if (n) n.textContent = v ? "on" : "off"; };
      st("weapons", this.allWeapons); st("god", this.god);
    },
    action(name) {
      if (name === "unlock") { this.unlockAll(); this.toast("All " + OMR.CHAR_ORDER.length + " heroes unlocked"); }
      else if (name === "coins") { this.giveCoins(10000); this.toast("+10,000 coins"); }
      else if (name === "meta") { this.maxMeta(); this.toast("All upgrades maxed"); }
      else if (name === "codex") { this.revealCodex(); this.toast("Codex revealed"); }
      else if (name === "weapons") { this.allWeapons = !this.allWeapons; this.toast("Next runs start with every weapon: " + (this.allWeapons ? "on" : "off")); }
      else if (name === "god") { this.god = !this.god; this.toast("God mode " + (this.god ? "on" : "off")); }
      else if (name === "reset") { this.resetSave(); return; }
      this.sync();
    },
    refresh() { OMR.Save.save(); if (OMR.UI.refreshTitle) OMR.UI.refreshTitle(); },
    toast(t) { if (OMR.UI.toast) OMR.UI.toast(t); },

    unlockAll() { const S = OMR.Save.data; for (const id of OMR.CHAR_ORDER) if (!S.unlocked.includes(id)) S.unlocked.push(id); this.refresh(); },
    giveCoins(n) { OMR.Save.data.coins += n || 10000; this.refresh(); },
    maxMeta() { const S = OMR.Save.data; for (const m of OMR.META) S.upgrades[m.id] = m.max; this.refresh(); },
    revealCodex() { const S = OMR.Save.data, now = Date.now(); for (const id in OMR.WEAPONS) S.codex.weapons[id] = now; for (const id in OMR.PASSIVES) S.codex.passives[id] = now; for (const id in OMR.EVOLUTIONS) S.codex.evolutions[id] = now; this.refresh(); },
    resetSave() { if (!window.confirm("Erase ALL progress (heroes, coins, upgrades, codex)?")) return; OMR.Save.reset(); location.reload(); },

    // in-run helpers (only while playing)
    levelUpNow() { const G = OMR.Game; if (G.state !== "playing") return false; G.pendingLevels = (G.pendingLevels || 0) + 1; G.openLevelUp(); return true; },
    addWeapon() {
      const G = OMR.Game; if (G.state !== "playing") return false;
      const id = Object.keys(OMR.WEAPONS).find((k) => !G.hasWeapon(k));
      if (!id || G.weapons.length >= OMR.CONFIG.WEAPON_SLOTS) { this.toast("Weapon slots full"); return false; }
      G.weapons.push(G.makeWeapon(id)); OMR.Save.discover("weapons", id); G.computeStats();
      if (OMR.UI.updateBuildBar) OMR.UI.updateBuildBar(G);
      this.toast(OMR.weaponName(id, G.heroId) + " added"); return true;
    },
  });
})();
