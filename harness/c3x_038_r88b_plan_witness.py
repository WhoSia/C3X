"""Post-hoc R88B: derive conditional plan witnesses from immutable R88 records."""
import argparse,hashlib,json,collections
from pathlib import Path
import chess
from c3x_conditional_plan_witness import compile_plan,render_ko
SOURCE="df04bac2e92b9f0d03be8240105acfa2daa2a657fb8e1dae4b81a08b5b50ab1c"
def main(src,out):
    raw=Path(src).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SOURCE:raise ValueError("source hash")
    d=json.loads(raw);records=[];c=collections.Counter()
    for r in d["records"]:
        p=r["packet"];t=p["timeline"];b=chess.Board(t["origin_fen"])
        for u in t["history_uci"]:b.push_uci(u)
        if b.fen(en_passant="fen")!=t["fen"]:raise ValueError("history")
        q=compile_plan(b,p);w=q["repeated_own_action"]
        c["roots"]+=1;c["pv_reply_in_sample"]+=q["pv_first_reply_in_sample"] is True
        c["recurring_action"]+=w is not None
        if w:
            c["recurring_with_shared_target"]+=bool(w["new_attacks_in_all_paths"])
            c["recurring_also_in_main_pv"]+=bool(w["main_pv_occurrences"])
        records.append({"case":r["case"],"witness":q,"ko":render_ko(q)})
        print("R88B_CASE",r["case"][:12],q["root"],json.dumps(w,ensure_ascii=False),flush=True)
    result={"schema":"c3x-r88b-posthoc-plan-witness-v1","r88_sha":SOURCE,"counts":dict(c),"engine_queries":0,"records":records}
    f=Path(out);f.parent.mkdir(parents=True,exist_ok=True);f.write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+"\n")
    print("R88B_RESULT",hashlib.sha256(f.read_bytes()).hexdigest(),json.dumps(dict(c)),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("src");p.add_argument("out");a=p.parse_args();main(a.src,a.out)
