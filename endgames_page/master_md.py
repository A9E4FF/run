#!/usr/bin/env python3
"""Print the master table (markdown) from the s_*.json files:  master_md.py DIR"""
import glob, json, os, re, sys
rows = []
for f in glob.glob(os.path.join(sys.argv[1], 's_*.json')):
    d = json.load(open(f)); key = re.search(r's_(.*)\.json', f).group(1)
    g = lambda stm, q: [r for r in d['rows'] if r['stm'] == stm and r['quiet'] == q][0]
    if key.endswith('e') and (d['files']%2==0 or d['ranks']%2==0): continue
    rows.append((d['files'], d['ranks'], key.endswith('e'), d['squares'], g('W', True), g('W', False), g('B', True)))
rows.sort(key=lambda r: r[:3])
p = lambda a, b: '%.1f%%' % (100 * a / b)
print('| board | dark sq. | WtM quiet won | quiet drawn | WtM all won | longest win (moves) | won in 7 moves | BtM quiet: 2K wins | BtM quiet drawn |')
print('|---|---|---|---|---|---|---|---|---|')
for nx, ny, e, sq, wq, wa, bq in rows:
    print('| %dx%d %s | %d | %s | %d | %s | %d | %s | %s | %s |' % (nx, ny, 'even' if e else 'odd', sq, p(wq['won'], wq['n']), wq['drawn'], p(wa['won'], wa['n']), wa['longest'], p(wa['in7'], wa['n']), p(bq['won'], bq['n']), p(bq['drawn'], bq['n'])))
