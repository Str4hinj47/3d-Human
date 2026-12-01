/* Algoritmi i strukture podataka — interaktivna mapa znanja i kvizovi */
'use strict';

const LS_KEY = 'asd-progress-v1';
const PASS_RATIO = 0.7;

const NODE_INDEX = Object.fromEntries(GRAPH_NODES.map(n => [n.id, n]));
const LESSON_ORDER = GRAPH_NODES.map(n => n.id);
const TOTAL_NODES = GRAPH_NODES.length;

/* ---------- čuvanje stanja ---------- */
function loadState() {
  try {
    const s = JSON.parse(localStorage.getItem(LS_KEY)) || freshState();
    const merged = Object.assign(freshState(), s);
    merged.streak = Object.assign({ count: 0, last: null }, s && s.streak);
    merged.achievements = Array.isArray(s && s.achievements) ? s.achievements : [];
    return merged;
  } catch { return freshState(); }
}
function saveState(s) { try { localStorage.setItem(LS_KEY, JSON.stringify(s)); } catch { /* storage nedostupan — napredak vazi samo za ovu sesiju */ } }
let STATE = loadState();

/* ---------- igra: XP, nivoi, bedževi, serija ---------- */
function freshState() {
  return Object.assign({ nodes: {}, final: null }, GameKit.freshGameState());
}
function readCount() {
  return GRAPH_NODES.filter(n => nodeEntry(n.id).read).length;
}
function statsSnapshot() {
  return {
    read: readCount(),
    done: doneCount(),
    total: TOTAL_NODES,
    perfect: STATE.perfectCount || 0,
    attempts: STATE.attemptCount || 0,
    streak: (STATE.streak && STATE.streak.count) || 0,
    examPassed: !!(STATE.final && STATE.final.passed),
    examBest: STATE.final ? STATE.final.best : 0,
    xp: STATE.xp || 0,
  };
}
function noteActivity() {
  const prevCount = (STATE.streak && STATE.streak.count) || 0;
  STATE.streak = GameKit.touchStreak(STATE.streak);
  if (STATE.streak.count > prevCount && STATE.streak.count >= 2) toast('🔥 Serija: ' + STATE.streak.count + ' dana zaredom');
  saveState(STATE);
}
function checkAchievements() {
  const newly = GameKit.evaluateAchievements(statsSnapshot(), STATE.achievements || []);
  if (!newly.length) return;
  STATE.achievements = (STATE.achievements || []).concat(newly.map(a => a.id));
  STATE.xp = (STATE.xp || 0) + newly.length * 15;
  saveState(STATE);
  GameKit.showUnlockModal(newly);
  renderGameHud();
}
function grantXP(n, anchorEl) {
  if (n <= 0) return 0;
  STATE.xp = (STATE.xp || 0) + n;
  saveState(STATE);
  GameKit.floatXp(n, anchorEl);
  renderGameHud();
  checkAchievements();
  return n;
}
function renderGameHud() {
  const hud = document.getElementById('arcadeHud');
  if (hud) {
    const lvl = GameKit.computeLevel(STATE.xp || 0);
    const flame = (STATE.streak && STATE.streak.count) || 0;
    hud.innerHTML = `<span class="hud-chip hud-level" title="${escapeHtml(lvl.name)} · ${STATE.xp || 0} XP">${lvl.emoji} Lv ${lvl.level} · ${STATE.xp || 0} XP</span><span class="hud-chip hud-streak" title="Serija učenja — uči bar kratko svaki dan">🔥 ${flame} ${flame === 1 ? 'dan' : 'dana'}</span>`;
  }
  renderNextStep();
}
function renderNextStep() {
  const el = document.getElementById('nextStep');
  if (!el) return;
  const nextId = GRAPH_NODES.map(n => n.id).find(id => !nodeEntry(id).done);
  if (!nextId) {
    el.innerHTML = `<div class="ns-inner ns-done"><span class="ns-emoji" aria-hidden="true">👑</span><div><strong>Mapa je u potpunosti savladana!</strong><small>Ostalo ti je samo da uživaš u znanju — ili jurni savršen završni ispit.</small></div><a class="btn primary sm" href="#/napredak">Pogledaj napredak →</a></div>`;
    return;
  }
  const n = NODE_INDEX[nextId];
  el.innerHTML = `<div class="ns-inner"><span class="ns-emoji" aria-hidden="true">🎯</span><div><strong>Sledeći korak: ${escapeHtml(n.title)}</strong><small>${escapeHtml(GameKit.goalGradientLine(doneCount(), TOTAL_NODES))}</small></div><button class="btn primary sm" data-lesson="${nextId}">Nastavi →</button></div>`;
}
function nextLessonTeaser(currentId) {
  const idx = GRAPH_NODES.findIndex(n => n.id === currentId);
  const after = GRAPH_NODES.slice(idx + 1).find(n => !nodeEntry(n.id).done) || GRAPH_NODES.find(n => n.id !== currentId && !nodeEntry(n.id).done);
  if (!after) return `<div class="next-card next-final"><span class="nc-emoji" aria-hidden="true">🎓</span><div><strong>Stigao si do kraja mape!</strong><small>Sve lekcije su iza tebe — proveri se završnim ispitom.</small></div><button class="btn primary sm" data-quiz="__final__">Završni ispit →</button></div>`;
  return `<div class="next-card"><span class="nc-emoji" aria-hidden="true">🔮</span><div><strong>Šta je sledeće?</strong><small>„${escapeHtml(NODE_INDEX[after.id].title)}“ — ${escapeHtml(NODE_INDEX[after.id].short || '')}</small></div><button class="btn primary sm" data-lesson="${after.id}">Otvori →</button></div>`;
}
function renderProgressGame() {
  const lm = document.getElementById('levelMeter');
  if (lm) lm.innerHTML = GameKit.levelMeterHtml(STATE.xp || 0);
  const sb = document.getElementById('streakBig');
  if (sb) {
    const flame = (STATE.streak && STATE.streak.count) || 0;
    sb.innerHTML = `<span class="streak-flame" aria-hidden="true">🔥</span><span class="streak-txt"><strong>${flame}</strong> ${flame === 1 ? 'dan' : 'dana'} zaredom<small>${escapeHtml(GameKit.streakHint(flame))}</small></span>`;
  }
  const rs = document.getElementById('gameStats');
  if (rs) rs.innerHTML = `<span>📖 Pročitano: <strong>${readCount()}/${TOTAL_NODES}</strong></span><span>💯 Savršenih: <strong>${STATE.perfectCount || 0}</strong></span><span>🔁 Pokušaja: <strong>${STATE.attemptCount || 0}</strong></span>`;
  const ag = document.getElementById('achievementsGrid');
  if (ag) ag.innerHTML = GameKit.achievementsGridHtml(STATE.achievements || []);
}


