#!/usr/bin/env python3
"""Visualise the pattern part of rún's summed-vector evaluation.

    python3 tools/visualize_patterns.py                       # Frisian 10x10 (default)
    python3 tools/visualize_patterns.py --variant frisian12
    python3 tools/visualize_patterns.py --net some.net --top 50 -o out.html

Needs only numpy.  Writes one self-contained HTML file (inline SVG) and prints the
rankings as text.  Networks exist for frisian8, frisian10, frisian12 and maleys10.

What is a "pattern value"?
  The net sums one 32-vector per 4x4 window (3^8 states: empty / own man / opponent
  man), then clips to [0,1] and takes a dot product with `out`.  Because of the clip
  the windows interact, so a window state has no value of its own.  We measure it in
  context: take a reference position (default: the start position), swap in the
  window state, and look at how much the network output changes:

      value(w, c) = f(S_ref - T[w][ref_w] + T[w][c]) - f(S_ref),   f(S) = out . clip(S, 0, 1)

  in hundredths of a man, from the side to move's point of view (own men move up the
  board).  Positive = good for the side to move.  Material, kings, promotion and
  king-restriction terms are not part of this; they do not depend on the patterns.
  --reference empty uses the empty board as the context instead.

  Excluded: states no game can reach (own man on the last row, opponent man on its
  last row, more than --max-pieces pieces) and states whose table row is all zeros
  (never trained).  There is no frequency data in the net file, so rankings treat every
  reachable state as equally likely; rare states with extreme values can rank high.

Heatmaps (per square, same units):
  own man / opponent man : mean value of all states with that piece on the square
  any piece              : mean value of all states in which the square is occupied
  own king               : value of an own king on the square (king table, same method)
"""

import argparse
import html
import json
import os
import re
import sys

import numpy as np

H = 32
CONFIGS = 6561
WOLF = 16
KING_CAP = 7

# variant -> (board width, dense squares per row, net file relative to the repo root, window layout)
VARIANTS = {
    "frisian10": dict(width=10, windows=9, file="engine/data/eval_frisian10.net", men_rows=4),
    "frisian12": dict(width=12, windows=13, file="engine/data/eval_frisian12.net", men_rows=5),
    "frisian8": dict(width=8, windows=9, file="engine/data/eval_frisian8.net", men_rows=3),
    "maleys10": dict(width=10, windows=9, file="engine/data/eval_maleys10.net", men_rows=4),
}
NO_NET = {}


def window_origins(width):
    """(row, col) of each 4x4 window, in the order the engine stores them"""
    if width == 8:
        return [(2 * r, 2 * c) for r in range(3) for c in range(3)]
    if width == 10:
        return [(3 * r, 3 * c) for r in range(3) for c in range(3)]
    o = [(4 * r, 4 * c) for r in range(3) for c in range(3)]
    return o + [(2 + 4 * r, 2 + 4 * c) for r in range(2) for c in range(2)]


def rc(d, per_row):
    r = d // per_row
    return r, 2 * (d % per_row) + (1 if r % 2 == 0 else 0)


def window_squares(r0, c0, per_row, board):
    """view-dense squares of a window, increasing (this is the digit order of the state index)"""
    out = [d for d in range(board)
           if r0 <= rc(d, per_row)[0] <= r0 + 3 and c0 <= rc(d, per_row)[1] <= c0 + 3]
    assert len(out) == 8
    return out


def load_net(path, windows, board):
    raw = open(path, "rb").read()
    if raw[:4] != b"FNET":
        sys.exit(f"{path}: not an evaluation file")
    # FNET0011 (Maleys, with a mobility table after the net) has one more header integer
    n_dims = 5 if raw[:8] == b"FNET0011" else 4
    dims = np.frombuffer(raw[8:8 + 4 * n_dims], dtype=np.int32)
    if dims[0] != H or dims[2] != CONFIGS or dims[1] != windows:
        sys.exit(f"{path}: unexpected network size {list(dims)}")
    data = np.frombuffer(raw[8 + 4 * n_dims:], dtype=np.float32)
    o = 0

    def take(*shape):
        nonlocal o
        n = int(np.prod(shape))
        a = data[o:o + n].reshape(shape)
        o += n
        return a

    return dict(table=take(windows, CONFIGS, H), king=take(2 * board, H), bias=take(H), out=take(H))


