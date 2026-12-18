#!/usr/bin/env python3
"""Independent check of kings_solve: solve 2 kings v 1 king with the Python reference rules and compare with the CSV.

    python3 kings_check.py BOARD CSV        BOARD as for frisian_ref.py (5x5o, 7x7e, ...)
"""
import os
import sys
import itertools

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "rules"))
import frisian_ref as ref

board = ref.parse_board(sys.argv[1])
nx, ny, par = ref.spec(board)
squares = [(r, c) for r in range(ny) for c in range(nx) if (r + c) % 2 == par]

def key(pos):
    return (frozenset(p for p, v in pos.board.items() if v[0] == 'w'), frozenset(p for p, v in pos.board.items() if v[0] == 'b'), pos.side)

nodes = {}
def add(pos):
    k = key(pos)
    if k not in nodes:
        nodes[k] = pos
    return k

for side in (ref.WHITE, ref.BLACK):
    for k in squares:
        for a in squares:
            if a == k: continue
            add(ref.Position(board, {a: 'wk', k: 'bk'}, side))
            for b in squares:
                if b > a and b != k:
                    add(ref.Position(board, {a: 'wk', b: 'wk', k: 'bk'}, side))

succ = {}
for k, pos in list(nodes.items()):
    lst = []
    for m in ref.legal_moves(pos):
        q = ref.apply_move(pos, m)
        # a side without pieces has lost
        mover = q.side
        if not any(v[0] == mover for v in q.board.values()):
            lst.append(None)
        else:
            lst.append(add(q))
    succ[k] = lst

res = {}
for k, l in succ.items():
    if not l: res[k] = -0  # loss in 0
val = {k: ('L', 0) for k, l in succ.items() if not l}
for d in range(1, 200):
    new = {}
    for k, l in succ.items():
        if k in val: continue
        ls = [x for x in l if x is None or (x in val and val[x][0] == 'L')]
        if any((x is None and d == 1) or (x is not None and val[x][1] == d - 1) for x in ls):
            new[k] = ('W', d); continue
        if all(x is not None and x in val and val[x][0] == 'W' for x in l) and max(val[x][1] for x in l) == d - 1:
            new[k] = ('L', d)
    if not new and d > 3: break
    val.update(new)

bad = 0; n = 0
num = nodes[next(iter(nodes))].numbers
for line in open(sys.argv[2]).read().split('\n')[1:]:
    if not line: continue
    w1, w2, bk, stm, v = line.split(',')
    inv = {n_: rc for rc, n_ in num.items()}
    pc = {inv[int(w1)]: 'wk', inv[int(bk)]: 'bk'}
    if int(w2): pc[inv[int(w2)]] = 'wk'
    pos = ref.Position(board, pc, ref.WHITE if stm == 'W' else ref.BLACK)
    r = val.get(key(pos))
    mine = 0 if r is None else (r[1] if r[0] == 'W' else -r[1])
    n += 1
    if mine != int(v):
        bad += 1
        if bad < 5: print('MISMATCH', line, 'reference', mine)
print('%s: %d positions compared, %d mismatches' % (sys.argv[1], n, bad))
