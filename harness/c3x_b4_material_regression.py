"""B4 repair regression, not new blinded acceptance; original 4/8 FAIL retained."""
import argparse,hashlib,json
from pathlib import Path
import chess,chess.engine
from c3x_game_review import build_card
BINARY="78cae269c73eb080c8a508e839dcde15ce48888b3fc4317fa3311de49e5ee7bb"
def run(engine,fixture,out):
    assert hashlib.sha256(Path(engine).read_bytes()).hexdigest()==BINARY
    cases=json.loads(Path(fixture).read_text())["cases"];assert len(cases)==8
    results=[]
    with chess.engine.SimpleEngine.popen_uci(str(Path(engine).resolve()),timeout=120) as e:
        e.configure({"Use NNUE":False,"Threads":1,"Hash":16})
        for c in cases:
            b=chess.Board(c["fen"]);a,z=(chess.Move.from_uci(c[k]) for k in ("A","B"))
            card=build_card(b,{"ply":len(b.move_stack)+1,"played_uci":a.uci(),"rival_uci":z.uci(),"display_label":c["id"],"fen_before":b.fen(en_passant="fen"),"played_san":b.san(a),"rival_san":b.san(z)},"CLAUDE_B4_REPAIR",e)
            n=card["narrative"];base=n["endpoint_material_cp"];late=n.get("late_material")
            results.append({"id":c["id"],"base":base,"old_stated":base[0]!=base[1],"late":late,"highlighted":n["late_material_highlighted"],
                            "gap":n["late_material_display_gap_cp"],"comparison":n["comparison"],
                            "pv":[r["pv"] for r in n["roots"]]})
    tac=[r for r in results if "-TAC-" in r["id"]];other=[r for r in results if "-TAC-" not in r["id"]]
    report={"old_stated":sum(r["old_stated"] for r in results),"tactical_primary":sum(r["old_stated"] or r["highlighted"] for r in tac),
            "tactical_witness_available":sum(r["old_stated"] or r["late"] is not None for r in tac),
            "tactical_n":len(tac),"small_gap_new_highlights":sum(r["highlighted"] for r in other),"rows":results}
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+"\n")
    print("B4_REPAIR",json.dumps({k:v for k,v in report.items() if k!="rows"}),hashlib.sha256(p.read_bytes()).hexdigest(),flush=True)
    x=next(r for r in results if r["id"]=="T04-TAC-3");print("B4_TAC3",json.dumps({k:v for k,v in x.items() if k!="pv"},ensure_ascii=False),flush=True)
    # Do NOT redefine original 6/8 or first repair primary target as passed.
    # Actual pinned run has gap 87; both lines capture on ply 7, B recaptured on ply 8.
    assert report["old_stated"]==4 and report["tactical_primary"]==4
    assert report["tactical_witness_available"]==5 and report["small_gap_new_highlights"]==0
    assert x["late"]["ply"]==7 and x["late"]["material_cp"]==[100,300]
    assert x["late"]["common_end_ply"]==8 and x["late"]["common_end_material_cp"]==[100,0]
    assert not x["highlighted"]
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("engine","fixture","out"):p.add_argument(k)
    a=p.parse_args();run(a.engine,a.fixture,a.out)