function nodeEntry(id) {
  return STATE.nodes[id] || { read: false, best: 0, attempts: 0, done: false };
}
function setNodeEntry(id, patch) {
  STATE.nodes[id] = Object.assign(nodeEntry(id), patch);
  saveState(STATE);
}
function nodeStatus(id) {
  const e = nodeEntry(id);
  if (e.done) return 'done';
  if (e.read || e.attempts > 0) return 'learning';
  return 'todo';
}
function doneCount() { return GRAPH_NODES.filter(n => nodeEntry(n.id).done).length; }

/* ---------- toast ---------- */
function toast(msg) {
  let t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(t._timer);
  t._timer = setTimeout(() => t.classList.remove('show'), 2600);
}

/* ---------- SVG: figure za Algoritme i strukture podataka ---------- */
const ASD_FIGURES = {
  stek: { svg: `<svg class="tree-svg" viewBox="0 0 220 190" role="img" aria-label="Stek sa vrednostima 8, 7, 6; vrh je 6">
    <text class="fig-note" x="12" y="16">Stek (vrh ↑)</text>
    <rect class="fig-box" x="56" y="32" width="110" height="36" rx="6"/><text class="fig-text" x="111" y="55">6</text>
    <rect class="fig-box" x="56" y="72" width="110" height="36" rx="6"/><text class="fig-text" x="111" y="95">7</text>
    <rect class="fig-box" x="56" y="112" width="110" height="36" rx="6"/><text class="fig-text" x="111" y="135">8</text>
    <path class="fig-arc" d="M180 130 L 208 130" marker-end="url(#figArrow)"/><text class="fig-note" x="172" y="160">push/pop ovde</text>
    <defs><marker id="figArrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#3d5350"/></marker></defs>
  </svg>`, caption: 'Stek: push(x) i pop() rade sa vrha — poslednji umetnut je prvi napolje.' },
  red: { svg: `<svg class="tree-svg" viewBox="0 0 330 130" role="img" aria-label="Red sa vrednostima 5, 8, 1, 2, 9">
    <text class="fig-note" x="8" y="18">dequeue → čelo</text><text class="fig-note" x="322" y="18" text-anchor="end">kraj ← enqueue</text>
    <rect class="fig-box" x="16" y="34" width="56" height="44"/><text class="fig-text" x="44" y="62">5</text>
    <rect class="fig-box" x="72" y="34" width="56" height="44"/><text class="fig-text" x="100" y="62">8</text>
    <rect class="fig-box" x="128" y="34" width="56" height="44"/><text class="fig-text" x="156" y="62">1</text>
    <rect class="fig-box" x="184" y="34" width="56" height="44"/><text class="fig-text" x="212" y="62">2</text>
    <rect class="fig-box" x="240" y="34" width="56" height="44"/><text class="fig-text" x="268" y="62">9</text>
    <path class="fig-arc" d="M8 96 L 4 96" marker-end="url(#figArrowR)"/><path class="fig-arc" d="M300 96 L 326 96" marker-end="url(#figArrowR)"/>
    <defs><marker id="figArrowR" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#3d5350"/></marker></defs>
  </svg>`, caption: 'Red: enqueue na kraj, dequeue sa čela — prvi umetnut prvi izlazi.' },
  deque: { svg: `<svg class="tree-svg" viewBox="0 0 330 140" role="img" aria-label="Deque b, e, b, a, c, d sa dvosmernim krajevima">
    <text class="fig-note" x="8" y="16">← oba kraja: push/pop</text><text class="fig-note" x="322" y="16" text-anchor="end">oba kraja →</text>
    <rect class="fig-box" x="16" y="34" width="46" height="42"/><text class="fig-text" x="39" y="61">b</text>
    <rect class="fig-box" x="62" y="34" width="46" height="42"/><text class="fig-text" x="85" y="61">e</text>
    <rect class="fig-box" x="108" y="34" width="46" height="42"/><text class="fig-text" x="131" y="61">b</text>
    <rect class="fig-box" x="154" y="34" width="46" height="42"/><text class="fig-text" x="177" y="61">a</text>
    <rect class="fig-box" x="200" y="34" width="46" height="42"/><text class="fig-text" x="223" y="61">c</text>
    <rect class="fig-box" x="246" y="34" width="46" height="42"/><text class="fig-text" x="269" y="61">d</text>
    <path class="fig-arc" d="M128 110 L 24 110" marker-end="url(#figArrowD)"/><path class="fig-arc" d="M204 110 L 308 110" marker-end="url(#figArrowD)"/>
    <defs><marker id="figArrowD" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#3d5350"/></marker></defs>
  </svg>`, caption: 'Deque: umetanje i brisanje na oba kraja u O(1) — osnova 0–1 BFS i sliding window algoritam.' },
  graf: { svg: `<svg class="tree-svg" viewBox="0 0 250 200" role="img" aria-label="Graf G sa čvorovima a, b, c, d i granama a-b, b-c, b-d, c-d">
    <line class="fig-edge" x1="48" y1="38" x2="196" y2="38"/><line class="fig-edge" x1="196" y1="38" x2="196" y2="160"/>
    <line class="fig-edge" x1="48" y1="160" x2="196" y2="160"/><line class="fig-edge" x1="196" y1="38" x2="48" y2="160"/>
    <circle class="fig-node" cx="48" cy="38" r="17"/><text class="fig-text" x="48" y="44">a</text>
    <circle class="fig-node" cx="196" cy="38" r="17"/><text class="fig-text" x="196" y="44">b</text>
    <circle class="fig-node" cx="48" cy="160" r="17"/><text class="fig-text" x="48" y="166">c</text>
    <circle class="fig-node" cx="196" cy="160" r="17"/><text class="fig-text" x="196" y="166">d</text>
  </svg>`, caption: 'G = (V, E) sa V = {a, b, c, d} i E = {ab, bc, bd, cd} — |V| = 4, |E| = 4.' },
  usmereni: { svg: `<svg class="tree-svg" viewBox="0 0 300 215" role="img" aria-label="Usmereni graf: 1→2, 1→3, 2→3, 3→4, 4→2, 4→5, 5→5">
    <defs><marker id="figArrowU" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#3d5350"/></marker></defs>
    <line class="fig-edge" x1="150" y1="26" x2="70" y2="76" marker-end="url(#figArrowU)"/>
    <line class="fig-edge" x1="150" y1="26" x2="232" y2="76" marker-end="url(#figArrowU)"/>
    <line class="fig-edge" x1="240" y1="80" x2="66" y2="80" marker-end="url(#figArrowU)"/>
    <line class="fig-edge" x1="66" y1="88" x2="150" y2="140" marker-end="url(#figArrowU)"/>
    <line class="fig-edge" x1="158" y1="136" x2="232" y2="82" marker-end="url(#figArrowU)"/>
    <line class="fig-edge" x1="164" y1="152" x2="246" y2="182" marker-end="url(#figArrowU)"/>
    <path class="fig-edge" d="M268 190 a14 14 0 1 1 2 -16" marker-end="url(#figArrowU)"/>
    <circle class="fig-node" cx="150" cy="22" r="15"/><text class="fig-text" x="150" y="27">1</text>
    <circle class="fig-node" cx="244" cy="80" r="15"/><text class="fig-text" x="244" y="85">2</text>
    <circle class="fig-node" cx="58" cy="80" r="15"/><text class="fig-text" x="58" y="85">3</text>
    <circle class="fig-node" cx="150" cy="146" r="15"/><text class="fig-text" x="150" y="151">4</text>
    <circle class="fig-node" cx="258" cy="190" r="15"/><text class="fig-text" x="258" y="195">5</text>
  </svg>`, caption: 'Usmereni graf E = {(1,2),(1,3),(2,3),(3,4),(4,2),(4,5),(5,5)} — ciklus 2→3→4→2, petlja na 5.' },
  rekurzija: { svg: `<svg class="tree-svg" viewBox="0 0 330 210" role="img" aria-label="Stablo poziva za T(n) = 2T(n/2) + n">
    <line class="fig-edge" x1="165" y1="26" x2="90" y2="82"/><line class="fig-edge" x1="165" y1="26" x2="240" y2="82"/>
    <line class="fig-edge" x1="90" y1="82" x2="52" y2="140"/><line class="fig-edge" x1="90" y1="82" x2="128" y2="140"/>
    <line class="fig-edge" x1="240" y1="82" x2="202" y2="140"/><line class="fig-edge" x1="240" y1="82" x2="278" y2="140"/>
    <rect class="fig-box hot" x="118" y="6" width="94" height="34" rx="6"/><text class="fig-text" x="165" y="28">T(n): n</text>
    <rect class="fig-box" x="48" y="62" width="86" height="34" rx="6"/><text class="fig-text" x="91" y="84">T(n/2)</text>
    <rect class="fig-box" x="198" y="62" width="86" height="34" rx="6"/><text class="fig-text" x="241" y="84">T(n/2)</text>
    <rect class="fig-box dim" x="14" y="120" width="80" height="34" rx="6"/><text class="fig-text" x="54" y="142">T(n/4)</text>
    <rect class="fig-box dim" x="98" y="120" width="80" height="34" rx="6"/><text class="fig-text" x="138" y="142">T(n/4)</text>
    <rect class="fig-box dim" x="180" y="120" width="80" height="34" rx="6"/><text class="fig-text" x="220" y="142">T(n/4)</text>
    <rect class="fig-box dim" x="262" y="120" width="60" height="34" rx="6"/><text class="fig-text" x="292" y="142">…</text>
    <text class="fig-note" x="165" y="185" text-anchor="middle">svaki nivo: n posla · log₂ n + 1 nivoa</text>
  </svg>`, caption: 'Stablo poziva za T(n) = 2T(n/2) + n — n posla na svakom od log₂ n + 1 nivoa → Θ(n log n).' },
  'stablo-poziva': { svg: `<svg class="tree-svg" viewBox="0 0 340 225" role="img" aria-label="Opšte stablo a-toj graničenja">
    <text class="fig-note" x="8" y="18">nivo i: a^i čvorova · veličina n/b^i</text>
    <line class="fig-edge" x1="170" y1="30" x2="70" y2="84"/><line class="fig-edge" x1="170" y1="30" x2="270" y2="84"/>
    <line class="fig-edge" x1="170" y1="30" x2="170" y2="84"/>
    <line class="fig-edge" x1="70" y1="84" x2="34" y2="140"/><line class="fig-edge" x1="70" y1="84" x2="106" y2="140"/><line class="fig-edge" x1="70" y1="84" x2="70" y2="140"/>
    <line class="fig-edge" x1="270" y1="84" x2="234" y2="140"/><line class="fig-edge" x1="270" y1="84" x2="306" y2="140"/><line class="fig-edge" x1="270" y1="84" x2="270" y2="140"/>
    <rect class="fig-box hot" x="120" y="8" width="100" height="30" rx="6"/><text class="fig-text" x="170" y="28">f(n)</text>
    <rect class="fig-box" x="30" y="62" width="80" height="30" rx="6"/><text class="fig-text" x="70" y="82">f(n/b)</text>
    <rect class="fig-box" x="130" y="62" width="80" height="30" rx="6"/><text class="fig-text" x="170" y="82">f(n/b)</text>
    <rect class="fig-box" x="230" y="62" width="80" height="30" rx="6"/><text class="fig-text" x="270" y="82">f(n/b)</text>
    <rect class="fig-box dim" x="2" y="118" width="64" height="28" rx="6"/><text class="fig-text" x="34" y="137">f(n/b²)</text>
    <rect class="fig-box dim" x="74" y="118" width="64" height="28" rx="6"/><text class="fig-text" x="106" y="137">f(n/b²)</text>
    <rect class="fig-box dim" x="140" y="118" width="64" height="28" rx="6"/><text class="fig-text" x="172" y="137">f(n/b²)</text>
    <text class="fig-note" x="170" y="180" text-anchor="middle">a^i čvorova na nivou i · visina = log_b n</text>
    <text class="fig-note" x="170" y="200" text-anchor="middle">ukupno = Θ(n^(log_b a)) — rad lišća</text>
  </svg>`, caption: 'Opšte stablo za T(n) = a·T(n/b) + f(n) — a^i čvorova po nivou; visina log_b n.' },
};

