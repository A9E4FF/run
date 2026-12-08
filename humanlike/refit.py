import sys,json,math,itertools,collections,pickle
sys.path.insert(0,'/tmp/w')
exec(open('/tmp/w/feat.py').read().split("# feature ->")[0])
BAD={}
for r in rows:
    rp=replays(r['id']) if r['id'] in G else None
    if rp is None or r['ply']>=len(rp): continue
    pos,mv=rp[r['ply']]
    moves={F.canonical_move(pos,m):m for m in F.legal_moves(pos)}
    sc=dict(cap(r['scores']));best=max(sc.values());bad=set()
    for cm,m in moves.items():
        if cm in sc and val(pos,m)-q(F.apply_move(pos,m))<=-0.5 and best-sc[cm]>0.3: bad.add(cm)
    if len(bad)==len(moves): bad=set()
    BAD[(r['id'],r['ply'])]=bad
pickle.dump(BAD,open('/tmp/w/bad.pkl','wb'))
d1={r['id'] for r in load('/tmp/w/d1.jsonl')};
def P_(r,p):
    T1,T2,w=p;bad=BAD[(r['id'],r['ply'])]
    sc=[(m,s) for m,s in cap(r['scores']) if m not in bad];b=cap(r['scores'])[0][1]
    a=[math.exp(-(b-s)/T1) for _,s in sc];c=[math.exp(-(b-s)/T2) for _,s in sc];za,zc=sum(a),sum(c)
    return {m:(1-w)*x/za+w*y/zc for (m,_),x,y in zip(sc,a,c)}
def nll(rs,p):
    t=n=0
    for r in rs:
        pr=P_(r,p).get(r['played'],0);t-=math.log(max(pr,2e-3));n+=1   # human moves we filtered count as a small prob
    return t/n
tr=[r for r in rows if r['id'] in d1 and (r['id'],r['ply']) in BAD];te=[r for r in rows if r['id'] not in d1 and (r['id'],r['ply']) in BAD]
grid=list(itertools.product([0.1,0.2,0.35,0.5],[2,3,4,6],[0.5,0.65,0.8,0.9]))
NEW=[]
for ph in range(3):
    sub=[r for r in tr if phase(r)==ph];v,p=min((nll(sub,p),p) for p in grid);NEW.append(p);print(ph,round(v,3),p)
json.dump(NEW,open('/tmp/w/mix_params_nogift.json','w'))
def stats(rs,PPs):
    n=top=l1=0.0
    for r in rs:
        Q=P_(r,PPs[phase(r)]);sc=dict(cap(r['scores']));b=cap(r['scores'])[0][1];n+=1
        top+=sum(p for m,p in Q.items() if b-sc[m]<1e-4);l1+=sum(p for m,p in Q.items() if b-sc[m]>1)
    return top/n,l1/n
hum=[sum(1 for r in te if (cap(r['scores'])[0][1]-dict(cap(r['scores'])).get(r['played'],-99))<1e-4 and True)/len(te),sum(1 for r in te if r['played'] in dict(r['scores']) and cap(r['scores'])[0][1]-dict(cap(r['scores']))[r['played']]>1)/len(te)]
print('test: human top1 %.3f loss>1 %.3f'%tuple(hum))
print('test: old params with filter  top1 %.3f loss>1 %.3f NLL %.3f'%(*stats(te,PP),sum(nll([r for r in te if phase(r)==ph],PP[ph])*len([r for r in te if phase(r)==ph]) for ph in range(3))/len(te)))
print('test: refit params with filter top1 %.3f loss>1 %.3f NLL %.3f'%(*stats(te,NEW),sum(nll([r for r in te if phase(r)==ph],NEW[ph])*len([r for r in te if phase(r)==ph]) for ph in range(3))/len(te)))
