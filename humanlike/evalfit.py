import json,random,math,sys
sys.path.insert(0,'/tmp/w')
from fit import *
tr=load('/tmp/w/d1.jsonl');te=load('/tmp/w/d2.jsonl')
def band(r):
    e=int(r['elo']) if r['elo'] and r['elo'].isdigit() else 1950
    return 0 if e<1800 else 1 if e<2100 else 2
Tb=[fit([r for r in tr if band(r)==b]) for b in range(3)]
Tall=fit(tr);print('T by band',Tb,'all',Tall)
def p_of(r,T): return probs(r,T,0)
def nllT(rows,Tf):
    t=n=0
    for r in rows:
        p=probs(r,Tf(r),0).get(r['played'])
        if p: t-=math.log(max(p,1e-6));n+=1
    return t/n
uni=sum(-math.log(1/len(r['scores'])) for r in te if r['played'] in dict(r['scores']))/len([r for r in te if r['played'] in dict(r['scores'])])
print('NLL uniform %.3f  global-T-all %.3f  per-phase %.3f  phase+band %.3f'%(uni,nllT(te,lambda r:[min(Tall)]*3 if False else [sum(Tall)/3]*3),nllT(te,lambda r:Tall),nllT(te,lambda r:Tb[band(r)])))
# simulate
rng=random.Random(1)
def sim(rows,Tf,reps=5):
    top=l3=l1=l2=n=0
    for r in rows:
        sc=cap(r['scores']);b=sc[0][1]
        for _ in range(reps):
            p=probs(r,Tf(r),0);ms=list(p);m=rng.choices(ms,[p[x] for x in ms])[0]
            l=b-dict(sc)[m];n+=1;top+=l<1e-4;l3+=l>0.3;l1+=l>1;l2+=l>2
    return top/n,l3/n,l1/n,l2/n
def hum(rows):
    n=t=a=b=c=0
    for r in rows:
        s=dict(cap(r['scores']))
        if r['played'] not in s: continue
        l=cap(r['scores'])[0][1]-s[r['played']];n+=1;t+=l<1e-4;a+=l>0.3;b+=l>1;c+=l>2
    return t/n,a/n,b/n,c/n
fmt=lambda x:' '.join('%.3f'%v for v in x)
print('metric order: top1, loss>0.3, >1, >2')
for name,sel in(('all',lambda r:True),('endgame<14',lambda r:r['pieces']<14),('mid',lambda r:14<=r['pieces']<24),('open',lambda r:r['pieces']>=24),('<1800',lambda r:band(r)==0),('2100+',lambda r:band(r)==2)):
    rows=[r for r in te if sel(r)]
    print(name,len(rows),'\n  human ',fmt(hum(rows)),'\n  sample',fmt(sim(rows,lambda r:Tb[band(r)])))