function figureSVG(name) { return (ASD_FIGURES[name] && ASD_FIGURES[name].svg) || ''; }
function figureCaption(name) { return (ASD_FIGURES[name] && ASD_FIGURES[name].caption) || ''; }


/* ---------- render: header progress ---------- */
function renderHeaderProgress() {
  const el = document.getElementById('headerProgress');
  if (el) el.innerHTML = `<span class="hp-bar"><span class="hp-fill" style="width:${(doneCount() / TOTAL_NODES) * 100}%"></span></span><span class="hp-text">${doneCount()}/${TOTAL_NODES}</span>`;
}

/* ---------- render: mapa znanja ---------- */
let mapTransform = { x: 0, y: 0, k: 1 };
let selectedNode = null;
let justCompletedId = null;

function nodeFill(status) {
  return status === 'done' ? 'var(--ok)' : status === 'learning' ? 'var(--warn)' : 'var(--todo)';
}
function buildMap() {
  const svg = document.getElementById('mapSvg');
  const W = 1411, H = 742;
  const defs = `<defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" class="arrow-head"/></marker>
    <radialGradient id="gTodo" cx="35%" cy="30%" r="85%"><stop offset="0%" stop-color="#fffef8"/><stop offset="100%" stop-color="#ece5d2"/></radialGradient>
    <radialGradient id="gLearn" cx="35%" cy="30%" r="85%"><stop offset="0%" stop-color="#fff3d6"/><stop offset="100%" stop-color="#f3d287"/></radialGradient>
    <radialGradient id="gDone" cx="35%" cy="30%" r="85%"><stop offset="0%" stop-color="#eef7ef"/><stop offset="100%" stop-color="#b9dcc9"/></radialGradient>
    <pattern id="dots" width="27" height="27" patternUnits="userSpaceOnUse"><circle cx="2.2" cy="2.2" r="1.9" class="dot"/></pattern>
  </defs>`;
  const edges = GRAPH_EDGES.map(([a, b]) => {
    const A = NODE_INDEX[a], B = NODE_INDEX[b];
    const x1 = A.x, y1 = A.y + 31, x2 = B.x, y2 = B.y - 31;
    const dx = x2 - x1, dy = y2 - y1;
    let c1x, c1y, c2x, c2y;
    if (Math.abs(dx) >= Math.abs(dy)) { c1x = x1 + dx * 0.35; c1y = y1 + dy * 0.1; c2x = x2 - dx * 0.35; c2y = y2 - dy * 0.1; }
    else { c1x = x1 + dx * 0.15; c1y = y1 + dy * 0.45; c2x = x2 - dx * 0.15; c2y = y2 - dy * 0.45; }
    return `<path class="edge" d="M ${x1} ${y1} C ${c1x} ${c1y}, ${c2x} ${c2y}, ${x2} ${y2}" marker-end="url(#arrow)" data-edge="${a}|${b}"/>`;
  }).join('');
  const nodes = GRAPH_NODES.map(n => {
    const st = nodeStatus(n.id);
    const words = n.title.split(' ');
    let lines = [], cur = '';
    for (const w of words) {
      if ((cur + ' ' + w).trim().length <= 26) cur = (cur + ' ' + w).trim();
      else { lines.push(cur); cur = w; }
    }
    lines.push(cur);
    const text = lines.map((l, i) => `<tspan x="0" dy="${i === 0 ? 0 : 15}">${escapeHtml(l)}</tspan>`).join('');
    const offY = lines.length > 1 ? -7 : 2;
    return `<g class="map-node st-${st}" data-id="${n.id}" transform="translate(${n.x}, ${n.y})" tabindex="0" role="button" aria-label="${escapeHtml(n.title)}">
      <rect x="-105" y="-31" width="210" height="62" rx="14"></rect>
      <circle class="num-badge" cx="-105" cy="-31" r="15"><text y="4.5" text-anchor="middle">${n.num}</text></circle>
      <text class="node-title" y="${offY}" text-anchor="middle">${text}</text>
      <circle class="status-dot" cx="92" cy="-18" r="6.2"/>
      <path class="status-check" d="M 89.5 -17.9 L 91.3 -16.2 L 95 -21.2"/>
    </g>`;
  }).join('');
  svg.innerHTML = `${defs}<rect class="map-bg" width="${W}" height="${H}" fill="url(#dots)"/><g id="mapWorld">${edges}${nodes}</g>`;
  svg.querySelectorAll('.map-node').forEach(g => {
    const open = () => selectNode(g.dataset.id);
    g.addEventListener('click', open);
    g.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); } });
  });
  if (justCompletedId) {
    const g = svg.querySelector(`.map-node[data-id="${justCompletedId}"]`);
    if (g) g.classList.add('just-completed');
    justCompletedId = null;
  }
  applyMapTransform();
}
function applyMapTransform() {
  const world = document.getElementById('mapWorld');
  if (world) world.setAttribute('transform', `translate(${mapTransform.x}, ${mapTransform.y}) scale(${mapTransform.k})`);
  document.querySelectorAll('.map-node').forEach(g => {
    const st = nodeStatus(g.dataset.id);
    g.classList.remove('st-todo', 'st-learning', 'st-done');
    g.classList.add('st-' + st);
  });
}
function setupMapPanZoom() {
  const svg = document.getElementById('mapSvg');
  let dragging = false, sx = 0, sy = 0, ox = 0, oy = 0;
  const toLocal = (e) => { const pt = svg.createSVGPoint(); pt.x = e.clientX; pt.y = e.clientY; return pt.matrixTransform(svg.getScreenCTM().inverse()); };
  svg.addEventListener('pointerdown', e => { dragging = true; const p = toLocal(e); sx = p.x; sy = p.y; ox = mapTransform.x; oy = mapTransform.y; svg.setPointerCapture(e.pointerId); svg.classList.add('dragging'); });
  svg.addEventListener('pointermove', e => { if (!dragging) return; const p = toLocal(e); mapTransform.x = ox + (p.x - sx); mapTransform.y = oy + (p.y - sy); applyMapTransform(); });
  const stop = () => { dragging = false; svg.classList.remove('dragging'); };
  svg.addEventListener('pointerup', stop); svg.addEventListener('pointercancel', stop); svg.addEventListener('pointerleave', stop);
  svg.addEventListener('wheel', e => {
    e.preventDefault();
    const p = toLocal(e);
    const factor = e.deltaY < 0 ? 1.12 : 1 / 1.12;
    const k2 = Math.min(2.4, Math.max(0.45, mapTransform.k * factor));
    mapTransform.x = p.x - (p.x - mapTransform.x) * (k2 / mapTransform.k);
    mapTransform.y = p.y - (p.y - mapTransform.y) * (k2 / mapTransform.k);
    mapTransform.k = k2;
    applyMapTransform();
  }, { passive: false });
  document.getElementById('zoomIn').addEventListener('click', () => { mapTransform.k = Math.min(2.4, mapTransform.k * 1.25); applyMapTransform(); });
  document.getElementById('zoomOut').addEventListener('click', () => { mapTransform.k = Math.max(0.45, mapTransform.k / 1.25); applyMapTransform(); });
  document.getElementById('zoomReset').addEventListener('click', () => { mapTransform = { x: 0, y: 0, k: 1 }; applyMapTransform(); });
}
function highlightEdges(id) {
  document.querySelectorAll('.edge').forEach(p => {
    const [a, b] = p.dataset.edge.split('|');
    p.classList.toggle('hot', !!id && (a === id || b === id));
    p.classList.toggle('dim', !!id && !(a === id || b === id));
  });
  document.querySelectorAll('.map-node').forEach(g => g.classList.toggle('dim', !!id && g.dataset.id !== id && !PREREQS[g.dataset.id]?.includes(id) && !FOLLOWS[id]?.includes(g.dataset.id)));
}
function selectNode(id) {
  selectedNode = id;
  const n = NODE_INDEX[id];
  const st = nodeStatus(id);
  const stLabel = { todo: 'Nije početo', learning: 'U učenju', done: 'Savladano' }[st];
  const prereqs = (PREREQS[id] || []).map(p => `<button class="chip" data-goto="${p}">${NODE_INDEX[p].num}. ${escapeHtml(NODE_INDEX[p].title)}</button>`).join('') || '<span class="muted">nema</span>';
  const follows = (FOLLOWS[id] || []).map(p => `<button class="chip" data-goto="${p}">${NODE_INDEX[p].num}. ${escapeHtml(NODE_INDEX[p].title)}</button>`).join('') || '<span class="muted">nema</span>';
  const best = nodeEntry(id).best;
  document.getElementById('nodePanel').innerHTML = `
    <div class="panel-head"><span class="panel-tag tag-${st}">${stLabel}</span><span class="panel-num">Korak ${n.num}/${TOTAL_NODES} · ${escapeHtml(n.tag)}</span></div>
    <h3>${escapeHtml(n.title)}</h3>
    <p class="panel-short">${escapeHtml(n.short)}</p>
    <ul class="panel-points">${n.points.map(p => `<li>${escapeHtml(p)}</li>`).join('')}</ul>
    <div class="panel-rel"><span>Preduslovi</span><div class="chip-row">${prereqs}</div></div>
    <div class="panel-rel"><span>Gde dalje</span><div class="chip-row">${follows}</div></div>
    ${best > 0 ? `<div class="panel-best">Najbolji rezultat kviza: <strong>${best}%</strong></div>` : ''}
    <div class="panel-actions"><button class="btn primary" data-lesson="${id}">Otvori lekciju</button><button class="btn ghost" data-quiz="${id}">Kviz</button></div>`;
  highlightEdges(id);
}

