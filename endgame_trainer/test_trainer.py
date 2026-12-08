"""Quick checks: python3 endgame_trainer/test_trainer.py (needs engine/scan built)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import board as bd, engine as eng

p = bd.from_fen("W:W32,34,35,37,40,45:B4,5,15,18,20,26")
assert bd.to_fen(p) == "W:W32,34,35,37,40,45:B4,5,15,18,20,26"
assert bd.counts(bd.from_fen("B:WK32:BK4"))["wk"] == 1
assert bd.from_fen("W:W1-5:B46-50").board.__len__() == 10
e = eng.Engine()
r = e.search(bd.to_hub(p), depth=8)
assert bd.parse_hub_move(p, r["move"]) is not None, r
e.close()
print("ok")
