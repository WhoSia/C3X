"""R88 actual standalone recommendation on all locked exposed R86 roots."""
import argparse,hashlib,json,collections
from pathlib import Path
import chess,chess.engine
from c3x_single_recommendation import explain
SOURCE="a71ed503f9404e213e4770a021b501bb73bdf0610dfee2c229be1bd7ca7dfb0c"
ENGINE="6458324545ef0f43b5a74de75c980e08413251247bba500d9befac113a43f325"
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main(source,engine,out):
    if sha(source)!=SOURCE or sha(engine)!=ENGINE:raise ValueError("identity")
    data=json.loads(Path(source).read_text());rows=data["records"]
    if len(rows)!=24 or len({r["case"] for r in rows})!=24:raise ValueError("scope")
    records=[];counts=collections.Counter();concept=collections.defaultdict(collections.Counter)
    with chess.engine.SimpleEngine.popen_uci(str(Path(engine).resolve()),timeout=120) as e:
        e.configure({"Threads":1,"Hash":16,"Use NNUE":True})
        for r in rows:
            b=chess.Board()
            for u in r["history"]:b.push_uci(u)
            if b.fen()!=r["fen"]:raise ValueError("root identity")
            p=explain(b,e);rec=p["recommendation"];q=p["consequences"]
            counts["roots"]+=1;counts["queries"]+=p["engine_queries"];counts["reported_nodes"]+=p["reported_nodes"]
            counts["leaves"]+=len(p["paths"]);counts["terminal_leaves"]+=sum(x["terminal"] for x in p["paths"])
            counts["opponent_nodes"]+=len(p["coverage"]);counts["legal_reply_slots"]+=sum(x["legal"] for x in p["coverage"])
            counts["sampled_reply_slots"]+=sum(x["sampled"] for x in p["coverage"])
            counts["exhaustive_opponent_nodes"]+=sum(x["sampled"]==x["legal"] for x in p["coverage"])
            counts["same_recommendation_as_r86"]+=rec["uci"]==r["root"]["bestmove"]
            counts["common_horizon_plies"]+=q["common_plies"]
            for k,v in q["concepts"].items():
                concept[k]["equal_sampled_endpoint"]+=v["all_sampled_equal"]
                concept[k]["changed_all"]+=v["changed_vs_root_in_all"]
                concept[k]["any_transient"]+=bool(v["transient_paths"])
                concept[k]["divergent"]+=bool(v["counterexample_indices"])
            records.append({"case":r["case"],"packet":p})
            print("R88_CASE",r["case"][:12],rec["san"],len(p["paths"]),q["common_plies"],[(k,v["common_horizon_values"]) for k,v in q["concepts"].items()],flush=True)
    result={"schema":"c3x-r88-exposed-single-recommendation-v1","source_sha":SOURCE,"engine_sha":ENGINE,"counts":dict(counts),"concepts":{k:dict(v) for k,v in concept.items()},"records":records}
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print("R88_RESULT",sha(p),json.dumps({k:v for k,v in result.items() if k!="records"}),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("source","engine","out"):p.add_argument(k)
    a=p.parse_args();main(a.source,a.engine,a.out)