/* ---------- lekcije ---------- */
function renderLessonsList() {
  const wrap = document.getElementById('lessonGrid');
  wrap.innerHTML = LESSON_ORDER.map(id => {
    const n = NODE_INDEX[id], l = LESSON_INDEX[id];
    const st = nodeStatus(id);
    const mins = l.minutes;
    return `<button class="lesson-card" data-lesson="${id}">
      <div class="lc-top"><span class="lc-num">${String(n.num).padStart(2, '0')}</span><span class="lc-state st-dot-${st}"></span></div>
      <h3>${escapeHtml(n.title)}</h3>
      <p>${escapeHtml(n.short)}</p>
      <div class="lc-foot"><span>${escapeHtml(n.tag)}</span><span>≈ ${mins} min</span></div>
    </button>`;
  }).join('');
}
function renderLesson(id) {
  const l = LESSON_INDEX[id]; if (!l) { location.hash = '#/lekcije'; return; }
  const n = NODE_INDEX[id];
  const html = l.html.replace(/%FIG:([\w-]+)%/g, (_, m) => `<figure class="tree-fig">${figureSVG(m)}<figcaption>${escapeHtml(figureCaption(m))}</figcaption></figure>`);
  const st = nodeStatus(id);
  document.getElementById('lessonView').innerHTML = `
    <div class="lesson-crumbs"><a href="#/lekcije">Lekcije</a><span>›</span><span>Korak ${n.num}/${TOTAL_NODES}: ${escapeHtml(n.title)}</span></div>
    <article class="lesson">
      <header><span class="lesson-tag">${escapeHtml(n.tag)} · ≈ ${l.minutes} min</span><h1>${escapeHtml(l.title)}</h1></header>
      ${html}
      <footer class="lesson-foot">
        <button class="btn primary" id="markReadBtn">${nodeEntry(id).read ? '✓ Označeno kao pročitano' : 'Označi kao pročitano'}</button>
        <button class="btn ghost" data-quiz="${id}">Proveri se kvizom →</button>
      </footer>
      ${nextLessonTeaser(id)}
    </article>`;
  document.getElementById('markReadBtn').addEventListener('click', (e) => {
    const wasRead = nodeEntry(id).read;
    setNodeEntry(id, { read: true });
    document.getElementById('markReadBtn').textContent = '✓ Označeno kao pročitano';
    if (!wasRead) {
      noteActivity();
      grantXP(10, e.target);
      toast('+10 XP ✦ — lekcija pročitana');
    } else {
      toast('Lekcija označena kao pročitana');
    }
    renderHeaderProgress();
    renderLessonsList();
  });
}