def digits():
    idx = np.arange(CONFIGS)
    d = np.zeros((CONFIGS, 8), dtype=np.int8)
    for k in range(8):
        d[:, k] = idx % 3
        idx //= 3
    return d  # 0 empty, 1 own man, 2 opponent man


def start_state_index(squares, per_row, rows):
    """state index of a window in the start position (opponent on the top rows, own on the bottom)"""
    n_rows = 2 * (rows + 1) + 0  # board height is width; compute from per_row below
    width = 2 * per_row
    idx = 0
    for k, d in enumerate(squares):
        r, _ = rc(d, per_row)
        digit = 2 if r < rows else (1 if r >= width - rows else 0)
        idx += digit * 3 ** k
    return idx


def analyse(net, variant, reference, max_pieces, skip_promo_rows=False, all_states=False, freq=None):
    cfg = VARIANTS[variant]
    width = cfg["width"]
    per_row = width // 2
    board = width * per_row
    origins = window_origins(width)
    dig = digits()
    out = net["out"].astype(np.float64)
    table = net["table"].astype(np.float64)
    bias = net["bias"].astype(np.float64)

    def f(s):
        return np.clip(s, 0.0, 1.0) @ out

    # reference context (start position: opponent men on the top rows, own men on the bottom rows)
    ref_idx = []
    for (r0, c0) in origins:
        sq = window_squares(r0, c0, per_row, board)
        ref_idx.append(start_state_index(sq, per_row, cfg["men_rows"]) if reference == "start" else 0)
    s_ref = bias + sum(table[w, ref_idx[w]] for w in range(len(origins)))
    f_ref = f(s_ref)

    records = []  # dicts: window, index, value, squares, digits
    for w, (r0, c0) in enumerate(origins):
        sq = window_squares(r0, c0, per_row, board)
        rows = np.array([rc(d, per_row)[0] for d in sq])
        legal = np.ones(CONFIGS, dtype=bool)
        legal &= ~((dig[:, rows == 0] == 1).any(axis=1))            # own man on the last row would be a king
        legal &= ~((dig[:, rows == width - 1] == 2).any(axis=1))    # same for the opponent
        legal &= (dig != 0).sum(axis=1) <= max_pieces
        if skip_promo_rows:  # men one step from promoting dominate the extremes; the net also has a separate term for them
            legal &= ~((dig[:, rows == 1] == 1).any(axis=1))
            legal &= ~((dig[:, rows == width - 2] == 2).any(axis=1))
        legal &= np.abs(table[w]).sum(axis=1) > 0                    # never trained
        if all_states:                                               # every one of the 3^8 states
            legal = np.ones(CONFIGS, dtype=bool)
        base = s_ref - table[w, ref_idx[w]]
        vals = np.clip(base[None, :] + table[w], 0.0, 1.0) @ out - f_ref
        for i in np.nonzero(legal)[0]:
            records.append(dict(window=w, index=int(i), value=float(vals[i]) * 100.0, squares=sq, digits=dig[i],
                                freq=(freq or {}).get((w, int(i)), 0)))

    # heatmaps
    sums = {k: np.zeros(board) for k in ("own", "opp", "any")}
    cnts = {k: np.zeros(board) for k in ("own", "opp", "any")}
    for rec in records:
        for k, d in enumerate(rec["digits"]):
            if d == 0:
                continue
            s = rec["squares"][k]
            key = "own" if d == 1 else "opp"
            for kk in (key, "any"):
                sums[kk][s] += rec["value"]
                cnts[kk][s] += 1
    heat = {k: np.where(cnts[k] > 0, sums[k] / np.maximum(cnts[k], 1), np.nan) for k in sums}

    # frequency-weighted maps (only with a PDN): where the pieces of real games sit, and how those patterns rate
    if freq:
        for key, who in (("own_w", 1), ("opp_w", 2)):
            num, den = np.zeros(board), np.zeros(board)
            for rec in records:
                if rec["freq"]:
                    for k, d in enumerate(rec["digits"]):
                        if d == who:
                            num[rec["squares"][k]] += rec["value"] * rec["freq"]
                            den[rec["squares"][k]] += rec["freq"]
            heat[key] = np.where(den > 0, num / np.maximum(den, 1), np.nan)

    # own-man heat minus its row mean: shows file/centre effects apart from advancement
    for key in ("own", "opp"):
        rel = heat[key].copy()
        for r in range(width):
            idx = [r * per_row + k for k in range(per_row)]
            m = np.nanmean(rel[idx]) if not np.all(np.isnan(rel[idx])) else 0.0
            rel[idx] -= m
        heat[key + "_rel"] = rel

    king = net["king"].astype(np.float64)[:board]
    heat["king"] = (np.clip(s_ref[None, :] + king, 0.0, 1.0) @ out - f_ref) * 100.0
    heat["king_opp"] = -(np.clip(s_ref[None, :] + net["king"].astype(np.float64)[board:], 0.0, 1.0) @ out - f_ref) * 100.0
    return dict(records=records, heat=heat, origins=origins, width=width, per_row=per_row, board=board,
                f_ref=f_ref * 100.0, reference=reference)


