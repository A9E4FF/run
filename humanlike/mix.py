import json,random,math,sys,itertools
sys.path.insert(0,'/tmp/w')
from fit import load,cap,phase
tr=load('/tmp/w/d1.jsonl')+[];te=load('/tmp/w/d2.jsonl')
def pr(r,T1,T2,w):
    sc=cap(r['scores']);b=sc[0][1]
    a=[math.exp(-(b-s)/T1) for _,s in sc];c=[math.exp(-(b-s)/T2) for _,s in sc]
    za,zc=sum(a),sum(c)
    return {m:(1-w)*x/za+w*y/zc for (m,_),x,y in zip(sc,a,c)}
def nll(rows,P):
    t=n=0
    for r in rows:
        p=pr(r,*P).get(r['played'])
        if p: t-=math.log(max(p,1e-6));n+=1
    return t/n
grid=list(itertools.product([0.05,0.1,0.2,0.35,0.5],[1,2,3,5,8],[0.2,0.35,0.5,0.65,0.8]))
def fitmix(rows): return min((nll(rows,P),P) for P in grid)
if __name__=='__main__':
    PP=[]
    for ph in range(3):
        v,P=fitmix([r for r in tr if phase(r)==ph]);PP.append(P);print(ph,round(v,3),P)
    json.dump(PP,open('/tmp/w/mix_params.json','w'))
    print('test NLL mix',sum(nll([r for r in te if phase(r)==ph],PP[ph])*len([r for r in te if phase(r)==ph]) for ph in range(3))/len(te))
    rng=random.Random(2)
    def sim(rows,reps=5):
        top=l3=l1=l2=n=0
        for r in rows:
            sc=cap(r['scores']);b=sc[0][1];d=dict(sc);p=pr(r,*PP[phase(r)]);ms=list(p)
            for _ in range(reps):
                m=rng.choices(ms,[p[x] for x in ms])[0];l=b-d[m];n+=1;top+=l<1e-4;l3+=l>0.3;l1+=l>1;l2+=l>2
        return top/n,l3/n,l1/n,l2/n
    def hum(rows):
        n=t=a=b=c=0
        for r in rows:
            s=dict(cap(r['scores']))
            if r['played'] not in s: continue
            l=cap(r['scores'])[0][1]-s[r['played']];n+=1;t+=l<1e-4;a+=l>0.3;b+=l>1;c+=l>2
        return t/n,a/n,b/n,c/n
    f=lambda x:' '.join('%.3f'%v for v in x)
    for name,sel in(('all',lambda r:True),('endgame',lambda r:phase(r)==0),('mid',lambda r:phase(r)==1),('open',lambda r:phase(r)==2)):
        rows=[r for r in te if sel(r)];print(name,'human ',f(hum(rows)),'| sample',f(sim(rows)))