/* ---------- kvizovi ---------- */
function renderQuizList() {
  const wrap = document.getElementById('quizGrid');
  const cards = GRAPH_NODES.map(n => {
    const e = nodeEntry(n.id);
    const qs = QUIZZES[n.id].questions.length;
    const best = e.best ? `${e.best}%` : '—';
    const st = e.done ? 'done' : e.attempts ? 'learning' : 'todo';
    return `<button class="quiz-card" data-quiz="${n.id}">
      <div class="qc-num">${String(n.num).padStart(2, '0')}</div>
      <div class="qc-body"><h3>${escapeHtml(n.title)}</h3><p>${qs} pitanja</p></div>
      <div class="qc-side"><span class="qc-best st-dot-${st}">${best}</span><span class="qc-label">najbolje</span></div>
    </button>`;
  }).join('');
  const finalBest = STATE.final ? `${STATE.final.best}%` : '—';
  const finalCard = `<button class="quiz-card final-card" data-quiz="__final__">
      <div class="qc-num">★</div>
      <div class="qc-body"><h3>Završni ispit</h3><p>${FINAL_EXAM.questions.length} pitanja iz celog gradiva</p></div>
      <div class="qc-side"><span class="qc-best">${finalBest}</span><span class="qc-label">${STATE.final ? 'najbolje' : 'nije rađeno'}</span></div>
    </button>`;
  wrap.innerHTML = cards + finalCard;
}

