# 2 kings against 1 king on 5x5 to 5x12, 6x6 to 6x12 and 7x7 to 7x12 (both colourings)

Exact retrograde analysis with the engine's own rules (`engine/tools/kings_solve.cpp`). Kings only, so the king
restriction does not apply; no move limit and no repetition rule; a side that cannot move has lost; a capture is
compulsory and the largest one must be played. "o" = squares with (rank+file) odd are dark (classic colouring), "e" = even,
counted from the top-left corner. White is the side with 2 kings. Values count plies. Every table was checked
position by position against an independent solver built on `rules/frisian_ref.py`
(`engine/tools/kings_check.py`): 0 mismatches over all 28,980 positions.

Run: `make -C engine/tools kings_solve && cd engine && tools/kings_solve frisian7x7e out.csv`
(CSV columns: white king, white king (0 for 1 king against 1), black king, side to move, value from the side to move: +d win in d plies, -d loss, 0 draw, a position without a move is a loss in 0;
squares numbered row by row from the top, from 1).

## White (2 kings) to move

| board | positions | won | drawn | lost | longest win | won within 7 moves (13 plies) |
|---|---|---|---|---|---|---|
| 5x5o (12 sq) | 660 | 652 | 8 | 0 | 15 plies (8 moves) | 632 |
| 5x5e (13 sq) | 858 | 638 | 220 | 0 | 5 plies | 638 |
| 7x7o (24 sq) | 6072 | 5968 | 104 | 0 | 13 plies (7 moves) | 5968 |
| 7x7e (25 sq) | 6900 | 6796 | 104 | 0 | 15 plies (8 moves) | 6780 |

Quiet positions only (no capture available to either side):

| board | quiet positions | won | drawn |
|---|---|---|---|
| 5x5o | 264 | 264 | 0 |
| 5x5e | 270 | 120 | 150 |
| 7x7o | 2028 | 2020 | 8 |
| 7x7e | 2182 | 2174 | 8 |

## Black (1 king) to move

| board | positions | Black wins | drawn | Black loses | longest loss |
|---|---|---|---|---|---|
| 5x5o | 660 | 40 (in 1 ply: the lone king takes both) | 212 | 408 | 16 plies |
| 5x5e | 858 | 136 (within 3 plies) | 500 | 222 | 6 plies |
| 7x7o | 6072 | 824 (in 1 ply) | 1956 | 3292 | 14 plies |
| 7x7e | 6900 | 1224 (within 3 plies) | 1968 | 3708 | 16 plies |

Quiet positions with Black to move are never won for Black: 5x5o 264 lost; 5x5e 190 drawn, 80 lost; 7x7o 108 drawn, 1920 lost;
7x7e 92 drawn, 2090 lost.

## 1 king against 1 king

Drawn unless a capture is forced: on 5x5o and 7x7o the side to move either captures (a win in 1 ply) or the position is drawn.
On 5x5e and 7x7e there are also a few positions (4 each) where the side to move must step into a capture and loses in 2 plies,
and wins in 3 plies.

## Reading

- On the classic colouring (o) White wins every quiet position with the move on 5x5 and almost all on 7x7 (8 draws).
- The even colouring (e) of 5x5 is very different: 13 squares, 150 of 270 quiet White-to-move positions are drawn.
- 7x7 matches the 7-move rule closely: on 7x7o every win fits in 7 White moves; on 7x7e 16 White-to-move positions need 8.
- These tables count plies from the position given. How Art. 18 counts the 7 moves (from the start of the 2 against 1 phase)
  decides which positions the rule turns into draws.

## Master table: all boards solved (2 kings against 1 king)

Board = files x ranks and colouring. "2K" = the side with 2 kings (White). WtM = White (2K) to move, BtM = lone king to move.
"quiet" = neither side has a capture. 7 moves = White moves counted from the given position.

