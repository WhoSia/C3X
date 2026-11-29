#!/usr/bin/env python3
"""R59 passive retry observer; compose and reverse exact R56 transform."""
import argparse,hashlib,json
from pathlib import Path
from c3x_031_r53_history_checkpoint_overlay import transform,rules
from c3x_031_r56_history_transfer_overlay import ANCHOR,HELPER

def main():
    p=argparse.ArgumentParser();p.add_argument("source",type=Path);p.add_argument("manifest",type=Path);a=p.parse_args()
    root=a.source/"src";old={n:(root/n).read_bytes().decode() for n in rules()}
    base=transform(old)
    s=base["search.cpp"]
    if s.count(ANCHOR)!=1:raise ValueError("R56 anchor")
    s=s.replace(ANCHOR,HELPER+ANCHOR,1)
    edits=[
        ('thread_local bool r53_marked = false;','thread_local bool r53_marked = false;\nthread_local bool r59_retry = false;'),
        ('static void r41_begin(Thread& t, int attempt, int alpha, int beta) {','static void r41_begin(Thread& t, int attempt, int alpha, int beta) {\n    r59_retry = attempt==28;'),
        ('if (r56_receiver || r56_image) {','if (!r59_retry && (r56_receiver || r56_image)) {'),
        ('"r41_snapshot.bin",std::ios','(r59_retry?"r59_snapshot.bin":"r41_snapshot.bin"),std::ios'),
        ('"r41_layout.txt",std::ios','(r59_retry?"r59_layout.txt":"r41_layout.txt"),std::ios'),
        ('"r41_events.txt",std::ios','(r59_retry?"r59_events.txt":"r41_events.txt"),std::ios'),
        ('"C3X_R41_CP attempt="','(r59_retry?"C3X_R59_CP attempt=":"C3X_R41_CP attempt=")'),
        ('"C3X_R41_END accesses="','(r59_retry?"C3X_R59_END accesses=":"C3X_R41_END accesses=")'),
        ('c3x_trace() && c3xAttempt==27','c3x_trace() && (c3xAttempt==27 || c3xAttempt==28)')
    ]
    new=s
    for x,y in edits:
        if new.count(x)!=1:raise ValueError("R59 anchor "+x)
        new=new.replace(x,y,1)
    restored=new
    for x,y in reversed(edits):
        if restored.count(y)!=1:raise ValueError("R59 reverse anchor "+y)
        restored=restored.replace(y,x,1)
    if restored!=s or restored.replace(HELPER,"",1)!=base["search.cpp"] or transform(base,True)!=old:raise ValueError("roundtrip")
    out=dict(base,**{"search.cpp":new})
    for n,v in out.items():(root/n).write_bytes(v.encode())
    h=lambda v:hashlib.sha256(v.encode()).hexdigest()
    a.manifest.write_text(json.dumps({"before":{n:h(v) for n,v in old.items()},"after":{n:h(v) for n,v in out.items()},"roundtrip":True,"scope":"R56 attempt27 splice unchanged; attempt28 passive scalar observation only"},sort_keys=True)+"\n")
if __name__=="__main__":main()
