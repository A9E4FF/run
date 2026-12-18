# Frisian draughts engine (rún)

One engine for four variants, chosen in `engine/scan.ini` with `variant = ...`:

| variant | board | rules | evaluation |
|---|---|---|---|
| `frisian10` | 10 x 10 | Frisian | summed-vector network `data/eval_frisian10.net`, opening book `data/book_frisian10` |
| `frisian12` | 12 x 12 | Frisian | summed-vector network `data/eval_frisian12.net` (transferred from the 10 x 10 net, see `engine/tools/transfer_net.py`) |
| `frisianN`, `frisianXxY` | N x N or X files x Y ranks, 5 to 12 each (`frisian8`, `frisian7x9`, ...) | Frisian | material only (no network trained yet) |
| `maleys10`  | 10 x 10 | Maleys (Malay draughts) | material only |

A board can end in `o` or `e` (`frisian7x9e`): dark squares are those with (rank + file) odd (`o`, the default and the
classic colouring) or even (`e`), counting from the top-left corner with White at the bottom. On boards with an odd side
both colourings are legal boards; X + Y odd boards are not symmetric between the sides.

The engine is Scan 3.1 by Fabien Letouzey (GPL-3.0, see `engine/UPSTREAM.md`) with its evaluation replaced and the
board size made a setting. The 12 x 12 frame is kept for every board size, so the same bitboard code runs all boards.

## Layout

| Path | What |
|---|---|
| `engine/src/` | the engine: search, move generation, positions, evaluation (`eval.cpp`, `nnet10.*`, `nnet12.*`), `gen_malays.cpp` for Maleys |
| `engine/data/` | opening book and networks |
| `engine/tools/` | `perft` (move counts, random games), `difftest` (10 x 10 rules check), `bookdump`, `datagen`, `trainer`, `match72`, and the Python helpers `check_walk.py` and `transfer_net.py` |
| `engine/tools/legacy/` | the original Scan pattern evaluation, only used for the first round of training labels |
| `rules/` | independent Python reference of the rules (`frisian_ref.py`, with the Maleys rules behind a flag), an array-based C++ move generator for 10 and 12 (`movegen.cpp`), hand-checked positions |
| `tests/run_all.sh` | all the checks below |
| `tools/hub_match_patch/` | changes to the hub_match tool (random start positions from a book) |
| `docs/` | the 10 x 10 project's README and release notes |

## Build and run

    make -C engine/src            # builds engine/scan
    make -C engine/tools          # perft, difftest and the other tools
    cd engine && ./scan           # text mode; ./scan hub for the Hub protocol

`scan.ini` selects the variant and the book. The `data/` files are read relative to the engine folder.

## Checks

    sh tests/run_all.sh
    sh tests/sizes.sh [DEPTH] [GAMES]   # all 128 boards 5..12 x 5..12, both colourings (about 1 minute)

- perft node counts from the start position for all four variants;
- random games in which every position's legal moves are compared with the Python reference;
- the 10 x 10 Frisian rules against the independent array implementation (`difftest`).

Reference node counts (start position): Frisian 8 x 8: 7, 49, 302, 1318, 5682, 22534 (depths 1-6); Frisian 10 x 10:
9, 81, 658, 3874, 21265, 102431 (as in Scan); Frisian 12 x 12: 11, 121, 1222, 9246, 64093, 372511; Maleys 10 x 10:
9, 25, 128, 606, 3091 (depths 1-5).

## Rules as implemented

Frisian (all sizes): men move one diagonal step forward; men capture in all eight directions and capture backwards too;
kings move along the diagonals and capture in all eight directions, flying; captured pieces stay on the board until the
sequence ends; the greatest-value capture is mandatory (a man counts 1000, a king 1999), and a king capture of equal value
is preferred; a king may make three quiet moves in a row, not a fourth while its side still has men. The start position
has (Y - 2) / 2 rows of men per side, rounded down (3 on 8 x 8, 4 on 10 x 10, 5 on 12 x 12, 3 on a board with 9 ranks), so
2 rows (even Y) or 3 rows (odd Y) stay free between the sides.

Maleys (from the rules sheet): the same as Frisian, except that
- a man captures only over an enemy piece with an empty square between the man and the piece (the man lands on the empty square beyond it);
- a king captures only if at least one empty square lies between it and the enemy piece;
- a king also moves along rows and columns;
- a side that still has pieces but no legal move wins.

## Open points

- The king's value and the 8 x 8 setup are assumptions (see the open questions in the thread).
- The 12 x 12 network was transferred from the 10 x 10 network without training on 12 x 12 positions.
- Not ported: the endgame bitbases, the 10 x 10 legacy datagen launcher (Windows), `selfmatch`, and the 72-square
  Windows executable from the 12 x 12 project (a build product, rebuilt by `make`).
