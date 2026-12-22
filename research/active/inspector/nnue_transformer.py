"""Independent SF16 HalfKAv2_hm feature refresh and signed LEB128 decoding.
Pinned upstream 68e1e9b3811e16cad014b590d7443b9063b3eb52 (GPL-3.0-or-later).
Raw NNUE evaluation only; no incremental cache or outer evaluation/search.
"""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile
import numpy as np
from inspector import NETWORK, load, require, trunc
from nnue_stacks import DIM, parse, forward
from nnue_accumulator import AccumulatorModel, audit_edge
from harness.c3x_rule_oracle import Board, legal, parse_move, push, checks


def decode(raw, count, width):
    require(width in (16,32) and count>0, 'LEB_CONTRACT')
    a=np.frombuffer(raw,dtype=np.uint8)
    out=np.empty(count,dtype=np.int16 if width==16 else np.int32)
    pos=written=0; maximum=(width+6)//7
    while pos<len(a):
        block=a[pos:min(pos+1048576,len(a))]
        ends=np.flatnonzero(block<128)
        require(len(ends)>0,'LEB_TERMINATOR')
        starts=np.r_[0,ends[:-1]+1];sizes=ends-starts+1
        require(int(sizes.max())<=maximum and written+len(ends)<=count,'LEB_COUNT_WIDTH')
        values=np.empty(len(ends),dtype=np.int64)
        for n in range(1,maximum+1):
            idx=np.flatnonzero(sizes==n)
            if not len(idx):continue
            start=starts[idx];v=np.zeros(len(idx),dtype=np.int64)
            for j in range(n):v|=(block[start+j].astype(np.int64)&127)<<(7*j)
            v-=((block[ends[idx]]&64)!=0).astype(np.int64)<<(7*n)
            require(np.all((v>=-(1<<(width-1)))&(v<(1<<(width-1)))),'LEB_RANGE')
            if n>1:
                bound=1<<(7*(n-1)-1)
                require(np.all((v < -bound)|(v>=bound)),'LEB_NONCANONICAL')
            values[idx]=v
        out[written:written+len(ends)]=values;written+=len(ends);pos+=int(ends[-1])+1
    require(written==count,'LEB_COUNT')
    return out


def indices(board,perspective):
    require(perspective in (1,-1) and len(board.b)==64 and board.b.count('K')==board.b.count('k')==1,'BOARD')
    k=board.b.index('K' if perspective==1 else 'k');f=k%8;r=k//8
    bucket=(7-r if perspective==1 else r)*4+min(f,7-f)
    orient=(56 if perspective==-1 else 0)^(7 if f<4 else 0)
    result=[]
    for s,p in enumerate(board.b):
        if p=='.':continue
        t=10 if p.lower()=='k' else 2*'pnbrq'.index(p.lower())+int(p.isupper()!=(perspective==1))
        result.append(bucket*704+t*64+(s^orient))
    require(2<=len(result)<=32 and len(set(result))==len(result) and max(result)<DIM,'FEATURES')
    return sorted(result)


