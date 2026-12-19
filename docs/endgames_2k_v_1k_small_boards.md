# 2 kings against 1 king on every board from 4x4 to 18x18 (both colourings)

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
## Master table: all boards 4x4 to 18x18 (2 kings against 1 king)

Board = files x ranks and colouring; with an even side the two colourings are the same game, so only "odd" is listed. "2K" = the side with 2 kings (White).
WtM = White (2K) to move, BtM = lone king to move. "quiet" = neither side has a capture. 7 moves = White moves counted from the given position.
Solved by `engine/tools/kings_big.cpp` (any X, Y in 4..18; about 35 s for all 148 boards on 4 cores).

| board | dark sq. | WtM quiet won | quiet drawn | WtM all won | longest win (moves) | won in 7 moves | BtM quiet: 2K wins | BtM quiet drawn |
|---|---|---|---|---|---|---|---|---|
| 4x4 odd | 8 | 82.6% | 16 | 90.5% | 8 | 88.1% | 78.3% | 21.7% |
| 4x5 odd | 10 | 100.0% | 0 | 99.7% | 7 | 99.7% | 100.0% | 0.0% |
| 4x6 odd | 12 | 100.0% | 0 | 99.4% | 5 | 99.4% | 100.0% | 0.0% |
| 4x7 odd | 14 | 99.0% | 4 | 98.4% | 5 | 98.4% | 99.8% | 0.2% |
| 4x8 odd | 16 | 99.1% | 6 | 98.7% | 5 | 98.7% | 98.4% | 1.6% |
| 4x9 odd | 18 | 99.1% | 8 | 98.8% | 5 | 98.8% | 98.8% | 1.2% |
| 4x10 odd | 20 | 99.1% | 12 | 98.8% | 5 | 98.8% | 97.4% | 2.6% |
| 4x11 odd | 22 | 99.1% | 16 | 98.6% | 6 | 98.6% | 96.3% | 3.7% |
| 4x12 odd | 24 | 99.2% | 20 | 98.6% | 6 | 98.6% | 95.2% | 4.8% |
| 4x13 odd | 26 | 99.2% | 24 | 98.6% | 7 | 98.6% | 95.0% | 5.0% |
| 4x14 odd | 28 | 99.3% | 28 | 98.6% | 7 | 98.6% | 94.4% | 5.6% |
| 4x15 odd | 30 | 99.4% | 32 | 98.6% | 8 | 98.6% | 94.4% | 5.6% |
| 4x16 odd | 32 | 99.4% | 36 | 98.7% | 9 | 98.4% | 94.0% | 6.0% |
| 4x17 odd | 34 | 99.5% | 40 | 98.7% | 9 | 98.0% | 94.2% | 5.8% |
| 4x18 odd | 36 | 99.5% | 44 | 98.7% | 9 | 97.2% | 94.0% | 6.0% |
| 5x5 odd | 12 | 100.0% | 0 | 98.8% | 8 | 95.8% | 100.0% | 0.0% |
| 5x5 even | 13 | 44.4% | 150 | 74.4% | 3 | 74.4% | 29.6% | 70.4% |
| 5x6 odd | 15 | 100.0% | 0 | 98.5% | 8 | 98.3% | 97.4% | 2.6% |
| 5x7 odd | 17 | 99.4% | 4 | 97.7% | 7 | 97.7% | 96.9% | 3.1% |
| 5x7 even | 18 | 99.5% | 4 | 98.8% | 5 | 98.8% | 96.6% | 3.4% |
| 5x8 odd | 20 | 99.5% | 6 | 98.7% | 6 | 98.7% | 96.9% | 3.1% |
| 5x9 odd | 22 | 99.3% | 12 | 98.4% | 6 | 98.4% | 96.5% | 3.5% |
| 5x9 even | 23 | 99.4% | 10 | 98.6% | 6 | 98.6% | 98.1% | 1.9% |
| 5x10 odd | 25 | 99.4% | 15 | 98.5% | 6 | 98.5% | 96.9% | 3.1% |
| 5x11 odd | 27 | 99.4% | 20 | 98.3% | 7 | 98.3% | 95.7% | 4.3% |
| 5x11 even | 28 | 99.6% | 16 | 98.9% | 6 | 98.9% | 97.8% | 2.2% |
| 5x12 odd | 30 | 99.5% | 23 | 98.8% | 7 | 98.8% | 96.2% | 3.8% |
| 5x13 odd | 32 | 99.5% | 30 | 98.6% | 8 | 98.5% | 95.2% | 4.8% |
| 5x13 even | 33 | 99.6% | 26 | 98.8% | 7 | 98.8% | 96.7% | 3.3% |
| 5x14 odd | 35 | 99.6% | 33 | 98.7% | 8 | 98.7% | 95.5% | 4.5% |
| 5x15 odd | 37 | 99.6% | 40 | 98.7% | 10 | 96.7% | 94.9% | 5.1% |
| 5x15 even | 38 | 99.7% | 36 | 98.8% | 8 | 98.8% | 96.0% | 4.0% |
| 5x16 odd | 40 | 99.7% | 43 | 98.8% | 9 | 98.1% | 95.3% | 4.7% |
| 5x17 odd | 42 | 99.7% | 50 | 98.8% | 11 | 88.3% | 95.0% | 5.0% |
| 5x17 even | 43 | 99.7% | 46 | 98.9% | 9 | 98.6% | 95.8% | 4.2% |
| 5x18 odd | 45 | 99.7% | 53 | 98.9% | 11 | 92.2% | 95.3% | 4.7% |
| 6x6 odd | 18 | 78.9% | 172 | 88.5% | 6 | 88.5% | 62.7% | 37.3% |
| 6x7 odd | 21 | 99.7% | 4 | 98.5% | 7 | 98.5% | 96.2% | 3.8% |
| 6x8 odd | 24 | 99.8% | 4 | 98.8% | 6 | 98.8% | 96.9% | 3.1% |
| 6x9 odd | 27 | 99.7% | 10 | 98.7% | 7 | 98.7% | 97.0% | 3.0% |
| 6x10 odd | 30 | 99.7% | 14 | 98.8% | 7 | 98.8% | 96.7% | 3.3% |
| 6x11 odd | 33 | 99.6% | 22 | 98.7% | 8 | 98.7% | 96.5% | 3.5% |
| 6x12 odd | 36 | 99.7% | 28 | 98.8% | 7 | 98.8% | 96.2% | 3.8% |
| 6x13 odd | 39 | 99.7% | 32 | 98.9% | 8 | 98.7% | 96.3% | 3.7% |
| 6x14 odd | 42 | 99.7% | 38 | 99.0% | 9 | 98.5% | 96.1% | 3.9% |
| 6x15 odd | 45 | 99.8% | 44 | 99.0% | 9 | 96.6% | 96.1% | 3.9% |
| 6x16 odd | 48 | 99.8% | 50 | 99.0% | 10 | 93.9% | 96.0% | 4.0% |
| 6x17 odd | 51 | 99.8% | 56 | 99.1% | 10 | 90.4% | 96.1% | 3.9% |
| 6x18 odd | 54 | 99.8% | 62 | 99.1% | 10 | 86.9% | 96.0% | 4.0% |
| 7x7 odd | 24 | 99.6% | 8 | 98.3% | 7 | 98.3% | 94.7% | 5.3% |
| 7x7 even | 25 | 99.6% | 8 | 98.5% | 8 | 98.3% | 95.8% | 4.2% |
| 7x8 odd | 28 | 99.7% | 11 | 98.7% | 8 | 98.7% | 95.6% | 4.4% |
| 7x9 odd | 31 | 99.6% | 18 | 98.5% | 7 | 98.5% | 94.5% | 5.5% |
| 7x9 even | 32 | 99.7% | 18 | 98.8% | 7 | 98.8% | 96.2% | 3.8% |
| 7x10 odd | 35 | 99.7% | 23 | 98.9% | 8 | 98.9% | 96.1% | 3.9% |
| 7x11 odd | 38 | 99.7% | 28 | 98.7% | 7 | 98.7% | 95.2% | 4.8% |
| 7x11 even | 39 | 99.7% | 28 | 99.0% | 8 | 99.0% | 96.7% | 3.3% |
| 7x12 odd | 42 | 99.7% | 35 | 98.9% | 9 | 98.9% | 96.0% | 4.0% |
| 7x13 odd | 45 | 99.8% | 42 | 98.9% | 9 | 97.8% | 95.4% | 4.6% |
| 7x13 even | 46 | 99.7% | 48 | 99.0% | 9 | 98.9% | 96.1% | 3.9% |
| 7x14 odd | 49 | 99.8% | 53 | 99.0% | 10 | 94.2% | 95.8% | 4.2% |
| 7x15 odd | 52 | 99.8% | 58 | 99.0% | 11 | 77.5% | 95.6% | 4.4% |
| 7x15 even | 53 | 99.8% | 60 | 99.1% | 10 | 92.7% | 96.3% | 3.7% |
| 7x16 odd | 56 | 99.8% | 67 | 99.1% | 12 | 74.7% | 96.0% | 4.0% |
| 7x17 odd | 59 | 99.8% | 74 | 99.1% | 13 | 63.4% | 95.7% | 4.3% |
| 7x17 even | 60 | 99.8% | 76 | 99.2% | 11 | 75.6% | 96.4% | 3.6% |
| 7x18 odd | 63 | 99.9% | 83 | 99.2% | 15 | 64.0% | 96.1% | 3.9% |
| 8x8 odd | 32 | 99.8% | 12 | 98.9% | 8 | 98.9% | 95.7% | 4.3% |
| 8x9 odd | 36 | 99.7% | 20 | 98.9% | 7 | 98.9% | 95.7% | 4.3% |
| 8x10 odd | 40 | 99.8% | 26 | 99.0% | 7 | 99.0% | 96.1% | 3.9% |
| 8x11 odd | 44 | 99.8% | 34 | 99.0% | 8 | 99.0% | 96.1% | 3.9% |
| 8x12 odd | 48 | 99.8% | 42 | 99.1% | 9 | 98.2% | 96.2% | 3.8% |
| 8x13 odd | 52 | 99.8% | 52 | 99.1% | 10 | 90.6% | 96.2% | 3.8% |
| 8x14 odd | 56 | 99.8% | 62 | 99.2% | 11 | 78.4% | 96.2% | 3.8% |
| 8x15 odd | 60 | 99.8% | 74 | 99.2% | 12 | 66.9% | 96.1% | 3.9% |
| 8x16 odd | 64 | 99.9% | 84 | 99.2% | 14 | 61.7% | 96.2% | 3.8% |
| 8x17 odd | 68 | 99.9% | 92 | 99.3% | 17 | 57.5% | 96.4% | 3.6% |
| 8x18 odd | 72 | 99.9% | 102 | 99.3% | 24 | 54.6% | 96.5% | 3.5% |
| 9x9 odd | 40 | 99.7% | 32 | 98.8% | 9 | 97.2% | 95.0% | 5.0% |
| 9x9 even | 41 | 99.8% | 28 | 98.9% | 8 | 98.8% | 95.7% | 4.3% |
| 9x10 odd | 45 | 99.8% | 40 | 99.0% | 8 | 98.9% | 95.6% | 4.4% |
| 9x11 odd | 49 | 99.8% | 48 | 99.0% | 10 | 92.9% | 95.0% | 5.0% |
| 9x11 even | 50 | 99.8% | 52 | 99.1% | 7 | 99.1% | 96.2% | 3.8% |
| 9x12 odd | 54 | 99.8% | 60 | 99.2% | 9 | 98.7% | 96.0% | 4.0% |
| 9x13 odd | 58 | 99.8% | 70 | 99.1% | 12 | 65.1% | 95.6% | 4.4% |
| 9x13 even | 59 | 99.8% | 70 | 99.2% | 10 | 93.0% | 96.1% | 3.9% |
| 9x14 odd | 63 | 99.8% | 82 | 99.2% | 12 | 67.5% | 96.1% | 3.9% |
| 9x15 odd | 67 | 23.4% | 51376 | 55.6% | 11 | 55.0% | 1.4% | 98.6% |
| 9x15 even | 68 | 99.9% | 94 | 99.3% | 18 | 61.9% | 96.4% | 3.6% |
| 9x16 odd | 72 | 23.9% | 65319 | 55.4% | 10 | 55.0% | 1.4% | 98.6% |
| 9x17 odd | 76 | 17.4% | 85546 | 51.1% | 10 | 50.6% | 0.9% | 99.1% |
| 9x17 even | 77 | 99.9% | 122 | 99.3% | 17 | 55.9% | 96.4% | 3.6% |
| 9x18 odd | 81 | 18.2% | 105394 | 51.0% | 11 | 50.6% | 0.9% | 99.1% |
| 10x10 odd | 50 | 99.8% | 52 | 99.1% | 10 | 97.2% | 95.6% | 4.4% |
| 10x11 odd | 55 | 99.8% | 64 | 99.2% | 9 | 97.1% | 95.7% | 4.3% |
| 10x12 odd | 60 | 99.8% | 74 | 99.3% | 11 | 81.0% | 96.1% | 3.9% |
| 10x13 odd | 65 | 99.9% | 88 | 99.3% | 13 | 63.6% | 96.1% | 3.9% |
| 10x14 odd | 70 | 99.9% | 102 | 99.3% | 12 | 65.7% | 96.2% | 3.8% |
| 10x15 odd | 75 | 21.8% | 75915 | 54.5% | 16 | 52.8% | 1.1% | 98.9% |
| 10x16 odd | 80 | 16.2% | 101710 | 50.6% | 9 | 50.5% | 0.6% | 99.4% |
| 10x17 odd | 85 | 14.1% | 128262 | 48.7% | 9 | 48.6% | 0.5% | 99.5% |
| 10x18 odd | 90 | 12.8% | 158502 | 47.2% | 9 | 47.2% | 0.4% | 99.6% |
| 11x11 odd | 60 | 99.8% | 72 | 99.1% | 20 | 56.3% | 95.4% | 4.6% |
| 11x11 even | 61 | 99.8% | 84 | 99.2% | 10 | 97.0% | 95.7% | 4.3% |
| 11x12 odd | 66 | 99.9% | 92 | 99.3% | 11 | 73.4% | 95.9% | 4.1% |
| 11x13 odd | 71 | 15.2% | 67284 | 51.8% | 5 | 51.8% | 0.4% | 99.6% |
| 11x13 even | 72 | 99.9% | 114 | 99.3% | 11 | 68.1% | 96.1% | 3.9% |
| 11x14 odd | 77 | 19.1% | 84745 | 53.4% | 11 | 53.0% | 0.9% | 99.1% |
| 11x15 odd | 82 | 12.4% | 114020 | 48.4% | 5 | 48.4% | 0.3% | 99.7% |
| 11x15 even | 83 | 99.9% | 142 | 99.4% | 15 | 53.9% | 96.4% | 3.6% |
| 11x16 odd | 88 | 13.6% | 143138 | 48.6% | 8 | 48.6% | 0.4% | 99.6% |
| 11x17 odd | 93 | 10.1% | 180040 | 45.7% | 5 | 45.7% | 0.2% | 99.8% |
| 11x17 even | 94 | 14.3% | 177404 | 48.5% | 10 | 48.4% | 0.5% | 99.5% |
| 11x18 odd | 99 | 11.1% | 219957 | 45.8% | 10 | 45.7% | 0.3% | 99.7% |
| 12x12 odd | 72 | 99.9% | 108 | 99.3% | 19 | 56.7% | 96.1% | 3.9% |
| 12x13 odd | 78 | 17.0% | 90158 | 52.4% | 9 | 52.3% | 0.7% | 99.3% |
| 12x14 odd | 84 | 13.7% | 120780 | 50.0% | 9 | 50.0% | 0.4% | 99.6% |
| 12x15 odd | 90 | 11.7% | 156157 | 48.0% | 6 | 48.0% | 0.3% | 99.7% |
| 12x16 odd | 96 | 10.7% | 197066 | 46.4% | 8 | 46.4% | 0.2% | 99.8% |
| 12x17 odd | 102 | 9.5% | 245204 | 44.9% | 6 | 44.9% | 0.2% | 99.8% |
| 12x18 odd | 108 | 8.7% | 300240 | 43.8% | 6 | 43.8% | 0.2% | 99.8% |
| 13x13 odd | 84 | 10.7% | 124408 | 47.7% | 4 | 47.7% | 0.1% | 99.9% |
| 13x13 even | 85 | 13.5% | 124804 | 50.2% | 9 | 50.1% | 0.5% | 99.5% |
| 13x14 odd | 91 | 10.6% | 163066 | 47.5% | 6 | 47.5% | 0.2% | 99.8% |
| 13x15 odd | 97 | 8.8% | 206646 | 45.5% | 5 | 45.5% | 0.1% | 99.9% |
| 13x15 even | 98 | 10.5% | 209070 | 47.2% | 6 | 47.2% | 0.3% | 99.7% |
| 13x16 odd | 104 | 9.2% | 260275 | 45.2% | 6 | 45.2% | 0.2% | 99.8% |
| 13x17 odd | 110 | 7.6% | 320216 | 43.2% | 5 | 43.2% | 0.1% | 99.9% |
| 13x17 even | 111 | 8.8% | 324868 | 44.3% | 6 | 44.3% | 0.2% | 99.8% |
| 13x18 odd | 117 | 7.6% | 393940 | 42.6% | 6 | 42.6% | 0.1% | 99.9% |
| 14x14 odd | 98 | 9.2% | 212410 | 45.8% | 5 | 45.8% | 0.1% | 99.9% |
| 14x15 odd | 105 | 8.4% | 269623 | 44.8% | 6 | 44.8% | 0.2% | 99.8% |
| 14x16 odd | 112 | 7.9% | 337200 | 43.9% | 6 | 43.9% | 0.2% | 99.8% |
| 14x17 odd | 119 | 7.3% | 415732 | 42.7% | 6 | 42.7% | 0.1% | 99.9% |
| 14x18 odd | 126 | 6.7% | 507244 | 41.5% | 5 | 41.5% | 0.1% | 99.9% |
| 15x15 odd | 112 | 6.8% | 340128 | 42.8% | 4 | 42.8% | 0.0% | 100.0% |
| 15x15 even | 113 | 7.7% | 346196 | 43.9% | 5 | 43.9% | 0.2% | 99.8% |
| 15x16 odd | 120 | 6.9% | 427665 | 42.5% | 6 | 42.5% | 0.1% | 99.9% |
| 15x17 odd | 127 | 5.8% | 522782 | 41.1% | 5 | 41.1% | 0.1% | 99.9% |
| 15x17 even | 128 | 6.7% | 530572 | 42.1% | 6 | 42.1% | 0.2% | 99.8% |
| 15x18 odd | 135 | 5.9% | 639699 | 40.6% | 6 | 40.6% | 0.1% | 99.9% |
| 16x16 odd | 128 | 6.1% | 533912 | 41.3% | 5 | 41.3% | 0.1% | 99.9% |
| 16x17 odd | 136 | 5.6% | 655840 | 40.5% | 6 | 40.5% | 0.1% | 99.9% |
| 16x18 odd | 144 | 5.3% | 795872 | 39.7% | 6 | 39.7% | 0.1% | 99.9% |
| 17x17 odd | 144 | 4.7% | 799156 | 39.0% | 4 | 39.0% | 0.0% | 100.0% |
| 17x17 even | 145 | 5.1% | 812852 | 39.7% | 5 | 39.7% | 0.1% | 99.9% |
| 17x18 odd | 153 | 4.7% | 975938 | 38.7% | 6 | 38.7% | 0.1% | 99.9% |
| 18x18 odd | 162 | 4.2% | 1182816 | 37.7% | 5 | 37.7% | 0.0% | 100.0% |

