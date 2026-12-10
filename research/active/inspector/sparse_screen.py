"""Train-only sparse raw-channel screening beyond a multivariate movement baseline."""
import argparse
import json
from pathlib import Path
import numpy as np
from inspector import load, require
from c3x_evidence_archive import load_archive

SIZES=(1,2,4,8)
RIDGE=10.0


def movement(row):
    def features(f):
        u=f['uci']; dx=ord(u[2])-ord(u[0]);dy=int(u[3])-int(u[1])
        return [int(f['actor'].lower()==p) for p in 'pnbrqk']+[int(f['victim'].lower()==p) for p in '.pnbrqk']+[abs(dx),abs(dy),dx,dy,int(len(u)==5)]
    a,b=map(features,row['facts']);return np.subtract(a,b).tolist()


def scale(x,q):
    m=x.mean(axis=0);s=x.std(axis=0);valid=s>0;s=np.where(valid,s,1.)
    return (x-m)/s,(q-m)/s,valid


def ridge(x,y,q):
    m=y.mean();c=np.linalg.solve(x.T@x+RIDGE*np.eye(x.shape[1]),x.T@(y-m))
    return x@c+m,q@c+m


def screen(train,test):
    require(not {r['family'] for r in train}&{r['family'] for r in test},'FAMILY')
    y=np.asarray([r['target'] for r in train],dtype=float);q=np.asarray([r['target'] for r in test],dtype=float)
    def matrix(rows,key):return np.asarray([r[key] for r in rows],dtype=float)
    m,mq,_=scale(matrix(train,'movement'),matrix(test,'movement'))
    pred0,pq=ridge(m,y,mq)
    result=dict(n=len(test),predictions={'mean':[float(y.mean())]*len(q),'movement':pq.tolist()},selected={})
    for key in ('transform','ac1'):
        x,xq,valid=scale(matrix(train,key),matrix(test,key));selected=[];pred=pred0
        for n in range(1,max(SIZES)+1):
            corr=np.abs(x.T@(y-pred));corr[~valid]=-1.;corr[selected]=-1.
            j=int(np.argmax(corr))
            if corr[j]>=0:selected.append(j)
            pred,pq=ridge(np.column_stack((m,x[:,selected])),y,np.column_stack((mq,xq[:,selected])))
            if n in SIZES:result['predictions'][key+str(n)]=pq.tolist()
        result['selected'][key]=selected
    return result


def run(bpath,cpath,receipt):
    old={r['case']:r for r in load_archive(receipt) if 'paths' in r};rows=[]
    for path,kind in ((bpath,'b'),(cpath,'c')):
        data,_=load(path,kind)
        for r in data['records']:
            if r['case'] not in old:continue
            o=old[r['case']];require(r['pair']==o['pair'] and r['split']==o['split'],'JOIN')
            a,b=[c['activation'] for c in r['children']];k=a['meta'][0];require(k==b['meta'][0],'BUCKET')
            rows.append(dict(case=r['case'],family=r['family'],split=r['split'],bucket=k,target=o['facts'][0]['reply_count']-o['facts'][1]['reply_count'],movement=movement(o),transform=np.subtract(a['transform'],b['transform']).tolist(),ac1=np.subtract(a['ac1'],b['ac1']).tolist()))
    require(len(rows)==len(old)==len({r['case'] for r in rows}),'COVERAGE')
    results=[];models={}
    for k in range(8):
        t=[r for r in rows if r['bucket']==k and r['split']=='train']
        if len(t)<20:continue
        for split in ('test','external_test'):
            q=[r for r in rows if r['bucket']==k and r['split']==split]
            if not q:continue
            s=screen(t,q);models[f'{k}:{split}']=s['selected']
            for i,r in enumerate(q):results.append(dict(case=r['case'],family=r['family'],split=split,bucket=k,target=r['target'],pred={key:p[i] for key,p in s['predictions'].items()}))
    return dict(schema='c3x-sparse-channel-screen-v1',scope='train-only fixed ridge and greedy residual raw-coordinate screening, exposed archive, not SAE or causal feature identification',ridge=RIDGE,sizes=SIZES,models=models,rows=results)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('b');p.add_argument('c');p.add_argument('receipt');p.add_argument('--output',required=True);a=p.parse_args();r=run(a.b,a.c,a.receipt)
    with Path(a.output).open('x',encoding='utf-8') as f:json.dump(r,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
if __name__=='__main__':main()
