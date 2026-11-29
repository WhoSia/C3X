#!/usr/bin/env python3
"""R59 retry contact diagnostic; exact R58 parity; one exposed case."""
import argparse,json,shutil
from collections import Counter
from pathlib import Path
from c3x_031_r53_history_checkpoint_court import CASES,inspect
from c3x_031_r41_history_contact_court import compare,snapshot
from c3x_031_r42_history_rescue_court import expected_image
from c3x_031_r47_frozen_discovery import load_frozen,sha,require,NET,BIN
from c3x_031_r48_new_cohort_intervention import DISCOVERY
from c3x_031_r51_root_guard_contrast import R48
from c3x_030_r23_native_replay import run,records
from c3x_030_r33_gate_panel import events
from c3x_031_p2_treatment import matched
from c3x_031_r40_checkpoint_tt_court import fields
CONTACT="0b7c4d7c3b97e93a8467f3b8064ccc8bdda284d1e61af37aaff06891093633b3"
def root_trace(lines):
    return [l for l in lines if l.startswith(("C3X_R23_","C3X_R33_"))]
def alignment(a,b):
    return all(a["cp"][k]==b["cp"][k] for k in ("attempt","root_depth","completed","alpha","beta")) and all(a["root"][k]==b["root"][k] for k in ("move","count","alpha","beta","depth"))
def signature(a):
    return {k:a["root"][k] for k in ("value","update")}
def retry_inspect(folder,lines):
    retry=folder/"retry"
    retry.mkdir()
    for suffix in ("snapshot.bin","layout.txt","events.txt"):
        shutil.copyfile(folder/("r59_"+suffix),retry/("r41_"+suffix))
    initial=snapshot(retry);current={k:v[:] for k,v in initial.items()}
    cp=[fields(l) for l in lines if l.startswith("C3X_R59_CP ")]
    end=[fields(l) for l in lines if l.startswith("C3X_R59_END ")]
    require(len(cp)==len(end)==1 and cp[0]["attempt"]=="28","checkpoint missing")
    starts=[r for r in records(lines,"START") if r["attempt"]=="28"]
    cand=[r for r in records(lines,"CANDIDATE") if r["attempt"]=="28"]
    require(len(starts)==1 and cand and cand[0]["count"]=="1","root alignment")
    require(all(cp[0][k]==starts[0][k] for k in ("alpha","beta")),"window drift")
    first={};written=set();counts=Counter();draws=[];total=0;y1=None
    with (retry/"r41_events.txt").open() as f:
        for line in f:
            serial,n,idx,op,val=line.split();total+=1;idx,val=int(idx),int(val)
            require(int(serial)==total,"serial drift")
            if op=="E":
                require(n=="endpoint" and y1 is None and val==int(cand[0]["value"]),"first return drift")
                y1=total;continue
            if op=="D":
                require(n=="draw" and val==-1+(idx&2),"draw drift")
                if y1 is None:draws.append((idx,val))
                continue
            require(n in current and op in ("R","U","W") and 0<=idx<len(current[n]),"unknown access or pointer")
            token=(n,idx)
            if op in ("R","U"):
                require(current[n][idx]==val,"read/write replay drift")
                if y1 is None and token not in written:first.setdefault((n,idx,op),total)
            else:
                current[n][idx]=val
                if y1 is None:written.add(token)
            if y1 is None:counts[n,op]+=1
    require(y1 is not None and total==int(end[0]["accesses"]),"trace incomplete")
    return {"initial":initial,"first":first,"counts":counts,"draws":draws,"cp":cp[0],"y1":y1,"total":total,"root":cand[0]}


def prefix_events(folder):
    with (folder/"r59_events.txt").open() as f:
        for line in f:
            serial,n,idx,op,val=line.split()
            if op=="E":break
            yield {"serial":int(serial),"family":n,"index":int(idx),"op":op,"value":int(val)}
def identity(r):
    return (r["family"],None if r["op"]=="D" else r["index"],r["op"])
