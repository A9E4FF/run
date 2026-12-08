const $ = id => document.getElementById(id);
const api = (path, body) => fetch('/api/' + path, body ? {method: 'POST', body: JSON.stringify(body)} : {}).then(r => r.json());

let S = null;          // state of the running drill
let drills = [];       // summaries
let kind = '';
let flipped = false;
let sel = null;        // selected square
let pieceEls = new Map(); // square -> element
let busy = false;

// ---------- geometry ----------
// squares are numbered 1..50, row by row from the top, 5 per row; row 0 has its dark squares on odd columns
const rc = n => { const i = n - 1, r = Math.floor(i / 5); return [r, 2 * (i % 5) + (r % 2 === 0 ? 1 : 0)]; };
function place(el, n) {
  let [r, c] = rc(n);
  if (flipped) { r = 9 - r; c = 9 - c; }
  el.style.transform = `translate(${c * 100}%,${r * 100}%)`;
  el.style.left = el.style.top = 0;
}

function buildBoard() {
  const sq = $('squares'); sq.innerHTML = '';
  for (let n = 1; n <= 50; n++) {
    const d = document.createElement('div'); d.className = 'sq'; d.dataset.n = n;
    place(d, n); d.addEventListener('click', () => clickSquare(n)); sq.appendChild(d);
  }
  const co = $('coords'); co.innerHTML = '';
  for (let n = 1; n <= 50; n++) {
    const d = document.createElement('div'); d.className = 'coord'; d.textContent = n;
    const [r, c] = rc(n); let rr = flipped ? 9 - r : r, cc = flipped ? 9 - c : c;
    d.style.left = cc * 10 + '%'; d.style.top = rr * 10 + '%'; co.appendChild(d);
  }
}

const pieceUrl = p => `piece/wide_crown/${p.color === 'white' ? 'w' : 'b'}${p.role === 'king' ? 'K' : 'M'}.svg`;

function renderPieces(animate) {
  const layer = $('pieces');
  const want = new Map(S.pieces.map(p => [p.sq, p]));
  const next = new Map();
  // reuse the element of a moved piece so that it slides
  if (animate && S.last && pieceEls.has(S.last[0]) && want.has(S.last[1])) {
    next.set(S.last[1], pieceEls.get(S.last[0])); pieceEls.delete(S.last[0]);
  }
  for (const [sq, el] of pieceEls) {
    if (want.has(sq) && !next.has(sq)) { next.set(sq, el); } else { el.classList.add('gone'); setTimeout(() => el.remove(), 260); }
  }
  for (const [sq, p] of want) {
    let el = next.get(sq);
    if (!el) { el = document.createElement('div'); el.className = 'piece'; layer.appendChild(el); next.set(sq, el); place(el, sq); }
    el.style.backgroundImage = `url(${pieceUrl(p)})`;
    el.classList.remove('gone'); el.dataset.sq = sq;
    el.onclick = () => clickSquare(sq);
    el.innerHTML = p.streak ? `<span class="dots">${'●'.repeat(p.streak)}</span>` : '';
    place(el, sq);
  }
  pieceEls = next;
}

function paintSquares() {
  document.querySelectorAll('.sq').forEach(d => d.className = 'sq');
  const q = n => document.querySelector(`.sq[data-n="${n}"]`);
  if (S.last) { q(S.last[0]).classList.add('last'); q(S.last[1]).classList.add('last'); }
  if (S.feedback && S.feedback.kind === 'mistake') {
    const m = S.feedback.hub.split(/[-x]/); q(+m[0]).classList.add('bad'); q(+m[1]).classList.add('bad');
  }
  if (S.feedback && S.feedback.kind === 'hint') {
    const m = S.feedback.hub.split(/[-x]/); q(+m[0]).classList.add('hint'); q(+m[1]).classList.add('hint');
  }
  if (sel) {
    q(sel).classList.add('sel');
    S.legal.filter(m => m.from === sel).forEach(m => q(m.to).classList.add('dest'));
  }
  document.querySelectorAll('.piece').forEach(el => el.classList.toggle('sel', +el.dataset.sq === sel));
}