# ---------------------------------------------------------------- PDN import

RESULTS = {"1-0", "0-1", "1-1", "2-0", "0-2", "0-0"}
MOVE_RE = re.compile(r"^(\d+)([-xX:]\d+)+$")


def pdn_games(text):
    """yield (tags, [move tokens]) for each game of a PDN file"""
    games, tags, body = [], {}, []

    def flush():
        if body or tags:
            games.append((dict(tags), " ".join(body)))

    state_body = False
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            if state_body:
                flush()
                tags, body, state_body = {}, [], False
            m = re.match(r'\[(\w+)\s+"(.*)"\]', line)
            if m:
                tags[m.group(1)] = m.group(2)
        elif line:
            state_body = True
            body.append(line)
    flush()
    out = []
    for tags, body in games:
        body = re.sub(r"\{[^}]*\}", " ", body)          # comments
        body = re.sub(r";[^\n]*", " ", body)
        while True:                                          # variations (possibly nested)
            new = re.sub(r"\([^()]*\)", " ", body)
            if new == body:
                break
            body = new
        toks = [t for t in body.replace("x", "x").split() if MOVE_RE.match(t.replace("X", "x").replace(":", "x")) and t not in RESULTS]
        out.append((tags, toks))
    return out


def parse_fen(fr, fen, width, per_row):
    """PDN/FEN such as B:W31,32,K35,37-40:B1-11,13  (side to move : white pieces : black pieces)"""
    parts = [x for x in fen.strip().rstrip(".").split(":") if x]
    if len(parts) < 3 or parts[0] not in ("W", "B"):
        raise ValueError(fen)
    board = {}
    for part in parts[1:]:
        side = part[0]
        if side not in "WB":
            raise ValueError(fen)
        for item in filter(None, part[1:].split(",")):
            king = item.startswith("K")
            item = item.lstrip("K")
            lo, _, hi = item.partition("-")
            for n in range(int(lo), int(hi or lo) + 1):
                r, c = (n - 1) // per_row, 0
                c = 2 * ((n - 1) % per_row) + (1 if r % 2 == 0 else 0)
                board[(r, c)] = side.lower() + ("k" if king else "m")
    return fr.Position(width, board, fr.WHITE if parts[0] == "W" else fr.BLACK)


