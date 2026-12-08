#!/usr/bin/env python3
"""rún endgame trainer: play your own lost endgames again against rún, locally.

usage: server.py [--port 8099] [--depth 16] [--drills data/drills.json]
then open http://localhost:8099
"""

import argparse
import datetime as dt
import json
import os
import random
import secrets
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import board as bd
import engine as eng

fr = bd.fr
HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(HERE, "static")

WIN = 1.0           # rún score that counts as winning
LOSS = -0.6         # and as losing
CAP_PLIES = 120     # your moves + rún's moves before the drill is judged on the score
INTERVALS = [1, 3, 7, 14, 30, 60]  # days, by box


def today():
    return dt.date.today()


class Store:
    """Drills (read-only) and progress (spaced repetition), as JSON files."""

    def __init__(self, drills_path, progress_path):
        self.lock = threading.Lock()
        with open(drills_path, encoding="utf-8") as f:
            self.drills = json.load(f)
        self.by_id = {d["id"]: d for d in self.drills}
        self.progress_path = progress_path
        self.progress = {}
        if os.path.exists(progress_path):
            with open(progress_path, encoding="utf-8") as f:
                self.progress = json.load(f)

    def save(self):
        tmp = self.progress_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.progress, f, indent=1)
        os.replace(tmp, self.progress_path)

    def entry(self, did):
        p = self.progress.get(did, {})
        return {"box": p.get("box", 0), "due": p.get("due"), "attempts": p.get("attempts", [])}

    def record(self, did, result, clean, mistakes, hints):
        with self.lock:
            p = self.progress.setdefault(did, {"box": 0, "due": None, "attempts": []})
            p["attempts"].append({"date": today().isoformat(), "result": result,
                                  "mistakes": mistakes, "hints": hints})
            if result == "success" and clean:
                p["box"] = min(p["box"] + 1, len(INTERVALS) - 1)
                days = INTERVALS[p["box"]]
            elif result == "success":
                days = 1
            else:
                p["box"] = 0
                days = 1
            p["due"] = (today() + dt.timedelta(days=days)).isoformat()
            self.save()
            return p

    def summary(self):
        t = today().isoformat()
        out = []
        for d in self.drills:
            e = self.entry(d["id"])
            att = e["attempts"]
            out.append({
                "id": d["id"], "kind": d["kind"], "date": d["date"], "opponent": d["opponent"],
                "side": d["side"], "score": d["score"], "total": d["total"], "pieces": d["pieces"],
                "phase": d["phase"], "box": e["box"], "due": e["due"],
                "status": "new" if not att else ("due" if (e["due"] or t) <= t else "later"),
                "tries": len(att),
                "last": att[-1]["result"] if att else None,
            })
        return out

    def next_id(self, kind=None, exclude=None):
        t = today().isoformat()
        rows = [r for r in self.summary() if (not kind or r["kind"] == kind) and r["id"] != exclude]
        due = sorted([r for r in rows if r["status"] == "due"], key=lambda r: (r["due"], r["box"]))
        if due:
            return due[0]["id"]
        new = [r for r in rows if r["status"] == "new"]
        if new:
            # most recent games first, but not always the same one
            new.sort(key=lambda r: r["date"], reverse=True)
            return random.choice(new[:10])["id"]
        later = sorted(rows, key=lambda r: (r["due"] or t))
        return later[0]["id"] if later else None


class Session:
    def __init__(self, drill, coach):
        self.id = secrets.token_hex(8)
        self.drill = drill
        self.coach = coach
        self.start = bd.from_fen(drill["fen"])
        self.user = self.start.side
        self.pos = self.start
        self.hub_moves = []          # since the start, for rún's king counts
        self.labels = []             # move list as shown
        self.last = None             # (from, to, captured) of the last move played
        self.seen = {}               # repetition count by position
        self.kings_only_count = 0    # moves by the side with two kings in 2 kings v 1 king
        self.user_eval = None        # rún's score for you, you to move
        self.best = None             # rún's best move for you
        self.mistakes = 0
        self.hints = 0
        self.status = "playing"
        self.result = None
        self.message = ""
        self.feedback = None
        self.evals = []
        self.lock = threading.Lock()
        self.rep = 1
        self._seen(self.pos)

    def _seen(self, pos):
        k = bd.to_fen(pos) + str(sorted(bd.streaks(pos).items()))
        self.seen[k] = self.seen.get(k, 0) + 1
        return self.seen[k]


