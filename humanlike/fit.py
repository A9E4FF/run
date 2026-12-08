import json,sys,math,collections
def load(f): return [json.loads(l) for l in open(f)]
def cap(sc,c=3.0):  # cap mate-like scores
    return [(m,max(-c*3,min(c*3,s))) for m,s in sc]
def phase(r): return 0 if r['pieces']<14 else 1 if r['pieces']<24 else 2
def probs(r,T,k):
    sc=cap(r['scores']);b=sc[0][1]
    w=[math.exp(-(b-s)/T[phase(r)])*1.0 for m,s in sc]
    z=sum(w);return {m:x/z for (m,_),x in zip(sc,w)}
def nll(rows,T):
    t=0;n=0
    for r in rows:
        p=probs(r,T,0).get(r['played'])
        if p: t-=math.log(max(p,1e-6));n+=1
    return t/n
def fit(rows):
    T=[0.5,0.5,0.5]
    for ph in range(3):
        sub=[r for r in rows if phase(r)==ph]
        best=min((nll(sub,[t]*3),t) for t in [0.05*1.15**i for i in range(40)])
        T[ph]=best[1]
    return T
if __name__=='__main__':
    R=load(sys.argv[1]);
    for name,sel in (('all',lambda r:True),('<1800',lambda r:r['elo'] and int(r['elo'])<1800),('1800-2100',lambda r:r['elo'] and 1800<=int(r['elo'])<2100),('2100+',lambda r:r['elo'] and int(r['elo'])>=2100)):
        sub=[r for r in R if sel(r)];print(name,len(sub),[round(t,2) for t in fit(sub)])
