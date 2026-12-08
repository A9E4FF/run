import json,sys,collections
R=[json.loads(l) for l in open(sys.argv[1])]
def stat(rows,name):
    n=len(rows);top=0;loss=[];inb=collections.Counter()
    for r in rows:
        s=dict(r['scores']);best=r['scores'][0][1]
        if r['played'] not in s: continue
        l=best-s[r['played']];loss.append(l);top+=l<=0.0001
        for k,t in ((0.3,'>0.3'),(1.0,'>1.0'),(2.0,'>2.0')): inb[t]+=l>k
    m=len(loss)
    print(f"{name:22s} n={m:5d} top1={top/m:.3f} loss>0.3={inb['>0.3']/m:.3f} >1.0={inb['>1.0']/m:.3f} >2.0={inb['>2.0']/m:.3f} mean={sum(loss)/m:.3f}")
stat(R,'all')
for lo,hi in((0,1400),(1400,1800),(1800,2000),(2000,2200),(2200,9999)):
    stat([r for r in R if r['elo'] and r['elo'].isdigit() and lo<=int(r['elo'])<hi],f'mover elo {lo}-{hi}')
stat([r for r in R if r['who']=='HawaiiBlue'],'HawaiiBlue')
for lo,hi in((0,14),(14,24),(24,40)):
    stat([r for r in R if lo<=r['pieces']<hi],f'pieces {lo}-{hi}')
