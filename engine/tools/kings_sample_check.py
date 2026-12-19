#!/usr/bin/env python3
"""Spot check of a kings_big table (.bin) with the independent Python rules (for boards too big for kings_check.py).

    python3 kings_sample_check.py BOARD TABLE.bin [SAMPLES [SEED]]       BOARD as for frisian_ref.py (4x7e, 18x18o, ...)

For random positions the legal moves come from rules/frisian_ref.py and the stored value must follow from the stored values
of the successors (a side without a move or without pieces has lost): a win in d plies needs a lost successor at d-1 and none
shorter, a loss in d plies needs all successors won, the longest at d-1, and a draw needs no lost successor and at least one
successor that is not won.  If this holds everywhere the table is the exact solution; a sample gives strong evidence.
Squares in the table are numbered from 0; the reference numbers them from 1.
"""
import os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "rules"))
import frisian_ref as ref

board = ref.parse_board(sys.argv[1])
samples = int(sys.argv[3]) if len(sys.argv) > 3 else 3000
rng = random.Random(int(sys.argv[4]) if len(sys.argv) > 4 else 1)
num = ref.start_position(board).numbers
inv = {n: rc for rc, n in num.items()}
S = len(num)
raw = open(sys.argv[2], 'rb').read()
n2 = S * (S - 1) // 2 * S * 2
assert len(raw) == n2 + S * S * 2, 'table size does not match the board'

def get(w, k, stm):  # w: frozenset of 1-based squares, k 1-based, stm 'W'/'B'
    st = 0 if stm == 'W' else 1
    if len(w) == 2:
        a, b = sorted(x - 1 for x in w)
        i = ((b * (b - 1) // 2 + a) * S + (k - 1)) * 2 + st
    else:
        i = n2 + ((next(iter(w)) - 1) * S + (k - 1)) * 2 + st
    v = raw[i]; v = v - 256 if v > 127 else v
    return 0 if v == -127 else v

def key_of(pos):
    w = frozenset(num[p] for p, v in pos.board.items() if v == 'wk')
    b = [num[p] for p, v in pos.board.items() if v == 'bk']
    return (w, b[0], 'W' if pos.side == ref.WHITE else 'B')

bad = checked = 0
for _ in range(samples):
    want_decided = rng.random() < 0.5  # half of the sample is positions with a decided result (wins and losses)
    for _try in range(2000):
        if rng.random() < 0.9:
            w = frozenset(rng.sample(range(1, S + 1), 2))
        else:
            w = frozenset(rng.sample(range(1, S + 1), 1))
        k = rng.choice([x for x in range(1, S + 1) if x not in w])
        stm = rng.choice('WB')
        if not want_decided or get(w, k, stm) != 0: break
    pieces = {inv[x]: 'wk' for x in w}
    pieces[inv[k]] = 'bk'
    pos = ref.Position(board, pieces, ref.WHITE if stm == 'W' else ref.BLACK)
    succ = []
    for m in ref.legal_moves(pos):
        q = ref.apply_move(pos, m)
        mover = q.side
        if not any(v[0] == mover for v in q.board.values()):
            succ.append(('L', 0)); continue
        v = get(*key_of(q))
        if v == 0 and not ref.legal_moves(q): succ.append(('L', 0))
        else: succ.append(('D', 0) if v == 0 else (('W', v) if v > 0 else ('L', -v)))
    v = get(w, k, stm)
    if not succ: want = 0
    else:
        losses = [d for kk, d in succ if kk == 'L']
        if losses: want = min(losses) + 1
        elif all(kk == 'W' for kk, d in succ): want = -(max(d for kk, d in succ) + 1)
        else: want = 0
    checked += 1
    if want != v:
        bad += 1
        if bad < 4: print('MISMATCH', sorted(w), k, stm, 'stored', v, 'implied', want)
print('%s: %d positions spot-checked, %d inconsistent' % (sys.argv[1], checked, bad))
