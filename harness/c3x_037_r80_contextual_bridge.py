"""R80 contextual relation census and direct evaluator/search mode bridge."""
import argparse,collections,hashlib,json
from pathlib import Path
import chess,chess.engine
from c3x_034_r72_candidate_admission import board_from,require
from c3x_029_p34_r3_direct_nnue_classical_eval_trace import trace
from c3x_candidate_hypotheses import after
from c3x_relational_contrast import RelationalContrast
from c3x_r75_frontier import direction,compare_directions
LOCK="2b57ce63b742c0bc30ebee455a93cc4427fb334f6fbcfa8de2fee04affccf0c9"
RESULT="1d245c0658769e867333c6a2bf7c0b73caccf385a6b4d0353fae6622da90f35f"
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def context(b,edge,color):
    a,t=map(chess.parse_square,edge["squares"])
    attacker,victim=b.piece_at(a),b.piece_at(t)
    require(attacker and victim and attacker.color!=color and victim.color==color and t in b.attacks(a),"geometry")
    legal=[m.uci() for m in b.legal_moves if m.from_square==a and m.to_square==t and b.is_capture(m)] if not b.is_game_over(claim_draw=False) else []
    defenders=len(b.attackers(color,t))
    coarse=attacker.symbol().lower()+":"+victim.symbol().lower()
    pin=b.is_pinned(not color,a);check=b.is_check()
    fine=coarse+f"|D{min(defenders,2)}|P{int(pin)}|C{int(check)}|L{int(bool(legal))}"
    return {"edge":edge["id"],"coarse":coarse,"fine":fine,"defenders":defenders,"pinned":pin,"in_check":check,
            "legal_captures":sorted(legal),"terminal":b.is_game_over(claim_draw=False)}
def measure(e,b,color):
    if b.is_game_over(claim_draw=False):return {"kind":"TERMINAL","cp":None,"nodes":0}
    v=e.analyse(b,chess.engine.Limit(depth=8),game=object(),info=chess.engine.INFO_ALL)
    require(v["depth"]>=8 and v["nodes"]>0 and v["pv"] and v["pv"][0] in b.legal_moves,"engine report")
    s=v["score"].pov(color)
    kind="BOUND" if v.get("lowerbound") or v.get("upperbound") else "MATE" if s.is_mate() else "CP"
    return {"kind":kind,"cp":s.score() if kind=="CP" else None,"mate":s.mate(),"nodes":v["nodes"],"depth":v["depth"],"pv_uci":[m.uci() for m in v["pv"]]}
def summarize(rows):
    contexts=[x for r in rows for v in r["children"] for x in v["contexts"]]
    coarse=collections.Counter(x["coarse"] for x in contexts);fine=collections.Counter(x["fine"] for x in contexts)
    games=collections.defaultdict(set)
    for r in rows:
        for v in r["children"]:
            for x in v["contexts"]:games[x["fine"]].add(r["case"])
    return {"games":len(rows),"contexts":len(contexts),"legal":sum(bool(x["legal_captures"]) for x in contexts),
      "terminal":sum(x["terminal"] for x in contexts),"coarse_types":dict(coarse),"fine_types":dict(fine),
      "fine_repeated_across_games":sum(len(v)>1 for v in games.values()),"fine_single_game":sum(len(v)==1 for v in games.values()),
      "static_mode_agreement":dict(collections.Counter(r["static_agreement"] for r in rows)),
      "search_mode_agreement":dict(collections.Counter(r["search_agreement"] for r in rows)),
      "static_vs_search":{m:dict(collections.Counter(compare_directions(r["static_directions"][m],r["search_directions"][m]) for r in rows)) for m in ("classical","nnue")}}
def run(candidate,result,binary,out):
    require(sha(candidate)==LOCK and sha(result)==RESULT,"input SHA")
    src=json.loads(Path(candidate).read_text())["rows"];old={r["case"]:r for r in json.loads(Path(result).read_text())["records"]}
    require(len(src)==len(old)==64 and sum(r["stable"] for r in src)==10,"scope")
    binary=str(Path(binary).resolve());rows=[]
    with chess.engine.SimpleEngine.popen_uci(binary,timeout=120) as classical,chess.engine.SimpleEngine.popen_uci(binary,timeout=120) as nnue:
        for mode,e in (("classical",classical),("nnue",nnue)):
            require("stockfish" in e.id["name"].lower() and "Use NNUE" in e.options,"identity")
            e.configure({"Threads":1,"Hash":16,"Use NNUE":mode=="nnue"})
        for r in src:
            b=board_from(r);g=RelationalContrast().build(b,*r["pair"]);prev=old[r["game_sha256"]]
            require(g==prev["graph"] and r["pair"]==prev["pair"],"prior graph replay")
            children=[];color=b.turn;victims=set("PNBRQ" if color else "pnbrq")
            for i,u in enumerate(r["pair"]):
                p=after(b,chess.Move.from_uci(u))
                cs=[context(p,x,color) for x in g["edges"] if x["stationary"] and x["kind"]=="attack" and x["pieces"][1] in victims and x["present"][i]]
                t,raw=trace(binary,r["moves_before_uci"]+[u])
                require(t["status"] in ("DIRECT_STATIC_TRACE_OK","IN_CHECK_EVAL_NOT_AVAILABLE"),"trace missing")
                static={m:t[m+"_white_pawns"]*(1 if color else -1) if t["status"]=="DIRECT_STATIC_TRACE_OK" else None for m in ("classical","nnue")}
                children.append({"uci":u,"contexts":cs,"trace":t,"raw_trace":raw,"raw_trace_sha256":hashlib.sha256(raw.encode()).hexdigest(),
                    "static":static,"search":{"classical":measure(classical,p,color),"nnue":measure(nnue,p,color)}})
            sd={m:direction(*[x["static"][m] for x in children]) for m in ("classical","nnue")}
            dd={m:direction(*[x["search"][m]["cp"] for x in children]) for m in ("classical","nnue")}
            rows.append({"case":r["game_sha256"],"stable":r["stable"],"pair":r["pair"],"san":prev["san"],"children":children,
                "static_directions":sd,"search_directions":dd,"static_agreement":compare_directions(sd["classical"],sd["nnue"]),
                "search_agreement":compare_directions(dd["classical"],dd["nnue"])})
    report={"scope":"exposed R79; coarse/fine contextual grammar; whole evaluator mode not learned-unit causality",
       "candidate_sha":LOCK,"prior_sha":RESULT,"binary_sha":sha(binary),"all":summarize(rows),"stable":summarize([r for r in rows if r["stable"]]),
       "static_calls":128,"search_calls":sum(v["search"][m]["kind"]!="TERMINAL" for r in rows for v in r["children"] for m in ("classical","nnue")),
       "search_nodes":{m:sum(v["search"][m]["nodes"] for r in rows for v in r["children"]) for m in ("classical","nnue")},"records":rows}
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    print("R80_FINAL",json.dumps({k:v for k,v in report.items() if k!="records"},sort_keys=True),sha(p),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("candidate","result","binary","out"):p.add_argument(k)
    a=p.parse_args();run(a.candidate,a.result,a.binary,a.out)
