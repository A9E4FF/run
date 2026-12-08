"""Positions for the trainer: Lidraughts FEN in, rún hub strings and legal moves out.

Built on the reference rules in rules/frisian_ref.py (10 x 10 Frisian)."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rules"))
import frisian_ref as fr  # noqa: E402

N = 10
SQUARES = N * N // 2


def rc(num):
    return fr._num_to_rc(N, num)


def num(p):
    return fr.Position.square_number(N, p)


def from_fen(fen):
    """Lidraughts FEN 'W:W31,K45:B1,2' (ranges like 1-5 allowed) -> Position."""
    parts = fen.strip().split(":")
    side = fr.WHITE if parts[0].upper().startswith("W") else fr.BLACK
    board = {}
    for part in parts[1:]:
        if not part:
            continue
        colour = fr.WHITE if part[0].upper() == "W" else fr.BLACK
        body = part[1:]
        if not body:
            continue
        for tok in body.split(","):
            tok = tok.strip()
            if not tok:
                continue
            king = tok[0].upper() == "K"
            if king:
                tok = tok[1:]
            tok = tok.split(".")[0]
            if "-" in tok:
                a, b = tok.split("-")
                nums = range(int(a), int(b) + 1)
            else:
                nums = [int(tok)]
            for n_ in nums:
                board[rc(n_)] = colour + ("k" if king else "m")
    return fr.Position(N, board, side)


def to_fen(pos):
    out = ["W" if pos.side == fr.WHITE else "B"]
    for colour in (fr.WHITE, fr.BLACK):
        toks = []
        for n_ in range(1, SQUARES + 1):
            pc = pos.board.get(rc(n_))
            if pc and pc[0] == colour:
                toks.append(("K" if pc[1] == "k" else "") + str(n_))
        out.append(colour.upper() + ",".join(toks))
    return ":".join(out)


def to_hub(pos):
    chars = {"wm": "w", "bm": "b", "wk": "W", "bk": "B"}
    s = "W" if pos.side == fr.WHITE else "B"
    for n_ in range(1, SQUARES + 1):
        s += chars.get(pos.board.get(rc(n_)), "e")
    return s


def move_hub(move):
    start, end, taken = move
    if not taken:
        return "%d-%d" % (num(start), num(end))
    return "%dx%d" % (num(start), num(end)) + "".join("x%d" % c for c in sorted(num(q) for q in taken))


def move_label(move):
    """Lidraughts style: 32-27, 27x18."""
    start, end, taken = move
    return "%d%s%d" % (num(start), "x" if taken else "-", num(end))


def parse_hub_move(pos, s):
    for m in fr.legal_moves(pos):
        if move_hub(m) == s:
            return m
    # tolerate a different order of the captured squares
    parts = s.replace("-", "x").split("x")
    for m in fr.legal_moves(pos):
        if num(m[0]) == int(parts[0]) and num(m[1]) == int(parts[1]) and \
                sorted(num(q) for q in m[2]) == sorted(int(x) for x in parts[2:]):
            return m
    return None


def counts(pos):
    c = {"wm": 0, "wk": 0, "bm": 0, "bk": 0}
    for pc in pos.board.values():
        c[pc] += 1
    return c


def streaks(pos):
    """King quiet-move counts, for the dots Lidraughts draws on kings: {square: count}."""
    out = {}
    for side in (fr.WHITE, fr.BLACK):
        st = pos.streak.get(side)
        if st:
            out[num(st[0])] = st[1]
    return out
