#!/usr/bin/env python3
"""Build the endgames page from kings_big tables:  build.py TABLE_DIR OUT_DIR

TABLE_DIR holds T_<board>.bin and s_<board>.json (written by engine/tools/kings_big, one per board and colouring).
Writes OUT_DIR/kings_endgames.html and OUT_DIR/data/T_<board>.js (the table, gzip + base64, and the precomputed lists).
Boards whose two colourings are the same game (a side is even) get only the 'o' entry.
"""
import base64, glob, gzip, json, os, re, sys

here = os.path.dirname(os.path.abspath(__file__))
src, out = sys.argv[1], sys.argv[2]
os.makedirs(os.path.join(out, 'data'), exist_ok=True)
stats = {}
for f in sorted(glob.glob(os.path.join(src, 's_*.json')), key=lambda f: (tuple(map(int, re.search(r'(\d+)x(\d+)', f).groups())), f.endswith('e.json'))):
    key = re.search(r's_(.*)\.json', f).group(1)
    d = json.load(open(f))
    nx, ny, par = d['files'], d['ranks'], 1 if key.endswith('o') else 0
    if par == 0 and (nx % 2 == 0 or ny % 2 == 0):
        continue  # same game as the 'o' board
    stats[key] = {"nx": nx, "ny": ny, "par": par, "squares": d['squares'], "symmetries": d['symmetries'], "rows": d['rows']}
    table = open(os.path.join(src, 'T_%s.bin' % key), 'rb').read()
    extra = {k: d[k] for k in ('hist', 'heat', 'drawCount', 'drawReps', 'longs')}
    js = '__B[%s]=%s;\n' % (json.dumps(key), json.dumps({"t": base64.b64encode(gzip.compress(table, 9, mtime=0)).decode(), "x": extra}, separators=(',', ':')))
    open(os.path.join(out, 'data', 'T_%s.js' % key), 'w').write(js)
tpl = open(os.path.join(here, 'template.html')).read()
tpl = tpl.replace('/*STYLE*/', open(os.path.join(here, 'style.css')).read()).replace('/*STATS*/', json.dumps(stats, separators=(',', ':')))
open(os.path.join(out, 'kings_endgames.html'), 'w').write(tpl)
print('wrote', len(stats), 'boards to', out)