let RUN = null;
function startQuiz(id) {
  const source = id === '__final__' ? FINAL_EXAM : QUIZZES[id];
  RUN = { id, source, index: 0, picked: [], answered: false, combo: 0 };
  document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
  document.getElementById('view-kviz').classList.add('active');
  renderQuestion();
  window.scrollTo(0, 0);
}
function renderQuestion() {
  const quiz = document.getElementById('quizRunner');
  const q = RUN.source.questions[RUN.index];
  const total = RUN.source.questions.length;
  const dots = RUN.source.questions.map((_, i) => {
    const p = RUN.picked[i];
    return `<span class="qdot ${p == null ? '' : p === RUN.source.questions[i].answer ? 'ok' : 'bad'} ${i === RUN.index ? 'cur' : ''}"></span>`;
  }).join('');
  quiz.innerHTML = `
    <div class="quiz-top"><span class="quiz-title">${escapeHtml(RUN.source.title || 'Završni ispit')}</span><span class="quiz-count">Pitanje ${RUN.index + 1}/${total}</span></div>
    <div class="qdots">${dots}</div>
    <h2 class="q-text">${escapeHtml(q.q)}</h2>
    <div class="q-options">${q.options.map((o, i) => `<button class="q-option" data-i="${i}"><span class="q-key">${i + 1}</span><span>${escapeHtml(o)}</span></button>`).join('')}</div>
    <div class="q-feedback" id="qFeedback" hidden></div>
    <div class="quiz-nav"><button class="btn ghost" id="quizAbort">✕ Prekini</button><button class="btn primary" id="quizNext" disabled>${RUN.index + 1 === total ? 'Završi' : 'Dalje →'}</button></div>`;
  quiz.querySelectorAll('.q-option').forEach(btn => btn.addEventListener('click', () => answerQuestion(Number(btn.dataset.i))));
  document.getElementById('quizNext').addEventListener('click', nextQuestion);
  document.getElementById('quizAbort').addEventListener('click', () => { location.hash = RUN.id === '__final__' ? '#/kvizovi' : '#/kvizovi'; });
}
function answerQuestion(i) {
  if (RUN.answered) return;
  RUN.answered = true;
  RUN.picked[RUN.index] = i;
  const q = RUN.source.questions[RUN.index];
  const ok = i === q.answer;
  document.querySelectorAll('.q-option').forEach(btn => {
    const bi = Number(btn.dataset.i);
    btn.disabled = true;
    if (bi === q.answer) btn.classList.add('correct');
    else if (bi === i) btn.classList.add('wrong');
  });
  if (ok) RUN.combo = (RUN.combo || 0) + 1; else RUN.combo = 0;
  const fb = document.getElementById('qFeedback');
  fb.hidden = false;
  fb.className = 'q-feedback ' + (ok ? 'ok' : 'bad');
  fb.innerHTML = `<strong>${ok ? GameKit.praise(RUN.combo) : 'Nije tačno.'}</strong> ${escapeHtml(q.explain)}`;
  document.getElementById('quizNext').disabled = false;
  quiz_scoreUpdate();
}
function quiz_scoreUpdate() {}
function nextQuestion() {
  const total = RUN.source.questions.length;
  RUN.index++;
  RUN.answered = false;
  if (RUN.index >= total) return finishQuiz();
  renderQuestion();
}
function finishQuiz() {
  const total = RUN.source.questions.length;
  const correct = RUN.source.questions.filter((q, i) => RUN.picked[i] === q.answer).length;
  const pct = Math.round((correct / total) * 100);
  const passed = pct / 100 >= PASS_RATIO;
  let review = RUN.source.questions.map((q, i) => {
    const picked = RUN.picked[i];
    const ok = picked === q.answer;
    return `<li class="${ok ? 'ok' : 'bad'}"><span class="rev-mark">${ok ? '✓' : '✗'}</span><div><p>${escapeHtml(q.q)}</p><p class="rev-ans">${picked == null ? 'Bez odgovora' : 'Tvoj odgovor: ' + escapeHtml(q.options[picked])} · Tačno: ${escapeHtml(q.options[q.answer])}</p></div></li>`;
  }).join('');
  let xpGain = 0;
  if (RUN.id === '__final__') {
    const hadPass = !!(STATE.final && STATE.final.passed);
    const best = Math.max(pct, STATE.final ? STATE.final.best : 0);
    STATE.final = { attempts: (STATE.final?.attempts || 0) + 1, best, passed: passed || hadPass };
    if (passed) xpGain = hadPass ? 15 : 50;
  } else {
    const prev = nodeEntry(RUN.id);
    setNodeEntry(RUN.id, { attempts: prev.attempts + 1, best: Math.max(prev.best, pct), done: prev.done || passed });
    if (passed) xpGain = prev.done ? 10 : 25;
    if (passed && !prev.done) justCompletedId = RUN.id;
  }
  if (pct === 100) { STATE.perfectCount = (STATE.perfectCount || 0) + 1; xpGain += 10; }
  STATE.attemptCount = (STATE.attemptCount || 0) + 1;
  noteActivity();
  if (xpGain > 0) STATE.xp = (STATE.xp || 0) + xpGain;
  saveState(STATE);
  buildMap();
  renderHeaderProgress(); renderQuizList(); renderLessonsList(); renderGameHud();
  const quiz = document.getElementById('quizRunner');
  quiz.innerHTML = `
    <div class="result ${passed ? 'pass' : 'fail'}">
      <div class="result-ring">${ringSVG(pct, passed)}</div>
      <h2>${passed ? (pct === 100 ? 'Savršeno! 🏆' : 'Odlično — savladano! 🎉') : 'Skoro! Pregledaj i pokušaj opet.'}</h2>
      <p class="result-sub">${correct} od ${total} tačnih · ${pct}% · granica prolaznosti ${Math.round(PASS_RATIO * 100)}%</p>
      ${passed
        ? `<div class="result-reward"><span class="rr-xp">+${xpGain} XP ✦</span><span class="rr-goal">${escapeHtml(GameKit.goalGradientLine(doneCount(), TOTAL_NODES))}</span></div>`
        : `<p class="result-encourage">Poraz je samo podatak — crvena polja ispod pokazuju gde treba da se vratiš. 💡</p>`}
      <div class="result-actions">
        ${!passed && RUN.id !== '__final__' ? `<a class="btn primary" href="#/lekcija/${RUN.id}">← Pročitaj lekciju</a>` : ''}
        <button class="btn ${passed ? 'primary' : 'ghost'}" id="retryBtn">↻ Ponovi</button>
        <a class="btn ghost" href="#/kvizovi">Svi kvizovi</a>
        <a class="btn ghost" href="#/mapa">Mapa znanja</a>
      </div>
      <ol class="review">${review}</ol>
    </div>`;
  document.getElementById('retryBtn').addEventListener('click', () => startQuiz(RUN.id));
  if (passed) GameKit.confettiBurst(RUN.id === '__final__' || doneCount() === TOTAL_NODES ? 2 : 1);
  checkAchievements();
}

