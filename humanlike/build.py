import sys,re,json,random,glob
sys.path.insert(0,'/tmp/r/rules');sys.path.insert(0,'/tmp/w')
import frisian_ref as F
from multiprocessing import Pool
def games():
    seen=set()
    for f in sorted(glob.glob('/mnt/project-files/uploads/hearth/*')):
        for g in open(f,errors='replace').read().split('\n\n\n'):
            m=re.search(r'Site "([^"]+)"',g)
            if not m or m.group(1) in seen: continue
            seen.add(m.group(1))
            h=dict(re.findall(r'\[(\w+) "([^"]*)"\]',g))
            if 'FEN' in h or 'AI' in h.get('White','')+h.get('Black',''): continue
            if not('Fris' in h.get('Event','') or 'Frysk' in h.get('Event','')): continue
            body=g.split('\n\n',1)[-1] if '\n\n' in g else ''
            body=re.sub(r'\{[^}]*\}','',body);body=re.sub(r'(1-0|0-1|1/2-1/2|2-0|0-2|1-1)\s*$','',body.strip())
            mv=re.findall(r'\d+[-x]\d+(?:x\d+)*',body)
            if len(mv)<10: continue
            yield h,mv
def replay(h,mv):
    pos=F.start_position(10);out=[]
    for i,t in enumerate(mv):
        parts=re.split('[-x]',t);a,b=int(parts[0]),int(parts[-1])
        cand=[m for m in F.legal_moves(pos) if pos.num(m[0])==a and pos.num(m[1])==b]
        if not cand: return None
        if len(cand)>1:
            # disambiguate by number of captures
            k=len(parts)-1
            c2=[m for m in cand if len(m[2])==k]; cand=c2 or cand
        out.append((pos,cand[0]));pos=F.apply_move(pos,cand[0])
    return out
def work(a):
    import hubscore
    h,mv,depth=a
    global H
    try: H
    except NameError: H=hubscore.Hub(depth)
    r=replay(h,mv)
    if r is None: return None
    rows=[]
    for i,(pos,m) in enumerate(r):
        if i<6 or len(F.legal_moves(pos))<2: continue   # skip forced / opening
        sc=hubscore.score_moves(H,pos,depth)
        col=pos.side
        rows.append(dict(id=h['Site'][-8:],ply=i,side=col,elo=h.get('WhiteElo' if col=='w' else 'BlackElo'),
          who=h['White' if col=='w' else 'Black'],tc=h.get('TimeControl'),pieces=len(pos.board),
          played=F.canonical_move(pos,m),scores=sc))
    return rows
if __name__=='__main__':
    n,seed,out=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]
    G=[x for x in games() if x[0].get('TimeControl') in('300+0','300+2','180+2')]
    random.Random(seed).shuffle(G);G=G[:n]
    with Pool(4) as p, open(out,'w') as f:
        for r in p.imap_unordered(work,[(h,mv,12) for h,mv in G]):
            if r:
                for x in r: f.write(json.dumps(x)+'\n')
                f.flush()
