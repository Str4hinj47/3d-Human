/* =====================================================================
   ONE MORE RUN — config.js
   All tuning + content data. Balance changes happen here only.
   ===================================================================== */
(function () {
  const OMR = (window.OMR = window.OMR || {});
  OMR.VERSION = "1.0.0";
  OMR.TITLE = "ONE MORE RUN";

  const TAU = Math.PI * 2;

  OMR.CONFIG = {
    RUN_LENGTH: 600, // seconds until dawn
    UNLOCK_ALL: false, // TEST BUILD: every hero unlocked, every meta upgrade at max, all feats met, full codex (see Save.testBuild). Keep false for release.
    // Build / portal flags — tools/build.js writes window.OMR_BUILD into <head> before this file. DEV (the unpacked sources):
    // the ?unlock=all and preview-host cheats work. PORTAL: the SDK this build talks to ("poki" | "crazygames" | null).
    // DESKTOP: the Electron build for the app stores — no ads anywhere: the revive is free, the 2× coins button is hidden.
    DEV: !(window.OMR_BUILD && (window.OMR_BUILD.portal || window.OMR_BUILD.desktop)),
    PORTAL: (window.OMR_BUILD && window.OMR_BUILD.portal) || null,
    DESKTOP: !!(window.OMR_BUILD && window.OMR_BUILD.desktop),
    STEP: 1 / 60,
    PLAYER: { hp: 100, speed: 195, radius: 13, pickup: 72 },
    MAX_ENEMIES: 320,
    MAX_PARTICLES: 420,
    MAX_TEXTS: 70,
    MAX_GEMS: 240,
    BODY_Y: -14, // the hero's visual centre (chest) relative to the feet point p.y — rings "around the hero" (aura, orbit) centre here
    WEAPON_SLOTS: 6,
    PASSIVE_SLOTS: 6,
    CRIT_BASE: 0.05,
    // XP curve: first level-up ≈ 10s, then ~1 level / 15-20s early, ~1 / 45-60s late → ~30-35 upgrades in a full run
    xpNeed: (lvl) => Math.floor(3 + lvl * 2.5 + Math.pow(lvl, 1.9)),
    // Gentle first two minutes, then exponential-ish HP growth so late builds still face a wall of flesh
    hpScale: (min) => Math.pow(1.15, Math.max(0, min - 1) * 1.75) * (1 + 0.12 * min),
    dmgScale: (min) => 1 + 0.06 * min,
    speedScale: (min) => 1 + 0.05 * min,
    rateScale: (min) => Math.max(0.3, 1 - 0.08 * min),
    coinsFor: (r) => Math.floor(r.kills * 0.3 + r.level * 4 + r.time * 0.2 + r.bossKills * 25 + r.chestsOpened * 5),
    metaCost: (lvl) => Math.floor(25 * Math.pow(lvl + 1, 1.6)),
    fmtTime: (s) => {
      s = Math.max(0, Math.floor(s));
      const m = Math.floor(s / 60), ss = s % 60;
      return m + ":" + (ss < 10 ? "0" : "") + ss;
    },
  };

  // Describe a level-up modifier for card text
  function describe(mods, kind, unit) {
    const out = []; unit = unit || (kind === "minion" ? "subject" : "projectile");
    for (const k in mods) {
      const v = mods[k];
      switch (k) {
        case "dmg": out.push("+" + v + " damage"); break;
        case "count": out.push("+" + v + (v > 1 ? " " + unit + "s" : " " + unit)); break;
        case "area": out.push("+" + v + " size"); break;
        case "cd": out.push(v < 0 ? "Cooldown −" + Math.abs(v).toFixed(2) + "s" : "Cooldown +" + v + "s"); break;
        case "pierce": out.push("+" + v + " pierce"); break;
        case "speed": out.push("+" + v + (kind === "minion" ? " subject speed" : " projectile speed")); break;
        case "life": out.push("+" + v + "s duration"); break;
        case "knock": out.push("+" + v + " knockback"); break;
        case "steer": out.push("+" + v + " shot deflection"); break;
        case "chain": out.push("+" + v + (v > 1 ? " jumps" : " jump")); break;
        case "jump": out.push("+" + v + " jump reach"); break;
        case "homing": out.push("Better homing"); break;
        case "slow": out.push("Slows enemies"); break;
        case "critBonus": out.push("+" + Math.round(v * 100) + "% crit"); break;
        case "spread": out.push("+" + v + "° spread"); break;
        case "orbitR": out.push("+" + v + " orbit radius"); break;
        case "orbitSpeed": out.push("Faster orbit"); break;
        case "burn": out.push("Leaves burning ground"); break;
        case "chain": out.push("Chains to " + v + " more"); break;
        case "fireCd": out.push(v < 0 ? "Cantors sing " + Math.abs(v).toFixed(2) + "s sooner" : "Fire rate +" + v); break;
        case "len": out.push("+" + v + " reach"); break;
        case "half": out.push("Wider cone"); break;
        case "pull": out.push("Stronger pull"); break;
        case "sweep": out.push("Wider sweep"); break;
        case "burst": out.push("Bursts when it ends"); break;
        case "healKill": out.push("Kills heal " + v + " HP"); break;
        default: out.push("+" + v + " " + k);
      }
    }
    return out.join(" · ");
  }
  OMR.describeMods = describe;

  // ----------------------------- WEAPONS -----------------------------
  // kinds: slash | bolt | arrows | aura | bomb | knives | orbit | lightning
  OMR.WEAPONS = {
    sword: {
      name: "Sword", icon: "⚔️", color: "#dfe9ff", kind: "slash", maxLevel: 8,
      desc: "Slashes at the nearest enemy.",
      base: { cd: 0.85, dmg: 16, count: 1, area: 80, speed: 240, pierce: 99, life: 0.17, knock: 90 },
      levels: [
        { dmg: 6 }, { area: 22 }, { cd: -0.15 }, { dmg: 10 }, { count: 1 }, { area: 30 }, { dmg: 14 },
      ],
      evo: { id: "bladesaw", with: "might" },
    },
    bolt: {
      name: "Bolt", icon: "🔮", color: "#6ec6ff", kind: "bolt", maxLevel: 8,
      desc: "Seeks out the nearest enemy.",
      base: { cd: 1.0, dmg: 11, count: 1, area: 9, speed: 430, pierce: 1, life: 2.2, knock: 20, homing: 6 },
      levels: [
        { dmg: 5 }, { count: 1 }, { cd: -0.12 }, { dmg: 7 }, { pierce: 1 }, { count: 1 }, { dmg: 10 },
      ],
      evo: { id: "storm", with: "haste" },
    },
    arrows: {
      name: "Arrows", icon: "🏹", color: "#c8ff8a", kind: "arrows", maxLevel: 8,
      desc: "Volley of arrows at the nearest enemy.",
      base: { cd: 1.2, dmg: 12, count: 2, area: 6, speed: 560, pierce: 1, life: 1.3, knock: 30, spread: 14 },
      levels: [
        { count: 1 }, { dmg: 5 }, { cd: -0.15 }, { count: 1 }, { pierce: 1 }, { dmg: 8 }, { count: 2 },
      ],
      evo: { id: "goldenarrows", with: "luck" },
    },
    aura: {
      name: "Aura", icon: "🟣", color: "#b388ff", kind: "aura", maxLevel: 8,
      desc: "A damaging ring around you. Always on.",
      base: { cd: 0.5, dmg: 6, area: 72, knock: 0 },
      levels: [
        { area: 14 }, { dmg: 3 }, { area: 14 }, { cd: -0.08 }, { dmg: 4 }, { area: 18 }, { dmg: 6 },
      ],
      evo: { id: "plague", with: "vitality" },
    },
    bomb: {
      name: "Bomb", icon: "💣", color: "#ff9f43", kind: "bomb", maxLevel: 8,
      desc: "Lobs a bomb at a random enemy. Explodes.",
      base: { cd: 2.6, dmg: 28, count: 1, area: 85, speed: 320, pierce: 99, life: 3, knock: 120 },
      levels: [
        { dmg: 12 }, { area: 20 }, { cd: -0.4 }, { count: 1 }, { dmg: 18 }, { area: 25 }, { dmg: 25 },
      ],
      evo: { id: "meteor", with: "area" },
    },
    knives: {
      name: "Knives", icon: "🔪", color: "#ffffff", kind: "knives", maxLevel: 8,
      desc: "Rapid knives at the nearest enemy.",
      base: { cd: 0.62, dmg: 8, count: 1, area: 5, speed: 680, pierce: 0, life: 1.1, knock: 15 },
      levels: [
        { count: 1 }, { dmg: 4 }, { cd: -0.1 }, { count: 1 }, { pierce: 1 }, { dmg: 6 }, { count: 2 },
      ],
      evo: { id: "thousandcuts", with: "speed" },
    },
    orbit: {
      name: "Orbit", icon: "🪐", color: "#ffd166", kind: "orbit", maxLevel: 8,
      desc: "Orbs that circle you and grind enemies.",
      base: { cd: 0, dmg: 12, count: 3, area: 12, orbitR: 80, orbitSpeed: 2.9, hitCd: 0.45, knock: 50 },
      levels: [
        { dmg: 5 }, { count: 1 }, { orbitR: 18 }, { dmg: 6 }, { orbitSpeed: 0.8 }, { count: 1 }, { dmg: 10 },
      ],
      evo: { id: "gravitywell", with: "magnet" },
    },
    lightning: {
      name: "Lightning", icon: "⚡", color: "#fff176", kind: "lightning", maxLevel: 8,
      desc: "Strikes a random enemy on screen.",
      base: { cd: 1.6, dmg: 34, count: 1, area: 60, knock: 40 },
      levels: [
        { dmg: 14 }, { count: 1 }, { cd: -0.3 }, { area: 15 }, { dmg: 18 }, { count: 1 }, { dmg: 28 },
      ],
      evo: { id: "thunderhead", with: "growth" },
    },
    // ---- signature powers. Each belongs to ONE caster (`exclusive`: never offered to anyone else) and has a mechanic
    // no other weapon has: summons that shoot (acolyte), a walking tornado that drags enemies in (tempest), a sweeping
    // beam from the book (sunpriest), a bubble of stopped time (voidwalker), a sustained cone that shoves (pyromancer).
    choir: {
      name: "Choir", icon: "🔔", color: "#ffd166", kind: "summon", maxLevel: 8, exclusive: "acolyte",
      desc: "Spectral cantors hover beside you and sing bolts at whatever comes near. Acolyte only.",
      base: { cd: 0.5, dmg: 7, count: 2, area: 6, speed: 420, pierce: 0, life: 1.6, knock: 10, homing: 3, fireCd: 0.9 },
      levels: [ { count: 1 }, { dmg: 3 }, { fireCd: -0.15 }, { count: 1 }, { dmg: 4 }, { fireCd: -0.15 }, { dmg: 5 } ],
      evo: { id: "seraph", with: "vitality" },
    },
    cyclone: {
      name: "Cyclone", icon: "🌬️", color: "#9fe8ff", kind: "vortex", maxLevel: 8, exclusive: "tempest",
      desc: "A tornado walks out of your staff into the crowd, drags enemies in and shreds them. Tempest only.",
      base: { cd: 4.0, dmg: 9, count: 1, area: 70, life: 4.5, speed: 95, pull: 150, knock: 0, tickEvery: 0.2 },
      levels: [ { life: 1 }, { area: 12 }, { dmg: 4 }, { cd: -0.6 }, { count: 1 }, { area: 16 }, { dmg: 6 } ],
      evo: { id: "hurricane", with: "area" },
    },
    sunbeam: {
      name: "Sunbeam", icon: "☀️", color: "#fff3c4", kind: "beam", maxLevel: 8, exclusive: "sunpriest",
      desc: "A searing beam from your book sweeps across the nearest enemy and the crowd behind it. Sun Priest only.",
      base: { cd: 3.2, dmg: 12, count: 1, area: 18, len: 240, life: 1.6, knock: 1, sweep: 1.2, tickEvery: 0.1 },
      levels: [ { dmg: 5 }, { life: 0.4 }, { area: 6 }, { cd: -0.4 }, { count: 1 }, { dmg: 8 }, { life: 0.5 } ],
      evo: { id: "solarflare", with: "growth" },
    },
    stasis: {
      name: "Stasis", icon: "⏳", color: "#c56cff", kind: "stasis", maxLevel: 8, exclusive: "voidwalker",
      desc: "A bubble of stopped time drops on the crowd that is on you. Nothing inside can move or strike. Voidwalker only.",
      base: { cd: 3.8, dmg: 12, count: 1, area: 95, life: 2.2, knock: 0, tickEvery: 0.3 },
      levels: [ { area: 15 }, { life: 0.5 }, { cd: -0.6 }, { dmg: 6 }, { area: 20 }, { life: 0.6 }, { dmg: 10 } ],
      evo: { id: "eventhorizon", with: "luck" },
    },
    bulwark: {
      name: "Bulwark", icon: "🛡️", color: "#8fd17a", kind: "shield", maxLevel: 8, exclusive: "warden",
      desc: "A ward around you that harms nothing: it shoves enemies back and turns one shot at a time around your body. Warden only.",
      base: { cd: 0, dmg: 0, area: 70, knock: 85, steer: 2400 },
      levels: [ { knock: 8 }, { area: 6 }, { knock: 8 }, { area: 6 }, { knock: 8 }, { area: 6 }, { knock: 8 } ],
      evo: { id: "bastion", with: "vitality" },
    },
    brood: {
      name: "Royal Brood", icon: "👑", color: "#6ff0c0", kind: "minion", maxLevel: 8, exclusive: "slimeking",
      desc: "Spits out loyal slime subjects that hop at your enemies and batter them. Only a few live at once. Slime King only.",
      base: { cd: 1.6, dmg: 8, count: 3, area: 11, speed: 150, life: 9, knock: 20, hitCd: 0.5 },
      levels: [ { dmg: 3 }, { count: 1 }, { cd: -0.2 }, { dmg: 4 }, { life: 2 }, { count: 1 }, { dmg: 5 } ],
      evo: { id: "legion", with: "growth" },
    },
    raisedead: {
      name: "Raise Dead", icon: "💀", color: "#e9e4d1", kind: "minion", maxLevel: 8, exclusive: "reaper", unit: "skeleton",
      desc: "Calls skeleton warriors out of the ground. They stalk the nearest enemy and cut it down with rusty blades; only a few stand at once. Reaper only.",
      base: { cd: 2.4, dmg: 14, count: 3, area: 13, speed: 118, life: 12, knock: 40, hitCd: 0.7, skin: "skeleton" },
      levels: [ { dmg: 4 }, { count: 1 }, { cd: -0.3 }, { dmg: 5 }, { life: 2 }, { count: 1 }, { dmg: 6 } ],
      evo: { id: "gravehost", with: "might" },
    },
    arclightning: {
      name: "Arc Lightning", icon: "⚡", color: "#9cc2ff", kind: "chain", maxLevel: 8, exclusive: "gambler",
      desc: "An arc leaps from your blade to the nearest enemy, then jumps to the next and the next. Stormcaller only.",
      base: { cd: 1.5, dmg: 12, count: 1, area: 0, chain: 3, jump: 110, range: 260, falloff: 0.8, knock: 20 },
      levels: [ { chain: 1 }, { dmg: 4 }, { cd: -0.15 }, { jump: 15 }, { dmg: 5 }, { chain: 1 }, { dmg: 6 } ],
      evo: { id: "chainstorm", with: "luck" },
    },
  };

  // --------------------------- EVOLUTIONS ---------------------------
  // Complete weapon definitions (maxLevel 1). Require base weapon at max + paired passive owned.
  OMR.EVOLUTIONS = {
    bladesaw: { name: "Bladesaw", icon: "🌀", color: "#e6f0ff", kind: "orbit", from: "sword", with: "might",
      desc: "Two giant saw blades orbit you, shredding everything.", hint: "Max the Sword and hold Might.",
      base: { cd: 0, dmg: 50, count: 2, area: 22, orbitR: 98, orbitSpeed: 4.2, hitCd: 0.32, knock: 70 } },
    storm: { name: "Storm", icon: "⚡", color: "#9be7ff", kind: "bolt", from: "bolt", with: "haste",
      desc: "Bolts of lightning that chain between enemies.", hint: "Max the Bolt and hold Haste.",
      base: { cd: 0.55, dmg: 40, count: 2, area: 13, speed: 540, pierce: 3, life: 2.2, knock: 20, homing: 7, chain: 3 } },
    plague: { name: "Plague", icon: "☠️", color: "#9dff6a", kind: "aura", from: "aura", with: "vitality",
      desc: "A vast rotting ring that damages and slows.", hint: "Max the Aura and hold Vitality.",
      base: { cd: 0.4, dmg: 22, area: 150, knock: 0, slow: true } },
    thousandcuts: { name: "Thousand Cuts", icon: "🌪️", color: "#ffffff", kind: "knives", from: "knives", with: "speed",
      desc: "An endless storm of knives in every direction.", hint: "Max the Knives and hold Speed.",
      base: { cd: 0.14, dmg: 17, count: 1, area: 5, speed: 720, pierce: 1, life: 1.2, knock: 10, allDirs: true } },
    meteor: { name: "Meteor", icon: "☄️", color: "#ff7b3c", kind: "bomb", from: "bomb", with: "area",
      desc: "Massive explosions that leave the ground burning.", hint: "Max the Bomb and hold Area.",
      base: { cd: 1.6, dmg: 95, count: 2, area: 150, speed: 380, pierce: 99, life: 3, knock: 140, burn: true } },
    gravitywell: { name: "Gravity Well", icon: "🕳️", color: "#b388ff", kind: "orbit", from: "orbit", with: "magnet",
      desc: "Four heavy orbs that drag XP gems toward you.", hint: "Max the Orbit and hold Magnet.",
      base: { cd: 0, dmg: 34, count: 4, area: 16, orbitR: 125, orbitSpeed: 2.2, hitCd: 0.4, knock: 40, pull: true } },
    goldenarrows: { name: "Golden Arrows", icon: "🌟", color: "#ffd700", kind: "arrows", from: "arrows", with: "luck",
      desc: "Arrows of light that pierce everything and crit often.", hint: "Max the Arrows and hold Luck.",
      base: { cd: 0.9, dmg: 42, count: 4, area: 7, speed: 700, pierce: 99, life: 1.4, knock: 30, spread: 16, critBonus: 0.35 } },
    thunderhead: { name: "Thunderhead", icon: "🌩️", color: "#fff176", kind: "lightning", from: "lightning", with: "growth",
      desc: "Triple lightning strikes, endlessly.", hint: "Max the Lightning and hold Growth.",
      base: { cd: 1.0, dmg: 85, count: 3, area: 75, knock: 40 } },
    seraph: { name: "Seraph", icon: "👼", color: "#fff3c4", kind: "summon", from: "choir", with: "vitality",
      desc: "Four winged cantors sing piercing lances — and every kill they score heals you.", hint: "Max the Choir and hold Vitality.",
      base: { cd: 0.3, dmg: 24, count: 4, area: 7, speed: 460, pierce: 1, life: 1.6, knock: 12, homing: 4, fireCd: 0.5, healKill: 1 } },
    hurricane: { name: "Hurricane", icon: "🌪️", color: "#cfefff", kind: "vortex", from: "cyclone", with: "area",
      desc: "One vast, long-lived tornado with a pull nothing escapes.", hint: "Max the Cyclone and hold Area.",
      base: { cd: 4.5, dmg: 22, count: 1, area: 130, life: 7, speed: 80, pull: 240, knock: 0, tickEvery: 0.2, slow: true } },
    solarflare: { name: "Solar Flare", icon: "🌠", color: "#ffd166", kind: "beam", from: "sunbeam", with: "growth",
      desc: "Twin beams that sweep wider and set the ground burning where they pass.", hint: "Max the Sunbeam and hold Growth.",
      base: { cd: 3.0, dmg: 30, count: 2, area: 26, len: 300, life: 2.2, knock: 1, sweep: 1.5, tickEvery: 0.1, burn: true } },
    eventhorizon: { name: "Event Horizon", icon: "⌛", color: "#e0b3ff", kind: "stasis", from: "stasis", with: "luck",
      desc: "A wider, longer bubble that bursts when it collapses.", hint: "Max the Stasis and hold Luck.",
      base: { cd: 4.2, dmg: 40, count: 1, area: 120, life: 4.0, knock: 60, tickEvery: 0.3, burst: 110 } },
    bastion: { name: "Bastion", icon: "🏰", color: "#bfe8a8", kind: "shield", from: "bulwark", with: "vitality",
      desc: "A wider, harder ward that every few seconds throws everything leaning on it — and the shots inside — clear of you.", hint: "Max the Bulwark and hold Vitality.",
      base: { cd: 0, dmg: 0, area: 120, knock: 150, steer: 3000, pulse: 3.5 } },
    legion: { name: "Slime Legion", icon: "🎖️", color: "#8fffd6", kind: "minion", from: "brood", with: "growth",
      desc: "Armoured subjects in greater numbers — and every one that scores a kill splits in two.", hint: "Max the Royal Brood and hold Growth.",
      base: { cd: 1.1, dmg: 15, count: 6, area: 14, speed: 165, life: 12, knock: 70, hitCd: 0.5, split: true } },
    gravehost: { name: "Grave Host", icon: "⚔️", color: "#d8f5c8", kind: "minion", from: "raisedead", with: "might", unit: "skeleton",
      desc: "Helmed skeletons with shields, more of them, and every enemy that falls anywhere on the field rises again under your banner.",
      hint: "Max the Raise Dead and hold Might.",
      base: { cd: 1.8, dmg: 24, count: 5, area: 14, speed: 130, life: 16, knock: 70, hitCd: 0.6, rise: true, big: true, skin: "skeleton" } },
    chainstorm: { name: "Chain Storm", icon: "🌩️", color: "#dfe9ff", kind: "chain", from: "arclightning", with: "luck",
      desc: "Every arc forks from its first target and leaps further — a web of lightning across the whole pack.", hint: "Max the Arc Lightning and hold Luck.",
      base: { cd: 1.2, dmg: 14, count: 1, area: 0, chain: 4, fork: 2, jump: 130, range: 300, falloff: 1, knock: 30 } },
  };

  // ---------------------------- PASSIVES ----------------------------
  OMR.PASSIVES = {
    might:    { name: "Might", icon: "💪", color: "#ff7b6b", maxLevel: 5, desc: "+8% damage per level",      apply: (s, l) => { s.dmgMul += 0.08 * l; } },
    haste:    { name: "Haste", icon: "⏱️", color: "#ffd166", maxLevel: 5, desc: "−5% weapon cooldown per level", apply: (s, l) => { s.cdMul *= Math.pow(0.95, l); } },
    vitality: { name: "Vitality", icon: "❤️", color: "#ff5d73", maxLevel: 5, desc: "+12 max HP per level (heals 12)", apply: (s, l) => { s.maxHp += 12 * l; } },
    speed:    { name: "Speed", icon: "👟", color: "#7cfc00", maxLevel: 5, desc: "+5% move speed per level",   apply: (s, l) => { s.speedMul += 0.05 * l; } },
    area:     { name: "Area", icon: "🎯", color: "#c792ea", maxLevel: 5, desc: "+6% weapon size per level",   apply: (s, l) => { s.areaMul += 0.06 * l; } },
    magnet:   { name: "Magnet", icon: "🧲", color: "#82aaff", maxLevel: 5, desc: "+20% pickup range per level", apply: (s, l) => { s.pickupMul += 0.2 * l; } },
    growth:   { name: "Growth", icon: "🌱", color: "#5ad35a", maxLevel: 5, desc: "+6% XP per level",           apply: (s, l) => { s.xpMul += 0.06 * l; } },
    luck:     { name: "Luck", icon: "🍀", color: "#ffc93c", maxLevel: 5, desc: "+8% crit chance per level, better chests", apply: (s, l) => { s.luck += 0.08 * l; } },
  };

  // --------------------------- HEROES ---------------------------
  // 14 heroes / 4 rarities. Common & Rare: coins. Epic: coins + milestone. Legendary: feat only (cost 0).
  OMR.RARITY = {
    common:    { name: "Common",    color: "#9fb0d8" },
    rare:      { name: "Rare",      color: "#4fa3ff" },
    epic:      { name: "Epic",      color: "#b06cff" },
    legendary: { name: "Legendary", color: "#ffc93c" },
  };
  // Feats. `met(d)` / `progress(d)` receive the save data object (so migration can evaluate against the data being migrated).
  const countCodex = (c) => ["weapons", "passives", "evolutions"].reduce((n, k) => n + Object.keys(c[k] || {}).filter((i) => c[k][i]).length, 0);
  OMR.REQ = {
    level20:   { text: "Reach level 20 in a single run",      met: (d) => (d.best.level || 0) >= 20,          progress: (d) => Math.min(100, Math.round(((d.best.level || 0) / 20) * 100)) },
    bosses3:   { text: "Defeat 3 bosses (lifetime)",           met: (d) => (d.totals.bosses || 0) >= 3,        progress: (d) => Math.min(100, Math.round(((d.totals.bosses || 0) / 3) * 100)) },
    chests10:  { text: "Open 10 chests (lifetime)",            met: (d) => (d.totals.chests || 0) >= 10,       progress: (d) => Math.min(100, Math.round(((d.totals.chests || 0) / 10) * 100)) },
    streak5:   { text: "Keep a 5-day Daily streak",            met: (d) => (d.daily.bestStreak || 0) >= 5,     progress: (d) => Math.min(100, Math.round(((d.daily.bestStreak || 0) / 5) * 100)) },
    dawn:      { text: "Survive until dawn (10:00)",           met: (d) => !!d.best.dawn,                        progress: (d) => Math.min(100, Math.round(((d.best.time || 0) / 600) * 100)) },
    codexAll:  { text: "Discover every weapon, passive & evolution", met: (d) => { const c = d.codex || {}; return countCodex(c) >= OMR.CODEX_TOTAL; }, progress: (d) => { const c = d.codex || {}; return Math.round((countCodex(c) / Math.max(1, OMR.CODEX_TOTAL)) * 100); } },
    bosses10:  { text: "Defeat 10 bosses (lifetime)",           met: (d) => (d.totals.bosses || 0) >= 10,       progress: (d) => Math.min(100, Math.round(((d.totals.bosses || 0) / 10) * 100)) },
  };
  OMR.reqMet = (ch, data) => !ch.req || !!OMR.REQ[ch.req].met(data || OMR.Save.data);
  OMR.reqProgress = (ch, data) => (ch.req ? OMR.REQ[ch.req].progress(data || OMR.Save.data) : 100);
  OMR.reqText = (ch) => (ch.req ? OMR.REQ[ch.req].text : "");

  const SKIN = { l: "#f6d5b8", m: "#e8b98e", t: "#c98a5c", p: "#ffd6e0", g: "#a7e0a0", u: "#c9b8ff" };
  OMR.CHARACTERS = {
    rookie: {
      id: "rookie", name: "Rookie", rarity: "common", cost: 0, req: null, weapon: "sword",
      tagline: "Everyone starts somewhere.",
      desc: "A farmhand with a borrowed sword and no plan. Balanced stats — the cleanest way to learn the rhythm of the night.",
      perks: ["Balanced stats", "Starts with Sword"],
      mods: {},
      look: { style: "tunic", skin: SKIN.l, hair: "#6b3f1d", hairStyle: "messy", body: "#3d6fb4", body2: "#2b4a7a", accent: "#e9eefc", hat: "bandana", hatColor: "#d64545", item: "sword", eyes: "dot", bracer: "#5a3a22" },
    },
    scout: {
      id: "scout", name: "Scout", rarity: "common", cost: 150, req: null, weapon: "arrows",
      tagline: "First in, first out, first to the loot.",
      desc: "Light gear, quick feet. Arrows seek the nearest threat while you keep moving — great for learning to kite.",
      perks: ["+10% move speed", "−10% max HP", "Starts with Arrows"],
      mods: { speedMul: 1.1, hpMul: 0.9 },
      look: { style: "tunic", skin: SKIN.m, hair: "#2f2a26", body: "#3f8f5a", body2: "#2c6a42", accent: "#d9ffd9", hat: "feathercap", hatColor: "#2f7a4a", quiver: true, item: "bow", eyes: "dot", cape: "#6b4a2a", bracer: "#5a3a22" },
    },
    acolyte: {
      id: "acolyte", name: "Acolyte", rarity: "common", cost: 250, req: null, weapon: "choir",
      tagline: "Reads one page of the grimoire per day.",
      desc: "Glass cannon in training. A choir of spectral cantors hovers round his staff and sings bolts at whatever comes near — he just has to stay out of reach.",
      perks: ["−5% cooldowns", "+5% move speed", "−15% max HP", "Starts with Choir"],
      mods: { cdMul: 0.95, speedMul: 1.05, hpMul: 0.85 },
      look: { style: "robe", skin: SKIN.l, hair: "#b9a86e", body: "#6a4bb8", body2: "#4a3390", accent: "#ffd166", hat: "wizard", hatColor: "#4a3390", item: "staff", eyes: "dot" },
    },
    knight: {
      id: "knight", name: "Knight", rarity: "rare", cost: 500, req: null, weapon: "sword",
      tagline: "Hold the line. Then hold it again.",
      desc: "Heavy plate, heavy blade. Trades a little speed for a lot of health — the forgiving pick for pushing deeper runs.",
      perks: ["+15% max HP", "−5% move speed", "Starts with Sword"],
      mods: { hpMul: 1.15, speedMul: 0.95 },
      look: { style: "armor", skin: SKIN.m, hair: null, body: "#8d9bb5", body2: "#5c6b85", accent: "#c8323a", hat: "greathelm", hatColor: "#a9b6cc", pauldrons: "#b9c4d8", tabard: "#f2f0e8", cross: "#c8323a", shield: "#f2f0e8", boots: "#7c8aa5", guard: "#d9a441", grip: "#4a3020", rim: false, item: "sword", cape: "#a8282f" }, // a crusader: great helm, white surcoat with a red cross, a kite shield on the off arm,
    },
    pyromancer: {
      id: "pyromancer", name: "Pyromancer", rarity: "rare", cost: 600, req: null, weapon: "bomb",
      tagline: "Fire solves most problems. The rest need more fire.",
      desc: "Bigger explosions, thinner skin. Every blast covers a wider area — ideal for clearing the big waves.",
      perks: ["+15% area", "−10% max HP", "Starts with Bomb"],
      mods: { areaMul: 1.15, hpMul: 0.9 },
      look: { style: "robe", skin: SKIN.t, hair: "#1f1a1a", body: "#c2452d", body2: "#7a2a1a", accent: "#ffc93c", hat: "hood", item: "bomb", eyes: "dot" }, // exactly the original: a red-robed hooded fire-mage with a bomb in his fist
    },
    warden: {
      id: "warden", name: "Warden", rarity: "rare", cost: 700, req: null, weapon: "bulwark", extra: "sword",
      tagline: "Nothing gets past. Nothing gets close.",
      desc: "A walking fortress. His ward harms nothing — it shoves whatever comes at him back and bends their shots around his body. Armor shrugs off the rest.",
      perks: ["+10% max HP", "+1 armor", "−10% move speed", "Starts with Bulwark + Shield Bash"],
      mods: { hpMul: 1.1, armor: 1, speedMul: 0.9 },
      look: { style: "armor", skin: SKIN.m, hair: "#4a3222", beard: "#5a3a22", body: "#4d7a4a", body2: "#2f5230", accent: "#e8c170", hat: "horns", hatColor: "#5a8a55", pauldrons: "#3f6a3e", brow: "angry", item: "shield", eyes: "dot", fur: "#d8cfc0", shieldEmblem: "tree" },
    },
    gambler: {
      id: "gambler", // id kept from the old Gambler so existing saves keep him; he is the Stormcaller now
      name: "Stormcaller", rarity: "rare", cost: 900, req: null, weapon: "arclightning",
      tagline: "Every storm needs a caller.",
      desc: "A warrior of the charged heavens. Arcs leap from his blade to the nearest foe — and from foe to foe.",
      perks: ["+10% area", "+8% move speed", "Starts with Arc Lightning"],
      mods: { areaMul: 1.1, speedMul: 1.08 },
      look: { style: "coat", skin: SKIN.m, hair: "#dff6ff", hairRoot: "#15171f", body: "#263a8c", body2: "#16245c", accent: "#7cc4ff", shirt: "#dfe8ff", hat: "fizz", hatColor: "#16245c", item: "sword", eyes: "glow", eyesColor: "#9ff1ff",
              cape: "#4f6bcf", pants: "#16245c", boots: "#2f3a5e", pauldrons: "#c9d3e6", emblem: "#9ff1ff", bladeGlow: "#7cc4ff", sparks: "#9ff1ff", mouth: "flat", brow: "angry", browColor: "#8a9bb0" }, // the storm warrior: electrified hair standing on end, steel over a navy coat, a lightning emblem, a charged blade
    },
    tempest: {
      id: "tempest", name: "Tempest", rarity: "epic", cost: 1500, req: "level20", weapon: "cyclone",
      tagline: "The storm doesn't walk. It arrives.",
      desc: "Cyclones leave his staff, wander into the crowd and drag it in. A tempo hero for players who have already seen level 20 once.",
      perks: ["+15% move speed", "+10% area", "Starts with Cyclone"],
      mods: { speedMul: 1.15, areaMul: 1.1 },
      look: { style: "coat", skin: SKIN.p, hair: "#e9f2ff", hairStyle: "long", body: "#2a6fb0", body2: "#1b4a7c", accent: "#9fe8ff", hat: null, mouth: "flat", item: "staff", eyes: "glow", eyesColor: "#9fe8ff", cape: "#9fe8ff", cape: "#cfe3ff" },
    },
    reaper: {
      id: "reaper", name: "Reaper's Apprentice", rarity: "epic", cost: 1800, req: "bosses3", weapon: "raisedead",
      tagline: "Not yet the Reaper. Don't rush it.",
      desc: "Raises skeletons from the ground to fight at his side and hits hard himself — but his own defenses are paper. Bosses fall, mistakes don't forgive.",
      perks: ["+20% damage", "−20% max HP", "Starts with Raise Dead"],
      mods: { dmgMul: 1.2, hpMul: 0.8 },
      look: { style: "robe", skin: "#9aa3b5", hair: null, body: "#2a1f3d", body2: "#1a1228", accent: "#9cff7a", hat: "hood", item: "scythe", eyes: "glow", eyesColor: "#9cff7a", cape: "#1a1228", skullFace: true, tatter: true },
    },
    tinkerer: {
      id: "tinkerer", name: "Tinkerer", rarity: "epic", cost: 1500, req: "chests10", weapon: "bomb",
      tagline: "If it isn't broken, I haven't finished.",
      desc: "Overclocked everything. Cooldowns tick like a clock with somewhere to be, at the cost of a little durability.",
      perks: ["−20% cooldowns", "−5% max HP", "Starts with Bomb"],
      mods: { cdMul: 0.8, hpMul: 0.95 },
      look: { style: "coat", skin: SKIN.l, hair: "#b0452a", hairStyle: "messy", body: "#8a6b2f", body2: "#5e4820", accent: "#9fe8ff", bandolier: "#5a3a22", hat: "goggles", hatColor: "#3e2723", item: "wrench", eyes: "dot" },
    },
    sunpriest: {
      id: "sunpriest", name: "Sun Priest", rarity: "epic", cost: 2000, req: "streak5", weapon: "sunbeam",
      tagline: "The sun rises because I show up.",
      desc: "A disciple of the streak. His book throws a beam of sunlight that sweeps the nearest crowd; he learns faster and lives longer.",
      perks: ["+20% XP", "+10% max HP", "Starts with Sunbeam"],
      mods: { xpMul: 1.2, hpMul: 1.1 },
      look: { style: "robe", skin: SKIN.m, hair: null, body: "#f0c04a", body2: "#c4902a", accent: "#fff3c4", hat: "halo", item: "book", eyes: "closed", stole: "#ffd166", sun: "#ffb03a" },
    },
    dawnbringer: {
      id: "dawnbringer", name: "Dawnbringer", rarity: "legendary", cost: 0, req: "dawn", weapon: "sword",
      tagline: "I have seen the morning. It is worth it.",
      desc: "Granted to those who survive until dawn. Slightly better at everything, wrapped in a trail of first light.",
      perks: ["+10% damage, speed & HP", "Golden trail", "Starts with Sword"],
      mods: { dmgMul: 1.1, speedMul: 1.1, hpMul: 1.1 },
      look: { style: "armor", skin: SKIN.l, hair: "#dcc46a", body: "#f3e3b0", body2: "#c9a85a", accent: "#ffd166", hat: "crown", pauldrons: "#f3e3b0", item: "sword", eyes: "glow", eyesColor: "#ffd166", cape: "#ffd166", wings: "#fff6d6", aura: "#ffc93c", trail: "#ffd166" },
    },
    voidwalker: {
      id: "voidwalker", name: "Voidwalker", rarity: "legendary", cost: 0, req: "codexAll", weapon: "stasis",
      tagline: "I have read everything. It read me back.",
      desc: "The codex is complete; the void noticed. She stops time in a bubble round the thickest crowd. Immense luck and reach, paid for in health.",
      perks: ["+30% luck", "+15% area", "−10% max HP", "Void trail", "Starts with Stasis"],
      mods: { luck: 0.3, areaMul: 1.15, hpMul: 0.9 },
      look: { style: "robe", skin: "#6c5a9c", hair: null, body: "#1b1530", body2: "#0f0b1e", accent: "#c56cff", hat: "voidcrest", item: "staff", eyes: "glow", eyesColor: "#e0b3ff", cape: "#3a1f5e", aura: "#b06cff", trail: "#c56cff", runes: "#c56cff" },
    },
    slimeking: {
      id: "slimeking", name: "Slime King", rarity: "legendary", cost: 0, req: "bosses10", weapon: "brood",
      tagline: "My subjects died so I could rule. I'm fine with that.",
      desc: "Ten bosses fell. The slimes crowned a new king. He does not fight — he spits out loyal subjects who do. Enormous health, natural armor.",
      perks: ["+30% max HP", "+1 armor", "−10% move speed", "Starts with Royal Brood"],
      mods: { hpMul: 1.3, armor: 1, speedMul: 0.9 },
      look: { style: "slime", skin: "#7ef29a", hair: null, body: "#2f9e4f", body2: "#1d6a35", accent: "#ffc93c", hat: "crown", cape: "#b3262e", crownGem: "#e63946", item: "none", eyes: "glow", eyesColor: "#ff2d2d", scale: 1.15, aura: "#7ef29a" },
    },
  };
  OMR.CHAR_ORDER = ["rookie", "scout", "acolyte", "knight", "pyromancer", "warden", "gambler", "tempest", "reaper", "tinkerer", "sunpriest", "dawnbringer", "voidwalker", "slimeking"];

  // ----------------------------- ATTACK SKINS -----------------------------
  // Every hero's main attack is visually distinct. `attack` is consulted by Game.fire()/auraTick()/orbitHits()
  // and by Render.drawWeapons()/drawProjs(). Balance is unchanged apart from the small "signature" tweaks.
  //   origin : where the projectile leaves the hero, in hero-local px (x mirrored by facing, y up-negative; feet = 0,0)
  //   skin   : projectile renderer key   trail/impact : particle colors   sig : small mechanical signature
  OMR.ATTACK = {
    rookie:       { skin: "slash",    origin: "sword",  color: "#e9eefc", trail: "#c9d6ff", sig: {} },
    scout:        { skin: "arrow",    origin: "bow",    color: "#d9ffd9", trail: "#7fdc8a", sig: { speed: 1.12, area: 0.85, pierce: 1 } },
    acolyte:      { skin: "choirWisp", origin: "staff",  color: "#ffd166", trail: "#fff3c4", sig: { homing: 2.2 } },
    knight:       { skin: "heavySlash", origin: "sword", color: "#c7d2e6", trail: "#4fa3ff", sig: { knock: 1.6, area: 1.12, speed: 0.92 } },
    pyromancer:   { skin: "firebomb", origin: "hand",   color: "#ff7a2f", trail: "#ffc93c", sig: {} },
    warden:       { skin: "briarWard",  origin: null,    color: "#8fd17a", trail: "#e8c170", sig: {} },
    gambler:      { skin: "chainArc",   origin: "hand",  color: "#9cc2ff", trail: "#ffffff", sig: {} },
    tempest:      { skin: "cyclone",   origin: "staff", color: "#9fe8ff", trail: "#ffffff", sig: {} },
    reaper:       { skin: "raiseDead", origin: "scythe", color: "#9cff7a", trail: "#5ad46a" }, // his minions wear it (Game.broodTick → Render.drawMinions)
    tinkerer:     { skin: "gearbomb",  origin: "hand",   color: "#e0b25a", trail: "#9fe8ff", sig: { count: 1 } },
    sunpriest:    { skin: "sunbeam",   origin: "book",   color: "#fff3c4", trail: "#ffb13d", sig: {} },
    dawnbringer:  { skin: "dawnSlash", origin: "sword",  color: "#ffd166", trail: "#ffffff", sig: { area: 1.18 } },
    voidwalker:   { skin: "stasisBubble", origin: "staff", color: "#c56cff", trail: "#7a2fd6", sig: {} },
    slimeking:    { skin: "royalBrood", origin: null,     color: "#6ff0c0", trail: "#ffc93c", sig: {} }
  };
  // hero-local anchor points (match drawHero/drawHeroBody geometry); x is mirrored by facing
  OMR.ATTACK_ORIGIN = { sword: [16, -30], bow: [14, -22], staff: [23.2, -54.2], hand: [14, -24], scythe: [18, -36], book: [14, -30], center: [0, -20] };

  // ----------------------------- HERO FIGHTING STYLE -----------------------------
  // EVERY weapon a hero picks up takes the hero's form: where it leaves from (STYLE_ORIGIN → ATTACK_ORIGIN),
  // the shape language of its projectiles (Render.drawGenericProj) and the hero's palette. A wizard casts
  // crescents, darts and flasks from his staff bowl — he never swings a sword or shoots arrows.
  OMR.HERO_STYLE = { rookie: "blade", scout: "bow", acolyte: "staff", knight: "blade", pyromancer: "hand", warden: "hand", gambler: "hand", tempest: "staff", reaper: "blade", tinkerer: "hand", sunpriest: "staff", dawnbringer: "blade", voidwalker: "staff", slimeking: "body" };
  OMR.STYLE_ORIGIN = { staff: "staff", bow: "bow", blade: "sword", hand: "hand", body: "center" };
  // small ornament used on trails / accents so same-style heroes still read differently
  OMR.HERO_MOTIF = { rookie: "sparkle", scout: "sparkle", acolyte: "halo", knight: "sparkle", pyromancer: "flame", warden: "leaf", gambler: "arc", tempest: "arc", reaper: "wisp", tinkerer: "gear", sunpriest: "rays", dawnbringer: "rays", voidwalker: "star", slimeking: "drop" };
  // ----------------------------- HELD ITEMS & ATTACK MOTIONS -----------------------------
  // What a hero physically holds for each weapon and how the arm moves when it fires. hand:"main" = the hand holding the
  // starting weapon (look.item); hand:"off" = the free hand, which only carries something once that weapon is picked up
  // (e.g. the Pyromancer's Flame Whip appears in the off-hand when Sword is taken). Keys are the weapon's base kind id;
  // evolutions inherit their base weapon's entry. `item` → Render.heldItem(), `anim` → Render.armPose().
  OMR.KIT_DEFAULT = {
    sword: { item: "sword", anim: "swing", hand: "off" }, knives: { item: "daggers", anim: "fling", hand: "off" },
    arrows: { item: "bow", anim: "draw", hand: "off" }, bolt: { item: "wand", anim: "cast", hand: "off" },
    bomb: { item: "bomb", anim: "throw", hand: "off" }, aura: { item: "orb", anim: "bash", hand: "off" },
    lightning: { item: "none", anim: "skyward", hand: "off" }, orbit: null, shield: { item: "shield", anim: "bash", hand: "main" }, minion: { item: "none", anim: "idle", hand: "main" }, chain: { item: "sword", anim: "cast", hand: "main" },
    summon: { item: "orb", anim: "cast", hand: "off" }, vortex: { item: "none", anim: "skyward", hand: "off" }, beam: { item: "none", anim: "cast", hand: "off" }, stasis: { item: "none", anim: "skyward", hand: "off" },
  };
  const M = (item, anim) => ({ item, anim, hand: "main" }), O = (item, anim) => ({ item, anim, hand: "off" });
  OMR.KIT = {
    rookie:     { sword: M("sword", "swing"), knives: O("daggers", "fling"), arrows: O("daggers", "fling"), bolt: O("daggers", "fling"), bomb: O("rock", "throw"), aura: O("shield", "bash"), lightning: O("none", "skyward") }, // Rock, Steel Dart, Thrown Daggers: what he holds is what he throws
    scout:      { arrows: M("bow", "draw"), sword: M("bow", "swing"), knives: O("daggers", "fling"), bolt: O("bow", "draw"), bomb: O("bomb", "throw"), aura: O("orb", "bash"), lightning: O("none", "skyward") },
    acolyte:    { bolt: M("staff", "cast"), sword: M("staff", "cast"), arrows: M("staff", "cast"), knives: M("staff", "cast"), lightning: M("staff", "cast"), bomb: O("flask", "throw"), aura: O("orb", "bash"), summon: M("staff", "cast") }, // the Choir gathers round the staff bowl
    knight:     { sword: M("sword", "swing"), bolt: M("sword", "cast"), lightning: M("sword", "cast"), aura: M("sword", "cast"), arrows: O("javelin", "throw"), knives: O("daggers", "fling"), bomb: O("bomb", "throw") },
    pyromancer: { bomb: M("bomb", "throw"), sword: O("whip", "whip"), knives: O("daggers", "fling"), arrows: O("ember", "fling"), bolt: M("ember", "throw"), lightning: M("none", "skyward"), aura: O("none", "bash") }, // the bomb in his fist is what he throws; bolts become embers from the same hand
    warden:     { aura: M("shield", "bash"), sword: M("shield", "bash"), shield: M("shield", "bash"), bolt: O("rock", "throw"), bomb: O("rock", "throw"), knives: O("daggers", "fling"), arrows: O("daggers", "fling"), lightning: O("none", "bash") },
    gambler:    { chain: M("sword", "cast"), lightning: M("sword", "skyward"), bolt: M("sword", "cast"), sword: M("sword", "swing"), knives: O("daggers", "fling"), arrows: O("daggers", "fling"), bomb: O("orb", "throw"), aura: O("orb", "bash") },
    tempest:    { vortex: M("staff", "cast"), orbit: M("staff", "cast"), bolt: M("staff", "cast"), sword: M("staff", "cast"), lightning: M("staff", "cast"), arrows: M("staff", "cast"), knives: O("daggers", "fling"), bomb: O("flask", "throw"), aura: O("orb", "bash") },
    reaper:     { knives: M("scythe", "swing"), sword: M("scythe", "swing"), bolt: M("scythe", "cast"), lightning: M("scythe", "cast"), arrows: O("daggers", "fling"), bomb: O("skull", "throw"), aura: O("orb", "bash"), minion: M("scythe", "cast") }, // the scythe rises when a skeleton does
    tinkerer:   { sword: M("wrench", "swing"), lightning: M("wrench", "cast"), bomb: O("bomb", "throw"), knives: O("gear", "fling"), arrows: O("daggers", "fling"), bolt: O("gear", "fling"), aura: O("none", "bash") },
    sunpriest:  { beam: M("book", "cast"), bolt: M("book", "cast"), sword: M("book", "cast"), lightning: M("book", "cast"), arrows: M("book", "cast"), knives: O("daggers", "fling"), bomb: O("flask", "throw"), aura: O("orb", "bash") },
    dawnbringer:{ sword: M("sword", "swing"), bolt: M("sword", "cast"), lightning: M("sword", "cast"), aura: M("sword", "cast"), arrows: O("javelin", "throw"), knives: O("daggers", "fling"), bomb: O("sun", "throw") },
    voidwalker: { stasis: M("staff", "cast"), lightning: M("staff", "cast"), bolt: M("staff", "cast"), sword: M("staff", "cast"), arrows: M("staff", "cast"), knives: O("daggers", "fling"), bomb: O("flask", "throw"), aura: O("orb", "bash") },
    slimeking:  { sword: M("none", "idle"), knives: M("none", "idle"), arrows: M("none", "idle"), bolt: M("none", "idle"), bomb: M("none", "idle"), aura: M("none", "idle"), lightning: M("none", "idle"), orbit: M("none", "idle"), minion: M("none", "idle") }
  };
  for (const kid in OMR.KIT) if (!OMR.KIT[kid].orbit) OMR.KIT[kid].orbit = { item: "none", anim: "idle", hand: "off" }; // orbit: nothing in hand, the orbs circle the hero
  // order in which the free hand picks up something to hold (first owned weapon whose kit says hand:"off")
  OMR.OFF_PRIORITY = ["sword", "knives", "bomb", "arrows", "bolt", "aura", "lightning"];
  // weapons whose attack goes toward a target (the hero turns to face it and the arm motion aims at it); aura/orbit/lightning don't
  OMR.DIRECTIONAL = { slash: 1, bolt: 1, arrows: 1, knives: 1, bomb: 1, beam: 1, flame: 1, chain: 1 };
  OMR.KIND_ID = { slash: "sword", knives: "knives", arrows: "arrows", bolt: "bolt", bomb: "bomb", aura: "aura", orbit: "orbit", lightning: "lightning", summon: "summon", vortex: "vortex", beam: "beam", stasis: "stasis", flame: "flame", shield: "shield", minion: "minion", chain: "chain" };
  /** kit entry for a weapon object (by its base kind) and a hero */
  OMR.kitFor = (heroId, w) => { const kid = w && w.stats ? OMR.KIND_ID[w.stats.kind] : null; return kid ? ((OMR.KIT[heroId] || {})[kid] || OMR.KIT_DEFAULT[kid] || null) : null; };

  // hero-flavoured weapon names (codex keeps the generic names). Keyed by weapon id.
  OMR.WEAPON_NOUNS = {
    rookie:      { sword: "Training Sword", bolt: "Steel Dart",    arrows: "Thrown Daggers",  aura: "Grit",           bomb: "Rock",          knives: "Throwing Knives", orbit: "Spinning Blades", lightning: "Sky Bolt" },
    scout:       { sword: "Bow Sweep",     bolt: "Spirit Arrow",   arrows: "Hunter's Arrows", aura: "Thorn Ring",     bomb: "Grenade",       knives: "Throwing Knives", orbit: "Arrow Ring",      lightning: "Sky Bolt" },
    acolyte:     { sword: "Holy Crescent", bolt: "Holy Orb",       arrows: "Holy Darts",     aura: "Holy Ward",      bomb: "Holy Flask",    knives: "Holy Shards",    orbit: "Halo",           lightning: "Smite" },
    knight:      { sword: "Greatsword",    bolt: "Sword Beam",     arrows: "Javelins",       aura: "Warcry",         bomb: "Iron Bomb",     knives: "Throwing Knives", orbit: "Blade Wheel",    lightning: "Oath Strike" },
    pyromancer:  { sword: "Flame Whip",    bolt: "Fireball",       arrows: "Fire Darts",     aura: "Heat Haze",      bomb: "Firebomb",      knives: "Fire Knives",    orbit: "Cinder Ring",    lightning: "Firestorm" },
    warden:      { sword: "Shield Bash",   bolt: "Stone",          arrows: "Splinters",      aura: "Briar Ring",     bomb: "Boulder",       knives: "Thorns",         orbit: "Standing Stones", lightning: "Root Strike" },
    gambler:     { sword: "Storm Edge",    bolt: "Spark Bolt",     arrows: "Arc Darts",      aura: "Static Field",   bomb: "Storm Sphere",  knives: "Spark Knives",   orbit: "Charged Orbs",   lightning: "Sky Arc" },
    tempest:     { sword: "Wind Crescent", bolt: "Storm Orb",      arrows: "Wind Darts",     aura: "Gale Ward",      bomb: "Thunder Flask", knives: "Ice Shards",     orbit: "Storm Orbs",     lightning: "Tempest Strike" },
    reaper:      { sword: "Scythe Sweep",  bolt: "Wraith Bolt",    arrows: "Bone Needles",   aura: "Dread Aura",     bomb: "Skull Bomb",    knives: "Sickles",        orbit: "Soul Ring",      lightning: "Pale Strike" },
    tinkerer:    { sword: "Wrench Arc",   bolt: "Cog Shot",       arrows: "Nails",          aura: "Steam Field",    bomb: "Gear Bomb",     knives: "Saw Discs",      orbit: "Gear Orbit",     lightning: "Tesla Strike" },
    sunpriest:   { sword: "Sun Crescent",  bolt: "Sunburst",       arrows: "Light Darts",    aura: "Glow Ward",      bomb: "Sun Flask",     knives: "Light Shards",   orbit: "Sun Ring",       lightning: "Judgement" },
    dawnbringer: { sword: "Dawnblade",     bolt: "Dawn Beam",      arrows: "Radiant Lances", aura: "Dawn Ward",      bomb: "Solar Bomb",    knives: "Radiant Knives", orbit: "Dawn Blades",    lightning: "Sun Strike" },
    voidwalker:  { sword: "Void Crescent", bolt: "Void Orb",       arrows: "Void Darts",     aura: "Void Ward",      bomb: "Void Flask",    knives: "Void Shards",    orbit: "Dark Halo",      lightning: "Collapse" },
    slimeking:   { sword: "Goo Splash",    bolt: "Goo Orb",        arrows: "Goo Spikes",     aura: "Goo Aura",       bomb: "Goo Bomb",      knives: "Goo Blades",     orbit: "Slimelings",     lightning: "Slime Strike" }
  };
  // form-neutral card descriptions per fighting style (hand heroes echo their own noun instead, see Game.weaponDesc)
  OMR.STYLE_DESC = {
    staff: { sword: "A crescent of cast magic slashes at the nearest enemy.", bolt: "A magic orb that seeks out the nearest enemy.", arrows: "A volley of magic darts at the nearest enemy.", aura: "A ward of power around you. Always on.", bomb: "Lobs a flask of raw magic at a random enemy. Explodes.", knives: "Rapid shards of magic at the nearest enemy.", orbit: "Orbs of power circle you and grind enemies.", lightning: "Calls a strike from above on a random enemy." },
    bow:   { sword: "A sweeping slash with the bow itself.", bolt: "A spirit arrow that seeks out the nearest enemy.", arrows: "Volley of arrows at the nearest enemy.", aura: "A ring of thorns around you. Always on.", bomb: "Lobs a grenade at a random enemy. Explodes.", knives: "Rapid throwing knives at the nearest enemy.", orbit: "Arrows circle you and grind enemies.", lightning: "Calls a bolt from the sky on a random enemy." },
    blade: { sword: "Slashes at the nearest enemy.", bolt: "A beam of force that seeks out the nearest enemy.", arrows: "Hurls a volley of daggers at the nearest enemy.", aura: "A warcry that damages everything around you. Always on.", bomb: "Lobs a bomb at a random enemy. Explodes.", knives: "Rapid throwing knives at the nearest enemy.", orbit: "Blades circle you and grind enemies.", lightning: "Calls a strike from above on a random enemy." },
    body:  { sword: "A splash of goo at the nearest enemy.", bolt: "A glob of goo that seeks out the nearest enemy.", arrows: "A volley of goo spikes at the nearest enemy.", aura: "A ring of goo around you. Always on.", bomb: "Lobs a goo bomb at a random enemy. Explodes.", knives: "Rapid goo blades at the nearest enemy.", orbit: "Slimelings circle you and grind enemies.", lightning: "Spits a strike at a random enemy." }
  };
  // evolution names = adjective + evolution name (e.g. "Holy Bladesaw")
  OMR.HERO_ADJ = { rookie: "Trainee's", scout: "Hunter's", acolyte: "Holy", knight: "Iron", pyromancer: "Blazing", warden: "Verdant", gambler: "Charged", tempest: "Howling", reaper: "Grim", tinkerer: "Clockwork", sunpriest: "Radiant", dawnbringer: "Dawnlit", voidwalker: "Void", slimeking: "Royal" };
  /** Hero-flavoured display name of a weapon / evolution. */
  OMR.weaponName = (id, heroId) => {
    const w = OMR.WEAPONS[id]; if (w) return (OMR.WEAPON_NOUNS[heroId] && OMR.WEAPON_NOUNS[heroId][id]) || w.name;
    const e = OMR.EVOLUTIONS[id]; if (e) return ((OMR.HERO_ADJ[heroId] || "") + " " + e.name).trim();
    return id;
  };
  // exact staff-bowl position (acolyte/voidwalker): derived from the staff item's pivot at the main hand (15,-16), orb (2,-39) — see Render.heldItem
  OMR.STAFF_BOWL = { x: 23.2, y: -54.2 };
  // per-skin mechanical signatures (multipliers) — applied in fire(); defaults keep base weapon stats
  OMR.ATTACK_SIG = {
    speed: (v, m) => v * m, area: (v, m) => v * m, pierce: (v, m) => v + m, knock: (v, m) => (v || 0) * m,
    homing: (v, m) => Math.max(v || 0, m), chain: (v, m) => (v || 0) + m, crit: (v, m) => v + m, count: (v, m) => v + m, burn: (v, m) => v || m
  };

  // ----------------------------- ENEMIES -----------------------------
  // `atk`  = a telegraphed melee strike: windup (s) → strike if the player is within r + player.r + reach → cooldown.
  //          Reads as an attack (raise → hit) instead of "touch damage"; stepping out during the windup avoids it.
  // `dive` = bats: a locked-direction speed burst toward where the player was.
  OMR.ENEMIES = {
    slime:      { name: "Slime",      hp: 8,    speed: 56,  dmg: 5,  xp: 1,  r: 14, color: "#4fc44c", dark: "#164216", shape: "slime", hop: true },
    bat:        { name: "Bat",        hp: 5,    speed: 118, dmg: 3,  xp: 1,  r: 11, color: "#a66bff", dark: "#4a2290", shape: "bat", wobble: true,
                  dive: { cd: 2.6, speedMul: 2.1, time: 0.42, minDist: 70, maxDist: 180 } },
    skeleton:   { name: "Skeleton",   hp: 18,   speed: 70,  dmg: 6,  xp: 2,  r: 15, color: "#eeeeee", dark: "#7a7a7a", shape: "skull",
                  atk: { kind: "slash", windup: 0.28, reach: 10, range: 26, cd: 1.0 } },
    spitter:    { name: "Spitter",    hp: 16,   speed: 52,  dmg: 5,  xp: 3,  r: 14, color: "#ff9f43", dark: "#9c4a08", shape: "spitter",
                  ranged: { cd: 2.8, range: 380, speed: 200, dmg: 6, kind: "spit" } },
    brute:      { name: "Brute",      hp: 70,   speed: 44,  dmg: 14, xp: 6,  r: 24, color: "#e0503c", dark: "#6e160c", shape: "brute",
                  atk: { kind: "slam", windup: 0.45, reach: 12, range: 30, cd: 1.3 } },
    ghost:      { name: "Ghost",      hp: 30,   speed: 84,  dmg: 7,  xp: 3,  r: 14, color: "#d6ecff", dark: "#6f9cc2", shape: "ghost" },
    boss_slime: { name: "Slime King", hp: 1500, speed: 42,  dmg: 20, xp: 120, r: 46, color: "#38b000", dark: "#154a00", shape: "slime", boss: true },
    boss_bone:  { name: "Bone Lord",  hp: 4500, speed: 48,  dmg: 25, xp: 220, r: 44, color: "#f6f6f6", dark: "#7a7a7a", shape: "skull", boss: true },
    boss_doom:  { name: "Doom Brute", hp: 9500, speed: 40,  dmg: 35, xp: 400, r: 54, color: "#b3261e", dark: "#4a0a06", shape: "brute", boss: true },
    death:      { name: "Death",      hp: 1e9,  speed: 185, dmg: 999, xp: 0,  r: 30, color: "#15131c", dark: "#000000", shape: "death", boss: true },
  };

  // ------------------------- SPAWN PHASES -------------------------
  // Continuous spawners. `until` = seconds; intervals in seconds (scaled by rateScale).
  OMR.WAVES = [
    { until: 25,  spawn: [{ type: "slime", every: 0.55 }] }, // plus the opening ring and the t=5 second wave: enemies on screen from second one
    { until: 60,  spawn: [{ type: "slime", every: 0.5 }, { type: "bat", every: 1.8 }] },
    { until: 120, spawn: [{ type: "slime", every: 0.45 }, { type: "bat", every: 1.3 }, { type: "skeleton", every: 2.6 }] },
    { until: 180, spawn: [{ type: "slime", every: 0.4 }, { type: "bat", every: 1.2 }, { type: "skeleton", every: 2.2 }, { type: "spitter", every: 3.6 }] },
    { until: 240, spawn: [{ type: "slime", every: 0.4 }, { type: "bat", every: 1.1 }, { type: "skeleton", every: 2.0 }, { type: "spitter", every: 3.2 }] },
    { until: 300, spawn: [{ type: "slime", every: 0.35 }, { type: "bat", every: 1.0 }, { type: "skeleton", every: 1.8 }, { type: "ghost", every: 3.2 }, { type: "brute", every: 5.5 }] },
    { until: 420, spawn: [{ type: "bat", every: 0.8 }, { type: "skeleton", every: 1.5 }, { type: "ghost", every: 2.2 }, { type: "brute", every: 4.2 }, { type: "spitter", every: 3.0 }] },
    { until: 540, spawn: [{ type: "bat", every: 0.62 }, { type: "skeleton", every: 1.2 }, { type: "ghost", every: 1.8 }, { type: "brute", every: 3.2 }, { type: "spitter", every: 2.6 }] },
    { until: 1e9, spawn: [{ type: "bat", every: 0.34 }, { type: "skeleton", every: 0.7 }, { type: "ghost", every: 1.0 }, { type: "brute", every: 1.7 }, { type: "spitter", every: 1.5 }] },
  ];

  // ----------------------------- BOSSES -----------------------------
  // One brain per boss (Game.updateBoss). Difficulty climbs with the slot: the Slime King is melee pressure with a
  // ranged answer, the Bone Lord is a caster you weave through, the Doom Brute mixes three telegraphed attacks and
  // enrages below 50 % HP. Everything is telegraphed (windup / aim line / ground circle) and dodgeable by movement.
  OMR.BOSSES = {
    boss_slime: {
      ai: "slime", minion: "slime", minionEvery: 7, minionCount: 4,
      fan: { cd: 3.2, minDist: 160, count: 6, spread: 0.9, speed: 250, dmgMul: 0.6, kind: "slime" },   // the original attack, unchanged
    },
    boss_bone: {
      ai: "bone", minion: "skeleton", minionEvery: 8, minionCount: 3, keepDist: 120,
      volley: { cd: 2.6, count: 5, spread: 0.85, speed: 230, dmgMul: 0.6, kind: "bone", enraged: { cd: 2.0, count: 7, spread: 1.15, speed: 265 } },
      ring:   { cd: 6.5, minDist: 150, count: 12, speed: 165, dmgMul: 0.6, kind: "bone", enraged: { cd: 5.5, count: 16, speed: 185 } },
    },
    boss_doom: {
      ai: "doom", minion: "brute", minionEvery: 9, minionCount: 2,
      charge: { cd: 5.0, minDist: 150, maxDist: 420, windup: 0.7, speed: 540, time: 0.55, dmgMul: 1.4, recover: 0.7, enraged: { windup: 0.55, double: true } },
      slam:   { cd: 3.6, maxDist: 150, windup: 0.65, r: 115, dmgMul: 1.0, sparks: 0, sparkDmg: 0.4, enraged: { r: 130, sparks: 10 } },
      meteor: { cd: 9.0, count: 4, r: 50, delay: 0.9, stagger: 0.25, spread: 110, dmgMul: 0.8, enraged: { count: 6, delay: 0.8 } },
    },
  };

  // One-time set pieces.
  OMR.EVENTS = [
    { t: 5,   type: "ring",  count: 14, enemy: "slime", edge: 0.85, quiet: true }, // the second wave walks in as the opening ring falls
    { t: 14,  type: "ring",  count: 10, enemy: "bat", edge: 1, quiet: true },
    { t: 22,  type: "ring",  count: 10, enemy: "slime", edge: 0.9, quiet: true },
    { t: 45,  type: "ring",  count: 14, enemy: "bat" },
    { t: 90,  type: "elite", enemy: "slime" },
    { t: 120, type: "ring",  count: 18, enemy: "bat" },
    { t: 180, type: "boss",  enemy: "boss_slime", msg: "The Slime King" },
    { t: 240, type: "ring",  count: 22, enemy: "skeleton" },
    { t: 270, type: "elite", enemy: "brute" },
    { t: 330, type: "ring",  count: 28, enemy: "ghost" },
    { t: 360, type: "boss",  enemy: "boss_bone", msg: "The Bone Lord rises" },
    { t: 420, type: "elite", enemy: "skeleton" },
    { t: 425, type: "elite", enemy: "spitter" },
    { t: 450, type: "ring",  count: 36, enemy: "bat" },
    { t: 500, type: "ring",  count: 10, enemy: "brute" },
    { t: 540, type: "boss",  enemy: "boss_doom", msg: "The Doom Brute" },
    { t: 570, type: "ring",  count: 44, enemy: "ghost" },
    { t: 585, type: "ring",  count: 48, enemy: "bat" },
  ];

  // --------------------------- META UPGRADES ---------------------------
  OMR.META = [
    { id: "might",    name: "Might", icon: "💪", max: 5, desc: "+4% damage per level",            apply: (s, l) => { s.dmgMul += 0.04 * l; } },
    { id: "haste",    name: "Haste", icon: "⏱️", max: 5, desc: "−3% cooldowns per level",          apply: (s, l) => { s.cdMul *= Math.pow(0.97, l); } },
    { id: "vitality", name: "Vitality", icon: "❤️", max: 5, desc: "+8 max HP per level",             apply: (s, l) => { s.maxHp += 8 * l; } },
    { id: "speed",    name: "Speed", icon: "👟", max: 5, desc: "+3% move speed per level",         apply: (s, l) => { s.speedMul += 0.03 * l; } },
    { id: "area",     name: "Area", icon: "🎯", max: 5, desc: "+4% weapon size per level",        apply: (s, l) => { s.areaMul += 0.04 * l; } },
    { id: "magnet",   name: "Magnet", icon: "🧲", max: 5, desc: "+12% pickup range per level",      apply: (s, l) => { s.pickupMul += 0.12 * l; } },
    { id: "growth",   name: "Growth", icon: "🌱", max: 5, desc: "+4% XP per level",                apply: (s, l) => { s.xpMul += 0.04 * l; } },
    { id: "luck",     name: "Luck", icon: "🍀", max: 5, desc: "+6% crit per level · +1 reroll at lvl 2/4", apply: (s, l) => { s.luck += 0.06 * l; } },
    { id: "armor",    name: "Armor", icon: "🛡️", max: 3, desc: "−1 damage taken per level",        apply: (s, l) => { s.armor += l; } },
    { id: "revival",  name: "Revival", icon: "👼", max: 1, desc: "Cheat death once per run",         apply: (s, l) => { s.revival += l; } },
  ];

  // --------------------------- ACHIEVEMENTS ---------------------------
  OMR.ACHIEVEMENTS = [
    { id: "first_blood", name: "First Blood", icon: "droplet", desc: "Kill your first monster",       coins: 10 },
    { id: "century",     name: "Century", icon: "target", desc: "100 kills in one run",          coins: 30 },
    { id: "slayer",      name: "Slayer", icon: "swords", desc: "1,000 total kills",             coins: 60 },
    { id: "level20",     name: "Seasoned", icon: "arrow-up-right", desc: "Reach level 20 in one run",     coins: 40 },
    { id: "level30",     name: "Veteran", icon: "chevrons-up", desc: "Reach level 30 in one run",     coins: 80 },
    { id: "survive3",    name: "Night Owl", icon: "moon", desc: "Survive 3:00",                  coins: 30 },
    { id: "survive5",    name: "Survivor", icon: "moon-star", desc: "Survive 5:00",                  coins: 60 },
    { id: "dawn",        name: "Dawn", icon: "sunrise", desc: "Survive until dawn (10:00)",    coins: 150 },
    { id: "evolution",   name: "Transcendence", icon: "wand-sparkles", desc: "Evolve a weapon",               coins: 40 },
    { id: "boss",        name: "Kingslayer", icon: "crown", desc: "Defeat a boss",                 coins: 50 },
    { id: "chests5",     name: "Looter", icon: "gift", desc: "Open 5 chests (total)",         coins: 40 },
    { id: "collector",   name: "Collector", icon: "book-open", desc: "Discover 10 codex entries",     coins: 60 },
    { id: "daily3",      name: "Regular", icon: "flame", desc: "3-day Daily streak",           coins: 50 },
    { id: "runs10",      name: "Persistent", icon: "repeat", desc: "Play 10 runs",                  coins: 50 },
  ];

  // ------------------------- ENGAGEMENT DIRECTOR -------------------------
  // Hidden pacing system (see docs/ADDICTIVENESS.md). Modulates spawn *density* only — never enemy
  // stats, drops or prices. Everything here is bounded and deterministic; the Director cannot
  // one-shot anyone, and every lever it touches is one the player can outplay with skill.
  OMR.DIRECTOR = {
    // Survivor intensity (Left 4 Dead). Rises with damage taken + kills near the player, decays
    // when nothing is happening. Feeds the pacing state machine; never shown to the player.
    intensity: {
      damageGain: 0.018,     // per 1% maxHp lost (a 10 % hit ≈ +0.18)
      killGain: 0.05,        // per kill at point-blank, falling linearly to 0 at `killRadius`
      killRadius: 150,       //   → sustained combat (≥ 1.2 kills/s nearby) out-paces decay and builds a peak
      decay: 0.04,           // per second, always
      decayRelax: 0.16,      // extra per second while in a relax phase
      eliteSpike: 0.3,       // one-time jump when an elite appears (a "special" — L4D)
      max: 1,
    },
    // Pacing cycle (L4D): build-up → sustain peak → peak fade → relax. Spawn rate multiplier per phase.
    pacing: {
      buildTarget: 0.35,     // intensity at which a peak is triggered
      sustain: [3, 5],       // seconds the peak holds
      fade: 1.6,
      relax: [30, 45],       // seconds of light pressure (L4D uses 3–5 s peaks / 30–45 s relax)
      spawnRate: { build: 1.0, peak: 1.6, fade: 1.15, fade0: 1.0, relax: 0.55 },
      minRelaxGap: 20,       // never start a relax right after another one
      firstPeakAt: 40,       // no peak before this (first session must feel like a win — see docs)
    },
    // "Most profitable" death window: when a death would land best for retention, scored 0..1.
    window: {
      minTime: 90,           // never before this on any run (time-to-first-fun; first-win rule)
      firstRunGrace: 25,     // extra grace on the very first run (T.runs === 0)
      runVsBest: 0.65,       // run length must reach this fraction of the previous best
      coinLow: 0.6,          // full pull once the run's payout ≥ 60 % of the next visible price
      goalMid: 0.5,          // hard gate: never before the midpoint of the current goal (goal-gradient)
      flowLow: 0.25,         // full "in the thick of it" credit at this intensity
    },
    // Near-miss generator. A death inside the window is replaced by a one-per-run "Death's door"
    // save (1 HP) with ~30% probability (Clark 2009 / Kassinove & Schare 2001: 30% is the
    // persistence sweet spot; more than that reads as pity or as rigging).
    nearMiss: { chance: 0.30, minGap: 60, minTime: 60 },
    // Hook ("addictiveness") score, 0..100. Computed from observable behaviour only.
    hook: {
      restartWeight: 0.35, runsWeight: 0.20, windowWeight: 0.25, sessionWeight: 0.10, streakWeight: 0.10,
      targetRestarts: 1.0, targetRuns: 6, targetWindow: 0.30, targetSessionMin: 10, targetStreak: 7,
    },
  };

  OMR.TAU = TAU;
  OMR.CODEX_TOTAL = Object.keys(OMR.WEAPONS).length + Object.keys(OMR.PASSIVES).length + Object.keys(OMR.EVOLUTIONS).length;
})();
