First working version of the Frisian draughts engine, built on Scan 3.1 (GPL-3.0) with its pattern evaluation replaced by a summed-vector network.

**Strength, honestly:** my own quick check (depth 8, 400 games) put the new evaluation about 17 Elo (± about 30) below the original Scan evaluation. The maintainer's longer matches below found it level with Scan. It is about 13% slower in nodes per second. The network was trained on only 1.1M positions labelled by the original evaluation, so it cannot be much better than that evaluation yet.

**Update, matches by the maintainer (hub_match, fixed depth, same 95 book openings played with both colours, 190 games each, no invalid games):**

| Run | Depth | New engine +/=/- | Score | Elo difference to Scan (95% interval) |
|---|---|---|---|---|
| 20261130-233059 | 10 | 74 / 54 / 62 | 53.2% | +22 (-27 to +71; -18 to +59 by position-cluster bootstrap) |
| 20261130-233159 | 14 | 56 / 84 / 50 | 51.6% | +11 (-38 to +60; -24 to +46 by position-cluster bootstrap) |

The hub_match "Elo vs field" column shows half of these values (+11 and +5.5), because it spreads the difference over both engines. Both runs are fixed-depth, so they ignore speed (the new evaluation is about 13% slower in nodes per second), and both are statistically indistinguishable from equal strength. Both runs use the same 95 openings, so they are not independent. No equal-time match has been run yet.

**Rules:** Scan's Frisian move generator matches an independent implementation of the official rules (perft depths 1 to 6 and about 290,000 random-playout positions, no differences). Not yet checked: the 1 king and 2 kings against 1 king end rules (Scan also draws on a 3-fold repetition, which the official rules do not have).

**Windows files:** cross-compiled on Linux with MinGW-w64. The maintainer's matches above ran on Windows, but I do not know whether they used this exact `scan.exe` or their own build; the data generator, trainer and launcher have not been tested on Windows. They need a CPU with BMI2. Source: this repository.

**Contents:** `scan.exe` (run `scan.exe hub` for the Hub protocol), the network `data/eval_frisian.net`, the opening book, the trainer, the data generator and its launcher. See `README.md`.