/* ---------- prsten rezultata/napretka ---------- */
function ringSVG(pct, good, size, stroke) {
  size = size || 148; stroke = stroke || 12;
  const r = (size - stroke) / 2, c = 2 * Math.PI * r;
  const off = c * (1 - pct / 100);
  return `<svg viewBox="0 0 ${size} ${size}" class="ring"><circle class="ring-bg" cx="${size / 2}" cy="${size / 2}" r="${r}" stroke-width="${stroke}"/><circle class="ring-fg ${good ? 'good' : 'warn'}" cx="${size / 2}" cy="${size / 2}" r="${r}" stroke-width="${stroke}" stroke-dasharray="${c}" stroke-dashoffset="${off}" transform="rotate(-90 ${size / 2} ${size / 2})"/><text x="50%" y="47%" class="ring-pct" text-anchor="middle">${pct}%</text><text x="50%" y="62%" class="ring-sub" text-anchor="middle">${good ? 'savladano' : 'učenje'}</text></svg>`;
}

/* ---------- napredak ---------- */
function renderProgress() {
  const done = doneCount(), pct = Math.round((done / TOTAL_NODES) * 100);
  document.getElementById('overallRing').innerHTML = ringSVG(pct, done === TOTAL_NODES, 190, 14);
  document.getElementById('overallStats').innerHTML = `<strong>${done}</strong> od ${TOTAL_NODES} tema savladano` + (STATE.final ? ` · završni ispit: najbolje <strong>${STATE.final.best}%</strong>` : ' · završni ispit još nije rađen');
  document.getElementById('progressRows').innerHTML = GRAPH_NODES.map(n => {
    const e = nodeEntry(n.id);
    const cls = e.done ? 'done' : (e.read || e.attempts) ? 'learning' : 'todo';
    const pctBest = e.best || 0;
    return `<div class="prow" data-quiz="${n.id}" role="button" tabindex="0" aria-label="Kviz: ${escapeHtml(n.title)}">
      <span class="prow-num">${String(n.num).padStart(2, '0')}</span>
      <span class="prow-title">${escapeHtml(n.title)}</span>
      <span class="prow-bar"><span class="prow-fill ${cls}" style="width:${Math.max(pctBest, e.done ? 100 : e.read ? 12 : 0)}%"></span></span>
      <span class="prow-state ${cls}">${e.done ? '✓' : pctBest ? pctBest + '%' : e.read ? 'čitano' : '—'}</span>
    </div>`;
  }).join('');
  renderProgressGame();
}

