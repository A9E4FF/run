# 2 kings against 1 king on 5x5 and 7x7 (both colourings)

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

## Local page

`docs/kings_endgames_small.html` is a self-contained page (no network needed) in the style of the 10x10 to 16x16 endgames page: trainer
(play either side, move outcomes, 7-move rule counter), overview (win lengths, where the lone king stands), drawn quiet positions and
longest wins, for all four boards. Rebuild it with `python3 endgames_page/build.py docs/kings_endgames_small.html k_5x5o.csv k_5x5e.csv k_7x7o.csv k_7x7e.csv`.
