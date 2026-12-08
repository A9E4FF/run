# Human-like sparring against rún

`sparring.html` is a whole game against rún in one file (rún as WebAssembly, no server). rún scores every legal move at depth 12
and then picks a move the way a human of the chosen rating would (a two-part mixture fitted on ~14,000 human moves, see
`../humanlike/`), so it makes human-sized mistakes instead of always playing its best move. Strength slider 1400–2500,
take back, flip, PDN export.

Build (needs the `single-file-html` branch of Frisian_Trainer for `scan.wasm`, `rules.js`, `worker.js` and the board/piece images):

    python3 build_spar.py --ft PATH/Frisian_Trainer --net engine/data/eval_frisian10.net --out sparring.html
    cp sparring.html launcher/ && cd launcher && GOOS=windows GOARCH=amd64 go build -ldflags "-H=windowsgui -s -w" -o RunSparring.exe .

`RunSparring.exe` serves the page on localhost, opens the browser and quits when the tab is closed.
Board and pieces are from Lidraughts (AGPL-3.0), see Frisian_Trainer/static/NOTICE.md.

Known limits: fitted on rún depth-12 scores of my own and similar-rated games; no tactics filter yet; the Windows exe was
cross-compiled and not run on Windows here.
