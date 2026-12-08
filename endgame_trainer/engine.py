"""Talk to rún (Scan 3.1 port) over the Hub protocol."""

import os
import subprocess
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE_DIR = os.path.join(os.path.dirname(HERE), "engine")


class Engine:
    def __init__(self, engine_dir=ENGINE_DIR, exe="scan"):
        self.lock = threading.Lock()
        self.proc = subprocess.Popen(
            [os.path.join(engine_dir, exe), "hub"], cwd=engine_dir,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        self._send("hub")
        self._wait_for("wait")
        self._send("set-param name=book value=false")
        self._send("init")
        self._wait_for("ready")

    def _send(self, line):
        self.proc.stdin.write(line + "\n")
        self.proc.stdin.flush()

    def _read(self):
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError("engine stopped")
        return line.strip()

    def _wait_for(self, word):
        while True:
            line = self._read()
            if line.split(" ")[0] == word:
                return line

    def search(self, hub_pos, moves=(), depth=16):
        """Search a position (side to move's point of view).
        Returns dict(move=, score=float, pv=list)."""
        with self.lock:
            self._send("new-game")
            cmd = "pos pos=" + hub_pos
            if moves:
                cmd += ' moves="' + " ".join(moves) + '"'
            self._send(cmd)
            self._send("level depth=%d" % depth)
            self._send("go analyze")
            score, pv = None, []
            while True:
                line = self._read()
                kv = parse_pairs(line)
                if line.startswith("info"):
                    if "score" in kv:
                        score = parse_score(kv["score"])
                    if "pv" in kv:
                        pv = kv["pv"].split()
                elif line.startswith("done"):
                    return {"move": kv.get("move"), "score": score, "pv": pv}
                elif line.startswith("error"):
                    raise RuntimeError(line)

    def close(self):
        try:
            self._send("quit")
        except Exception:
            pass


def parse_score(s):
    try:
        return float(s)
    except ValueError:
        return 0.0


def parse_pairs(line):
    out, i, n = {}, line.find(" "), len(line)
    if i < 0:
        return out
    while i < n:
        while i < n and line[i] == " ":
            i += 1
        j = line.find("=", i)
        if j < 0:
            break
        name = line[i:j]
        j += 1
        if j < n and line[j] == '"':
            k = line.find('"', j + 1)
            k = n if k < 0 else k
            out[name] = line[j + 1:k]
            i = k + 1
        else:
            k = line.find(" ", j)
            k = n if k < 0 else k
            out[name] = line[j:k]
            i = k
    return out
