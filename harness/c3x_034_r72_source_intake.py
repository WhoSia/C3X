"""R72 source-only intake; never imports chess.engine or consumes engine scores."""
import argparse, collections, hashlib, io, json, re
from pathlib import Path
import chess
import chess.pgn

ROUNDS = (
    ("YF2EnLnU","https://lichess.org/broadcast/2026-us-masters/round-9/YF2EnLnU"),
    ("g4MQ6WJ2","https://lichess.org/broadcast/european-small-nations-individual-chess-championship-2026-open/round-9/g4MQ6WJ2"),
)
SEED="C3X-R72-source-20261203-v1"
CHECKPOINTS=(24,32,40,48)
CAP=8
R64_SHA="03116f7b0bb3bd18148852cd16149e3ee3568be0b47f87a83b3eada333be7208"
G10_SHA="3bcff94621968cfd8a62dad4fc12331fc00c7041d633fbaec041b5a14434fa88"

def sha(x):
    return hashlib.sha256(x).hexdigest()

def salted(x):
    return sha((SEED+"|"+x).encode())

def fen4(fen):
    return " ".join(chess.Board(fen).fen().split()[:4])

def require(cond,msg):
    if not cond: raise ValueError(msg)

def prior_census(r64,g10):
    raw64,raw10=Path(r64).read_bytes(),Path(g10).read_bytes()
    require(sha(raw64)==R64_SHA and sha(raw10)==G10_SHA,"prior source SHA mismatch")
    x,y=json.loads(raw64),json.loads(raw10)
    rows=x["cases"]+y["cases"]
    fens=set()
    histories=set();events=set()
    for r in rows:
        for key in ('event','event_name','event_family','published_event_family'):
            if isinstance(r.get(key),str):events.add(normal_event(r[key]))
        f=r.get("root_fen") or r.get("position_fen")
        if f: fens.add(fen4(f))
        if isinstance(r.get("moves_before_uci"),list):
            histories.add(tuple(r["moves_before_uci"]))
    require(len(fens)>=6,"prior census incomplete")
    return fens,histories,events

def normal_event(s):
    return " ".join(re.sub(r"[^\w]+"," ",s.casefold()).split())

def harvest(raw,round_url,old_fens,old_histories,used_games,used_fens,old_events=()):
    require(len(raw)>64 and raw[:2]!=b"PK","raw PGN required")
    stream=io.StringIO(raw.decode("utf-8-sig",errors="strict"))
    counters=collections.Counter()
    pool=[]
    local_games=set()
    while (g:=chess.pgn.read_game(stream)) is not None:
        counters["parsed"]+=1
        hdr=g.headers
        if g.errors: counters["parse_error"]+=1;continue
        if hdr.get("Result") not in {"1-0","0-1","1/2-1/2"}:
            counters["unfinished"]+=1;continue
        if normal_event(hdr.get("Event","")) in old_events:
            counters["known_prior_event"]+=1;continue
        date=hdr.get("Date","").replace(".","-")
        if not re.fullmatch(r"2026-11-(25|26|27|28|29|30)",date):
            counters["date_excluded"]+=1;continue
        gameurl=hdr.get("GameURL","")
        if hdr.get("BroadcastURL")!=round_url and not gameurl.startswith(round_url+"/"):
            counters["round_mismatch"]+=1;continue
        b=g.board()
        if b.chess960 or b.fen()!=chess.STARTING_FEN:
            counters["variant"]+=1;continue
        moves=[m.uci() for m in g.mainline_moves()]
        digest=sha(" ".join(moves).encode())
        if digest in local_games or digest in used_games:
            counters["duplicate_game"]+=1;continue
        local_games.add(digest)
        if len(moves)<60: counters["short"]+=1;continue
        ply=CHECKPOINTS[int(salted(digest),16)%len(CHECKPOINTS)]
        for u in moves[:ply]: b.push_uci(u)
        if b.is_game_over(claim_draw=True) or b.is_check() or b.legal_moves.count()<2:
            counters["checkpoint_ineligible"]+=1;continue
        key=fen4(b.fen())
        if key in old_fens or tuple(moves[:ply]) in old_histories:
            counters["known_prior_overlap"]+=1;continue
        pool.append({"game_sha256":digest,"full_plies":len(moves),"date":date,
                     "event":hdr.get("Event",""),"source_round":round_url,
                     "ply":ply,"initial_fen":chess.STARTING_FEN,"moves_before_uci":moves[:ply],
                     "root_fen":b.fen(),"legal_count":b.legal_moves.count()})
    selected=[]
    for r in sorted(pool,key=lambda r:salted(r["game_sha256"])):
        k=fen4(r["root_fen"])
        if k in used_fens:
            counters["duplicate_position"]+=1;continue
        used_fens.add(k);used_games.add(r["game_sha256"]);selected.append(r)
        if len(selected)==CAP: break
    counters["eligible_before_selection"]=len(pool)
    counters["selected"]=len(selected)
    return selected,dict(counters)

def run(folder,r64,g10,out):
    fens,histories,events=prior_census(r64,g10)
    used_games,used_fens=set(),set()
    records=[];sources=[]
    for rid,url in ROUNDS:
        raw=(Path(folder)/(rid+".pgn")).read_bytes()
        selected,census=harvest(raw,url,fens,histories,used_games,used_fens,events)
        sources.append({"round":url,"bytes":len(raw),"sha256":sha(raw),"census":census})
        records.extend(selected)
    result={"schema":"c3x-r72-source-only-v1","status":"FROZEN_SOURCE_PILOT" if all(s["census"]["selected"]>=2 for s in sources) else "HOLD_INSUFFICIENT_SOURCE",
            "seed":SEED,"sources":sources,"known_prior_fen_count":len(fens),"known_prior_prefix_count":len(histories),"known_prior_event_name_count":len(events),
            "full_historical_disjointness_verified":False,"engine_queries":0,"positions":records}
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print("R72_SOURCE",json.dumps({k:v for k,v in result.items() if k!="positions"},sort_keys=True),"LOCK",sha(p.read_bytes()),flush=True)
    require(result["status"]=="FROZEN_SOURCE_PILOT","insufficient eligible source")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for arg in ("folder","r64","g10","out"):p.add_argument(arg)
    a=p.parse_args();run(a.folder,a.r64,a.g10,a.out)
