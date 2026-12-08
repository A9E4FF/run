import sys,subprocess,re,time
sys.path.insert(0,'/tmp/r/rules')
import frisian_ref as F
class Hub:
    def __init__(s,depth=12):
        s.p=subprocess.Popen(['./scan','hub'],cwd='/tmp/r/engine',stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
        s.send('hub');s.wait('wait')
        for k,v in [('variant','frisian10'),('book','false'),('tt-size','22')]: s.send(f'set-param name={k} value={v}')
        s.send('init');s.wait('ready');s.depth=depth
    def send(s,l): s.p.stdin.write(l+'\n');s.p.stdin.flush()
    def wait(s,w):
        out=[]
        while True:
            l=s.p.stdout.readline()
            if not l: raise EOFError
            out.append(l.strip())
            if l.split()[0:1]==[w]: return out
    def search(s,posstr,depth=None):
        s.send(f'pos pos={posstr}');s.send(f'level depth={depth or s.depth}');s.send('go analyze')
        out=s.wait('done');sc=None
        for l in out:
            m=re.search(r'score=(-?[\d.]+)',l)
            if m: sc=float(m.group(1))
        return sc,out[-1]
def posstr(pos):
    ch=[pos.side[0].upper()]
    for num in range(1,pos.n*pos.n//2+1):
        r,c=F._num_to_rc(pos.n,num);p=pos.board.get((r,c))
        ch.append('e' if not p else (p[0] if p[1]=='m' else p[0].upper()))
    return ''.join(ch)
def score_moves(h,pos,depth=None):
    res=[]
    for m in F.legal_moves(pos):
        ch=F.apply_move(pos,m)
        if not F.legal_moves(ch): res.append((F.canonical_move(pos,m),99.0));continue
        sc,_=h.search(posstr(ch),depth);res.append((F.canonical_move(pos,m),-sc))
    return sorted(res,key=lambda x:-x[1])
if __name__=='__main__':
    h=Hub()
    pos=F.start_position(10)
    for m in [F.legal_moves(pos)[3]]: pos=F.apply_move(pos,m)
    for d in (8,10,12,14):
        t=time.time();r=score_moves(h,pos,d);print(d,round(time.time()-t,2),len(r),r[:3])
