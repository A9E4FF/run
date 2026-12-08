import json,sys,itertools
sys.path.insert(0,'/tmp/w')
import mix
from fit import load,phase
PP=json.load(open('/tmp/w/mix_params.json'))
R=load('/tmp/w/d1.jsonl')+load('/tmp/w/d2.jsonl')
def band(r):
    e=int(r['elo']) if r['elo'] and r['elo'].isdigit() else None
    return None if e is None else 0 if e<1800 else 1 if e<2100 else 2
def nll(rows,mw,mt):
    t=n=0
    import math
    for r in rows:
        T1,T2,w=PP[phase(r)];P=(T1,T2*mt,min(.97,w*mw))
        p=mix.pr(r,*P).get(r['played'])
        if p:t-=math.log(max(p,1e-6));n+=1
    return t/n
for b in range(3):
    rows=[r for r in R if band(r)==b]
    best=min((nll(rows,mw,mt),mw,mt) for mw in [.5,.7,.85,1,1.15,1.3,1.5] for mt in [.6,.8,1,1.25,1.5])
    print(b,len(rows),best)
