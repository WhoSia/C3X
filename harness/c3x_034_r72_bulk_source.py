"""Extract only the already-frozen round identities from the official monthly export."""
import argparse, hashlib, json
from pathlib import Path
import chess.pgn
from c3x_034_r72_source_intake import ROUNDS, require, run

FILENAME="lichess_db_broadcast_2026-11.pgn.zst"
SIZE=23066630
URL="https://database.lichess.org/broadcast/"+FILENAME

def digest(p):
    h=hashlib.sha256()
    with Path(p).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()

def main(folder,r64,g10,out):
    folder=Path(folder)
    original=folder/FILENAME
    checks=(folder/"sha256sums.txt").read_text().splitlines()
    expected=[l.split()[0] for l in checks if len(l.split())==2 and l.split()[1]==FILENAME]
    require(len(expected)==1 and original.stat().st_size==SIZE and digest(original)==expected[0],"publisher archive size or checksum mismatch")
    files={rid:(folder/(rid+".pgn")).open("w",encoding="utf-8") for rid,_ in ROUNDS}
    counts={rid:0 for rid,_ in ROUNDS}
    total=0
    try:
        with (folder/"month.pgn").open(encoding="utf-8-sig") as f:
            while True:
                pos=f.tell()
                hdr=chess.pgn.read_headers(f)
                if hdr is None:break
                total+=1
                matches=[rid for rid,url in ROUNDS if hdr.get("BroadcastURL")==url or hdr.get("GameURL","").startswith(url+"/")]
                require(len(matches)<=1,"ambiguous round identity")
                if not matches:continue
                f.seek(pos)
                game=chess.pgn.read_game(f)
                require(game is not None,"round parse mismatch")
                require(not game.errors,"selected round has malformed PGN")
                exporter=chess.pgn.StringExporter(headers=True,variations=False,comments=False)
                files[matches[0]].write(game.accept(exporter)+"\n\n")
                counts[matches[0]]+=1
    finally:
        for f in files.values():f.close()
    print("R72_BULK_CENSUS",json.dumps({"archive_sha256":expected[0],"archive_bytes":SIZE,"headers":total,"round_matches":counts,"license":"CC BY-SA 4.0"},sort_keys=True),flush=True)
    require(all(n>0 for n in counts.values()),"frozen round not found in monthly export")
    run(folder,r64,g10,out)
    p=Path(out);data=json.loads(p.read_text())
    data["archive"]={"url":URL,"sha256":expected[0],"bytes":SIZE,"license":"CC BY-SA 4.0","attribution":"Lichess official broadcast database",
                     "derived_round_files":"mainline PGN reserialized without comments or variations; not original round API bytes","header_census":total,"round_matches":counts}
    p.write_text(json.dumps(data,sort_keys=True,indent=2)+"\n")
    print("R72_BULK_LOCK",digest(p),flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser()
    for k in ("folder","r64","g10","out"):a.add_argument(k)
    x=a.parse_args();main(x.folder,x.r64,x.g10,x.out)