| board | dark sq. | WtM quiet won | quiet drawn | WtM all won | longest win (moves) | won in 7 moves | BtM quiet: 2K wins | BtM quiet drawn |
|---|---|---|---|---|---|---|---|---|
| 5x5 odd | 12 | 100.0% | 0 | 98.8% | 8 | 95.8% | 100.0% | 0.0% |
| 5x5 even | 13 | 44.4% | 150 | 74.4% | 3 | 74.4% | 29.6% | 70.4% |
| 5x6 odd | 15 | 100.0% | 0 | 98.5% | 8 | 98.3% | 97.4% | 2.6% |
| 5x6 even | 15 | 100.0% | 0 | 98.5% | 8 | 98.3% | 97.4% | 2.6% |
| 5x7 odd | 17 | 99.4% | 4 | 97.7% | 7 | 97.7% | 96.9% | 3.1% |
| 5x7 even | 18 | 99.5% | 4 | 98.8% | 5 | 98.8% | 96.6% | 3.4% |
| 5x8 odd | 20 | 99.5% | 6 | 98.7% | 6 | 98.7% | 96.9% | 3.1% |
| 5x8 even | 20 | 99.5% | 6 | 98.7% | 6 | 98.7% | 96.9% | 3.1% |
| 5x9 odd | 22 | 99.3% | 12 | 98.4% | 6 | 98.4% | 96.5% | 3.5% |
| 5x9 even | 23 | 99.4% | 10 | 98.6% | 6 | 98.6% | 98.1% | 1.9% |
| 5x10 odd | 25 | 99.4% | 15 | 98.5% | 6 | 98.5% | 96.9% | 3.1% |
| 5x10 even | 25 | 99.4% | 15 | 98.5% | 6 | 98.5% | 96.9% | 3.1% |
| 5x11 odd | 27 | 99.4% | 20 | 98.3% | 7 | 98.3% | 95.7% | 4.3% |
| 5x11 even | 28 | 99.6% | 16 | 98.9% | 6 | 98.9% | 97.8% | 2.2% |
| 5x12 odd | 30 | 99.5% | 23 | 98.8% | 7 | 98.8% | 96.2% | 3.8% |
| 5x12 even | 30 | 99.5% | 23 | 98.8% | 7 | 98.8% | 96.2% | 3.8% |
| 6x6 odd | 18 | 78.9% | 172 | 88.5% | 6 | 88.5% | 62.7% | 37.3% |
| 6x6 even | 18 | 78.9% | 172 | 88.5% | 6 | 88.5% | 62.7% | 37.3% |
| 6x7 odd | 21 | 99.7% | 4 | 98.5% | 7 | 98.5% | 96.2% | 3.8% |
| 6x7 even | 21 | 99.7% | 4 | 98.5% | 7 | 98.5% | 96.2% | 3.8% |
| 6x8 odd | 24 | 99.8% | 4 | 98.8% | 6 | 98.8% | 96.9% | 3.1% |
| 6x8 even | 24 | 99.8% | 4 | 98.8% | 6 | 98.8% | 96.9% | 3.1% |
| 6x9 odd | 27 | 99.7% | 10 | 98.7% | 7 | 98.7% | 97.0% | 3.0% |
| 6x9 even | 27 | 99.7% | 10 | 98.7% | 7 | 98.7% | 97.0% | 3.0% |
| 6x10 odd | 30 | 99.7% | 14 | 98.8% | 7 | 98.8% | 96.7% | 3.3% |
| 6x10 even | 30 | 99.7% | 14 | 98.8% | 7 | 98.8% | 96.7% | 3.3% |
| 6x11 odd | 33 | 99.6% | 22 | 98.7% | 8 | 98.7% | 96.5% | 3.5% |
| 6x11 even | 33 | 99.6% | 22 | 98.7% | 8 | 98.7% | 96.5% | 3.5% |
| 6x12 odd | 36 | 99.7% | 28 | 98.8% | 7 | 98.8% | 96.2% | 3.8% |
| 6x12 even | 36 | 99.7% | 28 | 98.8% | 7 | 98.8% | 96.2% | 3.8% |
| 7x7 odd | 24 | 99.6% | 8 | 98.3% | 7 | 98.3% | 94.7% | 5.3% |
| 7x7 even | 25 | 99.6% | 8 | 98.5% | 8 | 98.3% | 95.8% | 4.2% |
| 7x8 odd | 28 | 99.7% | 11 | 98.7% | 8 | 98.7% | 95.6% | 4.4% |
| 7x8 even | 28 | 99.7% | 11 | 98.7% | 8 | 98.7% | 95.6% | 4.4% |
| 7x9 odd | 31 | 99.6% | 18 | 98.5% | 7 | 98.5% | 94.5% | 5.5% |
| 7x9 even | 32 | 99.7% | 18 | 98.8% | 7 | 98.8% | 96.2% | 3.8% |
| 7x10 odd | 35 | 99.7% | 23 | 98.9% | 8 | 98.9% | 96.1% | 3.9% |
| 7x10 even | 35 | 99.7% | 23 | 98.9% | 8 | 98.9% | 96.1% | 3.9% |
| 7x11 odd | 38 | 99.7% | 28 | 98.7% | 7 | 98.7% | 95.2% | 4.8% |
| 7x11 even | 39 | 99.7% | 28 | 99.0% | 8 | 99.0% | 96.7% | 3.3% |
| 7x12 odd | 42 | 99.7% | 35 | 98.9% | 9 | 98.9% | 96.0% | 4.0% |
| 7x12 even | 42 | 99.7% | 35 | 98.9% | 9 | 98.9% | 96.0% | 4.0% |

On boards with an even side (any 6, 8, 10 or 12) the two colourings are the same game (reflecting the board along the even side swaps them, and with kings only the direction of play does not matter), so their rows are identical. Only boards with both sides odd (5, 7, 9 or 11 by 5, 7, 9 or 11) have two different colourings. Every board was checked position by position against the independent
solver (`engine/tools/kings_check.py`): 0 mismatches. Solving all 42 boards takes about 10 seconds (`sh endgames_page/solve_all.sh OUTDIR`), the checker about 25 seconds on 4 cores.

Two boards stand out: 5x5 even (only 44.4% of the quiet White-to-move positions are won) and 6x6 (78.9% won, 172 of 816 quiet positions drawn);
on every other board 99.3% to 100% are won.

## Local page

`docs/kings_endgames_small.html` is a self-contained page (no network needed) in the style of the 10x10 to 16x16 endgames page: trainer
(play either side, move outcomes, 7-move rule counter), overview (win lengths, where the lone king stands), drawn quiet positions and
longest wins, for every solved board, and a master table that compares all boards (the first tab). Rebuild it with `sh endgames_page/solve_all.sh OUTDIR   (solves every board, then runs endgames_page/build.py)`.
