"""R82C black-mover external source-only lock, no native evaluation or feature access."""
import argparse, collections, hashlib, json, re
from pathlib import Path
import chess, chess.pgn
from c3x_034_r72_source_intake import prior_census, fen4, normal_event, require
from c3x_036_r79_source import family, ARCHIVE, PREVIOUS

SEED="C3X-R82C-source-v1"
PRIOR_SHA=(PREVIOUS,"9039d8dbc7e52965fe51c7889378e1df0bad6d3767b5cd1af5ecb46175f4e3a8",
           "f6e90e28d9264530af2b85b7c45fd46581dfdd79c355f2a36544f0393da6e850",
           "2dec5f5ae34badcfbf919e77dd15deac904377572ffa1272b9ce6910fe9e8310")
CHECKPOINTS=(21,29,37,45,53,61,69,77,85,93,101)
CAP=192

def sha(raw):return hashlib.sha256(raw).hexdigest()
def salted(value):return sha((SEED+"|"+value).encode())
def proxy(slug):
    tokens=[v for v in re.findall(r"[a-z0-9]+",slug.casefold()) if not re.fullmatch(r"20\d{2}(?:20\d{2}|\d{2})?",v)]
    return "-".join(tokens[:4])
def partition(group):
    return "external_test"

def select(pool):
    selected=[];groups=collections.Counter();buckets=collections.Counter();fens=set();games=set()
    # Round-robin over available root buckets to avoid domination by opening positions.
    queues=collections.defaultdict(collections.deque)
    for r in sorted(pool,key=lambda r:salted(r["game_sha256"])):
        queues[r["root_bucket"]].append(r)
    while queues and len(selected)<CAP:
        for b in sorted(list(queues)):
            q=queues[b]
            while q and buckets[b]<48:
                r=q.popleft();g=r["group"];f=fen4(r["root_fen"]);d=r["game_sha256"]
                if groups[g]>=8 or f in fens or d in games:continue
                selected.append(r);groups[g]+=1;buckets[b]+=1;fens.add(f);games.add(d)
                break
            if not q or buckets[b]>=48:del queues[b]
            if len(selected)==CAP:break
    return selected

def run(archive,pgn,r64,g10,r72,r75,r79,r82b,out):
    require(sha(Path(archive).read_bytes())==ARCHIVE,"archive SHA")
    old_fens,old_hist,old_events=prior_census(r64,g10)
    old_games=set();old_families=set()
    for path,digest in zip((r72,r75,r79,r82b),PRIOR_SHA,strict=True):
        raw=Path(path).read_bytes();require(sha(raw)==digest,"prior SHA")
        for r in json.loads(raw)["positions"]:
            old_fens.add(fen4(r["root_fen"]));old_hist.add(tuple(r["moves_before_uci"]));old_games.add(r["game_sha256"])
            if r.get("event"):old_events.add(normal_event(r["event"]))
            if fam:=family(r["source_round"]):old_families.add(fam)
    old_groups={proxy(f) for f in old_families}
    pool=[];counts=collections.Counter()
    with Path(pgn).open(encoding="utf-8-sig") as f:
        while True:
            start=f.tell();h=chess.pgn.read_headers(f)
            if h is None:break
            counts["headers"]+=1
            url=h.get("BroadcastURL") or h.get("GameURL","");fam=family(url)
            if not fam or not proxy(fam) or not re.fullmatch(r"2026\.11\.(0[1-9]|[12]\d|30)",h.get("Date","")):continue
            group=proxy(fam)
            if fam in old_families or group in old_groups or normal_event(h.get("Event","")) in old_events:
                counts["known_event_excluded"]+=1;continue
            if h.get("Result") not in {"1-0","0-1","1/2-1/2"}:continue
            f.seek(start);game=chess.pgn.read_game(f)
            if game is None or game.errors:counts["parse_error"]+=1;continue
            b=game.board()
            if b.chess960 or b.fen()!=chess.STARTING_FEN:continue
            moves=[m.uci() for m in game.mainline_moves()]
            digest=sha(" ".join(moves).encode())
            if digest in old_games:counts["known_game_excluded"]+=1;continue
            available=[p for p in CHECKPOINTS if p<len(moves)]
            if not available:continue
            ply=available[int(salted(digest),16)%len(available)]
            for u in moves[:ply]:
                if b.is_game_over(claim_draw=False):break
                b.push_uci(u)
            if len(b.move_stack)!=ply or b.turn!=chess.BLACK or b.is_game_over(claim_draw=True) or b.is_check() or b.legal_moves.count()<2:continue
            if fen4(b.fen()) in old_fens or tuple(moves[:ply]) in old_hist:
                counts["known_position_excluded"]+=1;continue
            pool.append({"game_sha256":digest,"family":fam,"group":group,"split":partition(group),
                         "source_round":url,"event":h.get("Event",""),"date":h["Date"],"ply":ply,
                         "initial_fen":chess.STARTING_FEN,"moves_before_uci":moves[:ply],"root_fen":b.fen(),
                         "legal_count":b.legal_moves.count(),"root_bucket":(len(b.piece_map())-1)//4,
                         "played_uci":moves[ply],"full_plies":len(moves)})
    selected=select(pool)
    groups={s:sorted({r["group"] for r in selected if r["split"]==s}) for s in ("external_test",)}
    split_counts=collections.Counter(r["split"] for r in selected)
    require(not set(groups["external_test"])&old_groups,"prior group overlap")
    ok=len(selected)>=128 and len(groups["external_test"])>=16
    result={"schema":"c3x-r82c-source-v1","status":"FROZEN" if ok else "HOLD_SOURCE","archive_sha":ARCHIVE,
            "prior_source_shas":list(PRIOR_SHA),"license":"Lichess broadcast CC BY-SA 4.0","seed":SEED,
            "counts":dict(counts),"pool":len(pool),"split_counts":dict(split_counts),"groups":groups,
            "root_buckets":dict(collections.Counter(r["root_bucket"] for r in selected)),
            "known_excluded_proxy_groups":sorted(old_groups),"full_umbrella_event_disjointness_verified":False,
            "full_historical_disjointness_verified":False,"engine_queries":0,"positions":selected}
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print("R82C_SOURCE",json.dumps({k:v for k,v in result.items() if k not in {"positions","groups","known_excluded_proxy_groups"}},sort_keys=True),"SHA",sha(p.read_bytes()),flush=True)
    require(ok,"source support hold")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("archive","pgn","r64","g10","r72","r75","r79","r82b","out"):p.add_argument(k)
    a=p.parse_args();run(a.archive,a.pgn,a.r64,a.g10,a.r72,a.r75,a.r79,a.r82b,a.out)
