#!/usr/bin/env python3
"""R60 single-cell retry exchange; exact R59 baseline parity."""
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
    for k in ("census","discovery","prior","contact","r58","r59","folder","base","observer","net","out","receipt"):p.add_argument(k,type=Path)
    a=p.parse_args()
    for f,h in ((a.discovery,DISCOVERY),(a.prior,R48),(a.contact,CONTACT),(a.base,BIN),(a.net,NET)):
        require(sha(f.read_bytes())==h,"identity drift "+f.name)
    require(sha(a.r58.read_bytes())=="d670f7d1e21ba07f1dbe4ee7a3f6ad15203adaedd699cdc0981ace4c49171d7a","R58 receipt drift")
    require(sha(a.r59.read_bytes())=="4157b7ad58f3d0e57b3acba79b4780129df9cd1401a7a284a813f1a470b820a2","R59 receipt drift")
    r59=json.loads(a.r59.read_text())
    r59_rows={(r["receiver"],r["mode"]):r for r in r59["rows"]}
    old_rows={(r["receiver"],r["mode"]):r for r in json.loads(a.r58.read_text())["rows"]}
    cases={r["id"]:r for r in load_frozen(a.census,a.folder)}
    prior={r["id"]:r for r in json.loads(a.prior.read_text())["cases"]}
    frozen={r["id"]:r for r in json.loads(a.discovery.read_text())["cases"]}
    reference={r["id"]:r for r in json.loads(a.contact.read_text())["cases"]}
    rows=[]; count=0; retries={}; treatments=[]; base_arms={}; base_images={}
    def search(ident,g,name,mode,receiver=None,image=None,retry_receiver=None,retry_image=None):
        nonlocal count
        target=frozen[ident]["targets"][g]["target"]
        skip=int(name=="both");folder=a.out/ident/name/mode
        env={"C3X_R33_OBSERVE":"1","C3X_R33_TARGET":target["event"],"C3X_R33_SKIP_FUTILITY":str(skip),"C3X_R33_SKIP_NULL":str(skip),
             "C3X_R29_PROBES":"0","C3X_R31_OBSERVE":"0","C3X_NO_TT_PICKER":"0","C3X_NO_TT_VALUE":"0","C3X_R29_MASK_MOVE":"0","C3X_R29_MASK_VALUE":"0","C3X_R41_HISTORY":"1"}
        if receiver is not None:env.update(C3X_R56_RECEIVER=str(receiver.resolve()),C3X_R56_IMAGE=str(image.resolve()))
        if retry_receiver is not None:env.update(C3X_R60_RECEIVER=str(retry_receiver.resolve()),C3X_R60_IMAGE=str(retry_image.resolve()))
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
        if mode.startswith("full"):
            obs["retry"]=retry_inspect(folder,lines)
            require(obs["retry"]["cp"]["attempt"]=="28","retry boundary")
        else:
            require(not (folder/"r59_events.txt").exists(),"unexpected retry in control")
        obs["starts"]=records(lines,"START")
        if retry_image is not None:
            require((folder/"r59_snapshot.bin").read_bytes()==retry_image.read_bytes(),"retry post-image drift")
            marks=[fields(l) for l in lines if l.startswith("C3X_R60_SPLICE ")]
            require(marks==[{"changed":"1" if mode=="full_exchange" else "0"}],"retry splice marker")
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
            for mode,keys in (("full",D),):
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
                require(json.loads(json.dumps(row))==r59_rows[n,mode],"R59 baseline row drift")
                require(sha((o["folder"]/"r59_snapshot.bin").read_bytes())==r59["retry_audit"]["snapshot_sha256"][n],"R59 retry snapshot drift")
                require(o["retry"]["initial"]["main"][324]==(-3908 if n=="sham" else -560),"R59 scalar drift")
                rows.append(row);base_arms[n]=o;base_images[n]=(receiver,image)
                print("R60_BASELINE",n,flush=True)
        for n,other in (("sham","both"),("both","sham")):
            baseline=base_arms[n];donor=base_arms[other]
            receiver,image=base_images[n]
            rr=baseline["folder"]/"r59_snapshot.bin";dr=donor["folder"]/"r59_snapshot.bin"
            for mode,keys in (("full_self",()),("full_exchange",(("main",324),))):
                ri=a.out/ident/n/(mode+".image")
                ri.write_bytes(expected_image(rr.read_bytes(),dr.read_bytes(),keys))
                o=search(ident,g,n,mode,receiver,image,rr,ri)
                require(o["cp"]==baseline["cp"] and o["root"]==baseline["root"],"attempt27 prefix drift")
                require(o["retry"]["cp"]==baseline["retry"]["cp"],"retry checkpoint drift")
                def before_retry(arm):
                    out=[]
                    for line in arm["trace"]:
                        out.append(line)
                        if line.startswith("C3X_R23_START ") and fields(line)["attempt"]=="28":return out
                    raise ValueError("missing attempt28 start")
                require(before_retry(o)==before_retry(baseline),"pre-retry root trace drift")
                if mode=="full_self":
                    require(o["trace"]==baseline["trace"] and o["best"]==baseline["best"] and o["reports"]==baseline["reports"],"retry self parity")
                    require((o["folder"]/"r59_events.txt").read_bytes()==(baseline["folder"]/"r59_events.txt").read_bytes(),"retry self event parity")
                x=o["retry"];y=baseline["retry"];z=donor["retry"]
                row={"receiver":n,"mode":mode,"aligned_own":alignment(x,y),"aligned_donor":alignment(x,z),
                     "retry":{"cp":x["cp"],"root":x["root"],"y1":x["y1"],"total":x["total"]},
                     "own_root":y["root"],"donor_root":z["root"],"scalar":x["initial"]["main"][324],
                     "best":o["best"],"own_best":baseline["best"],"donor_best":donor["best"],
                     "d13_reports":[v for v in o["reports"] if v["public"]["depth"]=="13"],
                     "retry_starts":[v for v in o["starts"] if int(v["attempt"])>=28],
                     "draws":x["draws"],"image_sha256":sha(ri.read_bytes()),"trace_sha256":o["trace_hash"],
                     "prefix_vs_own":prefix_difference(prefix_events(o["folder"]),prefix_events(baseline["folder"])),
                     "prefix_vs_donor":prefix_difference(prefix_events(o["folder"]),prefix_events(donor["folder"]))}
                treatments.append(row);print("R60_RESULT",json.dumps(row,sort_keys=True),flush=True)
    require(count==8 and len(rows)==2 and len(treatments)==4,"denominator")
    left,lf=retries["sham"];right,rf=retries["both"]
    audit={"contact":compare(left,right),"prefix":prefix_difference(prefix_events(lf),prefix_events(rf)),"snapshot_sha256":{n:sha(f.joinpath("r59_snapshot.bin").read_bytes()) for n,(_,f) in retries.items()}}
    require(json.loads(json.dumps(audit))==r59["retry_audit"],"R59 retry audit drift")
    result={"scope":"one exposed R47-024; retry-only main324 exchange; conditional causal test","native_searches":count,"r59_full_row_parity":2,"baseline_rows":rows,"treatments":treatments,"retry_audit":audit,"observer_sha256":sha(a.observer.read_bytes()),"contact_sha256":CONTACT}
    a.receipt.parent.mkdir(parents=True,exist_ok=True);a.receipt.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
if __name__=="__main__":main()
