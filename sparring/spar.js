// Sparring page: play a game against rún, which picks its moves like a human of the chosen rating.
(function () {
  const R = Rules, $ = id => document.getElementById(id);
  const START_FEN = 'W:W31-50:B1-20', DEPTH = 12;
  // Mixture sampler fitted on ~14,000 human moves (see humanlike/mix.py). Per phase: [T1, T2, w]
  // = [temperature of the careful part, temperature of the loose part, weight of the loose part].
  const PARAMS = {end: [0.3, 6, 0.65], mid: [0.15, 4, 0.65], open: [0.3, 4, 0.35]};   // refit on 82,000 positions (1,597 games) with the no-gift filter and style weights
  const BETA = {end: [0.916, 0.466, 0.135, -0.846, 0.228], mid: [1.190, -0.033, 0.850, -1.012, 3.955], open: [0.950, 0.156, 1.555, -0.420, 4.708]};   // log-weights for: same piece again, quiet exchange offer, backward man capture, move from 47/50 (1/4), change in sideways spread of own pieces
  const lerp = (x, xs, ys) => { if (x <= xs[0]) return ys[0]; for (let i = 1; i < xs.length; i++) if (x <= xs[i]) return ys[i-1] + (ys[i]-ys[i-1]) * (x-xs[i-1]) / (xs[i]-xs[i-1]); return ys[ys.length-1]; };
  // The slider is shifted: setting X plays like the fitted rating X + SHIFT (B's recalibration: new 2000 = old 2200, and so on).
  // The fit covers up to ~2250; beyond that (fitted rating 2500-2700, i.e. slider 2300-2500) the values are extrapolated.
  const SHIFT = 200, eff = e => e + SHIFT;
  const looseW = e => lerp(eff(e), [1400, 1650, 1950, 2250, 2500, 2600, 2700], [1.4, 1.2, 1.0, 0.8, 0.7, 0.62, 0.55]);
  const looseT = e => lerp(eff(e), [1400, 1650, 1950, 2250, 2500, 2600, 2700], [2.0, 2.0, 1.0, 0.8, 0.7, 0.62, 0.55]);
  const CAP = 9;
  // Giving away pieces for nothing: net material of the forced capture sequence after a move (men 1, kings 2.5).
  const cval = (pos, m) => m[2].reduce((t, k) => t + (pos.board.get(k)[1] === 'k' ? 2.5 : 1), 0);
  function qgain(pos, d) {                      // material the side to move wins by its mandatory captures, with best play
    const ms = R.legalMoves(pos);
    if (!ms.length || !ms[0][2].length || d > 12) return 0;
    let best = -1e9;
    for (const m of ms) best = Math.max(best, cval(pos, m) - qgain(R.applyMove(pos, m), d + 1));
    return best;
  }
  const netOf = (pos, m) => cval(pos, m) - qgain(R.applyMove(pos, m), 0);
  // drop moves that lose >= 0.5 of material in the forced sequence unless rún scores them within 0.3 of its best move
  function noGift(pos, scored) {
    const cl = x => Math.max(-9, Math.min(9, x)), best = Math.max(...scored.map(x => cl(x.s)));
    const keep = scored.filter(x => !(best - cl(x.s) > 0.3 && netOf(pos, x.mv) <= -0.5));
    return keep.length ? keep : scored;
  }
  // opening book: first BOOK_PLIES moves by frequency; deeper for stronger settings
  const bookPlies = e => Math.round(lerp(eff(e), [1400, 2200], [4, 10]) / 2) * 2;
  function bookMove(pos, ply, elo) {
    if (g.offBook || typeof OPENING_BOOK === 'undefined' || ply >= bookPlies(elo)) return null;
    const ent = OPENING_BOOK.book[R.toHub(pos)];
    if (!ent) { g.offBook = true; return null; }
    let tot = ent.reduce((t, x) => t + x[1], 0), u = Math.random() * tot;
    for (const [hub, c] of ent) { u -= c; if (u <= 0) return R.parseHubMove(pos, hub); }
    return R.parseHubMove(pos, ent[0][0]);
  }
  // style features of a candidate move: [same piece as my previous move, quiet exchange offer, backward man capture, back-rank man leaves]
  const BACKSQ = {w: [47, 50], b: [1, 4]};
  function styleFeat(pos, m, prevEnd) {
    const side = pos.side, piece = pos.board.get(m[0]), cap = m[2].length > 0;
    const same = prevEnd !== null && m[0] === prevEnd ? 1 : 0;
    let xo = 0;
    if (!cap) { const net = netOf(pos, m); if (Math.abs(net) < 0.01 && R.legalMoves(R.applyMove(pos, m)).some(x => x[2].length)) xo = 1; }
    let bc = 0;
    if (cap && piece[1] === 'm') bc = (side === 'w' ? R.rowOf(m[1]) > R.rowOf(m[0]) : R.rowOf(m[1]) < R.rowOf(m[0])) ? 1 : 0;
    const back = !cap && piece[1] === 'm' && BACKSQ[side].includes(R.numOf(m[0])) ? 1 : 0;
    return [same, xo, bc, back, colSpread(R.applyMove(pos, m), side) - colSpread(pos, side)];
  }
  // sideways spread: mean distance of a side's pieces from the mean column of those pieces
  function colSpread(pos, side) {
    const cols = [];
    for (const [k, v] of pos.board) if (v[0] === side) cols.push(R.colOf(k));
    if (!cols.length) return 0;
    const mean = cols.reduce((t, x) => t + x, 0) / cols.length;
    return cols.reduce((t, x) => t + Math.abs(x - mean), 0) / cols.length;
  }
  function sample(pos, scored, elo) {         // scored: [{mv, s}] with s from the mover's side, in pawns
    const n = R.counts(pos), pcs = n.wm + n.wk + n.bm + n.bk;
    const [T1, T2, w0] = PARAMS[pcs < 14 ? 'end' : pcs < 24 ? 'mid' : 'open'];
    const w = Math.min(0.97, w0 * looseW(elo)), t2 = T2 * looseT(elo);
    const best = Math.max(...scored.map(x => Math.max(-CAP, Math.min(CAP, x.s))));
    const a = scored.map(x => Math.exp(-(best - Math.max(-CAP, Math.min(CAP, x.s))) / T1));
    const c = scored.map(x => Math.exp(-(best - Math.max(-CAP, Math.min(CAP, x.s))) / t2));
    const za = a.reduce((p, q) => p + q, 0), zc = c.reduce((p, q) => p + q, 0);
    const prevEnd = g.moves.length >= 2 ? g.moves[g.moves.length - 2][1] : null, beta = BETA[pcs < 14 ? 'end' : pcs < 24 ? 'mid' : 'open'];
    let p = scored.map((x, i) => ((1 - w) * a[i] / za + w * c[i] / zc) * Math.exp(styleFeat(pos, x.mv, prevEnd).reduce((t, f, k) => t + f * beta[k], 0)));
    const zp = p.reduce((t, q) => t + q, 0); p = p.map(q => q / zp);
    let u = Math.random();
    for (let i = 0; i < p.length; i++) { u -= p[i]; if (u <= 0) return scored[i]; }
    return scored[0];
  }

  // ---- engine ----
  let worker = null, nid = 1; const pending = new Map();
  function call(msg) { return new Promise((res, rej) => { msg.id = nid++; pending.set(msg.id, {res, rej}); worker.postMessage(msg); }); }
  function startWorker(wasmGz, netGz) {
    worker = new Worker(URL.createObjectURL(new Blob([$('worker-src').textContent], {type: 'text/javascript'})));
    worker.onmessage = e => { const p = pending.get(e.data.id); pending.delete(e.data.id); e.data.error ? p.rej(new Error(e.data.error)) : p.res(e.data.result || true); };
    return call({cmd: 'init', wasm: wasmGz, net: netGz});
  }
  const startPos = R.fromFen(START_FEN), startHub = R.toHub(startPos);

  // ---- game state ----
  let g = null, sel = null, busy = false, flipped = false, token = 0;
  function newGame(colour) {
    token++;
    if (colour === 'r') colour = Math.random() < 0.5 ? 'w' : 'b';
    g = {user: colour, moves: [], pos: startPos, hist: [], over: null, offBook: false, seen: {}, kingsOnly: 0, elo: +$('elo').value, startedAt: new Date()};
    flipped = colour === 'b'; sel = null; busy = false;
    bump(); render(); maybeEngine();
  }
  const key = pos => R.toFen(pos) + JSON.stringify(R.streaks(pos));
  function bump() { const k = key(g.pos); g.seen[k] = (g.seen[k] || 0) + 1; return g.seen[k]; }
  function rebuild(list) {        // replay moves from the start (used by takeback)
    g.pos = startPos; g.moves = []; g.hist = []; g.seen = {}; g.kingsOnly = 0; g.over = null; bump();
    for (const m of list) apply(m, true);
  }
  function apply(mv, quiet) {
    g.hist.push({pos: g.pos, mv});
    g.moves.push(mv); g.pos = R.applyMove(g.pos, mv);
    const c = R.counts(g.pos);
    if (c.wm === 0 && c.bm === 0 && c.wk + c.bk === 3) { if (c[R.other(g.pos.side) + 'k'] === 2) g.kingsOnly++; } else g.kingsOnly = 0;
    const rep = bump();
    const moves = R.legalMoves(g.pos);
    const userWon = g.pos.side !== g.user;
    if (!moves.length) g.over = {r: g.pos.side === 'w' ? '0-1' : '1-0', why: userWon ? 'You won.' : 'You lost.'};
    else if (c.wm === 0 && c.bm === 0 && c.wk === 1 && c.bk === 1 && !moves.some(m => m[2].length)) g.over = {r: '1-1', why: 'Draw: one king against one king.'};
    else if (g.kingsOnly >= 7) g.over = {r: '1-1', why: 'Draw: two kings against one king, not won within seven moves.'};
    else if (rep >= 3) g.over = {r: '1-1', why: 'Draw: the same position three times.'};
  }

  async function maybeEngine() {
    if (!g || g.over || g.pos.side === g.user || busy) return;
    busy = true; const my = token; setMsg('rún is thinking…');
    const t0 = performance.now();
    const moves = R.legalMoves(g.pos);
    let pick;
    const bk = moves.length > 1 ? bookMove(g.pos, g.moves.length, g.elo) : null;
    if (moves.length === 1) pick = moves[0];
    else if (bk) pick = bk;
    else {
      const hubs = g.moves.map(R.moveHub), scored = [];
      for (const m of moves) {
        const after = R.applyMove(g.pos, m);
        if (!R.legalMoves(after).length) { scored.push({mv: m, s: 99}); continue; }
        const r = await call({cmd: 'go', pos: startHub, moves: hubs.concat(R.moveHub(m)), depth: DEPTH});
        if (my !== token) return;
        scored.push({mv: m, s: -(r.score || 0)});
      }
      pick = sample(g.pos, noGift(g.pos, scored), g.elo).mv;
    }
    const wait = 450 - (performance.now() - t0); if (wait > 0) await new Promise(r => setTimeout(r, wait));
    if (my !== token) return;
    busy = false; apply(pick); render();
  }

  // ---- board ----
  const board = $('board');
  const sqXY = n => { const k = R.keyOf(n), r = R.rowOf(k), c = R.colOf(k); return flipped ? [9 - c, 9 - r] : [c, r]; };
  function legalFor(from) { return R.legalMoves(g.pos).filter(m => R.numOf(m[0]) === from); }
  function render() {
    let h = '';
    for (let n = 1; n <= 50; n++) {
      const [x, y] = sqXY(n);
      h += `<div class="sq" data-n="${n}" style="left:${x * 10}%;top:${y * 10}%"></div>`;
    }
    const last = g.hist.length ? g.hist[g.hist.length - 1].mv : null;
    const hl = new Set(), dests = new Set();
    if (last) { hl.add(R.numOf(last[0])); hl.add(R.numOf(last[1])); }
    const mine = g && !g.over && g.pos.side === g.user && !busy;
    if (mine && sel) for (const m of legalFor(sel)) dests.add(R.numOf(m[1]));
    let pcs = '';
    for (let n = 1; n <= 50; n++) {
      const pc = g.pos.board.get(R.keyOf(n)); if (!pc) continue;
      const [x, y] = sqXY(n);
      pcs += `<div class="pc${n === sel ? ' sel' : ''}" data-n="${n}" style="left:${x * 10}%;top:${y * 10}%;background-image:url(${PIECES[pc[0] + (pc[1] === 'k' ? 'K' : 'M')]})"></div>`;
    }
    board.innerHTML = h + pcs;
    for (const el of board.querySelectorAll('.sq')) {
      const n = +el.dataset.n;
      if (hl.has(n)) el.classList.add('last');
      if (dests.has(n)) el.classList.add('dest');
    }
    // move list
    let ml = '';
    for (let i = 0; i < g.moves.length; i += 2)
      ml += `<div class="mv"><b>${i / 2 + 1}.</b> ${R.moveLabel(g.moves[i])} ${g.moves[i + 1] ? R.moveLabel(g.moves[i + 1]) : ''}</div>`;
    $('moves').innerHTML = ml; $('moves').scrollTop = 1e6;
    $('who').textContent = `You: ${g.user === 'w' ? 'white' : 'black'}  ·  rún plays like a ~${g.elo} player`;
    if (g.over) setMsg(g.over.why + '  (' + g.over.r + ')');
    else if (g.pos.side === g.user) {
      const forced = R.legalMoves(g.pos).some(m => m[2].length);
      setMsg(forced ? 'Your move: you must capture.' : 'Your move.');
    }
    $('b-undo').disabled = !g.moves.length || (g.moves.length === 1 && g.user === 'b' && false);
  }
  const setMsg = t => $('msg').textContent = t;
  board.addEventListener('click', e => {
    if (!g || g.over || busy || g.pos.side !== g.user) return;
    const el = e.target.closest('.sq, .pc'); if (!el) return;
    const n = +el.dataset.n, pc = g.pos.board.get(R.keyOf(n));
    if (pc && pc[0] === g.user) { sel = n === sel ? null : n; $('chooser').hidden = true; render(); return; }
    if (!sel) return;
    const opts = legalFor(sel).filter(m => R.numOf(m[1]) === n);
    if (!opts.length) { sel = null; render(); return; }
    if (opts.length === 1) return play(opts[0]);
    const ch = $('chooser'); ch.hidden = false; ch.innerHTML = 'Which capture? ' + opts.map((m, i) => `<button data-i="${i}">${R.moveHub(m).replace(/x/g, ' x ')}</button>`).join('');
    ch.onclick = ev => { const b = ev.target.closest('button'); if (b) { ch.hidden = true; play(opts[+b.dataset.i]); } };
  });
  function play(mv) { sel = null; apply(mv); render(); maybeEngine(); }

  // ---- buttons ----
  $('b-new').onclick = () => newGame($('colour').value);
  $('b-flip').onclick = () => { flipped = !flipped; render(); };
  $('b-resign').onclick = () => { if (g && !g.over) { token++; busy = false; g.over = {r: g.user === 'w' ? '0-1' : '1-0', why: 'You resigned.'}; render(); } };
  $('b-undo').onclick = () => {          // take back your last move (and rún's reply)
    if (!g || busy) return; token++;
    const n = g.moves.length, drop = g.pos.side === g.user ? 2 : 1;
    const keep = g.moves.slice(0, Math.max(0, n - drop));
    const wasOver = !!g.over; rebuild(keep); sel = null; render();
    if (g.pos.side !== g.user) maybeEngine();
  };
  $('elo').oninput = () => { $('elo-v').textContent = $('elo').value; if (g) { g.elo = +$('elo').value; $('who').textContent = `You: ${g.user === 'w' ? 'white' : 'black'}  ·  rún plays like a ~${g.elo} player`; } };
  function pdn() {
    const d = g.startedAt, p2 = n => String(n).padStart(2, '0');
    const date = `${d.getFullYear()}.${p2(d.getMonth() + 1)}.${p2(d.getDate())}`;
    const me = $('me').value.trim() || 'Me', bot = `rún (~${g.elo})`;
    const res = g.over ? g.over.r : '*';
    const H = {Event: 'Sparring vs rún (human-like)', Site: 'local', Date: date, Round: '-', White: g.user === 'w' ? me : bot, Black: g.user === 'b' ? me : bot,
      Result: res, GameType: '40', TimeControl: '-', Termination: g.over ? 'Normal' : 'Unterminated'};
    let s = Object.entries(H).map(([k, v]) => `[${k} "${v}"]`).join('\n') + '\n\n', line = '';
    for (let i = 0; i < g.moves.length; i += 2) line += `${i / 2 + 1}. ${R.moveLabel(g.moves[i])} ${g.moves[i + 1] ? R.moveLabel(g.moves[i + 1]) + ' ' : ''}`;
    return s + line.trim() + ' ' + res + '\n';
  }
  $('b-pdn').onclick = () => {
    const blob = new Blob([pdn()], {type: 'application/x-draughts-pdn'}), a = document.createElement('a');
    a.href = URL.createObjectURL(blob); const d = new Date();
    a.download = `run_sparring_${d.toISOString().slice(0, 16).replace(/[-:T]/g, '')}.pdn`; a.click();
  };
  $('b-copy').onclick = async () => { try { await navigator.clipboard.writeText(pdn()); setMsg('PDN copied to the clipboard.'); } catch (e) { setMsg('Copy failed; use Export PDN.'); } };
  $('me').value = localStorage.getItem('spar-name') || 'HawaiiBlue';
  $('me').onchange = () => localStorage.setItem('spar-name', $('me').value);
  const saved = localStorage.getItem('spar-elo'); if (saved) { $('elo').value = saved; $('elo-v').textContent = saved; }
  $('elo').onchange = () => localStorage.setItem('spar-elo', $('elo').value);

  window.Spar = {startWorker, newGame};
})();
