/* Stabla C# — interaktivna mapa znanja i kvizovi */
'use strict';

const LS_KEY = 'stabla-csharp-progress-v1';
const PASS_RATIO = 0.7;

const NODE_INDEX = Object.fromEntries(GRAPH_NODES.map(n => [n.id, n]));
const LESSON_ORDER = GRAPH_NODES.map(n => n.id);
const TOTAL_NODES = GRAPH_NODES.length;

/* ---------- čuvanje stanja ---------- */
function loadState() {
  try { return JSON.parse(localStorage.getItem(LS_KEY)) || { nodes: {}, final: null }; }
  catch { return { nodes: {}, final: null }; }
}
function saveState(s) { try { localStorage.setItem(LS_KEY, JSON.stringify(s)); } catch { /* storage nedostupan — napredak vazi samo za ovu sesiju */ } }
let STATE = loadState();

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

/* ---------- SVG: dijagram primera stabla ---------- */
const TREE_POS = { '5': [150, 34], '9': [84, 108], '2': [216, 108], '4': [44, 184], '7': [124, 184] };
const TREE_EDGES = [['5', '9'], ['5', '2'], ['9', '4'], ['9', '7']];

function treeSVG(mode) {
  mode = mode || 'full';
  const dim = { full: [], subtree9: ['5', '2'], leaves: ['5', '9'], levels: [], path: ['2', '4'], rekurzija: [] }[mode] || [];
  const hot = { full: [], subtree9: ['9', '4', '7'], leaves: ['4', '7', '2'], levels: [], path: ['5', '9', '7'], rekurzija: ['5', '9', '2', '4', '7'] }[mode] || [];
  const counted = { '5': '1 + 3 + 1 = 5', '9': '1 + 1 + 1 = 3', '2': '1', '4': '1', '7': '1' };
  const node = (key) => {
    const [x, y] = TREE_POS[key];
    const isDim = dim.includes(key);
    const isHot = hot.includes(key);
    const cls = 'tnode' + (isDim ? ' dim' : '') + (isHot ? ' hot' : '');
    let badge = '';
    if (mode === 'rekurzija') badge = `<text class="count" x="${x + 24}" y="${y - 14}">${counted[key]}</text>`;
    return `<g class="${cls}"><circle cx="${x}" cy="${y}" r="19"/><text class="tval" x="${x}" y="${y + 6}">${key}</text>${badge}</g>`;
  };
  const edge = ([a, b]) => {
    const [x1, y1] = TREE_POS[a], [x2, y2] = TREE_POS[b];
    const hotEdge = hot.includes(a) && hot.includes(b) && mode === 'path';
    return `<line class="tedge${hotEdge ? ' hot' : ''}${(dim.includes(a) || dim.includes(b)) ? ' dim' : ''}" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"/>`;
  };
  let levelLines = '';
  if (mode === 'levels') {
    levelLines = [['Nivo 0', 34], ['Nivo 1', 108], ['Nivo 2', 184]]
      .map(([t, y]) => `<line class="level" x1="6" y1="${y + 30}" x2="294" y2="${y + 30}"/><text class="level-tag" x="292" y="${y + 25}" text-anchor="end">${t}</text>`).join('');
  }
  return `<svg class="tree-svg" viewBox="0 0 300 240" role="img" aria-label="Primer stabla: koren 5, deca 9 i 2; čvor 9 ima decu 4 i 7">${levelLines}${TREE_EDGES.map(edge).join('')}${Object.keys(TREE_POS).map(node).join('')}</svg>`;
}

/* ---------- render: header progress ---------- */
function renderHeaderProgress() {
  const el = document.getElementById('headerProgress');
  if (el) el.innerHTML = `<span class="hp-bar"><span class="hp-fill" style="width:${(doneCount() / TOTAL_NODES) * 100}%"></span></span><span class="hp-text">${doneCount()}/${TOTAL_NODES}</span>`;
}

/* ---------- render: mapa znanja ---------- */
let mapTransform = { x: 0, y: 0, k: 1 };
let selectedNode = null;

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
  const html = l.html.replace(/%TREE:(\w+)%/g, (_, m) => `<figure class="tree-fig">${treeSVG(m)}<figcaption>Primer stabla iz časa: koren 5, deca 9 i 2; čvor 9 ima decu 4 i 7.</figcaption></figure>`);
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
    </article>`;
  document.getElementById('markReadBtn').addEventListener('click', () => {
    setNodeEntry(id, { read: true });
    document.getElementById('markReadBtn').textContent = '✓ Označeno kao pročitano';
    toast('Lekcija označena kao pročitana');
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
  RUN = { id, source, index: 0, picked: [], answered: false };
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
  const fb = document.getElementById('qFeedback');
  fb.hidden = false;
  fb.className = 'q-feedback ' + (ok ? 'ok' : 'bad');
  fb.innerHTML = `<strong>${ok ? 'Tačno!' : 'Nije tačno.'}</strong> ${escapeHtml(q.explain)}`;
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
  if (RUN.id === '__final__') {
    const best = Math.max(pct, STATE.final ? STATE.final.best : 0);
    STATE.final = { attempts: (STATE.final?.attempts || 0) + 1, best, passed: passed || (STATE.final?.passed || false) };
    saveState(STATE);
  } else {
    const prev = nodeEntry(RUN.id);
    setNodeEntry(RUN.id, { attempts: prev.attempts + 1, best: Math.max(prev.best, pct), done: prev.done || passed });
  }
  renderHeaderProgress(); renderQuizList(); renderLessonsList();
  const quiz = document.getElementById('quizRunner');
  quiz.innerHTML = `
    <div class="result ${passed ? 'pass' : 'fail'}">
      <div class="result-ring">${ringSVG(pct, passed)}</div>
      <h2>${passed ? 'Odlično — savladano!' : 'Skoro! Pregledaj i pokušaj opet.'}</h2>
      <p class="result-sub">${correct} od ${total} tačnih · ${pct}% · granica prolaznosti ${Math.round(PASS_RATIO * 100)}%</p>
      <div class="result-actions">
        <button class="btn primary" id="retryBtn">↻ Ponovi</button>
        <a class="btn ghost" href="#/kvizovi">Svi kvizovi</a>
        <a class="btn ghost" href="#/mapa">Mapa znanja</a>
      </div>
      <ol class="review">${review}</ol>
    </div>`;
  document.getElementById('retryBtn').addEventListener('click', () => startQuiz(RUN.id));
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
      STATE = { nodes: {}, final: null };
      saveState(STATE);
      renderHeaderProgress(); renderLessonsList(); renderQuizList(); renderProgress(); buildMap();
      toast('Napredak je obrisan');
    }
  });
  window.addEventListener('hashchange', route);
  route();
}
document.addEventListener('DOMContentLoaded', init);
