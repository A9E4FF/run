import json,numpy as np,sys
sys.path.insert(0,'/tmp/w')
from fit7 import load
from fit3 import pack,nll
H='/mnt/project-files/frisian/humanlike/'
tr=load([H+'d3_fit.jsonl',H+'d4_fit.jsonl']);te=load([H+'d3_heldout.jsonl',H+'d4_heldout.jsonl'])
for D in (tr,te):
    for d in D: d['X']=d['X'][:,[0,1,2,3,6]]
S=json.load(open('/tmp/w/style5_params.json'))
def band(d):
    e=int(d['elo']) if d['elo'] and d['elo'].isdigit() else None
    return None if e is None else 0 if e<1800 else 1 if e<2100 else 2
def nb(D,mw,mt):
    t=n=0
    for ph in range(3):
        sub=[d for d in D if d['ph']==ph]
        if not sub: continue
        T1,T2,w=S['mix'][ph];t+=nll(pack(sub),(T1,T2*mt,min(.97,w*mw)),np.array(S['beta'][ph]))*len(sub);n+=len(sub)
    return t/n
out={}
for b in range(3):
    D=[d for d in tr if band(d)==b];Hh=[d for d in te if band(d)==b]
    best=min(((nb(D,mw,mt),mw,mt) for mw in [.6,.8,1,1.2,1.4,1.7] for mt in [.6,.8,1,1.25,1.5,2]))
    print('band',b,'n',len(D),'best mults',best[1:],'heldout NLL at 1,1',round(nb(Hh,1,1),4),'at best',round(nb(Hh,best[1],best[2]),4));out[b]=best[1:]
json.dump(out,open('/tmp/w/band5.json','w'),default=float)