def count_pdn(path, variant, origins, per_row, board, width):
    """count window states over all positions of all games (each position counts once per window)"""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rules"))
    import frisian_ref as fr
    fr.MALEYS = variant == "maleys10"

    wsq = [window_squares(r0, c0, per_row, board) for (r0, c0) in origins]
    counts = {}
    n_pos = n_ok = 0
    skipped = []
    text = open(path, encoding="utf-8", errors="replace").read()

    def tally(pos):
        nonlocal n_pos
        n_pos += 1
        flip = pos.side == fr.BLACK
        view = [0] * board  # 0 empty, 1 own man, 2 opponent man (kings are not part of the windows)
        for (r, c), piece in pos.board.items():
            if piece[1] != "m":
                continue
            d = r * per_row + c // 2
            if flip:
                d = board - 1 - d
            view[d] = 1 if piece[0] == pos.side else 2
        for w, sq in enumerate(wsq):
            idx = 0
            for k, d in enumerate(sq):
                idx += view[d] * 3 ** k
            counts[(w, idx)] = counts.get((w, idx), 0) + 1

    for gi, (tags, toks) in enumerate(pdn_games(text), 1):
        if "FEN" in tags:
            try:
                pos = parse_fen(fr, tags["FEN"], width, per_row)
            except ValueError as e:
                skipped.append((gi, f"unreadable FEN: {e}"))
                continue
        else:
            pos = fr.start_position(width)
        seq = [pos]
        bad = None
        for t in toks:
            nums = [int(x) for x in re.split(r"[-xX:]", t)]
            moves = fr.legal_moves(pos)
            # plain "from-to" / "fromxto", or Scan's "from x to x captured squares..."
            cand = [m for m in moves if pos.num(m[0]) == nums[0] and pos.num(m[1]) == nums[1]]
            if len(nums) > 2:
                cand = [m for m in cand if sorted(pos.num(q) for q in m[2]) == sorted(nums[2:])]
            if not cand:
                bad = f"illegal or unreadable move {t} at ply {len(seq)}"
                break
            pos = fr.apply_move(pos, cand[0])
            seq.append(pos)
        if bad:
            skipped.append((gi, bad))
            if len(seq) < 2:
                continue
        for q in seq:  # positions up to the failure still count
            tally(q)
        n_ok += 1
    return counts, n_pos, n_ok, skipped


# ---------------------------------------------------------------- rendering

BLUE, ORANGE = (33, 102, 172), (214, 96, 28)


def colour(v, vmax):
    """diverging scale: blue = bad for the side to move, orange = good, light grey at 0"""
    if v is None or np.isnan(v):
        return "#e6e6e6"
    t = max(-1.0, min(1.0, v / vmax)) if vmax > 0 else 0.0
    end = ORANGE if t > 0 else BLUE
    a = abs(t)
    base = (245, 245, 245)
    c = tuple(int(round(base[i] + (end[i] - base[i]) * a)) for i in range(3))
    return "#%02x%02x%02x" % c


def svg_pattern(rec, per_row, cell=15):
    """the whole board, with the pattern's 4x4 window highlighted and the rest dimmed"""
    width = 2 * per_row
    sq = rec["squares"]
    r0, c0 = rec["origin"]
    size = width * cell
    parts = [f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}">']
    for r in range(width):
        for c in range(width):
            dark = (r + c) % 2 == 1
            inside = r0 <= r < r0 + 4 and c0 <= c < c0 + 4
            fill = ("#8a7a68" if dark else "#efe6d6") if inside else ("#c9c3ba" if dark else "#f3f0ea")
            parts.append(f'<rect x="{c * cell}" y="{r * cell}" width="{cell}" height="{cell}" fill="{fill}"/>')
    for k, d in enumerate(rec["digits"]):
        if d == 0:
            continue
        r, c = rc(sq[k], per_row)
        cx, cy = (c + 0.5) * cell, (r + 0.5) * cell
        fill, stroke = ("#fafafa", "#222") if d == 1 else ("#1a1a1a", "#eee")
        parts.append(f'<circle cx="{cx}" cy="{cy}" r="{cell * 0.38}" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>')
    parts.append(f'<rect x="{c0 * cell + 1}" y="{r0 * cell + 1}" width="{4 * cell - 2}" height="{4 * cell - 2}" fill="none" stroke="#d6601c" stroke-width="2"/>')
    parts.append(f'<rect x="0.5" y="0.5" width="{size - 1}" height="{size - 1}" fill="none" stroke="#777"/>')
    parts.append("</svg>")
    return "".join(parts)