class App:
    def __init__(self, store, engine, depth):
        self.store = store
        self.engine = engine
        self.depth = depth
        self.sessions = {}

    # ---- engine helpers -------------------------------------------------

    def search(self, s, pos_moves=None):
        moves = s.hub_moves if pos_moves is None else pos_moves
        return self.engine.search(bd.to_hub(s.start), moves, self.depth)

    def evaluate_user_turn(self, s):
        r = self.search(s)
        s.user_eval = r["score"] or 0.0
        s.best = r["move"]
        s.evals.append(round(s.user_eval, 2))

    # ---- game flow ------------------------------------------------------

    def start(self, did, coach):
        d = self.store.by_id[did]
        s = Session(d, coach)
        self.sessions[s.id] = s
        self.evaluate_user_turn(s)
        s.message = self.goal_text(s)
        return self.state(s)

    def goal_text(self, s):
        colour = "white" if s.user == fr.WHITE else "black"
        if s.drill["kind"] == "convert":
            return "You play %s. You are winning here: convert it against full-strength rún." % colour
        return "You play %s. The position is holdable: don't lose it." % colour

    def play(self, s, move_hub, force=False):
        if s.status != "playing":
            return
        s.feedback = None
        mv = bd.parse_hub_move(s.pos, move_hub)
        if mv is None or s.pos.side != s.user:
            s.message = "That move is not legal here."
            return
        label = bd.move_label(mv)
        after = fr.apply_move(s.pos, mv)
        moves_after = s.hub_moves + [bd.move_hub(mv)]

        reply = None
        if fr.legal_moves(after):
            reply = self.search(s, moves_after)
            you_after = -(reply["score"] or 0.0)
            before = s.user_eval
            if s.coach and not force and bd.move_hub(mv) != s.best and self.is_mistake(before, you_after):
                s.mistakes += 1
                s.feedback = {"kind": "mistake", "played": label, "hub": bd.move_hub(mv),
                              "before": round(before, 2), "after": round(you_after, 2),
                              "best": self.label_of(s.pos, s.best)}
                s.message = ("%s lets it slip: rún goes from %s to %s for you. Try again."
                             % (label, fmt(before), fmt(you_after)))
                return

        self.push(s, mv, after)
        if self.check_end(s):
            return
        # rún answers
        rmv = bd.parse_hub_move(s.pos, reply["move"]) if reply and reply["move"] else None
        if rmv is None:
            rmv = random.choice(fr.legal_moves(s.pos))
        self.push(s, rmv, fr.apply_move(s.pos, rmv))
        if self.check_end(s):
            return
        self.evaluate_user_turn(s)
        if len(s.hub_moves) >= CAP_PLIES:
            self.judge_on_score(s)
            return
        s.message = "Your move."

    def label_of(self, pos, hub):
        m = bd.parse_hub_move(pos, hub) if hub else None
        return bd.move_label(m) if m else hub

    def is_mistake(self, before, after):
        drop = before - after
        if drop < 0.5:  # search noise, not a real mistake
            return False
        if before >= WIN and after < WIN:
            return True
        if before > LOSS and after <= LOSS:
            return True
        return drop >= 2.0 and after < 3.0

    def push(self, s, mv, new):
        s.labels.append(bd.move_label(mv))
        s.hub_moves.append(bd.move_hub(mv))
        s.last = (bd.num(mv[0]), bd.num(mv[1]), sorted(bd.num(q) for q in mv[2]))
        s.pos = new
        s.rep = s._seen(new)
        c = bd.counts(new)
        if c["wm"] == 0 and c["bm"] == 0 and sum(c.values()) == 3:
            # 2 kings v 1 king: the side with two kings has seven moves to win
            mover = fr.other(new.side)
            if c[mover + "k"] == 2:
                s.kings_only_count += 1
        else:
            s.kings_only_count = 0

    def check_end(self, s):
        pos = s.pos
        moves = fr.legal_moves(pos)
        if not moves:
            self.finish(s, "won" if pos.side != s.user else "lost")
            return True
        c = bd.counts(pos)
        if c["wm"] == 0 and c["bm"] == 0 and c["wk"] == 1 and c["bk"] == 1 and not any(m[2] for m in moves):
            self.finish(s, "drawn", "One king against one king is a draw.")
            return True
        if s.kings_only_count >= 7:
            self.finish(s, "drawn", "Two kings against one king: not won within seven moves, a draw.")
            return True
        if getattr(s, "rep", 1) >= 3:
            self.finish(s, "drawn", "The same position came up three times: a draw.")
            return True
        return False

    def judge_on_score(self, s):
        e = s.user_eval
        if s.drill["kind"] == "convert":
            ok = e >= 2.0
        else:
            ok = e > LOSS
        self.finish(s, "judged", "Move limit reached; rún gives %s for you." % fmt(e), ok)

    def finish(self, s, outcome, why="", ok=None):
        kind = s.drill["kind"]
        if ok is None:
            ok = outcome == "won" if kind == "convert" else outcome in ("won", "drawn")
        s.status = outcome
        clean = s.mistakes == 0 and s.hints == 0
        s.result = "success" if ok else "fail"
        p = self.store.record(s.drill["id"], s.result, clean, s.mistakes, s.hints)
        head = {"won": "You won.", "lost": "You lost.", "drawn": "Draw.", "judged": ""}[outcome]
        if ok and clean:
            verdict = "Clean success. Next review in %d days." % INTERVALS[p["box"]]
        elif ok:
            verdict = "Done, with %d mistake(s) and %d hint(s). It comes back tomorrow." % (s.mistakes, s.hints)
        else:
            verdict = "Not converted. It comes back tomorrow." if kind == "convert" else "Not held. It comes back tomorrow."
        s.message = " ".join(x for x in (head, why, verdict) if x)

    def hint(self, s):
        if s.status == "playing" and s.best:
            s.hints += 1
            s.feedback = {"kind": "hint", "best": self.label_of(s.pos, s.best), "hub": s.best}
            s.message = "rún's move: %s." % s.feedback["best"]

    def resign(self, s):
        if s.status == "playing":
            self.finish(s, "lost", "You stopped the drill.")

    # ---- serialising ----------------------------------------------------

    def state(self, s):
        pos = s.pos
        streak = bd.streaks(pos)
        pieces = []
        for n_ in range(1, bd.SQUARES + 1):
            pc = pos.board.get(bd.rc(n_))
            if pc:
                pieces.append({"sq": n_, "color": "white" if pc[0] == "w" else "black",
                               "role": "king" if pc[1] == "k" else "man", "streak": streak.get(n_, 0)})
        legal = []
        if s.status == "playing" and pos.side == s.user:
            for m in fr.legal_moves(pos):
                legal.append({"from": bd.num(m[0]), "to": bd.num(m[1]),
                              "caps": sorted(bd.num(q) for q in m[2]),
                              "hub": bd.move_hub(m), "label": bd.move_label(m)})
        d = s.drill
        return {
            "sid": s.id, "status": s.status, "result": s.result,
            "fen": bd.to_fen(pos), "pieces": pieces, "legal": legal,
            "user": "white" if s.user == fr.WHITE else "black",
            "turn": "white" if pos.side == fr.WHITE else "black",
            "last": s.last, "moves": s.labels, "startWhite": s.start.side == fr.WHITE,
            "eval": None if s.user_eval is None else round(s.user_eval, 2),
            "evals": s.evals,
            "message": s.message, "feedback": s.feedback,
            "mistakes": s.mistakes, "hints": s.hints, "coach": s.coach,
            "plies": len(s.hub_moves), "cap": CAP_PLIES,
            "drill": {k: d[k] for k in ("id", "kind", "date", "link", "opponent", "move_number",
                                        "error_type", "you_played", "engine_move", "game_score_before",
                                        "game_score_after", "score", "total")},
            "progress": self.store.entry(d["id"]),
        }


