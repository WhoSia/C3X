"""Independent research-only orthodox chess move oracle. No draw adjudication or search."""
from dataclasses import dataclass
from collections import Counter
FILES = 'abcdefgh'
DIR = ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1))
KN = ((1,2),(2,1),(2,-1),(1,-2),(-1,-2),(-2,-1),(-2,1),(-1,2))
START = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
def idx(s): return FILES.index(s[0])+8*(int(s[1])-1)
def sq(i): return FILES[i%8]+str(i//8+1)
def step(i,dx,dy):
    x,y=i%8+dx,i//8+dy
    return y*8+x if 0<=x<8 and 0<=y<8 else None
def color(p): return 0 if p=='.' else 1 if p.isupper() else -1
def king(c): return 'K' if c==1 else 'k'
@dataclass(frozen=True)
class Board:
    b: str
    turn: int
    rights: str
    ep: int|None
    half: int
    full: int
    @classmethod
    def parse(cls,fen):
        pos,t,r,e,h,n=fen.split(); rows=[]
        for rank in reversed(pos.split('/')):
            row=''.join('.'*int(p) if p.isdigit() else p for p in rank)
            if len(row)!=8 or set(row)-set('.PNBRQKpnbrqk'): raise ValueError('rank')
            rows.append(row)
        b=''.join(rows)
        if len(b)!=64 or b.count('K')!=1 or b.count('k')!=1 or t not in ('w','b'): raise ValueError('fen')
        return cls(b,1 if t=='w' else -1,'' if r=='-' else r,None if e=='-' else idx(e),int(h),int(n))
    def fen(self):
        rows=[]
        for r in range(7,-1,-1):
            s='';n=0
            for p in self.b[r*8:r*8+8]:
                if p=='.': n+=1
                else: s+=(str(n) if n else '')+p;n=0
            rows.append(s+(str(n) if n else ''))
        # Normalize en passant to the legal-only source convention.
        ep=self.ep if self.ep is not None and any(is_ep(self,m) for m in legal(self)) else None
        return ' '.join(('/'.join(rows),'w' if self.turn==1 else 'b',self.rights or '-',sq(ep) if ep is not None else '-',str(self.half),str(self.full)))
def attackers(b,t,c):
    out=set()
    for dx,dy in DIR:
        s=step(t,dx,dy); distance=1
        while s is not None:
            p=b[s]
            if p!='.':
                if color(p)==c:
                    k=p.lower();diag=bool(dx and dy)
                    if k=='q' or k==('b' if diag else 'r') or (distance==1 and (k=='k' or (k=='p' and diag and dy==-c))):out.add(s)
                break
            s=step(s,dx,dy);distance+=1
    for dx,dy in KN:
        s=step(t,dx,dy)
        if s is not None and b[s]==('N' if c==1 else 'n'):out.add(s)
    return out
def checks(B,c):return attackers(B.b,B.b.index(king(c)),-c)
def is_ep(B,m):
    f,t,_=m
    return B.b[f].lower()=='p' and B.ep==t and B.b[t]=='.' and f%8!=t%8
def pseudo(B):
    b,c=B.b,B.turn
    for f,p in enumerate(b):
        if color(p)!=c:continue
        k=p.lower()
        if k=='p':
            t=step(f,0,c)
            if t is None:continue
            targets=[]
            if b[t]=='.':
                targets.append(t);u=step(t,0,c)
                if f//8==(1 if c==1 else 6) and b[u]=='.':targets.append(u)
            for dx in (-1,1):
                u=step(f,dx,c)
                if u is not None and (color(b[u])==-c and b[u].lower()!='k' or u==B.ep and b[u]=='.' and b[u-8*c]==('p' if c==1 else 'P')):targets.append(u)
            for u in targets:
                for promo in ('q','r','b','n') if u//8 in (0,7) else ('',):yield f,u,promo
        else:
            dirs=KN if k=='n' else DIR[:4] if k=='r' else DIR[4:] if k=='b' else DIR
            for dx,dy in dirs:
                t=step(f,dx,dy)
                while t is not None:
                    if color(b[t])==c or b[t].lower()=='k':break
                    yield f,t,''
                    if b[t]!='.' or k in ('n','k'):break
                    t=step(t,dx,dy)
            home=4 if c==1 else 60
            if k=='k' and f==home and not checks(B,c):
                for sign,flag,rook,gaps in ((1,'K',home+3,(1,2)),(-1,'Q',home-4,(-1,-2,-3))):
                    if (flag if c==1 else flag.lower()) not in B.rights or b[rook]!=('R' if c==1 else 'r') or any(b[home+d]!='.' for d in gaps):continue
                    # Transit attack is evaluated with king relocated, rook unmoved.
                    if not checks(push(B,(f,f+sign,'')),c):yield f,f+2*sign,''
def push(B,m):
    f,t,promo=m;b=list(B.b);p=b[f];capt=b[t];c=B.turn
    b[f]='.';b[t]=promo.upper() if promo and c==1 else promo if promo else p
    if is_ep(B,m):b[t-8*c]='.';capt='p'
    rights=B.rights
    if p.lower()=='k':
        rights=''.join(r for r in rights if color(r)!=c)
        if abs(t-f)==2:
            rook=f+3 if t>f else f-4;dest=f+1 if t>f else f-1;b[dest]=b[rook];b[rook]='.'
    for s,r in ((0,'Q'),(7,'K'),(56,'q'),(63,'k')):
        if f==s or t==s:rights=rights.replace(r,'')
    return Board(''.join(b),-c,rights,(f+t)//2 if p.lower()=='p' and abs(f-t)==16 else None,0 if p.lower()=='p' or capt!='.' else B.half+1,B.full+(c==-1))
def legal(B):return [m for m in pseudo(B) if not checks(push(B,m),B.turn)]
def uci(m):return sq(m[0])+sq(m[1])+m[2]
def parse_move(u):return idx(u[:2]),idx(u[2:4]),u[4:]
def perft(B,d):return 1 if d==0 else sum(perft(push(B,m),d-1) for m in legal(B))
def pins(B):
    """Own king, single friendly blocker, enemy compatible slider."""
    c=B.turn;k=B.b.index(king(c));out={}
    for dx,dy in DIR:
        s=step(k,dx,dy);ray=set();front=None
        while s is not None:
            ray.add(s);p=B.b[s]
            if p!='.':
                if front is None and color(p)==c:front=s
                else:
                    if front is not None and color(p)==-c and p.lower() in ('q','b' if dx and dy else 'r'):out[front]=ray.copy()
                    break
            s=step(s,dx,dy)
    return out
def passed(B,f):
    c=color(B.b[f]);opp='p' if c==1 else 'P'
    return not any(p==opp and abs(i%8-f%8)<=1 and (i//8-f//8)*c>0 for i,p in enumerate(B.b))
def evasion_mask(B):
    """Intersection of capture/interposition squares for current checkers, ordinary nonking moves only."""
    k=B.b.index(king(B.turn));mask=set(range(64))
    for a in checks(B,B.turn):
        possible={a};p=B.b[a].lower()
        if p in ('q','r','b'):
            dx=(a%8>k%8)-(a%8<k%8);dy=(a//8>k//8)-(a//8<k//8)
            s=step(k,dx,dy)
            while s is not None and s!=a:possible.add(s);s=step(s,dx,dy)
        mask &= possible
    return mask
