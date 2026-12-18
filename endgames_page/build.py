#!/usr/bin/env python3
"""Build kings_endgames_small.html from the kings_solve CSV files: build.py OUTFILE CSV...  (files named k_5x5o.csv etc., with s_5x5o.json next to each, written by kings_solve)"""
import base64, json, os, re, sys
here = os.path.dirname(os.path.abspath(__file__))
out, files = sys.argv[1], sorted(sys.argv[2:], key=lambda f: (tuple(map(int, re.search(r'(\d+)x(\d+)', os.path.basename(f)).groups())), f.endswith('e.csv')))
data = {}
for f in files:
    key = re.search(r'(\d+x\d+[oe])', os.path.basename(f)).group(1)
    nx, ny = map(int, key[:-1].split('x')); par = 1 if key[-1] == 'o' else 0
    S = sum(1 for r in range(ny) for c in range(nx) if (r + c) % 2 == par)
    n21 = S * (S - 1) // 2 * S * 2
    t = bytearray(n21 + S * S * 2)
    for line in open(f).read().split('\n')[1:]:
        if not line: continue
        w1, w2, bk, stm, v = line.split(',')
        w1, w2, bk, v = int(w1) - 1, int(w2) - 1, int(bk) - 1, int(v)
        s = 0 if stm == 'W' else 1
        if w2 >= 0:
            a, b = min(w1, w2), max(w1, w2)
            i = ((b * (b - 1) // 2 + a) * S + bk) * 2 + s
        else:
            i = n21 + (w1 * S + bk) * 2 + s
        t[i] = v & 0xFF
    stats = json.load(open(os.path.join(os.path.dirname(f), 's_' + key + '.json')))
    data[key] = {"nx": nx, "ny": ny, "par": par, "t": base64.b64encode(bytes(t)).decode(), "stats": stats}
tpl = open(os.path.join(here, 'template.html')).read()
tpl = tpl.replace('/*STYLE*/', open(os.path.join(here, 'style.css')).read()).replace('/*DATA*/', json.dumps(data))
open(out, 'w').write(tpl)
print('wrote', out, len(tpl), 'bytes')
