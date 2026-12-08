#!/usr/bin/env python3
"""Turn an error-set CSV (from the loss review) into trainer drills.

Keeps the endgame and kings-on-board errors, re-scores each position with rún and sorts them into
  convert: you were winning (rún >= +1.0 for you): win it against full-strength rún;
  hold:    the position was level (-0.6 .. +1.0):   don't lose it.

usage: build_drills.py ERRORS.csv [OUT.json] [--depth 16] [--all-phases]
"""

import argparse
import csv
import json
import os
import sys

import board as bd
import engine as eng

HERE = os.path.dirname(os.path.abspath(__file__))
PHASES = {"endgame", "kings on board"}


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("out", nargs="?", default=os.path.join(HERE, "data", "drills.json"))
    ap.add_argument("--depth", type=int, default=16)
    ap.add_argument("--all-phases", action="store_true")
    a = ap.parse_args(argv)

    rows = list(csv.DictReader(open(a.csv, newline="", encoding="utf-8")))
    e = eng.Engine()
    drills, seen = [], set()
    for i, r in enumerate(rows):
        if not a.all_phases and r["phase"] not in PHASES:
            continue
        fen = r["FEN before your move"]
        try:
            pos = bd.from_fen(fen)
        except Exception:
            continue
        key = bd.to_fen(pos)
        if key in seen or not bd.fr.legal_moves(pos):
            continue
        seen.add(key)
        res = e.search(bd.to_hub(pos), depth=a.depth)
        score = res["score"] or 0.0
        if score >= 1.0:
            kind = "convert"
        elif score >= -0.6:
            kind = "hold"
        else:
            continue
        c = bd.counts(pos)
        drills.append({
            "id": "d%04d" % i,
            "kind": kind,
            "fen": key,
            "side": "white" if pos.side == "w" else "black",
            "score": round(score, 2),
            "best": res["move"],
            "date": r["date"],
            "link": r["game link"],
            "opponent": r["opponent"],
            "move_number": r["move number"],
            "phase": r["phase"],
            "error_type": r["error type"],
            "you_played": r["you played"],
            "engine_move": r["engine move"],
            "game_score_before": r["score before"],
            "game_score_after": r["score after"],
            "pieces": c,
            "total": sum(c.values()),
        })
        if len(drills) % 25 == 0:
            sys.stderr.write("%d drills...\n" % len(drills))
    e.close()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(drills, f, indent=1)
    k = {}
    for d in drills:
        k[d["kind"]] = k.get(d["kind"], 0) + 1
    print("\nwrote %d drills to %s: %s" % (len(drills), a.out, k))


if __name__ == "__main__":
    main(sys.argv[1:])
