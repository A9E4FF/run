# Opening book (first 10 plies)
Source: B's PDN uploads, standard-start Frisian games, both players rated >=1800 (6,514 games).
`book.json` / `book.js` (sets `window.OPENING_BOOK`, ~116 KB): `{plies, minGames, book:{hubPos:[[hubMove,count],...]}}`.
Key = same string as `Rules.toHub(pos)`; move = `Rules.moveHub(m)`. A position is in the book only if >=3 games reached it.
Usage: `const e=OPENING_BOOK.book[R.toHub(pos)]; if(e && ply<10){ sample move with prob ~ count; R.parseHubMove(pos,mv) }`
Once a position is missing, leave the book for the rest of the game (don't re-enter). Strength knob idea: book depth = 4 plies at 1400 up to 10 at 2200+.
Coverage of games within book: 4 plies 99%, 6 96%, 8 91%, 10 84%. Rebuild: `mkbook.py`.