// ---------- interaction ----------
function clickSquare(n) {
  if (busy || !S || S.status !== 'playing' || S.turn !== S.user) return;
  hideChooser();
  const mine = S.pieces.find(p => p.sq === n && p.color === S.user);
  const options = sel ? S.legal.filter(m => m.from === sel && m.to === n) : [];
  if (options.length === 1) return doMove(options[0]);
  if (options.length > 1) return choose(options);
  if (mine && S.legal.some(m => m.from === n)) { sel = sel === n ? null : n; } else sel = null;
  paintSquares();
}

function choose(options) {
  const c = $('chooser'); c.hidden = false;
  c.innerHTML = '<h4>Which pieces do you take?</h4>';
  options.forEach(o => {
    const b = document.createElement('button');
    b.textContent = o.label.replace(/-|x/, 'x') + ' taking ' + o.caps.join(', ');
    b.onmouseenter = () => o.caps.forEach(s => document.querySelector(`.sq[data-n="${s}"]`).classList.add('cap'));
    b.onmouseleave = () => document.querySelectorAll('.sq.cap').forEach(d => d.classList.remove('cap'));
    b.onclick = () => { hideChooser(); doMove(o); };
    c.appendChild(b);
  });
}
const hideChooser = () => { $('chooser').hidden = true; };

async function doMove(m) {
  busy = true; sel = null;
  // show your own move at once
  const el = pieceEls.get(m.from);
  if (el) { pieceEls.delete(m.from); pieceEls.set(m.to, el); place(el, m.to); }
  m.caps.forEach(s => { const e = pieceEls.get(s); if (e) { e.classList.add('gone'); pieceEls.delete(s); } });
  const r = await api('move', {sid: S.sid, move: m.hub});
  busy = false;
  if (r.error) { alert(r.error); return; }
  const wasMistake = r.feedback && r.feedback.kind === 'mistake';
  S = r;
  if (wasMistake) { await refreshBoardNoAnim(); } else { render(true); }
  await refreshList();
}

async function refreshBoardNoAnim() {
  pieceEls.forEach(e => e.remove()); pieceEls = new Map(); render(false);
}

// ---------- rendering ----------
function render(animate) {
  renderPieces(animate);
  paintSquares();
  const d = S.drill;
  $('kindtag').className = 'kindtag ' + d.kind;
  $('kindtag').textContent = d.kind === 'convert' ? 'Convert the win' : 'Hold the position';
  $('title').textContent = `vs ${d.opponent}`;
  $('meta').innerHTML = `${d.date} · move ${d.move_number} · <a href="${d.link}" target="_blank" rel="noopener">game on Lidraughts</a><br>` +
    `You played ${d.you_played} (rún: ${d.engine_move}) · ${d.error_type}`;
  const m = $('msg'); m.textContent = S.message || '';
  m.className = 'msg' + (S.result === 'success' ? ' good' : S.result === 'fail' ? ' bad' : (S.feedback && S.feedback.kind === 'mistake' ? ' bad' : ''));
  $('plies-fill').style.width = Math.min(100, S.plies / S.cap * 100) + '%';
  $('plies-text').textContent = `${S.plies}/${S.cap} plies · ${S.mistakes} mistake${S.mistakes === 1 ? '' : 's'} · ${S.hints} hint${S.hints === 1 ? '' : 's'}`;
  // gauge
  const e = S.eval === null ? 0 : S.eval;
  const frac = 50 + 50 * Math.tanh(e / 3);
  $('gauge-fill').style.height = frac + '%';
  $('gauge-label').textContent = Math.abs(e) > 50 ? '#' : (e > 0 ? '+' : '') + e.toFixed(1);
  $('gauge').style.background = S.user === 'white' ? '#222' : '#f4f4f2';
  $('gauge-fill').style.background = S.user === 'white' ? '#f4f4f2' : '#222';
  // moves
  const mv = $('moves'); mv.innerHTML = '';
  let first = S.startWhite;
  const youFirst = S.user === (first ? 'white' : 'black');
  const cells = [];
  S.moves.forEach((t, i) => cells.push({t, you: (i % 2 === 0) === youFirst}));
  let no = 1;
  for (let i = 0; i < cells.length; i += 2) {
    const n = document.createElement('div'); n.className = 'n'; n.textContent = no++ + '.'; mv.appendChild(n);
    for (let j = i; j < i + 2; j++) {
      const c = document.createElement('div'); c.className = 'm';
      if (cells[j]) { c.textContent = cells[j].t; if (cells[j].you) c.classList.add('you'); if (j === cells.length - 1) c.classList.add('last'); }
      mv.appendChild(c);
    }
  }
  mv.scrollTop = mv.scrollHeight;
  // history
  const hist = (S.progress.attempts || []).map(a => `<i class="${a.result === 'success' ? 'ok' : ''}" title="${a.date}"></i>`).join('');
  $('ref').innerHTML = `<b>Earlier attempts</b> · box ${S.progress.box + 1}/6${S.progress.due ? ' · due ' + S.progress.due : ''}<div class="hist">${hist || 'none yet'}</div>`;
  const over = S.status !== 'playing';
  $('b-hint').disabled = over; $('b-stop').disabled = over;
  $('coach').checked = S.coach;
  document.querySelectorAll('#drill-list li').forEach(li => li.classList.toggle('cur', li.dataset.id === d.id));
}

