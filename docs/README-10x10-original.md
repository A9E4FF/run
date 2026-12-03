# FrisianDraughts

A Frisian draughts engine based on Scan 3.1 by Fabien Letouzey (GPL-3.0, see
`scan/UPSTREAM.md`).  Scan already plays the Frisian variant; here its pattern
evaluation is replaced by a **summed-vector network** and the tools to train it
are added.

## Layout

| Path | What |
|---|---|
| `scan/src/` | the engine (Scan 3.1 + new evaluation `nnet.hpp/.cpp`, `eval.cpp`) |
| `scan/data/` | `book_frisian` (opening book), `eval_frisian.net` (the network) |
| `scan/tools/` | trainer, data generator, test and helper programs (below) |
| `scan/tools/legacy/` | the original Scan pattern evaluation, used only to make the very first training labels |
| `hub_match_patch/` | changes to the user's hub_match tool (random start positions from a book) |

Build the engine: `cd scan/src && make` (g++ with `-mbmi2`; remove that flag for CPUs without BMI2,
the code then falls back to a slower path).  Run it from the `scan` folder: `./src/scan hub`
(Hub protocol) or `./src/scan` (text mode); `scan.ini` selects `variant = frisian`.

## The evaluation (`scan/src/nnet.hpp`)

9 overlapping 4x4 windows (3x3 grid, stride 3, 8 dark squares each, 3^8 = 6561 states of
empty / own man / opponent man).  Each state has a vector of 32 values; the nine vectors, one
vector per king (own/opponent, square) and a bias are summed, passed through a clipped ReLU, and
a dot product with an output vector gives the score.  Added directly: a material table indexed by
(own men, own kings, opponent men, opponent kings), a table for the king-restriction counters of both
sides, and one for men one or two steps from promotion.  All of it is seen from the side to move, in men
(the engine multiplies by 100).  The sum is currently recomputed per position (about 30 ns for the
features and 55 ns for the vectors); updating it incrementally per move is the next optimisation.

## Training

    make -C scan/tools                      # trainer, datagen, datagen_legacy, ... (add -j)

1. **Round 0 labels** from the original Scan evaluation (needs `tools/legacy/data/eval_frisian`; run from that folder):

       cd scan/tools/legacy
       ../datagen_legacy --out D:/data/gen0 --processes 9 --games 3000 --depth 8 --seed 100 \
           --openings ../frisian_book_6-14_60.txt

   `--processes P` starts P copies of the program (own seed, files `<out>_<seed>.bin` and `.log`);
   one process is one search thread.  About 1,500 positions per second per process at depth 8 (one game
   is about 60 stored positions).  The Windows launcher code (`CreateProcess`) is written but has not been compiled or run yet.
2. **Train**:

       scan/tools/trainer --out new.net --data D:/data/gen0_101.bin --data ... --epochs 10 --threads 8

   `--lambda` mixes the search score (1.0) with the game result (0.0), default 0.75; `--init old.net`
   continues from a net; `--lr`, `--lr-end`, `--scale` are described at the top of `trainer.cpp`.
3. **Install**: copy `new.net` to `scan/data/eval_frisian.net`.
4. **Next round**: run `datagen` (not `_legacy`) from the `scan` folder so the labels come from the new net,
   train on the new data (optionally plus the old), install, repeat.

`scan/tools/selfmatch` plays the new net against the original evaluation at equal search depth
(a fast sanity check; real strength tests at equal time are done with hub_match).

## Rules check

`scan/tools/difftest.cpp` compares Scan's Frisian move generator with an independent array-based
implementation of the official rules (perft from the start position and random playouts comparing the
full move set at every ply):

    make -C scan/tools difftest
    cd scan && ./tools/difftest perft 6
    cd scan && ./tools/difftest random 1000 1

## Start positions from the book

`scan/tools/bookdump` samples balanced start positions from `book_frisian`; see the top of
`bookdump.cpp`.  `frisian_book_6-14_60.txt` has 13,561 of them.

## Windows: standalone data generator

`scan/tools/Makefile.win` builds static `.exe` files with MinGW-w64 (`mingw32-make -f Makefile.win` in `scan\tools`).
`gen_launcher.exe` (double-click or run from a console) starts 9 `datagen.exe` processes in parallel, shows combined
progress and stops at the target (default 5,000,000 positions; output in `scan\gen_data\gen_<seed>.bin`, re-running
continues).  Options: `--processes 9 --target 5000000 --depth 8 --legacy` (round 0, labels from the original Scan
evaluation via `datagen_legacy.exe`), `--out-dir`, `--openings`, `--seed`, `--tt`.
