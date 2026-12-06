"""R86A: actual full Maia policy and forced Stockfish comparisons on completed games."""
import argparse,hashlib,json,collections
from pathlib import Path
import chess,chess.engine
from c3x_034_r72_candidate_admission import board_from
from c3x_037_r82c_native import score_receipt
from c3x_human_contrast import full_policy,select_alternative,contrast,render_ko,need
SOURCES=("2dec5f5ae34badcfbf919e77dd15deac904377572ffa1272b9ce6910fe9e8310","8e472f205dd784aae8bc78bf185be82d034e046b8471d3f6c2e1eff009e399f0")
MODEL="ba14208b2992d85502f5fb501934abf6aaaeb355e9f3fdf90e326911f562524f"
ENGINE="6458324545ef0f43b5a74de75c980e08413251247bba500d9befac113a43f325"
BANDS=(1200,1800,2400)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def sample(path,expected):
    need(sha(path)==expected,"source hash")
    rows=json.loads(Path(path).read_text())["positions"]
    return sorted(rows,key=lambda r:hashlib.sha256(("C3X-R86A|"+r["game_sha256"]).encode()).hexdigest())[:12]
def observe(e,b,n,move=None):
    last=None
    with e.analysis(b,chess.engine.Limit(nodes=n),game=object(),root_moves=[move] if move is not None else None,info=chess.engine.INFO_ALL) as stream:
        for v in stream:
            if "score" in v:last=dict(v)
        best=stream.wait();nodes=stream.info.get("nodes",0)
    need(last is not None and last.get("pv") and best.move in b.legal_moves,"score message missing")
    if move is not None:need(best.move==move and last["pv"][0]==move,"forced candidate drift")
    return {**score_receipt(last,b.turn),"bestmove":best.move.uci(),"actual_nodes":nodes}
def policies(maia,b):
    root=b.root()
    cmd="position fen "+root.fen()+" moves "+" ".join(m.uci() for m in b.move_stack)
    maia.cmd_position(cmd)
    need(maia.board.fen()==b.fen() and list(maia.board.move_stack)==list(b.move_stack),"Maia history drift")
    maia.multipv=b.legal_moves.count()
    out={}
    for elo in BANDS:
        maia.self_elo=maia.oppo_elo=elo
        _,items=maia.score_moves()
        out[str(elo)]=full_policy(b,items)
    return out
def run(source_b,source_c,checkpoint,engine,out):
    need(sha(checkpoint)==MODEL and sha(engine)==ENGINE,"instrument hash")
    from maia3.uci import Maia3UCIEngine,parse_args
    import torch
    torch.set_num_threads(1)
    cfg=parse_args(["--model","maia3-5m","--checkpoint-path",checkpoint,"--device","cpu","--no-use-amp","--use-uci-history","--temperature","0"])
    maia=Maia3UCIEngine(cfg);maia.ensure_model_loaded()
    rows=sample(source_b,SOURCES[0])+sample(source_c,SOURCES[1])
    need(len(rows)==len({r["game_sha256"] for r in rows})==24,"source scope")
    records=[]
    with chess.engine.SimpleEngine.popen_uci(str(Path(engine).resolve()),timeout=120) as e:
        e.configure({"Threads":1,"Hash":16,"Use NNUE":True})
        for r in rows:
            b=board_from(r);p=policies(maia,b)
            root=observe(e,b,40000)
            engine_move=root["bestmove"];human_move=select_alternative(p["1800"],engine_move)
            measurements={u:{str(n):observe(e,b,n,chess.Move.from_uci(u)) for n in (10000,40000)} for u in (engine_move,human_move)}
            packet=contrast(b,engine_move,human_move,p,measurements)
            records.append({"case":r["game_sha256"],"group":r["group"],"fen":b.fen(),"mover_white":b.turn,"history":r["moves_before_uci"],
                            "played":r["played_uci"],"full_policies":p,"root":root,"measurements":measurements,"packet":packet,"ko":render_ko(packet)})
            print("R86_CASE",r["game_sha256"][:12],packet["engine"]["san"],packet["human"]["san"],packet["preference"],flush=True)
    result={"schema":"c3x-r86a-human-contrast-v1","sources":SOURCES,"model_sha":MODEL,"engine_sha":ENGINE,
            "pairs":24,"policy_rows":72,"legal_policy_entries":sum(len(p) for r in records for p in r["full_policies"].values()),
            "native_queries":120,"nodes":sum(r["root"]["actual_nodes"]+sum(x["actual_nodes"] for d in r["measurements"].values() for x in d.values()) for r in records),
            "top1_agreement_by_band":{str(k):sum(r["packet"]["policy"][str(k)]["top1"]==r["root"]["bestmove"] for r in records) for k in BANDS},
            "status":dict(collections.Counter(r["packet"]["preference"]["status"] for r in records)),
            "reason_status":dict(collections.Counter(r["packet"]["reason_status"] for r in records)),
            "records":records}
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n")
    print("R86_RESULT",sha(p),json.dumps({k:v for k,v in result.items() if k!="records"}),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("source_b","source_c","checkpoint","engine","out"):p.add_argument(k)
    a=p.parse_args();run(a.source_b,a.source_c,a.checkpoint,a.engine,a.out)
