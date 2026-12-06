"""Queen Appendix D inspired finite-tree comparison, not Queen reproduction.

Bottom-up interval backup over retained branches. Scores are Stockfish
finite-search reports converted to the SF16 WDL expected-score scale,
not measured win probabilities or game-theoretic bounds.
"""
from dataclasses import dataclass
import math
import chess.engine

@dataclass(frozen=True)
class Value:
    lower: float
    upper: float
    def __post_init__(self):
        if not all(isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) for x in (self.lower,self.upper)) or not 0<=self.lower<=self.upper<=1:
            raise ValueError("BACKUP_VALUE")

UNKNOWN=Value(0.,1.)

def score_interval(score,ply):
    if type(ply) is not int or ply<0:raise ValueError("BACKUP_PLY")
    bound=score["bound"];cp=score["cp"]
    if bound not in ("none","lower","upper","both"):raise ValueError("BACKUP_BOUND")
    # Mate-distance scores are intentionally excluded from this diagnostic.
    if score["mate"] is not None or cp is None or bound=="both":return UNKNOWN
    if type(cp) is not int:raise ValueError("BACKUP_CP")
    # python-chess SF16 model expected score = win + half draw.
    v=chess.engine.Cp(cp).wdl(model="sf16",ply=ply).expectation()
    return Value(0 if bound=="upper" else v,1 if bound=="lower" else v)

def backup(values,*,maximize,missing=0):
    if type(maximize) is not bool or type(missing) is not int or missing<0:
        raise ValueError("BACKUP_SCOPE")
    vs=list(values)
    if any(not isinstance(v,Value) for v in vs):raise ValueError("BACKUP_TYPE")
    if missing:vs.append(UNKNOWN)
    if not vs:return UNKNOWN
    f=max if maximize else min
    return Value(f(v.lower for v in vs),f(v.upper for v in vs))

def preference(a,b,margin=.10):
    if not isinstance(a,Value) or not isinstance(b,Value) or isinstance(margin,bool) or not isinstance(margin,(float,int)) or not math.isfinite(margin) or not 0<margin<=1:
        raise ValueError("BACKUP_MARGIN")
    lo,hi=a.lower-b.upper,a.upper-b.lower
    status="A_AHEAD" if lo>=margin else "B_AHEAD" if hi<=-margin else "UNRESOLVED"
    return {"lower_gap":lo,"upper_gap":hi,"status":status,
            "scope":"finite score interval backup under declared retained tree; not causal or exhaustive chess value"}

def reply_tree(scores,legal,ply,margin=.10):
    legal=set(legal)
    if not legal or not scores or not set(scores)<=legal:raise ValueError("BACKUP_REPLY_SCOPE")
    values={r:score_interval(s,ply) for r,s in scores.items()}
    sampled=backup(values.values(),maximize=False)
    expanded=backup(values.values(),maximize=False,missing=len(legal)-len(values))
    # For each observed reply, compare to retained alternatives from opponent POV.
    # Root mover score larger means worse for the opponent.
    refuted=[]
    for r,v in values.items():
        others=[x for u,x in values.items() if u!=r]
        if others and preference(v,backup(others,maximize=False),margin)["status"]=="A_AHEAD":
            refuted.append(r)
    return {"sampled":{"lower":sampled.lower,"upper":sampled.upper},
            "with_unsearched":{"lower":expanded.lower,"upper":expanded.upper},
            "sampled_replies":len(values),"legal_replies":len(legal),
            "inferior_observed_replies":sorted(refuted),
            "scope":"observed opponent reply scores on common scale; missing replies unresolved"}
