#!/usr/bin/env python3
"""Spot check of a kings_solve table with the independent Python rules (for boards too big for kings_check.py).

    python3 kings_sample_check.py BOARD CSV [SAMPLES [SEED]]

For random positions of the CSV the legal moves come from rules/frisian_ref.py and the stored value must follow from the
stored values of the successors (a side without a move or without pieces has lost): a win in d plies needs a lost successor
at d-1 and none shorter, a loss in d plies needs all successors won, the longest at d-1, and a draw needs no lost successor and
at least one successor that is not won.  If this holds everywhere the table is the exact solution; a sample gives strong evidence.
"""
import os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "rules"))
import frisian_ref as ref

board = ref.parse_board(sys.argv[1])
samples = int(sys.argv[3]) if len(sys.argv) > 3 else 3000
rng = random.Random(int(sys.argv[4]) if len(sys.argv) > 4 else 1)
num = ref.start_position(board).numbers
inv = {n: rc for rc, n in num.items()}

val = {}
rows = []
for line in open(sys.argv[2]).read().split('\n')[1:]:
    if not line: continue
    w1, w2, bk, stm, v = line.split(',')
    w = frozenset(x for x in (int(w1), int(w2)) if x)
    val[(w, int(bk), stm)] = int(v)
    rows.append((w, int(bk), stm))

def key_of(pos):
    w = frozenset(num[p] for p, v in pos.board.items() if v == 'wk')
    b = [num[p] for p, v in pos.board.items() if v == 'bk']
    return (w, b[0] if b else None, 'W' if pos.side == ref.WHITE else 'B')

bad = checked = 0
for w, bk, stm in rng.sample(rows, min(samples, len(rows))):
    pieces = {inv[x]: 'wk' for x in w}
    pieces[inv[bk]] = 'bk'
    pos = ref.Position(board, pieces, ref.WHITE if stm == 'W' else ref.BLACK)
    succ = []  # (kind, depth) of each successor from its own mover's view; None = no pieces
    for m in ref.legal_moves(pos):
        q = ref.apply_move(pos, m)
        mover = q.side
        if not any(v[0] == mover for v in q.board.values()):
            succ.append(('L', 0)); continue
        k = key_of(q); v = val[k]
        if v == 0 and not ref.legal_moves(q): succ.append(('L', 0))
        else: succ.append(('D', 0) if v == 0 else (('W', v) if v > 0 else ('L', -v)))
    v = val[(w, bk, stm)]
    if not succ: want = 0           # no move: lost in 0 (stored as 0)
    else:
        losses = [d for k, d in succ if k == 'L']
        if losses: want = min(losses) + 1
        elif all(k == 'W' for k, d in succ): want = -(max(d for k, d in succ) + 1)
        else: want = 0
    checked += 1
    if want != v:
        bad += 1
        if bad < 4: print('MISMATCH', sorted(w), bk, stm, 'stored', v, 'implied', want)
print('%s: %d positions spot-checked, %d inconsistent' % (sys.argv[1], checked, bad))