/* ---------- utils ---------- */
function escapeHtml(s) { return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])); }

/* ---------- router ---------- */
const ROUTES = ['mapa', 'lekcije', 'kvizovi', 'napredak'];
function showView(name) {
  document.querySelectorAll('.view').forEach(v => v.classList.toggle('active', v.id === 'view-' + name));
  document.querySelectorAll('.nav-link').forEach(a => a.classList.toggle('active', a.dataset.view === name));
}
function route() {
  const hash = location.hash || '#/mapa';
  const parts = hash.replace(/^#\/?/, '').split('/');
  const page = parts[0] || 'mapa';
  const arg = parts[1];
  if (page === 'mapa') { showView('mapa'); requestAnimationFrame(() => applyMapTransform()); }
  else if (page === 'lekcije') { showView('lekcije'); renderLessonsList(); }
  else if (page === 'lekcija' && arg && LESSON_INDEX[arg]) { showView('lekcija'); renderLesson(arg); }
  else if (page === 'kvizovi') { showView('kvizovi'); renderQuizList(); }
  else if (page === 'kviz' && arg) { startQuiz(arg); return; }
  else if (page === 'napredak') { showView('napredak'); renderProgress(); }
  else { location.hash = '#/mapa'; return; }
  if (!['kviz'].includes(page)) window.scrollTo(0, 0);
}

/* ---------- događaji + init ---------- */
function init() {
  buildMap();
  setupMapPanZoom();
  renderHeaderProgress();
  renderGameHud();
  // delegirani klik-akcije
  document.addEventListener('click', e => {
    const lesson = e.target.closest('[data-lesson]');
    if (lesson) { location.hash = '#/lekcija/' + lesson.dataset.lesson; return; }
    const quiz = e.target.closest('[data-quiz]');
    if (quiz) { location.hash = '#/kviz/' + quiz.dataset.quiz; return; }
    const goto = e.target.closest('[data-goto]');
    if (goto) { selectNode(goto.dataset.goto); return; }
    const prow = e.target.closest('.prow[data-quiz]');
    if (prow) { location.hash = '#/kviz/' + prow.dataset.quiz; }
  });
  // tastatura za kviz
  document.addEventListener('keydown', e => {
    if (!document.getElementById('view-kviz').classList.contains('active') || !RUN) return;
    if (e.key >= '1' && e.key <= '4' && !RUN.answered) {
      const btn = document.querySelector(`.q-option[data-i="${Number(e.key) - 1}"]`);
      if (btn) btn.click();
    } else if (e.key === 'Enter' && RUN.answered) {
      document.getElementById('quizNext')?.click();
    } else if (e.key === 'Escape') {
      location.hash = '#/kvizovi';
    }
  });
  document.getElementById('resetProgress').addEventListener('click', () => {
    if (confirm('Obrisati sav napredak (pročitane lekcije, rezultati kvizova i ispit)?')) {
      STATE = freshState();
      saveState(STATE);
      renderHeaderProgress(); renderLessonsList(); renderQuizList(); renderProgress(); buildMap(); renderGameHud();
      toast('Napredak je obrisan');
    }
  });
  window.addEventListener('hashchange', route);
  route();
}
document.addEventListener('DOMContentLoaded', init);
