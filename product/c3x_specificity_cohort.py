"""Outcome-blind completed-game cohort selection for private local research.

TWIC original bytes are not committed or redistributed. A new issue is not
automatically an independent historical holdout; archive overlap is separate.
"""
import hashlib
import io
import json
import zipfile
from pathlib import Path
import chess
import chess.pgn

SEED = "C3X-effect-specificity-twic1673-frozen"
MAX_GAMES = 24
MAX_PER_EVENT = 2
PLIES = (30, 41, 50, 61, 70, 81)

def digest(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()

def game_records(text):
    stream=io.StringIO(text)
    ordinal=0
    while (g:=chess.pgn.read_game(stream)) is not None:
        ordinal+=1
        h=g.headers
        event=h.get("Event","").strip()
        date=h.get("Date","")
        lower=event.casefold()
        if (g.errors or h.get("Result") not in ("1-0","0-1","1/2-1/2")
            or not event or any(x in lower for x in ("world chess championship","blitz","rapid","speed chess","3-0 thursday"))
            or not "2026.11.24" <= date <= "2026.11.30"
            or not g.board().is_valid() or g.board().fen()!=chess.STARTING_FEN
            or g.board().chess960):
            continue
        moves=[m.uci() for m in g.mainline_moves()]
        if len(moves)<42:
            continue
        key=digest(" ".join(moves))
        choices=[p for p in PLIES if p+8<=len(moves)]
        if not choices:continue
        ply=choices[int(digest(SEED+key+"ply"),16)%len(choices)]
        b=chess.Board()
        for u in moves[:ply]:
            if b.is_game_over(claim_draw=False):break
            b.push_uci(u)
        if len(b.move_stack)!=ply or b.is_game_over(claim_draw=False):continue
        yield {"game_hash":key,"event":event,"date":date,"ordinal":ordinal,
               "result":h["Result"],"ply":ply,"fen":b.fen(en_passant="fen"),
               "fen4":" ".join(b.fen().split()[:4]),"history":moves[:ply],
               "rank":digest(SEED+key+"rank")}

def select(records,limit=MAX_GAMES):
    selected=[];games=set();positions=set();events={}
    for r in sorted(records,key=lambda r:(r["rank"],r["ordinal"])):
        event=r["event"].casefold()
        if r["game_hash"] in games or r["fen4"] in positions or events.get(event,0)>=MAX_PER_EVENT:
            continue
        selected.append(r);games.add(r["game_hash"]);positions.add(r["fen4"])
        events[event]=events.get(event,0)+1
        if len(selected)==limit:break
    if len(selected)!=limit:raise ValueError("COHORT_INSUFFICIENT")
    return selected

def freeze(zip_path):
    raw=Path(zip_path).read_bytes()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=[n for n in z.namelist() if n.lower().endswith(".pgn")]
        if len(names)!=1 or z.testzip() is not None:raise ValueError("COHORT_ZIP")
        pgn=z.read(names[0])
    rows=list(game_records(pgn.decode("latin-1")))
    return {"schema":"c3x-specificity-cohort-v1","source":"TWIC 1673 (2026-11-30)",
            "zip_sha256":hashlib.sha256(raw).hexdigest(),"pgn_sha256":hashlib.sha256(pgn).hexdigest(),
            "eligible_records":len(rows),"seed":SEED,"positions":select(rows)}

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("zip")
    p.add_argument("output")
    a=p.parse_args()
    result=freeze(a.zip)
    Path(a.output).write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("COHORT_FREEZE",json.dumps({k:v for k,v in result.items() if k!="positions"}),flush=True)