def transform(board,bias,weights,psqt):
    require(bias.shape==(1536,) and weights.shape==(DIM,1536) and psqt.shape==(DIM,8),'PARAMETER_SHAPE')
    i,j=indices(board,board.turn),indices(board,-board.turn);bucket=(len(i)-1)//4
    parts=[];scores=[]
    for ids in (i,j):
        # SIMD int16 accumulation is modular; clip signed results after refresh.
        acc=(bias.astype(np.int64)+weights[ids].sum(axis=0,dtype=np.int64)).astype(np.int16).astype(np.int64)
        a=np.clip(acc,0,127);parts.append(a[:768]*a[768:]//128)
        scores.append(int(psqt[ids,bucket].sum(dtype=np.int64)))
    require(all(-2**31<=v<2**31 for v in scores) and -2**31<=scores[0]-scores[1]<2**31,'PSQT_OVERFLOW')
    return dict(bucket=bucket,transform=np.concatenate(parts).tolist(),psqt=trunc(scores[0]-scores[1],2))


def parameters(raw):
    desc,blocks,stacks=parse(raw)
    a=[decode(memoryview(raw)[b['offset']:b['offset']+b['bytes']],b['values'],b['bits']) for b in blocks]
    return desc,a[0],a[1].reshape(DIM,1536),a[2].reshape(DIM,8),stacks


def cohort(path,kind):
    data,_=load(path,kind)
    with zipfile.ZipFile(path) as z:
        raw=z.read('R82'+kind.upper()+'_CANDIDATE_LOCK.json')
    require(hashlib.sha256(raw).hexdigest()==data['candidate_sha'],'LOCK')
    rows=json.loads(raw)['rows'];by={r['game_sha256']:r for r in rows}
    require(len(by)==len(rows)==len(data['records']),'COVERAGE');seen=set()
    for r in data['records']:
        k=by[r['case']];require(r['case'] not in seen and k['pair']==r['pair']==[c['uci'] for c in r['children']] and k['group']==r['family'] and k['split']==r['split'],'JOIN');seen.add(r['case'])
        root=Board.parse(k['root_fen']);moves=list(map(parse_move,r['pair']));require(all(m in legal(root) for m in moves),'LEGAL')
        yield r,root,[push(root,m) for m in moves]


def audit(bpath,cpath,net=None):
    params=None
    if net is not None:
        with Path(net).open('rb') as f:raw=f.read(128*1024*1024+1)
        require(len(raw)<=128*1024*1024 and hashlib.sha256(raw).hexdigest()==NETWORK,'NETWORK_SHA');params=parameters(raw)
    model=AccumulatorModel(params[1],params[2],params[3]) if params is not None else None
    rows=[]
    for path,kind in ((bpath,'b'),(cpath,'c')):
        for r,root,children in cohort(path,kind):
            sets=[[set(indices(b,p)) for p in (1,-1)] for b in [root]+children]
            row=dict(case=r['case'],split=r['split'],pair=r['pair'],root_fen=root.fen(),root_to_child=[[[len(sets[0][i]-s[i]),len(s[i]-sets[0][i])] for i in range(2)] for s in sets[1:]],between_children=[len(sets[1][i]^sets[2][i]) for i in range(2)],native_exact=0,trace_available=0)
            if model is not None: row['accumulator_delta_parity']=[]
            for b,c in zip(children,r['children']):
                a=c['activation'];require((a is None)==bool(checks(b,b.turn)),'CHECK_SCOPE')
                if a is None:
                    if model is not None: row['accumulator_delta_parity'].append(None)
                    continue
                row['trace_available']+=1;require(a['meta'][0]==(len(indices(b,1))-1)//4 and a['meta'][2]==int(b.turn==-1),'META')
                if params is not None:
                    _,bias,w,p,stacks=params;t=transform(b,bias,w,p);out=forward(stacks[t['bucket']],t['transform'])
                    incremental,trace=audit_edge(model,root,b,indices)
                    require(incremental==t,'ACCUMULATOR_READOUT_PARITY '+r['case'])
                    row['accumulator_delta_parity'].append(trace)
                    require(t['transform']==a['transform'] and t['psqt']==a['meta'][1] and all(a[k]==v for k,v in out.items()),'NATIVE_PARITY '+r['case']);row['native_exact']+=1
            rows.append(row)
    return dict(schema='c3x-sf16-transformer-v2' if model is not None else 'c3x-sf16-transformer-v1',network_verified=params is not None,accumulator_parity_scope=('INTERNAL_CONSISTENCY_NON_DISCRIMINATING: delta and refresh share indices(); index correctness is tested separately by test_nnue_index_cpp.py against pinned SF16 make_index' if model is not None else None),scope=('source feature indices, full refresh and feature delta parity; native arithmetic only when pinned net supplied; no native cache scheduling, outer eval or search' if model is not None else 'source feature indices and full refresh; native arithmetic only when pinned net supplied; no outer eval or search'),rows=rows)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('b');p.add_argument('c');p.add_argument('--net');p.add_argument('--output',required=True);a=p.parse_args();result=audit(a.b,a.c,a.net)
    with Path(a.output).open('x',encoding='utf-8') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
if __name__=='__main__':main()
