#!/usr/bin/env python3
"""R63 retrospective offline evidence pilot. No model inference or recommendations."""
from __future__ import annotations
import argparse, hashlib, json, math, statistics, zipfile, copy
from pathlib import Path
from collections import Counter
import chess

ARCHIVE="15598b8de5a82066028f16002febc80a686846679bcdfc446b0310a04c464019"
SOURCE="3bcff94621968cfd8a62dad4fc12331fc00c7041d633fbaec041b5a14434fa88"
MODEL="ba14208b2992d85502f5fb501934abf6aaaeb355e9f3fdf90e326911f562524f"
BANDS=("1200","1800","2400")
CHANNEL={"choice_probability":"HUMAN_POLICY_MODEL_ONLY","choice_probability_interval":"HUMAN_POLICY_CENSORED","legal_move":"BOARD_RULE","occupancy":"CONDITIONAL_BOARD_RULE","geometric_attack":"CONDITIONAL_GEOMETRY"}
class Refuse(ValueError):pass
def require(ok,msg):
    if not ok:raise Refuse(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def identity(initial,moves):return sha(canonical({"initial":initial,"moves":moves}))
def sign(a,b):return int(a>b)-int(a<b)
def prob(x):return type(x) in (float,int) and math.isfinite(x) and 0<=x<=1
def bands_for(row):
    h=row["validity"]["human_salience"]
    require(h["instrument"]=="Maia-3 5M" and h["actual_human_judgment"] is False,"model semantics")
    require(set(h["rating_bands"])==set(BANDS),"rating grid")
    b=h["rating_bands"]
    for k in BANDS:
        x=b[k];a,c=x["candidate_a_probability"],x["candidate_b_probability"]
        require(prob(a) and prob(c) and a+c<=1+1e-12,"invalid pair probabilities")
        require(abs(a+c-x["candidate_pair_mass"])<=1e-12,"pair mass mismatch")
        require(x["pair_supported"]==(a>=.03 and c>=.03 and a+c>=.20),"support mismatch")
        require(prob(x["topk_mass"]) or 1<x["topk_mass"]<=1+1e-6,"topk mass")
        for prefix in ("candidate_a","candidate_b","played"):
            rank=x[prefix+"_rank"]
            require((rank is None and x[prefix+"_probability"]==0) or (type(rank) is int and 1<=rank<=x["topk_size"]),"rank invalid")
        if a!=c and x["candidate_a_rank"] is not None and x["candidate_b_rank"] is not None:require(sign(a,c)==sign(x["candidate_b_rank"],x["candidate_a_rank"]),"rank mismatch")
    count=sum(b[k]["pair_supported"] for k in BANDS)
    require(h["supported_band_count"]==count and h["human_pair_supported"]==(count>=2),"support aggregate mismatch")
    require(h["rating_band_top1_reversal"]==(len({b[k]["top1_move"] for k in BANDS})>1),"top1 mismatch")
    return b
def frame_bank(row):
    initial=chess.Board(row["initial_fen"])
    require(initial.is_valid(),"invalid initial")
    moves=row["moves_before_uci"]
    root=initial.copy(stack=True)
    for u in moves:
        m=chess.Move.from_uci(u);require(m in root.legal_moves,"illegal history");root.push(m)
    supplied=chess.Board(row["position_fen"])
    require(root.fen()==supplied.fen() and supplied.is_valid(),"root replay mismatch")
    pair=row["p0"]["candidate_pair"].split("::")
    require(len(pair)==2 and len(set(pair))==2 and pair==row["validity"]["engine_stability"]["candidate_pair"],"pair identity")
    root_id=identity(initial.fen(),moves)
    frames={root_id:{"board":root,"scope":"RECORDED_ROOT","parent":None,"move":None}}
    children={}
    for u in pair:
        m=chess.Move.from_uci(u);require(m in root.legal_moves,"illegal root candidate")
        child=root.copy(stack=True);child.push(m)
        fid=identity(initial.fen(),moves+[u])
        require(fid not in frames,"frame collision")
        frames[fid]={"board":child,"scope":"CONDITIONAL","parent":root_id,"move":u};children[u]=fid
    return root_id,pair,frames,children
def claim(row,frame,kind,**args):
    x={"case":row["case_id"],"source":SOURCE,"frame":frame,"kind":kind,"channel":CHANNEL[kind],**args}
    return {"id":sha(canonical(x)),**x}
def verify(c,row,bank):
    require(set(c)>= {"id","case","source","frame","kind","channel"},"claim shape")
    require(c["id"]==sha(canonical({k:v for k,v in c.items() if k!="id"})),"claim digest")
    require(c["case"]==row["case_id"] and c["source"]==SOURCE,"source/case mismatch")
    kind=c["kind"];require(kind in CHANNEL and c["channel"]==CHANNEL[kind],"authority mismatch")
    common={"id","case","source","frame","kind","channel"}
    specific={"choice_probability":{"candidate","band","probability","model","units"},"choice_probability_interval":{"candidate","band","lower","upper","model","units"},"legal_move":{"candidate"},
              "occupancy":{"square","piece","scope"},"geometric_attack":{"actor","piece","target","scope"}}
    require(set(c)==common|specific[kind],"claim field mismatch")
    rid,pair,frames,children=bank;require(c["frame"] in frames,"unknown frame")
    f=frames[c["frame"]];b=f["board"]
    if kind in ("choice_probability","choice_probability_interval"):
        require(c["frame"]==rid and c["candidate"] in pair and c["band"] in BANDS,"choice identity")
        require(c["model"]==MODEL and c["units"]=="probability","policy provenance or units")
        x=bands_for(row)[c["band"]]
        prefix="candidate_a" if c["candidate"]==pair[0] else "candidate_b"
        expected=x[prefix+"_probability"]
        if kind=="choice_probability_interval":
            require(x[prefix+"_rank"] is None and c["lower"]==0 and c["upper"]==min(1.,max(0.,1-x["topk_mass"])+1e-6),"censored interval mismatch")
            return "Candidate omitted from archived top-k; only a residual-mass bound, not a zero-probability claim."
        require(x[prefix+"_rank"] is not None,"omitted probability")
        require(prob(c["probability"]) and c["probability"]==expected,"probability mismatch")
        return f"Archived Maia-3 choice estimate at configured band {c['band']}: {c['probability']:.6f}. Not move strength."
    if kind=="legal_move":
        require(c["frame"]==rid and c["candidate"] in pair and chess.Move.from_uci(c["candidate"]) in b.legal_moves,"legal root mismatch")
        return "Candidate is legal on the recorded root."
    require(f["scope"]=="CONDITIONAL" and c["scope"]=="CONDITIONAL","frame scope mismatch")
    m=chess.Move.from_uci(f["move"]);dest=chess.square_name(m.to_square)
    square=c["square"] if kind=="occupancy" else c["actor"]
    require(square==dest,"wrong actor")
    piece=b.piece_at(chess.parse_square(square));require(piece is not None and c["piece"]==piece.symbol(),"wrong piece")
    if kind=="occupancy":return "After the conditional first move, the specified piece occupies its destination."
    require(chess.parse_square(c["target"]) in b.attacks(chess.parse_square(square)),"geometric relation false")
    return "After the conditional first move, the specified piece geometrically attacks the target; capture safety not certified."
def verify_batch(claims,row,bank):
    require(len({c["id"] for c in claims})==len(claims),"duplicate claim")
    return [verify(c,row,bank) for c in claims]
def resign(c):
    c["id"]=sha(canonical({k:v for k,v in c.items() if k!="id"}));return c
def mutations(row,bank,claims):
    rid,pair,frames,children=bank
    p=next(c for c in claims if c["kind"]=="choice_probability")
    o=next(c for c in claims if c["kind"]=="occupancy")
    l=next(c for c in claims if c["kind"]=="legal_move")
    attacks=[c for c in claims if c["kind"]=="geometric_attack"]
    bad=[("wrong_probability",p,{"probability":1-p["probability"] if p["probability"]!=.5 else .25}),
         ("wrong_units",p,{"units":"percent"}),("wrong_model",p,{"model":"0"*64}),
         ("strength_promotion",p,{"channel":"CHESS_VALUE"}),
         ("wrong_frame",p,{"frame":children[pair[0]]}),("wrong_case",p,{"case":"forged"}),
         ("wrong_source",p,{"source":"0"*64}),("wrong_candidate",p,{"candidate":"a1a1"}),
         ("false_played_scope",o,{"scope":"PLAYED"}),("wrong_piece",o,{"piece":"?"}),
         ("wrong_actor",o,{"square":"a1" if o["square"]!="a1" else "h8"}),
         ("illegal_move",l,{"candidate":"a1a1"}),("unlicensed_causal",l,{"kind":"causal_reason"}),
         ("missing_evidence",p,{"frame":"0"*64})]
    if attacks:
        a=attacks[0];b=frames[a["frame"]]["board"];src=chess.parse_square(a["actor"])
        target=next(s for s in chess.SQUARES if s not in b.attacks(src))
        bad.append(("false_geometry",a,{"target":chess.square_name(target)}))
    for c in claims:
        if c["kind"]=="choice_probability_interval":
            bad.append(("false_interval",c,{"upper":1.0 if c["upper"]!=1.0 else .5}))
    counts=Counter()
    for name,c,changes in bad:
        forged=resign(dict(c,**changes))
        try:verify(forged,row,bank)
        except Refuse:counts[name]+=1
        else:raise RuntimeError("accepted semantic mutation "+name)
    for c in claims:
        if c["kind"]=="choice_probability_interval":
            forged={k:v for k,v in c.items() if k not in ("lower","upper")}
            forged.update(kind="choice_probability",channel=CHANNEL["choice_probability"],probability=0.0)
            try:verify(resign(forged),row,bank)
            except Refuse:counts["censored_as_zero"]+=1
            else:raise RuntimeError("censored as zero accepted")
    try:verify_batch([p,p],row,bank)
    except Refuse:counts["duplicate_claim"]+=1
    else:raise RuntimeError("duplicate accepted")
    return counts
def build(row):
    bank=frame_bank(row);rid,pair,frames,children=bank;b=bands_for(row);claims=[]
    for i,u in enumerate(pair):
        for band in BANDS:
            x=b[band];prefix="candidate_a" if i==0 else "candidate_b"
            if x[prefix+"_rank"] is None:
                claims.append(claim(row,rid,"choice_probability_interval",candidate=u,band=band,lower=0,upper=min(1.,max(0.,1-x["topk_mass"])+1e-6),model=MODEL,units="probability"))
            else:
                claims.append(claim(row,rid,"choice_probability",candidate=u,band=band,probability=x[prefix+"_probability"],model=MODEL,units="probability"))
        claims.append(claim(row,rid,"legal_move",candidate=u))
        fid=children[u];board=frames[fid]["board"];dest=chess.Move.from_uci(u).to_square
        piece=board.piece_at(dest);require(piece is not None,"missing moved piece")
        claims.append(claim(row,fid,"occupancy",square=chess.square_name(dest),piece=piece.symbol(),scope="CONDITIONAL"))
        targets=list(board.attacks(dest))
        if targets:claims.append(claim(row,fid,"geometric_attack",actor=chess.square_name(dest),piece=piece.symbol(),target=chess.square_name(targets[0]),scope="CONDITIONAL"))
    rendered=verify_batch(claims,row,bank)
    require(len(rendered)==len(claims),"render mismatch")
    counts=mutations(row,bank,claims)
    # Roundtrip exact record content, not proof of prose semantics.
    require(json.loads(canonical(claims))==claims,"serialization drift")
    return Counter(c["kind"] for c in claims),counts
def stats(rows):
    mass={k:[] for k in BANDS};tv=[];upper=[];conditional=[];rev=ties=0;low_mass_confident=0
    supported=top1=0;claims=Counter();mut=Counter();incomplete=0;missing_band_rows=0
    for r in rows:
        b=bands_for(r);h=r["validity"]["human_salience"]
        supported+=h["human_pair_supported"];top1+=h["rating_band_top1_reversal"]
        order=[]
        for k in BANDS:
            a,c=b[k]["candidate_a_probability"],b[k]["candidate_b_probability"]
            mass[k].append(a+c)
            if b[k]["candidate_a_rank"] is None or b[k]["candidate_b_rank"] is None:missing_band_rows+=1;continue
            order.append(sign(a,c))
            if a+c>0 and a+c<.20 and max(a,c)/(a+c)>=.8:low_mass_confident+=1
        rev+=(-1 in order and 1 in order);ties+=(0 in order);incomplete+=len(order)<3
        a,c=(b["1200"]["candidate_a_probability"],b["1200"]["candidate_b_probability"])
        x,y=(b["2400"]["candidate_a_probability"],b["2400"]["candidate_b_probability"])
        if all(b[k][f] is not None for k in ("1200","2400") for f in ("candidate_a_rank","candidate_b_rank")):
            rest1=max(0.,1-a-c);rest2=max(0.,1-x-y)
            lower=.5*(abs(a-x)+abs(c-y)+abs(rest1-rest2))
            hi=.5*(abs(a-x)+abs(c-y)+rest1+rest2)
            require(-1e-12<=lower<=hi+1e-12<=1+2e-12,"TV bound")
            tv.append(lower);upper.append(hi)
            if a+c>0 and x+y>0:conditional.append(abs(a/(a+c)-x/(x+y)))
        cc,mm=build(r);claims.update(cc);mut.update(mm)
    return {"cases":len(rows),"unique_game_groups":len({r["game_id"] for r in rows}),
            "pair_supported":supported,"top1_reversal":top1,"within_pair_strict_order_reversal":rev,"within_pair_any_tie":ties,"incomplete_pair_cases":incomplete,"missing_pair_band_rows":missing_band_rows,
            "archived_pair_mass_lower_bound_by_band":{k:{"min":min(v),"median":statistics.median(v),"mean":statistics.mean(v),"max":max(v)} for k,v in mass.items()},
            "low_mass_high_conditional_share_band_rows":low_mass_confident,"band_rows":len(rows)*3,
            "tv_complete_endpoint_cases":len(tv),"tv_lower_mean":statistics.mean(tv),"tv_upper_mean":statistics.mean(upper),"tv_lower_max":max(tv),
            "conditional_pair_tv_mean":statistics.mean(conditional),"conditional_pair_tv_count":len(conditional),
            "p0_replay_exact":sum(r["p0_replay_match"] is True for r in rows),
            "accepted_typed_claims":dict(claims),"rejected_semantic_mutations":dict(mut)}
def audit(folder):
    raw=(folder/"g10-p1-scores.json").read_bytes();require(sha(raw)==SOURCE,"source digest")
    d=json.loads(raw);rows=d["cases"];require(d["case_count"]==len(rows)==96 and not d["fresh_local_certificate_induction_opened"],"source denominator")
    require(len({r["case_id"] for r in rows})==96,"duplicate case")
    groups={k:[r for r in rows if r["case_kind"]==k] for k in ("base","annotation_control")}
    require(all(len(v)==48 for v in groups.values()),"strata denominator")
    out={k:stats(v) for k,v in groups.items()}
    require(out["base"]["pair_supported"]==23,"historical support parity")
    return {"schema":"c3x-033-r63-evidence-pilot/1","source_archive":ARCHIVE,"source_member":SOURCE,"model_checkpoint":MODEL,
            "new_maia_inferences":0,"new_engine_searches":0,"strata":out,
            "limits":"Archived top-k pair marginals with explicit missingness; no full-policy KL, calibration, human cognition, causal reason or generated-prose truth. Synthetic mutations are software tests. Exposed historical positions, not prospective confirmation."}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("folder",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    out=audit(a.folder);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(out,indent=2,sort_keys=True)+"\n");print("R63_RESULT",json.dumps(out,sort_keys=True),flush=True)
