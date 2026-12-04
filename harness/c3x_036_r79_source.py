"""R79 source-only intake from frozen November broadcast archive.
No engine imports or goal measures. One checkpoint per completed game.
"""
import argparse,collections,hashlib,json,re
from pathlib import Path
from urllib.parse import urlsplit
import chess,chess.pgn
from c3x_034_r72_source_intake import prior_census,fen4,normal_event,require
ARCHIVE="b6803dbb689344ada45fd0562a4f921a0b344596918774a1dddc09503977812d"
PREVIOUS="723450f51a8ac6977cbb444bd63ec1c201409e3498d1c680ecdaee4259b5583e"
SEED="C3X-R79-source-v1"
CHECKPOINTS=(24,32,40,48)
CAP=64
FAMILY_CAP=4

def sha(x):return hashlib.sha256(x).hexdigest()
def salted(x):return sha((SEED+"|"+x).encode())
def family(url):
    p=urlsplit(url)
    bits=p.path.strip("/").split("/")
    return bits[1].casefold() if p.hostname=="lichess.org" and len(bits)>=3 and bits[0]=="broadcast" else None

def choose(pool):
    result=[];families=collections.Counter();seen_fen=set();seen_game=set()
    for r in sorted(pool,key=lambda r:(salted(r["game_sha256"]),r["source_round"])):
        key=fen4(r["root_fen"]);g=r["game_sha256"];f=r["family"]
        if families[f]>=FAMILY_CAP or key in seen_fen or g in seen_game:continue
        result.append(r);families[f]+=1;seen_fen.add(key);seen_game.add(g)
        if len(result)==CAP:break
    return result,dict(families)

def run(archive,pgn,r64,g10,previous,r75,out):
    require(sha(Path(archive).read_bytes())==ARCHIVE and sha(Path(previous).read_bytes())==PREVIOUS,"archive or prior SHA")
    old_fens,old_hist,old_events=prior_census(r64,g10)
    require(sha(Path(r75).read_bytes())=="9039d8dbc7e52965fe51c7889378e1df0bad6d3767b5cd1af5ecb46175f4e3a8","R75 source SHA")
    prev=json.loads(Path(previous).read_text())["positions"]+json.loads(Path(r75).read_text())["positions"]
    old_events.update(normal_event(r["event"]) for r in prev if r.get("event"))
    old_fens.update(fen4(r["root_fen"]) for r in prev)
    old_hist.update(tuple(r["moves_before_uci"]) for r in prev)
    old_games={r["game_sha256"] for r in prev}
    old_families={family(r["source_round"]) for r in prev}
    pool=[];counts=collections.Counter()
    with Path(pgn).open(encoding="utf-8-sig") as f:
        while True:
            pos=f.tell();h=chess.pgn.read_headers(f)
            if h is None:break
            counts["headers"]+=1
            url=h.get("BroadcastURL") or h.get("GameURL","")
            fam=family(url);date=h.get("Date","")
            if not fam or fam in old_families or not re.fullmatch(r"2026\.11\.(0[1-9]|1[0-9]|2[0-4])",date):continue
            if normal_event(h.get("Event","")) in old_events or h.get("Result") not in {"1-0","0-1","1/2-1/2"}:continue
            counts["header_eligible"]+=1
            f.seek(pos);g=chess.pgn.read_game(f)
            if g is None or g.errors:counts["parse_error"]+=1;continue
            board=g.board()
            if board.chess960 or board.fen()!=chess.STARTING_FEN:continue
            moves=[m.uci() for m in g.mainline_moves()]
            if len(moves)<60:continue
            digest=sha(" ".join(moves).encode())
            if digest in old_games:continue
            ply=CHECKPOINTS[int(salted(digest),16)%len(CHECKPOINTS)]
            for u in moves[:ply]:
                if board.is_game_over(claim_draw=False):break
                board.push_uci(u)
            if len(board.move_stack)!=ply or board.is_game_over(claim_draw=True) or board.is_check() or board.legal_moves.count()<2:continue
            if fen4(board.fen()) in old_fens or tuple(moves[:ply]) in old_hist:continue
            pool.append({"game_sha256":digest,"family":fam,"source_round":url,"event":h.get("Event",""),"date":date,
                         "ply":ply,"initial_fen":chess.STARTING_FEN,"moves_before_uci":moves[:ply],
                         "root_fen":board.fen(),"legal_count":board.legal_moves.count(),"full_plies":len(moves)})
    selected,families=choose(pool)
    result={"schema":"c3x-r79-source-lock-v1","archive_sha":ARCHIVE,"prior_r72_sha":PREVIOUS,
            "license":"Lichess broadcast CC BY-SA 4.0","seed":SEED,"counts":dict(counts),
            "eligible_pool":len(pool),"families":families,"positions":selected,"engine_queries":0,
            "known_fens":len(old_fens),"known_histories":len(old_hist),"excluded_r72_r75_slugs":sorted(old_families),
            "full_historical_disjointness_verified":False,
            "status":"FROZEN" if len(selected)==CAP and len(families)>=16 else "HOLD_SOURCE"}
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print("R79_SOURCE",json.dumps({k:v for k,v in result.items() if k!="positions"},sort_keys=True),sha(p.read_bytes()),flush=True)
    require(result["status"]=="FROZEN","source admission hold")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("archive","pgn","r64","g10","previous","r75","out"):p.add_argument(k)
    a=p.parse_args();run(a.archive,a.pgn,a.r64,a.g10,a.previous,a.r75,a.out)