def svg_heat(values, width, per_row, vmax, cell=44):
    size = width * cell
    parts = [f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}">']
    parts.append(f'<rect width="{size}" height="{size}" fill="#f4f1ea"/>')
    for d in range(width * per_row):
        r, c = rc(d, per_row)
        v = values[d]
        parts.append(f'<rect x="{c * cell}" y="{r * cell}" width="{cell}" height="{cell}" fill="{colour(v, vmax)}"/>')
        if not np.isnan(v):
            tc = "#fff" if abs(v) > 0.6 * vmax else "#222"
            parts.append(f'<text x="{(c + 0.5) * cell}" y="{(r + 0.5) * cell + 4}" text-anchor="middle" font-size="12" fill="{tc}">{v:+.0f}</text>')
    parts.append("</svg>")
    return "".join(parts)


PAGE_JS = r"""
const D = __DATA__;
const N = D.width, PR = N / 2, CELL = 15;
const el = id => document.getElementById(id);
const order = []; let list = [], page = 0;

function decode(w, idx) {  // digits of the state, in the window's square order: 0 empty, 1 own, 2 opponent
  const d = []; for (let k = 0; k < 8; k++) { d.push(idx % 3); idx = Math.floor(idx / 3); } return d;
}
function card(i, rank) {
  const w = D.W[i], [r0, c0] = D.origins[w], dg = decode(w, D.I[i]), sq = D.wsq[w];
  let s = `<svg width="${N*CELL}" height="${N*CELL}" viewBox="0 0 ${N*CELL} ${N*CELL}">`;
  for (let r = 0; r < N; r++) for (let c = 0; c < N; c++) {
    const dark = (r + c) % 2 === 1, inside = r >= r0 && r < r0 + 4 && c >= c0 && c < c0 + 4;
    const f = inside ? (dark ? "#8a7a68" : "#efe6d6") : (dark ? "#c9c3ba" : "#f3f0ea");
    s += `<rect x="${c*CELL}" y="${r*CELL}" width="${CELL}" height="${CELL}" fill="${f}"/>`;
  }
  dg.forEach((d, k) => { if (!d) return; const [r, c] = sq[k];
    s += `<circle cx="${(c+.5)*CELL}" cy="${(r+.5)*CELL}" r="${CELL*.38}" fill="${d===1?"#fafafa":"#1a1a1a"}" stroke="${d===1?"#222":"#eee"}" stroke-width="1.2"/>`; });
  s += `<rect x="${c0*CELL+1}" y="${r0*CELL+1}" width="${4*CELL-2}" height="${4*CELL-2}" fill="none" stroke="#d6601c" stroke-width="2"/>`;
  s += `<rect x=".5" y=".5" width="${N*CELL-1}" height="${N*CELL-1}" fill="none" stroke="#777"/></svg>`;
  const v = D.V[i], fr = D.F[i];
  const freq = D.hasFreq ? `<div class="win">seen ${fr.toLocaleString()}x (${(100*fr/D.nPos).toFixed(2)}% of positions)</div>` : "";
  return `<div class="pat"><div class="rk">#${rank.toLocaleString()}</div>${s}<div class="val" style="color:${v>0?"#b04a10":"#1f5f9f"}">${v>0?"+":""}${v.toFixed(1)}</div><div class="win">w${w} r${r0}-${r0+3} c${c0}-${c0+3}</div>${freq}</div>`;
}
function refresh() {
  const wsel = el("win").value, seen = el("seen") && el("seen").checked, sort = el("sort").value;
  list = [];
  for (let i = 0; i < D.W.length; i++) {
    if (wsel !== "all" && D.W[i] !== +wsel) continue;
    if (seen && !D.F[i]) continue;
    if (el("noempty").checked && D.I[i] === 0) continue;
    list.push(i);
  }
  const key = { vhi: i => -D.V[i], vlo: i => D.V[i], fhi: i => -D.F[i], flo: i => D.F[i] }[sort];
  list.sort((a, b) => key(a) - key(b) || a - b);
  page = 0; draw();
}
function draw() {
  const size = +el("size").value, pages = Math.max(1, Math.ceil(list.length / size));
  page = Math.min(page, pages - 1);
  const from = page * size;
  el("grid").innerHTML = list.slice(from, from + size).map((i, k) => card(i, from + k + 1)).join("");
  el("info").textContent = `${list.length.toLocaleString()} patterns, page ${page+1} of ${pages}`;
  el("prev").disabled = page === 0; el("next").disabled = page >= pages - 1;
}
el("win").innerHTML = `<option value="all">all windows</option>` + D.origins.map((o, w) => `<option value="${w}">window ${w} (rows ${o[0]}-${o[0]+3}, cols ${o[1]}-${o[1]+3})</option>`).join("");
["win", "sort", "size"].forEach(id => el(id).addEventListener("change", id === "size" ? draw : refresh));
if (el("seen")) el("seen").addEventListener("change", refresh);
el("noempty").addEventListener("change", refresh);
el("prev").onclick = () => { page--; draw(); window.scrollTo(0, el("browser").offsetTop); };
el("next").onclick = () => { page++; draw(); window.scrollTo(0, el("browser").offsetTop); };
if (D.hasFreq) el("sort").value = "fhi";
refresh();
"""