async function refreshList() {
  const r = await api('drills'); drills = r.drills;
  const due = drills.filter(d => d.status === 'due').length, nw = drills.filter(d => d.status === 'new').length;
  const done = drills.filter(d => d.last === 'success').length;
  $('stats').innerHTML = `<span><b>${due}</b> due</span><span><b>${nw}</b> new</span><span><b>${done}</b>/${drills.length} converted</span>`;
  const ul = $('drill-list'); ul.innerHTML = '';
  const onlyDue = $('only-due').checked;
  drills.filter(d => (!kind || d.kind === kind) && (!onlyDue || d.status !== 'later')).forEach(d => {
    const li = document.createElement('li'); li.dataset.id = d.id;
    if (S && S.drill.id === d.id) li.className = 'cur';
    const label = d.status === 'new' ? 'new' : d.status === 'due' ? 'due' : (d.last === 'success' ? '✓' : '·');
    li.innerHTML = `<span class="dot ${d.kind}"></span><span class="who">${d.opponent}</span><span class="st ${d.status === 'later' ? 'ok' : d.status}">${label}</span>` +
      `<span></span><span class="when">${d.date} · ${d.total} pieces · ${d.score > 0 ? '+' : ''}${d.score}</span><span></span>`;
    li.onclick = () => start({id: d.id});
    ul.appendChild(li);
  });
}

async function start(req) {
  req.coach = $('coach').checked;
  const r = await api('start', req);
  if (r.error) { alert(r.error); return; }
  S = r; sel = null; hideChooser(); flipped = S.user === 'black';
  buildBoard(); pieceEls.forEach(e => e.remove()); pieceEls = new Map();
  render(false); refreshList();
}

// ---------- buttons ----------
$('b-next').onclick = () => start({kind, exclude: S && S.drill.id});
$('b-again').onclick = () => start({id: S.drill.id});
$('b-hint').onclick = async () => { S = await api('hint', {sid: S.sid}); render(false); };
$('b-stop').onclick = async () => { S = await api('resign', {sid: S.sid}); render(false); refreshList(); };
$('b-flip').onclick = () => { flipped = !flipped; buildBoard(); pieceEls.forEach((el, sq) => place(el, sq)); paintSquares(); };
$('coach').onchange = async () => { if (S) S = await api('coach', {sid: S.sid, coach: $('coach').checked}); };
$('only-due').onchange = refreshList;
$('kind-tabs').onclick = e => { if (e.target.dataset.kind === undefined) return;
  kind = e.target.dataset.kind; document.querySelectorAll('#kind-tabs button').forEach(b => b.classList.toggle('on', b === e.target)); refreshList(); };
$('nav-list').onclick = e => { e.preventDefault(); document.body.classList.toggle('hide-list'); };
$('theme').onclick = () => { const d = document.documentElement; d.dataset.theme = d.dataset.theme === 'dark' ? '' : 'dark'; localStorage.theme = d.dataset.theme; };
document.documentElement.dataset.theme = localStorage.theme || '';
document.addEventListener('keydown', e => { if (e.key === 'f') $('b-flip').click(); if (e.key === 'n' && S && S.status !== 'playing') $('b-next').click(); });

buildBoard();
refreshList().then(() => start({}));
