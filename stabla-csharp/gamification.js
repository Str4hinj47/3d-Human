/* GameKit — zajednički "game" sloj za mape znanja (Stabla i ASD)
   XP, nivoi, bedževi, dnevna serija (streak), konfete.
   Principi (na srpskom, latinica): napredak koji se vidi (goal-gradient),
   nezavršeni poslovi koji vuku (Zeigarnik), gubitak koji boli (loss aversion / streak),
   varijabilne nagrade (bedževi), efekat poklonjenog napretka (endowed progress). */
'use strict';
const GameKit = (() => {
  const LEVELS = [
    { at: 0, name: 'Seme', emoji: '🌰' },
    { at: 40, name: 'Klica', emoji: '🌱' },
    { at: 90, name: 'Prvi list', emoji: '🌿' },
    { at: 150, name: 'Grana', emoji: '🍃' },
    { at: 220, name: 'Kruna', emoji: '🌳' },
    { at: 300, name: 'Stari hrast', emoji: '🌲' },
    { at: 400, name: 'Šuma', emoji: '🏔️' },
    { at: 520, name: 'Legenda', emoji: '👑' },
  ];
  const PRAISE = ['Tačno!', 'Tačno! 👏', 'Tačno! Na vatri si! 🔥', 'Tačno! Nezaustavljiv si! ⚡', 'Tačno! Ovo je tvoje! 🧠'];

  const ACHIEVEMENTS = [
    { id: 'prvi-korak', emoji: '👣', title: 'Prvi korak', desc: 'Označi prvu lekciju kao pročitanu', test: s => s.read >= 1 },
    { id: 'pet-citanih', emoji: '✋', title: 'Pet je pristojno', desc: 'Pročitano 5 lekcija', test: s => s.read >= 5 },
    { id: 'pola-citano', emoji: '📚', title: 'Pola gradiva', desc: 'Pročitano bar pola lekcija', test: s => s.read >= Math.ceil(s.total / 2) },
    { id: 'sve-procitano', emoji: '📖', title: 'Bibliotekar', desc: 'Sve lekcije su pročitane', test: s => s.read >= s.total },
    { id: 'prva-pobeda', emoji: '🥇', title: 'Prva pobeda', desc: 'Položi prvi kviz (≥ 70%)', test: s => s.done >= 1 },
    { id: 'pet-pobeda', emoji: '🏵️', title: 'Petorka', desc: 'Savladaj 5 tema kvizom', test: s => s.done >= 5 },
    { id: 'pola-mape', emoji: '🗺️', title: 'Na pola puta', desc: 'Savladaj pola mapa', test: s => s.done >= Math.ceil(s.total / 2) },
    { id: 'cela-mapa', emoji: '🏆', title: 'Cela mapa!', desc: 'Sve teme savladane kvizom', test: s => s.done >= s.total },
    { id: 'savrseno', emoji: '💯', title: 'Savršenih 100%', desc: 'Uradi bilo koji kviz bez i jedne greške', test: s => s.perfect >= 1 },
    { id: 'maraton', emoji: '🏃', title: 'Kviz maratonac', desc: '8 pokušaja kvizova ili završnog ispita', test: s => s.attempts >= 8 },
    { id: 'serija-3', emoji: '🔥', title: 'Tri dana zaredom', desc: 'Uči 3 dana u nizu', test: s => s.streak >= 3 },
    { id: 'serija-7', emoji: '🌋', title: 'Nedelja vatre', desc: 'Uči 7 dana u nizu', test: s => s.streak >= 7 },
    { id: 'ispit-polozen', emoji: '🎓', title: 'Završni ispit', desc: 'Položi završni ispit (≥ 70%)', test: s => s.examPassed },
    { id: 'ispit-savrsen', emoji: '🌟', title: 'Zlatni listić', desc: '100% na završnom ispitu', test: s => s.examBest >= 100 },
    { id: 'xp-250', emoji: '⚡', title: '250 XP', desc: 'Sakupi 250 iskustvenih poena', test: s => s.xp >= 250 },
  ];

  function esc(s) { return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])); }

  function freshGameState() {
    return { xp: 0, achievements: [], streak: { count: 0, last: null }, perfectCount: 0, attemptCount: 0 };
  }

  function localDateStr(d) {
    const p = n => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
  }

  /* Vraća novu streak vrednost za danas (isto menja samo ako je novi dan). */
  function touchStreak(streak) {
    const today = localDateStr(new Date());
    const cur = streak && typeof streak === 'object' ? streak : { count: 0, last: null };
    if (cur.last === today) return { count: Math.max(1, cur.count || 1), last: today };
    const y = new Date(); y.setDate(y.getDate() - 1);
    const count = cur.last === localDateStr(y) ? (cur.count || 0) + 1 : 1;
    return { count, last: today };
  }

  function streakHint(n) {
    if (!n || n <= 0) return 'Uradi bilo šta danas — lekciju ili kviz.';
    if (n < 3) return 'Još malo pa bedž „Tri dana zaredom“ 🔥';
    if (n < 7) return 'Drži ritam — 7 dana donosi bedž „Nedelja vatre“ 🌋';
    return 'Legenda svakodnevice. Ne staji. 🏔️';
  }

  function computeLevel(xp) {
    xp = Math.max(0, xp | 0);
    let i = 0;
    for (let j = 0; j < LEVELS.length; j++) if (xp >= LEVELS[j].at) i = j;
    const cur = LEVELS[i], next = LEVELS[i + 1] || null;
    const span = next ? next.at - cur.at : 1;
    const into = next ? xp - cur.at : span;
    return {
      level: i + 1, name: cur.name, emoji: cur.emoji, at: cur.at, nextAt: next ? next.at : null,
      pct: next ? Math.min(100, Math.round((into / span) * 100)) : 100,
    };
  }

  function levelMeterHtml(xp) {
    const l = computeLevel(xp);
    const label = l.nextAt == null ? `Max nivo · ${xp} XP` : `${xp} / ${l.nextAt} XP do sledećeg nivoa`;
    return `<div class="level-top"><span class="level-badge" aria-hidden="true">${l.emoji}</span><div class="level-meta"><strong>Nivo ${l.level} · ${esc(l.name)}</strong><small>${esc(label)}</small></div></div>
<div class="level-track" role="img" aria-label="Nivo ${l.level}: ${esc(label)}"><div class="level-fill" style="width:${l.pct}%"></div></div>`;
  }

  /* Goal-gradient copy: što je cilj bliži, to je poruka jača (Hull 1934; Kivetz et al. 2006). */
  function goalGradientLine(done, total) {
    const left = total - done;
    if (left <= 0) return 'Sve je savladano — ti si sada gazda ovog gradiva. 👑';
    if (left === 1) return 'Još samo 1 tema do kraja — cilj je na dlanu! 🏁';
    if (left <= 3) return `Još samo ${left} teme do kraja — idi do cilja! 🎯`;
    if (done >= Math.ceil(total / 2)) return 'Preko pola — nemoj stati sada! 💪';
    if (done > 0) return `${left} tema su pred tobom — svaka te vodi bliže kraju. 🌱`;
    return 'Svako veliko putovanje počinje jednim čvorom. 🌱';
  }

  function praise(combo) {
    const i = Math.max(0, Math.min(PRAISE.length - 1, (combo | 0) - 1));
    return PRAISE[i];
  }

  function evaluateAchievements(stats, unlockedIds) {
    const unlocked = new Set(unlockedIds || []);
    return ACHIEVEMENTS.filter(a => !unlocked.has(a.id) && safeTest(a, stats));
  }
  function safeTest(a, stats) { try { return !!a.test(stats); } catch { return false; } }

  function achievementsGridHtml(unlockedIds) {
    const unlocked = new Set(unlockedIds || []);
    const cells = ACHIEVEMENTS.map(a => {
      const on = unlocked.has(a.id);
      return `<div class="ach ${on ? 'on' : 'off'}" tabindex="0" title="${esc(on ? a.desc : 'Tajni bedž — nastavi sa učenjem')}" aria-label="${esc(on ? a.title + ' — ' + a.desc : 'Zaključan bedž')}"><span class="ach-emoji" aria-hidden="true">${on ? a.emoji : '🔒'}</span><span class="ach-name">${esc(on ? a.title : '???')}</span></div>`;
    }).join('');
    return `<div class="ach-summary"><strong>${unlocked.size}</strong> / ${ACHIEVEMENTS.length} bedževa osvojeno</div><div class="ach-grid">${cells}</div>`;
  }

  /* ---------- konfete (čisti canvas, bez biblioteka) ---------- */
  function confettiBurst(power) {
    try {
      const canvas = document.createElement('canvas');
      canvas.className = 'confetti-canvas';
      canvas.setAttribute('aria-hidden', 'true');
      document.body.appendChild(canvas);
      const ctx = canvas.getContext && canvas.getContext('2d');
      if (!ctx) { canvas.remove(); return; }
      const W = window.innerWidth || document.documentElement.clientWidth || 360;
      const H = window.innerHeight || document.documentElement.clientHeight || 640;
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      canvas.width = Math.floor(W * dpr);
      canvas.height = Math.floor(H * dpr);
      ctx.scale(dpr, dpr);
      const colors = ['#0e6f62', '#e2a63d', '#f6f1e6', '#17322f', '#4caf7d', '#d1495b'];
      const N = power >= 2 ? 170 : 90;
      const parts = Array.from({ length: N }, () => ({
        x: Math.random() * W,
        y: -40 - Math.random() * H * 0.35,
        w: 6 + Math.random() * 8,
        h: 8 + Math.random() * 13,
        vy: 2 + Math.random() * 3.1,
        vx: -1.6 + Math.random() * 3.2,
        rot: Math.random() * Math.PI,
        vr: -0.08 + Math.random() * 0.16,
        color: colors[(Math.random() * colors.length) | 0],
      }));
      const start = (typeof performance !== 'undefined' && performance.now) ? performance.now() : Date.now();
      function frame(now) {
        const t = now - start;
        ctx.clearRect(0, 0, W, H);
        let alive = 0;
        for (const p of parts) {
          p.y += p.vy;
          p.x += p.vx + Math.sin((t + p.rot * 1000) / 300) * 0.7;
          p.rot += p.vr;
          if (p.y < H + 24) alive++; else continue;
          ctx.save();
          ctx.translate(p.x, p.y);
          ctx.rotate(p.rot);
          ctx.globalAlpha = Math.max(0, Math.min(1, 1.2 - t / 3800));
          ctx.fillStyle = p.color;
          ctx.fillRect(-p.w / 2, -p.h / 2, p.w, p.h);
          ctx.restore();
        }
        if (t < 4200 && alive > 0) requestAnimationFrame(frame);
        else canvas.remove();
      }
      requestAnimationFrame(frame);
    } catch { /* konfete su ukras — nikad ne smeju da sruše aplikaciju */ }
  }

  function floatXp(amount, anchorEl) {
    try {
      const el = anchorEl || document.getElementById('arcadeHud');
      if (!el || !el.getBoundingClientRect) return;
      const rect = el.getBoundingClientRect();
      const s = document.createElement('span');
      s.className = 'xp-float';
      s.textContent = `+${amount} XP ✦`;
      s.style.left = `${rect.left + rect.width / 2}px`;
      s.style.top = `${Math.max(8, rect.top - 4)}px`;
      document.body.appendChild(s);
      setTimeout(() => s.remove(), 1700);
    } catch { /* dekoracija */ }
  }

  function showUnlockModal(achievements) {
    if (!achievements || !achievements.length) return;
    try {
      const overlay = document.createElement('div');
      overlay.className = 'unlock-overlay';
      overlay.innerHTML = `<div class="unlock-card" role="dialog" aria-modal="true" aria-label="Novi bedž${achievements.length > 1 ? 'evi' : ''} osvojen">
        <div class="unlock-kicker">${achievements.length > 1 ? 'Bedževi osvojeni!' : 'Bedž osvojen!'}</div>
        <div class="unlock-list">${achievements.map(a => `<div class="unlock-item"><span class="unlock-emoji" aria-hidden="true">${a.emoji}</span><span class="unlock-meta"><strong>${esc(a.title)}</strong><small>${esc(a.desc)}</small></span></div>`).join('')}</div>
        <div class="unlock-xp">+${achievements.length * 15} XP ✦</div>
        <button class="btn primary unlock-close" type="button">Nastavi 🚀</button>
      </div>`;
      document.body.appendChild(overlay);
      const close = () => { overlay.remove(); document.removeEventListener('keydown', onKey); };
      const onKey = e => { if (e.key === 'Escape') close(); };
      overlay.addEventListener('click', e => { if (e.target === overlay) close(); });
      overlay.querySelector('.unlock-close').addEventListener('click', close);
      document.addEventListener('keydown', onKey);
      confettiBurst(1);
    } catch { /* modal je dekoracija — bedž se i dalje računa */ }
  }

  return {
    LEVELS, ACHIEVEMENTS, PRAISE,
    freshGameState, touchStreak, streakHint, computeLevel, levelMeterHtml,
    goalGradientLine, praise, evaluateAchievements, achievementsGridHtml,
    confettiBurst, floatXp, showUnlockModal,
  };
})();
