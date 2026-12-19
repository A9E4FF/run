#!/bin/sh
# Solve 2 kings against 1 on every board 4x4 .. 18x18 and build the page:  sh endgames_page/solve_all.sh OUTDIR [JOBS]
# About 35 s on 4 cores; needs g++, python3.  OUTDIR gets the tables (T_*.bin), stats (s_*.json) and the page (page/).
# Boards: every X <= Y in 4..18 with the colouring "o"; odd x odd boards also with "e" (with an even side the two colourings are the same game).
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
OUT=${1:-/tmp/kings_tables}; JOBS=${2:-6}
mkdir -p "$OUT"
g++ -std=c++14 -O2 -o "$OUT/kings_big" "$ROOT/engine/tools/kings_big.cpp"
for x in 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18; do
  for y in 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18; do
    [ $y -lt $x ] && continue
    echo "$x $y 1"
    [ $((x % 2)) -eq 1 ] && [ $((y % 2)) -eq 1 ] && echo "$x $y 0"
  done
done | xargs -P "$JOBS" -L 1 sh -c '"$0/kings_big" $1 $2 $3 "$0" >/dev/null' "$OUT"
python3 "$ROOT/endgames_page/build.py" "$OUT" "$OUT/page"
