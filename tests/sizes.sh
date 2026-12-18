#!/bin/sh
# Every board X x Y with X, Y in 5..12 and both dark-square colourings (o = (rank+file) odd, e = even):
# engine perft against the Python reference, and random games replayed in the reference.
#   sh tests/sizes.sh [DEPTH] [GAMES]        defaults: depth 4, 30 games
# Run from anywhere (needs g++, make, python3).  Prints one line per failing board and a summary.

ROOT=$(cd "$(dirname "$0")/.." && pwd)
DEPTH=${1:-4}
GAMES=${2:-30}
TMP=${TMPDIR:-/tmp}/run_engine_sizes
mkdir -p "$TMP"
make -s -C "$ROOT/engine/src" && make -s -C "$ROOT/engine/tools" perft || exit 1

cd "$ROOT/engine"
fail=0; n=0
for x in 5 6 7 8 9 10 11 12; do
  for y in 5 6 7 8 9 10 11 12; do
    for p in o e; do
      b=${x}x${y}${p}
      n=$((n+1))
      tools/perft frisian$b $DEPTH | awk '{print $NF}' > "$TMP/eng.txt"
      python3 "$ROOT/rules/frisian_ref.py" perft $b $DEPTH | awk '{print $NF}' > "$TMP/ref.txt"
      if ! cmp -s "$TMP/eng.txt" "$TMP/ref.txt"; then echo "FAIL perft $b"; fail=$((fail+1)); continue; fi
      tools/perft frisian$b walk $GAMES 7 "$TMP/walk.txt" > /dev/null
      res=$(python3 tools/check_walk.py "$TMP/walk.txt" $b | tail -1)
      case "$res" in *"mismatches 0 "*) ;; *) echo "FAIL walk $b: $res"; fail=$((fail+1));; esac
    done
  done
done
echo "boards $n, failures $fail"
[ $fail -eq 0 ]