## Findings

- Up to about 70 squares (everything up to 12x12) the two kings win 99%+ of the quiet positions, except 4x4 (82.6%), 5x5 even (44.4%) and 6x6 (78.9%).
- Boards with at most 8 files stay won up to 18 ranks; the longest win is 24 White moves (8x18).
- Wide and large boards flip to mostly drawn (9x15 odd 23% won, 11x13 odd 15%, 10x15 21.8%, 18x18 4.2%). Exceptions that stay won: 9x15 even, 9x17 even, 11x13 even, 11x15 even, 12x12, 10x14, 8x18.
- The 7-move rule matters on long boards: 11x11 56.3% and 12x12 56.7% of positions are won within 7 White moves.

## Verification

- kings_big tables equal the engine-rules solver (`kings_solve`) byte for byte on all 72 boards 5x5..12x12, and the existing 10x10, 12x12, 14x14 and 16x16 endgame tables on every position.
- Independent Python solver (`kings_check.py`): 0 mismatches on all boards up to 7x12.
- `kings_sample_check.py` (random positions against `rules/frisian_ref.py` moves): 0 inconsistencies on all boards, 6000 samples each.
- In the page, best-line replays of 5,920 random won positions on all 148 boards reproduce the stored lengths.

## Local page

`sh endgames_page/solve_all.sh OUTDIR` solves every board and writes `OUTDIR/page/kings_endgames.html` plus `data/` (one lazy-loaded file per board; keep `data/` next to the html). Trainer, overview, drawn positions, longest wins and a master table with a 4..18 colour grid.
