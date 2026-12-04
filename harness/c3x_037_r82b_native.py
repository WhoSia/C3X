"""R82B native activation acquisition, fixed source lock and reference judge."""
import argparse,collections,hashlib,json
from pathlib import Path
import chess,chess.engine
from c3x_034_r72_candidate_admission import board_from,record,classify,require
from c3x_034_r75_candidates import decide
from c3x_029_p34_r3_direct_nnue_classical_eval_trace import trace
from c3x_037_r81_activation import parse
from c3x_candidate_hypotheses import after
from c3x_concept_contrast import material_balance_cp

SOURCE="2dec5f5ae34badcfbf919e77dd15deac904377572ffa1272b9ce6910fe9e8310"
NODES=20000

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write(path,obj):
    path.write_text(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+"\n")
    return sha(path)

def judge(engine,board,color):
    if board.is_game_over(claim_draw=False):return {"kind":"TERMINAL","cp":None,"nodes":0}
    v=engine.analyse(board,chess.engine.Limit(nodes=NODES),game=object(),info=chess.engine.INFO_ALL)
    require(v.get("nodes",0)>0 and v.get("pv") and v["pv"][0] in board.legal_moves,"judge incomplete")
    s=v["score"].pov(color)
    k="BOUND" if v.get("lowerbound") or v.get("upperbound") else "MATE" if s.is_mate() else "CP"
    return {"kind":k,"cp":s.score() if k=="CP" else None,"mate":s.mate(),"nodes":v["nodes"],"depth":v["depth"],
            "pv_uci":[m.uci() for m in v["pv"]]}

def features(b,color):
    # Exact simple rule baselines, not a learned concept ontology.
    return [material_balance_cp(b,color),b.legal_moves.count(),
            sum(len(b.attacks(s)) for s,p in b.piece_map().items() if p.color==color),
            sum(len(b.attacks(s)) for s,p in b.piece_map().items() if p.color!=color),
            int(b.is_check()),len(b.piece_map())]

def run(source,original,patched,out):
    require(sha(source)==SOURCE,"source lock SHA")
    src=json.loads(Path(source).read_text());rows=src["positions"]
    require(src["status"]=="FROZEN" and src["engine_queries"]==0 and len(rows)==384,"source scope")
    require(len({r["game_sha256"] for r in rows})==384 and not set(src["groups"]["train"])&set(src["groups"]["test"]),"source overlap")
    original=str(Path(original).resolve());patched=str(Path(patched).resolve())
    require(sha(original)!=sha(patched),"instrument identity")
    out=Path(out);out.mkdir(parents=True,exist_ok=True);screen=[]
    with chess.engine.SimpleEngine.popen_uci(original,timeout=120) as e:
        require("Use NNUE" in e.options,"SF16 option")
        e.configure({"Threads":1,"Hash":16,"Use NNUE":False})
        for r in rows:
            b=board_from(r)
            def probe(depth):
                infos=e.analyse(b,chess.engine.Limit(depth=depth),multipv=2,game=object(),info=chess.engine.INFO_ALL)
                require(len(infos)==2 and all(v["depth"]>=depth for v in infos),"screen scope")
                return [record(b,v) for v in infos]
            a=probe(8);d=classify(a);z=probe(14) if d["admitted"] else None
            stable=decide(a,z)["stable"] if z is not None else False
            screen.append({**r,"pair":[v["uci"] for v in a],"d8":a,"d14":z,"stable":stable})
    lock=write(out/"R82B_CANDIDATE_LOCK.json",{"source_sha":SOURCE,"original_sha":sha(original),"rows":screen,
                   "activation_seen":False,"judge_seen":False})
    print("R82B_CANDIDATE",lock,"stable",sum(r["stable"] for r in screen),flush=True)
    records=[];parity=missing=0
    with chess.engine.SimpleEngine.popen_uci(original,timeout=120) as e:
        e.configure({"Threads":1,"Hash":16,"Use NNUE":True})
        for i,r in enumerate(screen):
            b=board_from(r);children=[]
            for u in r["pair"]:
                child=after(b,chess.Move.from_uci(u));history=r["moves_before_uci"]+[u]
                t,raw=trace(patched,history)
                if i%24==0:
                    t0,_=trace(original,history);require(t==t0,"static parity");parity+=1
                a=None
                if t["status"]=="IN_CHECK_EVAL_NOT_AVAILABLE":
                    require(child.is_check() and "C3X_ACT " not in raw,"missing reason");missing+=1
                else:
                    require(t["status"]=="DIRECT_STATIC_TRACE_OK" and not child.is_check(),"trace status")
                    a=parse(raw)
                    require(a["meta"][0]==(len(child.piece_map())-1)//4 and a["meta"][2]==int(not child.turn),"bucket/turn")
                children.append({"uci":u,"trace":t,"activation":a,"raw_sha":hashlib.sha256(raw.encode()).hexdigest(),
                    "rule_features":features(child,b.turn),"judge":judge(e,child,b.turn)})
            records.append({"case":r["game_sha256"],"family":r["group"],"source_family":r["family"],"split":r["split"],
                    "pair":r["pair"],"stable":r["stable"],"mover_white":b.turn,"children":children})
            if (i+1)%48==0:print("R82B_PROGRESS",i+1,flush=True)
    require(sha(out/"R82B_CANDIDATE_LOCK.json")==lock,"candidate lock drift")
    result={"schema":"c3x-r82b-native-activation-v1","source_sha":SOURCE,"candidate_sha":lock,
            "original_sha":sha(original),"patched_sha":sha(patched),"static_parity":parity,"missing_children":missing,
            "judge_requested_nodes_per_child":NODES,"judge_actual_nodes":sum(c["judge"]["nodes"] for r in records for c in r["children"]),
            "groups":src["groups"],"records":records}
    digest=write(out/"R82B_ACTIVATIONS.json",result)
    print("R82B_NATIVE",digest,"records",len(records),"parity",parity,"missing_children",missing,
          "judge_nodes",result["judge_actual_nodes"],flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("source","original","patched","out"):p.add_argument(k)
    a=p.parse_args();run(a.source,a.original,a.patched,a.out)