def build_html(res, variant, pdn_info=None):
    recs = res["records"]
    per_row, width = res["per_row"], res["width"]
    has_freq = bool(res.get("freq"))

    heat = res["heat"]
    hv = np.concatenate([heat[k][~np.isnan(heat[k])] for k in ("own", "opp", "any", "king")])
    hmax = float(np.percentile(np.abs(hv), 98)) if len(hv) else 1.0
    rv = np.concatenate([heat[k][~np.isnan(heat[k])] for k in ("own_rel", "opp_rel")])
    rel_max = float(np.percentile(np.abs(rv), 98)) if len(rv) else 1.0
    titles = [("own", "Own man on square (mean pattern value)"),
              ("own_rel", "Own man, minus row average (files / centre only)"),
              ("opp", "Opponent man on square (mean pattern value)"),
              ("opp_rel", "Opponent man, minus row average (files / centre only)"),
              ("any", "Any piece on square (mean pattern value)"),
              ("king", "Own king on square (king table)")]
    if has_freq:
        titles += [("own_w", "Own man, mean value weighted by how often the pattern occurs in the PDN"),
                   ("opp_w", "Opponent man, mean value weighted by how often the pattern occurs in the PDN")]
    heats = "".join(f'<div class="hm"><h3>{html.escape(t)}</h3>{svg_heat(heat[k], width, per_row, rel_max if k.endswith("_rel") else hmax)}</div>' for k, t in titles)

    wsq = []
    for (r0, c0) in res["origins"]:
        wsq.append([list(rc(d, per_row)) for d in window_squares(r0, c0, per_row, res["board"])])
    data = dict(width=width, origins=res["origins"], wsq=wsq, hasFreq=has_freq, nPos=res.get("n_pos", 0),
                W=[r["window"] for r in recs], I=[r["index"] for r in recs],
                V=[round(r["value"], 1) for r in recs], F=[r["freq"] for r in recs])
    js = PAGE_JS.replace("__DATA__", json.dumps(data, separators=(",", ":")))

    freq_opts = ""
    freq_ctl = ""
    if has_freq:
        freq_opts = '<option value="fhi">most common first</option><option value="flo">least common first</option>'
        freq_ctl = '<label><input type="checkbox" id="seen"> only patterns that occur in the PDN</label>'
    pdn_note = f"<p class=\"note\">{html.escape(pdn_info)}</p>" if pdn_info else ""

    return f"""<!doctype html><html><head><meta charset="utf-8"><title>rún pattern evaluation: {variant}</title>
<style>
body{{font:14px system-ui,sans-serif;margin:24px;color:#222;background:#fff;max-width:1400px}}
h1{{font-size:20px}} h2{{margin-top:32px;font-size:17px}} h3{{font-size:13px;margin:0 0 6px}}
.note{{max-width:900px;color:#444;line-height:1.45}}
.hms{{display:flex;flex-wrap:wrap;gap:24px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:10px;margin-top:12px}}
.pat{{text-align:center;padding:6px;border:1px solid #ddd;border-radius:6px}}
.rk{{font-size:11px;color:#777;text-align:left}} .val{{font-weight:600;font-size:15px}} .win{{font-size:10px;color:#777}}
.legend span{{display:inline-block;width:14px;height:14px;vertical-align:middle;margin:0 4px 0 12px}}
.ctl{{display:flex;flex-wrap:wrap;gap:14px;align-items:center}} select,button{{font:inherit;padding:3px 6px}}
</style></head><body>
<h1>rún pattern evaluation, {variant} ({width}x{width})</h1>
<p class="note">Values are in hundredths of a man for the side to move (white discs; they move up the board), measured in the
context of the {res["reference"]} position: how much the net output changes when a 4x4 window is swapped for this pattern. The net clips
its summed vectors, so values depend on the other windows; treat them as guides, not exact numbers. Unless a PDN is loaded, every reachable
window state counts equally, so rare states can rank high. Heatmap numbers are the same unit.</p>
{pdn_note}
<p class="legend">Colour scale: <span style="background:{colour(-1, 1)}"></span>bad for side to move
<span style="background:{colour(0, 1)}"></span>neutral <span style="background:{colour(1, 1)}"></span>good.
White disc = own man, black disc = opponent man. The orange frame marks the 4x4 window the pattern was read from; the rest of the board is dimmed and not part of the pattern (row 0 at the top is the opponent's back rank). Each window position has its own table, so the same shape in another window is a separate entry.</p>
<h2>Where patterns are better on average</h2><div class="hms">{heats}</div>
<h2 id="browser">All patterns</h2>
<div class="ctl">
<label>Rank by <select id="sort"><option value="vhi">value, best first</option><option value="vlo">value, worst first</option>{freq_opts}</select></label>
<label>Window <select id="win"></select></label>
<label>Per page <select id="size"><option>50</option><option selected>100</option><option>250</option><option>500</option></select></label>
{freq_ctl}
<label><input type="checkbox" id="noempty"> hide empty windows</label>
<button id="prev">&larr; previous</button><button id="next">next &rarr;</button><span id="info"></span>
</div>
<div class="grid" id="grid"></div>
<script>{js}</script>
</body></html>"""