def prefix_difference(a,b):
    from itertools import zip_longest
    first_value=None;first_draw=None;first_identity=None;aligned=0
    for x,y in zip_longest(a,b):
        if x is None or y is None or identity(x)!=identity(y):
            first_identity={"left":x,"right":y};break
        aligned+=1
        if x["value"]!=y["value"]:
            if first_value is None:first_value={"left":x,"right":y}
            if x["op"]=="D" and first_draw is None:first_draw={"left":x,"right":y}
    return {"identity_aligned_events":aligned,"first_identity_difference":first_identity,"first_value_difference":first_value,"first_draw_value_difference":first_draw}

def main():
    p=argparse.ArgumentParser()
    for k in ("census","discovery","prior","contact","r58","folder","base","observer","net","out","receipt"):p.add_argument(k,type=Path)
    a=p.parse_args()
    for f,h in ((a.discovery,DISCOVERY),(a.prior,R48),(a.contact,CONTACT),(a.base,BIN),(a.net,NET)):
        require(sha(f.read_bytes())==h,"identity drift "+f.name)
    require(sha(a.r58.read_bytes())=="d670f7d1e21ba07f1dbe4ee7a3f6ad15203adaedd699cdc0981ace4c49171d7a","R58 receipt drift")
    old_rows={(r["receiver"],r["mode"]):r for r in json.loads(a.r58.read_text())["rows"]}
    cases={r["id"]:r for r in load_frozen(a.census,a.folder)}
    prior={r["id"]:r for r in json.loads(a.prior.read_text())["cases"]}
    frozen={r["id"]:r for r in json.loads(a.discovery.read_text())["cases"]}
    reference={r["id"]:r for r in json.loads(a.contact.read_text())["cases"]}
    rows=[]; count=0; retries={}
    def search(ident,g,name,mode,receiver=None,image=None):
        nonlocal count
        target=frozen[ident]["targets"][g]["target"]
        skip=int(name=="both");folder=a.out/ident/name/mode
        env={"C3X_R33_OBSERVE":"1","C3X_R33_TARGET":target["event"],"C3X_R33_SKIP_FUTILITY":str(skip),"C3X_R33_SKIP_NULL":str(skip),
             "C3X_R29_PROBES":"0","C3X_R31_OBSERVE":"0","C3X_NO_TT_PICKER":"0","C3X_NO_TT_VALUE":"0","C3X_R29_MASK_MOVE":"0","C3X_R29_MASK_VALUE":"0","C3X_R41_HISTORY":"1"}
        if receiver is not None:env.update(C3X_R56_RECEIVER=str(receiver.resolve()),C3X_R56_IMAGE=str(image.resolve()))
        uci,proof=run(a.observer,{"history":cases[ident]["moves"]},a.net,folder,logging=True,paired=False,nnue=True,depth=13,environment=env)
        count+=1
        lines=(folder/"stderr.txt").read_text().splitlines()
        old=prior[ident]["targets"][g]["arms"][name]
        e=matched(events(lines),target)
        require(e["close"]["value"]==old["child_return"],"source target drift")
        obs=inspect(folder,lines)
        obs.update(folder=folder,best=proof["best"],reports=proof["reports"],attempt_ends=records(lines,"END"),trace=root_trace(lines),trace_hash=sha(("\n".join(root_trace(lines))+"\n").encode()))
        require(obs["cp"]==reference[ident]["checkpoints"][name],"receiver checkpoint drift")
        require(proof["best"]["completed"]=="13","completed depth drift")
        if receiver is None:
            require(obs["root"]==reference[ident]["first_roots"][name],"R53 Y1 parity")
        else:
            require((folder/"r41_snapshot.bin").read_bytes()==image.read_bytes(),"post-splice image drift")
            markers=[fields(l) for l in lines if l.startswith("C3X_R56_SPLICE ")]
            require(len(markers)==1,"splice marker")
            obs["changed"]=int(markers[0]["changed"])
        if mode=="full":
            obs["retry"]=retry_inspect(folder,lines)
            require(obs["retry"]["cp"]["attempt"]=="28","retry boundary")
        else:
            require(not (folder/"r59_events.txt").exists(),"unexpected retry in control")
        return obs
    for ident,g in (("R47-024","1"),):
        natural={n:search(ident,g,n,"natural") for n in ("sham","both")}
        x,y=(natural[n] for n in ("sham","both"))
        observed=json.loads(json.dumps(compare(x,y)))
        expected=reference[ident]["contact"]
        require(all(observed[k]==expected[k] for k in ("families","draw_calls_before_y1","draw_values_before_y1","counts_before_y1")),"R53 pre-Y1 contact replay drift")
        D={(n,i) for n in x["initial"] for i,(v,w) in enumerate(zip(x["initial"][n],y["initial"][n])) if v!=w}
        C=D & {(n,i) for arm in natural.values() for (n,i,op) in arm["first"] if op=="R"}
        U=D & {(n,i) for arm in natural.values() for (n,i,op) in arm["first"] if op=="U"}
        P=D-C
        require(len(D)==34 and len(C)==32,"R56 cell count drift")
        freeze={"D":sorted(D),"C":sorted(C),"P":sorted(P),"U":sorted(U)}
        (a.out/ident/"FROZEN_CELLS.json").write_text(json.dumps(freeze,sort_keys=True)+"\n")
        print("R58_FROZEN",ident,json.dumps({k:len(v) for k,v in freeze.items()}),flush=True)
        for n,other in (("sham","both"),("both","sham")):
            own,donor=natural[n],natural[other]
            receiver=own["folder"]/"r41_snapshot.bin";donorfile=donor["folder"]/"r41_snapshot.bin"
            for mode,keys in (("self",set()),("full",D)):
                image=a.out/ident/n/(mode+".image")
                image.write_bytes(expected_image(receiver.read_bytes(),donorfile.read_bytes(),sorted(keys)))
                o=search(ident,g,n,mode,receiver,image)
                require(o["changed"]==len(keys),"changed-cell count")
                if mode=="self":require(o["trace"]==own["trace"] and o["best"]==own["best"],"self parity")
                row={"id":ident,"receiver":n,"mode":mode,"changed":len(keys),"aligned_own":alignment(o,own),"aligned_donor":alignment(o,donor),"checkpoint":o["cp"],"first_root":o["root"],"own_first_root":own["root"],"donor_first_root":donor["root"],"first_signature_matches_own":alignment(o,own) and signature(o)==signature(own),"first_signature_matches_donor":alignment(o,donor) and signature(o)==signature(donor),"best":o["best"],"own_best":own["best"],"donor_best":donor["best"],"draw_calls_before_y1":len(o["draws"]),"image_sha256":sha(image.read_bytes()),"trace_sha256":o["trace_hash"],"cells":{"D":len(D),"C":len(C),"P":len(P),"U":len(U)}}
                row["d13_reports"]=[v for v in o["reports"] if v["public"]["depth"]=="13"]
                row["attempt27_end"]=[v for v in o["attempt_ends"] if v["attempt"]=="27"]
                row["draw_sequence_before_y1"]=o["draws"]
                prior_row=old_rows[n,mode]
                require(json.loads(json.dumps(row))==prior_row,"R58 exact row parity "+n+"/"+mode)
                if mode=="full":
                    retries[n]=(o["retry"],o["folder"])
                    row["retry"]={k:o["retry"][k] for k in ("cp","root","y1","total")}
                rows.append(row);print("R59_RESULT",n,mode,flush=True)
    require(count==6 and len(rows)==4,"denominator")
    left,lf=retries["sham"];right,rf=retries["both"]
    audit={"contact":compare(left,right),"prefix":prefix_difference(prefix_events(lf),prefix_events(rf)),"snapshot_sha256":{n:sha(f.joinpath("r59_snapshot.bin").read_bytes()) for n,(_,f) in retries.items()}}
    print("R59_AUDIT",json.dumps(audit,sort_keys=True),flush=True)
    result={"scope":"one exposed R47-024; passive attempt28 scalar contact; not causal mediation","native_searches":count,"r58_exact_row_parity":4,"rows":rows,"retry_audit":audit,"observer_sha256":sha(a.observer.read_bytes()),"contact_sha256":CONTACT}
    a.receipt.parent.mkdir(parents=True,exist_ok=True);a.receipt.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
if __name__=="__main__":main()
