import sys,json,itertools,numpy as np
sys.path.insert(0,'/tmp/w')
from fit3 import *
tr=load('/mnt/project-files/frisian/humanlike/d3_fit.jsonl');te=load('/mnt/project-files/frisian/humanlike/d3_heldout.jsonl')
S=json.load(open('/tmp/w/style_params.json'))
def band(d):
    e=int(d['elo']) if d['elo'] and d['elo'].isdigit() else None
    return None if e is None else 0 if e<1800 else 1 if e<2100 else 2
def nll_band(D,mw,mt):
    t=0;n=0
    for ph in range(3):
        sub=[d for d in D if d['ph']==ph]
        if not sub: continue
        P=pack(sub);T1,T2,w=S['mix'][ph];mp=(T1,T2*mt,min(.97,w*mw))
        t+=nll(P,mp,np.array(S['beta'][ph]))*len(sub);n+=len(sub)
    return t/n
out={}
for b in range(3):
    D=[d for d in tr if band(d)==b];H=[d for d in te if band(d)==b]
    best=min(((nll_band(D,mw,mt),mw,mt) for mw in [.6,.8,1,1.2,1.4,1.7] for mt in [.6,.8,1,1.25,1.5,2]))
    print('band',b,'train n',len(D),'best',best,'heldout NLL at 1,1:',round(nll_band(H,1,1),4),'at best',round(nll_band(H,best[1],best[2]),4))
    out[b]=best[1:]
json.dump(out,open('/tmp/w/band3.json','w'))
