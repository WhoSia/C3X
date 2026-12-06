"""Acquire bounded, source-ordered completed human-game cohort before inference."""
import hashlib,io,json,re,urllib.request
from pathlib import Path
import chess,chess.pgn,zstandard as zstd
URL="https://database.lichess.org/standard/lichess_db_standard_rated_2026-06.pgn.zst"
N=16*1024*1024
ANCHORS=(1200,1800,2400)
def sha(s):return hashlib.sha256(s if isinstance(s,bytes) else s.encode()).hexdigest()
def acquire():
    req=urllib.request.Request(URL,headers={"Range":f"bytes=0-{N-1}","User-Agent":"C3X-R89-research/1.0"})
    with urllib.request.urlopen(req,timeout=90) as r:
        cr=r.headers.get("Content-Range","")
        if r.status!=206 or not cr.startswith(f"bytes 0-{N-1}/"):raise RuntimeError(f"PREFIX_RANGE_UNAVAILABLE:{r.status}:{cr}")
        raw=r.read(N+1)
    if len(raw)!=N:raise RuntimeError("PREFIX_SIZE")
    with zstd.ZstdDecompressor().stream_reader(io.BytesIO(raw)) as reader:
        data=reader.read(256*1024*1024+1)
    if len(data)>256*1024*1024:raise RuntimeError("DECOMPRESS_CAP")
    chunks=re.split(r"(?m)(?=^\[Event )",data.decode("utf-8",errors="replace"))
    rows=[];counts={a:0 for a in ANCHORS};seen_players=set();seen_games=set();seen_fen=set()
    scanned=0
    for chunk in chunks[1:-1]:
        scanned+=1
        if min(counts.values())>=16:break
        g=chess.pgn.read_game(io.StringIO(chunk))
        if g is None or g.errors:continue
        h=g.headers
        if h.get("Event") not in ("Rated Blitz game","Rated Rapid game","Rated Classical game") or h.get("Termination")!="Normal" or h.get("Result") not in ("1-0","0-1","1/2-1/2"):continue
        if "BOT" in (h.get("WhiteTitle"),h.get("BlackTitle")) or g.board().fen()!=chess.STARTING_FEN:continue
        try:ratings=(int(h["WhiteElo"]),int(h["BlackElo"]))
        except (ValueError,KeyError):continue
        a=next((x for x in ANCHORS if all(x-200<=r<x+200 for r in ratings)),None)
        if a is None or counts[a]>=16:continue
        if not h.get("Site","").startswith("https://lichess.org/"):continue
        gid=sha("R89-game:"+h["Site"]);players={sha("R89-player:"+h.get(c,"").casefold()) for c in ("White","Black")}
        if gid in seen_games or len(players)!=2 or players&seen_players:continue
        nodes=list(g.mainline());moves=[n.move.uci() for n in nodes];b=g.board();eligible=[]
        for i,node in enumerate(nodes):
            if 22<=i<=60 and i>=2 and nodes[i-2].clock() is not None and nodes[i-2].clock()>=30 and not b.is_game_over(claim_draw=False):
                fen=b.fen(en_passant="fen")
                if " ".join(fen.split()[:4]) not in seen_fen:eligible.append((sha(gid+":"+str(i)),i,fen))
            b.push(node.move)
        if not eligible:continue
        _,i,fen=min(eligible)
        rows.append({"game_id_hash":gid,"anchor":a,"ratings":ratings,"format":h["Event"],"root_ply":i,"history":moves[:i],"played":moves[i],"fen":fen,"past_indices":list(range(i-8,i,2)),"clock_before":nodes[i-2].clock()})
        counts[a]+=1;seen_players.update(players);seen_games.add(gid);seen_fen.add(" ".join(fen.split()[:4]))
    out={"schema":"c3x-r89-source-v1","url":URL,"range":cr,"prefix_sha256":sha(raw),"prefix_bytes":len(raw),"complete_records_scanned":scanned,"counts":counts,"rows":rows}
    path=Path("R89_SOURCE.json");path.write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
    print("SOURCE_SHA",sha(path.read_bytes()),"COUNTS",counts)
    if min(counts.values())!=16:raise RuntimeError("FROZEN_COHORT_INCOMPLETE")
if __name__=="__main__":acquire()
