#!/usr/bin/env python3
"""Build sparring.html: play a game against a human-like rún, all in one file (rún as WebAssembly).
usage: build_spar.py --ft PATH/Frisian_Trainer (single-file-html branch) --net PATH/eval_frisian10.net --out sparring.html"""
import argparse, base64, gzip, json, os
ap = argparse.ArgumentParser()
ap.add_argument('--ft', required=True); ap.add_argument('--net', required=True); ap.add_argument('--book', default=''); ap.add_argument('--out', default='sparring.html')
a = ap.parse_args()
HERE = os.path.dirname(os.path.abspath(__file__))
rd = lambda p: open(p, encoding='utf-8').read()
b64 = lambda d: base64.b64encode(d).decode()
def uri(p, mime): return 'data:%s;base64,%s' % (mime, b64(open(p, 'rb').read()))
ST = os.path.join(a.ft, 'static')
pieces = {f[:2]: uri(os.path.join(ST, 'piece', 'wide_crown', f), 'image/svg+xml') for f in os.listdir(os.path.join(ST, 'piece', 'wide_crown')) if f.endswith('.svg')}
css = rd(os.path.join(HERE, 'spar.css')).replace('BOARD', uri(os.path.join(ST, 'board', 'maple_100.jpg'), 'image/jpeg'))
gz = lambda p: gzip.compress(open(p, 'rb').read(), 9)
esc = lambda s: s.replace('</', '<\\/')
page = '''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>rún sparring</title><style>%s</style></head><body>
<header>rún <span>human-like sparring · Frisian draughts 10x10</span></header>
<main>
<div class="bwrap"><div class="board" id="board"></div></div>
<div class="side">
 <div class="box"><div id="msg">Loading rún…</div><div id="who"></div><div id="chooser" hidden></div></div>
 <div class="box">
  <label>Strength: <b id="elo-v">2000</b> (rating of the player rún imitates)</label>
  <input type="range" id="elo" min="1400" max="2500" step="50" value="2000" style="width:100%%">
  <label>Your colour</label>
  <select id="colour"><option value="w">White</option><option value="b">Black</option><option value="r">Random</option></select>
  <div style="margin-top:8px"><button class="primary" id="b-new" disabled>New game</button><button id="b-undo">Take back</button><button id="b-flip">Flip</button><button id="b-resign">Resign</button></div>
 </div>
 <div class="box"><h3 style="margin:0 0 6px;font-size:1em">Moves</h3><div class="moves" id="moves"></div></div>
 <div class="box"><label style="margin-top:0">Your name in the PDN</label><input type="text" id="me">
  <div style="margin-top:8px"><button id="b-pdn">Export PDN</button><button id="b-copy">Copy PDN</button></div></div>
</div></main>
<script id="wasm-b64" type="text/plain">%s</script>
<script id="net-b64" type="text/plain">%s</script>
<script id="worker-src" type="text/plain">%s</script>
<script>window.PIECES=%s;</script><script>%s</script>
<script>%s</script>
<script>%s</script>
<script>
(async()=>{const dec=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
 try{await Spar.startWorker(dec(document.getElementById('wasm-b64').textContent.trim()),dec(document.getElementById('net-b64').textContent.trim()));
 document.getElementById('b-new').disabled=false;Spar.newGame('w');setInterval(()=>fetch('/ping').catch(()=>{}),5000);}catch(e){document.getElementById('msg').textContent='Engine failed to load: '+e.message}})();
</script></body></html>''' % (css, b64(gz(os.path.join(a.ft, 'html', 'scan.wasm'))), b64(gz(a.net)),
        esc(rd(os.path.join(a.ft, 'html', 'worker.js'))), json.dumps(pieces), (rd(a.book) if a.book else ''), esc(rd(os.path.join(a.ft, 'html', 'rules.js'))), esc(rd(os.path.join(HERE, 'spar.js'))))
open(a.out, 'w', encoding='utf-8').write(page)
print('wrote', a.out, round(os.path.getsize(a.out) / 1e6, 1), 'MB')
