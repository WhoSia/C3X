"""Replay actual R86A/B engine traces with temporal facts; no new searches."""
import argparse,collections,hashlib,json
from pathlib import Path
import chess
from c3x_strategy_timeline import build,frames_from_uci,markdown
from c3x_human_contrast import need
A="a71ed503f9404e213e4770a021b501bb73bdf0610dfee2c229be1bd7ca7dfb0c"
B="95bc2eec48eb37c47f3366811906da0b1a2cd42218eac287283f5d049ae076c9"
def read(path,sha):
    data=Path(path).read_bytes();need(hashlib.sha256(data).hexdigest()==sha,"archive SHA")
    return json.loads(data)
def main(a,b,out):
    a=read(a,A);b=read(b,B)
    need(b["r86a_sha"]==A and len(a["records"])==len(b["records"])==24,"scope")
    records=[];counts=collections.Counter();concepts=collections.Counter()
    lookup={r["case"]:r for r in b["records"]}
    need(len(lookup)==24 and set(lookup)=={r["case"] for r in a["records"]},"case identity")
    for r in a["records"]:
        board=chess.Board()
        for u in r["history"]:board.push_uci(u)
        need(board.fen()==r["fen"],"root identity")
        p=r["packet"];pair=[p["engine"]["uci"],p["human"]["uci"]]
        w=lookup[r["case"]];need(w["pair"]==pair,"pair identity")
        branches=[]
        for u in pair:
            pv=r["measurements"][u]["40000"]["pv_uci"]
            need(pv and pv[0]==u,"PV identity")
            replies=[]
            for q in w["witnesses"]:
                for v in q["branches"]:
                    if v["candidate"]!=u or not v["legal"]:continue
                    trace=[u,q["reply_uci"]]+v["scores"]["40000"]["pv_uci"]
                    frames=frames_from_uci(board,trace)
                    need(chess.Board(frames[1]["fen"]).fen()==v["fen"],"reply frame")
                    replies.append({"frames":frames})
            branches.append({"san":board.san(chess.Move.from_uci(u)),"pv":frames_from_uci(board,pv),"replies":replies})
        packet=build(board,branches)
        single=build(board,branches[:1])
        need(single["comparison"] is None and single["roots"][0]==packet["roots"][0],"single mode drift")
        c=packet["comparison"]
        counts["pairs"]+=1;counts["single_focus"]+=1
        counts["main_plies"]+=sum(x["main"]["plies"] for x in packet["roots"])
        counts["reply_paths"]+=sum(len(x["replies"]) for x in packet["roots"])
        counts["reply_plies"]+=sum(y["plies"] for x in packet["roots"] for y in x["replies"])
        counts["reconvergent_pairs"]+=bool(c["fen4_reconvergence_plies"])
        counts["any_delayed_first_difference"]+=any(d["first_ply"]>1 for d in c["differences"])
        counts["any_transient_difference"]+=any(d["end_equal"] for d in c["differences"])
        counts["any_difference"]+=bool(c["differences"])
        for d in c["differences"]:
            concepts[d["concept"]]+=1
        counts["common_plies"]+=c["common_plies"]
        records.append({"case":r["case"],"preference":p["preference"],"timeline":packet,"ko":markdown(packet)})
        print("R87_CASE",r["case"][:12],[x["san"] for x in packet["roots"]],c["common_plies"],[(d["concept"],d["first_ply"],d["unequal_suffix_from"]) for d in c["differences"]],flush=True)
    result={"schema":"c3x-r87-temporal-diagnostic-v1","r86a_sha":A,"r86b_sha":B,"counts":dict(counts),"concept_pairs":dict(concepts),"engine_queries":0,"records":records}
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print("R87_RESULT",hashlib.sha256(p.read_bytes()).hexdigest(),json.dumps({k:v for k,v in result.items() if k!="records"}),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("a","b","out"):p.add_argument(k)
    x=p.parse_args();main(x.a,x.b,x.out)
