# Fitting a human-like move chooser

- `hubscore.py`: score every legal move by searching the position after it (rún in Hub mode, `engine/scan hub`).
- `build.py`: replay PDN games (Lidraughts exports), score the positions, write jsonl.
- `stats.py`, `fit.py`, `mix.py`, `bandfit.py`, `evalfit.py`: baseline statistics, softmax and mixture fits, rating-band multipliers, held-out test.
- `mix_params.json`: fitted (T1, T2, w) for endgame / middlegame / opening.
Paths inside the scripts point at /tmp/r (the repo) and /tmp/w (work dir); adjust before use.