def ascii_pattern(rec, per_row):
    sq = rec["squares"]
    r0 = min(rc(d, per_row)[0] for d in sq)
    c0 = min(rc(d, per_row)[1] for d in sq)
    grid = [["." if (r0 + r + c0 + c) % 2 == 1 else " " for c in range(4)] for r in range(4)]
    for k, d in enumerate(rec["digits"]):
        r, c = rc(sq[k], per_row)
        grid[r - r0][c - c0] = ".ox"[d] if d else grid[r - r0][c - c0]
    return ["".join(row) for row in grid]


def print_text(res, top):
    recs = sorted(res["records"], key=lambda r: r["value"])
    per_row = res["per_row"]
    print(f"{len(recs)} reachable trained window states; reference output {res['f_ref']:+.1f} (hundredths of a man)")
    for name, sel in (("BEST", recs[::-1][:top]), ("WORST", recs[:top])):
        print(f"\n{name} {len(sel)} (o = own man, x = opponent man; own men move up)")
        for rank, rec in enumerate(sel, 1):
            r0, c0 = res["origins"][rec["window"]]
            print(f"#{rank:<3} {rec['value']:+7.1f}  window {rec['window']} (rows {r0}-{r0 + 3}, cols {c0}-{c0 + 3})  " +
                  " | ".join(ascii_pattern(rec, per_row)))
    if any(r["freq"] for r in recs):
        print(f"\nMOST COMMON {min(top, 20)} in the PDN")
        for rank, rec in enumerate(sorted(recs, key=lambda r: -r["freq"])[:min(top, 20)], 1):
            r0, c0 = res["origins"][rec["window"]]
            print(f"#{rank:<3} seen {rec['freq']:6d}x  value {rec['value']:+7.1f}  window {rec['window']} (rows {r0}-{r0 + 3}, cols {c0}-{c0 + 3})  " +
                  " | ".join(ascii_pattern(rec, per_row)))
    print("\nMean pattern value per square, own man on it (rows top to bottom):")
    w = res["width"]
    for r in range(w):
        line = [" ."] * 0
        cells = []
        for c in range(w):
            if (r + c) % 2 == 1:
                d = r * res["per_row"] + c // 2
                v = res["heat"]["own"][d]
                cells.append("    -" if np.isnan(v) else f"{v:+5.0f}")
            else:
                cells.append("     ")
        print(" ".join(cells))


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--variant", default="frisian10", choices=sorted(list(VARIANTS) + list(NO_NET)))
    ap.add_argument("--net", help="network file (default: the variant's file under engine/data)")
    ap.add_argument("--top", type=int, default=100, help="patterns per ranking in the text output (default 100); the HTML lists all")
    ap.add_argument("--reference", choices=("start", "empty"), default="start")
    ap.add_argument("--max-pieces", type=int, default=8, help="skip window states with more pieces than this (default 8 = all)")
    ap.add_argument("--skip-promo-rows", action="store_true",
                    help="leave out states with a man one step from promotion (they dominate the extremes)")
    ap.add_argument("--pdn", help="PDN file: count how often each window state occurs in its games (every position counts once per window)")
    ap.add_argument("--all-states", action="store_true", help="include all 3^8 states per window, also unreachable or untrained ones")
    ap.add_argument("-o", "--output", default=None, help="HTML file (default: patterns_<variant>.html)")
    args = ap.parse_args()

    if args.variant in NO_NET:
        sys.exit(f"{NO_NET[args.variant]} uses material-only evaluation; there is no pattern network to visualise.")
    cfg = VARIANTS[args.variant]
    path = args.net or os.path.join(here, "..", cfg["file"])
    width = cfg["width"]
    net = load_net(path, cfg["windows"], width * width // 2)
    freq, pdn_info, n_pos = None, None, 0
    if args.pdn:
        per_row = width // 2
        freq, n_pos, n_ok, skipped = count_pdn(args.pdn, args.variant, window_origins(width), per_row, width * per_row, width)
        pdn_info = (f"Frequencies from {os.path.basename(args.pdn)}: {n_ok} games, {n_pos:,} positions"
                    + (f"; {len(skipped)} game(s) skipped or cut short" if skipped else "") + ".")
        print(pdn_info)
        for gi, why in skipped[:10]:
            print(f"  game {gi}: {why}")
    res = analyse(net, args.variant, args.reference, args.max_pieces, args.skip_promo_rows, args.all_states, freq)
    res["freq"], res["n_pos"] = bool(freq), n_pos
    if freq:
        shown = sum(r["freq"] for r in res["records"])
        total = sum(freq.values())
        print(f"{shown / total:.1%} of the counted window states are among the ranked patterns")
    print_text(res, args.top)
    out = args.output or f"patterns_{args.variant}.html"
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(build_html(res, args.variant, pdn_info))
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
