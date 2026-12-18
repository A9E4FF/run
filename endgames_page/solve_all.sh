#!/bin/sh
# Solve 2 kings against 1 on every board of the page and build it:  sh endgames_page/solve_all.sh OUTDIR
# (about 25 seconds in total; needs g++, make, python3).  Boards: every X x Y with 5 <= X <= Y <= 12, both colourings (72 boards).
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
OUT=${1:-/tmp/kings_tables}
mkdir -p "$OUT"
make -s -C "$ROOT/engine/src" && make -s -C "$ROOT/engine/tools" kings_solve
cd "$ROOT/engine"
for x in 5 6 7 8 9 10 11 12; do
  for y in 5 6 7 8 9 10 11 12; do
    [ $y -lt $x ] && continue
    [ $x -eq 6 ] && [ $y -eq 5 ] && continue
    for p in o e; do
      b=${x}x$y$p
      tools/kings_solve frisian$b "$OUT/k_$b.csv" "$OUT/s_$b.json" > /dev/null 2>&1
      [ "$CHECK" = 1 ] && python3 tools/kings_check.py $b "$OUT/k_$b.csv"
    done
  done
done
python3 "$ROOT/endgames_page/build.py" "$OUT/kings_endgames_small.html" "$OUT"/k_*.csv