def fmt(x):
    return "%+.2f" % x


class Handler(SimpleHTTPRequestHandler):
    app = None

    def __init__(self, *a, **k):
        super().__init__(*a, directory=STATIC, **k)

    def log_message(self, *a):
        pass

    def send_json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        app = self.app
        if self.path.startswith("/api/drills"):
            rows = app.store.summary()
            return self.send_json({"drills": rows, "today": today().isoformat()})
        return super().do_GET()

    def do_POST(self):
        app = self.app
        n = int(self.headers.get("Content-Length") or 0)
        try:
            req = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self.send_json({"error": "bad json"}, 400)
        path = self.path
        try:
            if path == "/api/start":
                did = req.get("id") or app.store.next_id(req.get("kind"), req.get("exclude"))
                if not did or did not in app.store.by_id:
                    return self.send_json({"error": "no drill"}, 404)
                return self.send_json(app.start(did, bool(req.get("coach", True))))
            s = app.sessions.get(req.get("sid"))
            if s is None:
                return self.send_json({"error": "no session"}, 404)
            with s.lock:
                if path == "/api/move":
                    app.play(s, req.get("move", ""), bool(req.get("force")))
                elif path == "/api/hint":
                    app.hint(s)
                elif path == "/api/resign":
                    app.resign(s)
                elif path == "/api/coach":
                    s.coach = bool(req.get("coach"))
                elif path != "/api/state":
                    return self.send_json({"error": "unknown"}, 404)
                return self.send_json(app.state(s))
        except Exception as ex:  # keep the server up
            return self.send_json({"error": str(ex)}, 500)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8099)
    ap.add_argument("--depth", type=int, default=16)
    ap.add_argument("--drills", default=os.path.join(HERE, "data", "drills.json"))
    ap.add_argument("--progress", default=os.path.join(HERE, "data", "progress.json"))
    a = ap.parse_args(argv)
    if not os.path.exists(a.drills):
        sys.exit("no drills at %s: run build_drills.py on your error CSV first" % a.drills)
    store = Store(a.drills, a.progress)
    Handler.app = App(store, eng.Engine(), a.depth)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    print("rún endgame trainer: %d drills, http://localhost:%d" % (len(store.drills), a.port))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main(sys.argv[1:])
