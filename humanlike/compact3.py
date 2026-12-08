import sys,json,pickle,collections
sys.path.insert(0,'/tmp/r/rules');sys.path.insert(0,'/tmp/w')
import frisian_ref as F, build
from multiprocessing import Pool
DIAG=[(-1,-1),(-1,1),(1,-1),(1,1)]

def feats(pos,side):
    own=[(p,v) for p,v in pos.board.items() if v[0]==side]
    if not own: return (0,0,0,0)
    pts=[p for p,_ in own];n=len(pts)
    cr=sum(p[0] for p in pts)/n;cc=sum(p[1] for p in pts)/n
    spread=sum(max(abs(p[0]-cr),abs(p[1]-cc)) for p in pts)/n
    rs=sum(abs(p[0]-cr) for p in pts)/n;cs=sum(abs(p[1]-cc) for p in pts)/n
    adv=sum((9-p[0] if side=='w' else p[0]) if v[1]=='m' else 9 for p,v in own)/n
    return (spread,rs,cs,adv)
def work(a):
    h,mv,need=a
    r=build.replay(h,mv)
    if not r: return {}
    out={}
    for ply in need:
        if ply>=len(r): continue
        pos,_=r[ply];side=pos.side;b=feats(pos,side)
        d={}
        for m in F.legal_moves(pos):
            f=feats(F.apply_move(pos,m),side)
            d[F.canonical_move(pos,m)]=tuple(round(f[i]-b[i],4) for i in range(4))
        out[(h['Site'][-8:],ply)]=(b,d)
    return out
if __name__=='__main__':
    need=collections.defaultdict(list)
    for fn in ('d3_fit','d3_heldout','d4_fit','d4_heldout'):
        for l in open(f'/mnt/project-files/frisian/humanlike/{fn}.jsonl'):
            r=json.loads(l);need[r['id']].append(r['ply'])
    G={}
    for h,mv in build.games():
        i=h['Site'][-8:]
        if i in need: G[i]=(h,mv)
    print('games needed',len(need),'found',len(G),flush=True)
    res={}
    with Pool(4) as p:
        for k,o in enumerate(p.imap_unordered(work,[(h,mv,need[i]) for i,(h,mv) in G.items()],chunksize=4)):
            res.update(o)
            if k%200==0: print(k,flush=True)
    pickle.dump(res,open('/tmp/w/compact3.pkl','wb'));print('positions',len(res))
