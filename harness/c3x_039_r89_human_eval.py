"""Frozen R89 diagnostic: no optimization on the held root label."""
import argparse,hashlib,json,statistics
from pathlib import Path
import chess,chess.engine
from c3x_assistant_maia import MaiaPolicy
from c3x_human_policy import ANCHORS,prior,posterior,mixture,metrics,candidate_portfolio

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--source",required=True);ap.add_argument("--stockfish",required=True);ap.add_argument("--checkpoint",required=True);ap.add_argument("--nnue",required=True)
    a=ap.parse_args();raw=Path(a.source).read_bytes();src=json.loads(raw)
    assert src["schema"]=="c3x-r89-source-v1" and len(src["rows"])==48
    assert all(sum(x["anchor"]==r for x in src["rows"])==16 for r in ANCHORS)
    model=MaiaPolicy(a.checkpoint);out=[]
    with chess.engine.SimpleEngine.popen_uci(a.stockfish) as sf:
        sf.configure({"Threads":1,"Hash":32,"Use NNUE":True,"EvalFile":a.nnue})
        for row in src["rows"]:
            b=chess.Board();past=[];anchor=row["anchor"]
            for i,u in enumerate(row["history"]):
                if i in row["past_indices"]:past.append(({r:model(b,r) for r in ANCHORS},u))
                b.push_uci(u)
            assert b.fen(en_passant="fen")==row["fen"] and len(past)==4
            ps={r:model(b,r) for r in ANCHORS};w=posterior(prior(anchor),past)
            policies={"matched":ps[anchor],"uniform":mixture(ps,{r:1/3 for r in ANCHORS}),"prior":mixture(ps,prior(anchor)),"posterior":mixture(ps,w)}
            played=row["played"];record={"game_id_hash":row["game_id_hash"],"anchor":anchor,"played":played,"weights":w,"root_policies":ps,"past_likelihoods":[{r:p[r][u] for r in ANCHORS} for p,u in past],"metrics":{k:metrics(p,played) for k,p in policies.items()},"sf":{}}
            for d in (1,5,9):
                infos=sf.analyse(b,chess.engine.Limit(depth=d),multipv=min(3,b.legal_moves.count()),game=object())
                ranked=[i["pv"][0].uci() for i in infos]
                assert len(ranked)==len(set(ranked)) and set(ranked)<={m.uci() for m in b.legal_moves}
                record["sf"][d]={"moves":ranked,"top1":ranked[0]==played,"top3":played in ranked,"nodes":max(i.get("nodes",0) for i in infos)}
            p=candidate_portfolio(ps[anchor],record["sf"][9]["moves"])
            p.update(old_hit=played in p["old_union"],new_hit=played in p["new_union"])
            record["portfolio"]=p;out.append(record)
            print("ROW",len(out),anchor,flush=True)
    def agg(rows):
        return {"n":len(rows),"policies":{k:{m:statistics.mean(r["metrics"][k][m] for r in rows) for m in ("top1","top3","nll","brier")} for k in ("matched","uniform","prior","posterior")},"sf":{d:{m:statistics.mean(r["sf"][d][m] for r in rows) for m in ("top1","top3","nodes")} for d in (1,5,9)},"portfolio":{m:statistics.mean(r["portfolio"][m] for r in rows) for m in ("old_hit","new_hit","old_mass","new_mass","old_extra_count","new_extra_count")}}
    result={"source_sha256":hashlib.sha256(raw).hexdigest(),"scope":"bounded source prefix, diagnostic not training-independent","all":agg(out),"bands":{r:agg([x for x in out if x["anchor"]==r]) for r in ANCHORS},"records":out}
    Path("R89_RESULT.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k!="records"},indent=2))
if __name__=="__main__":main()
