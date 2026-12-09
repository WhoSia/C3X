"""Train-only channel screening and fixed-head exact pair interactions."""
import argparse,json
from pathlib import Path
import numpy as np
from inspector import load,require
from recover_fc1 import run as recover,infer_tail
from product.c3x_evidence_archive import load_archive


def interactions(a,b,coef,head):
    d=np.asarray(a['mixed0'],dtype=np.int64)-b['mixed0']
    w=np.asarray(coef[1:],dtype=np.int64)
    u=w[:15]*d[:15,None]+w[15:]*d[15:,None]
    active=np.flatnonzero(np.any(u!=0,axis=1)).tolist()
    states=np.asarray([b['fc1']],dtype=np.int64)
    for i in active:states=np.concatenate((states,states+u[i]),axis=0)
    v=np.clip(states>>6,0,127)@np.asarray(head['weights'],dtype=np.int64)+head['bias']
    require(np.array_equal(states[-1],a['fc1']) and int(v[0])==b['scalar'][0] and int(v[-1])==a['scalar'][0],'ENDPOINT')
    masks=np.arange(len(v),dtype=np.int64);edges=[]
    for j,i in enumerate(active):
        for k,h in enumerate(active[j+1:],j+1):
            x,y=1<<j,1<<k;s=masks[(masks&(x|y))==0]
            q=v[s+x+y]-v[s+x]-v[s+y]+v[s]
            edges.append(dict(i=i,j=h,sum=int(q.sum()),n=len(q),abs_sum=int(abs(q).sum()),min=int(q.min()),max=int(q.max())))
    return edges,len(v)


def fit(x,y):
    x=np.asarray(x,dtype=float);y=np.asarray(y,dtype=float)
    xc=x-x.mean(axis=0);yc=y-y.mean();norm=np.sqrt((xc*xc).sum(axis=0)*(yc@yc))
    corr=np.divide(xc.T@yc,norm,out=np.zeros(x.shape[1]),where=norm>0)
    i=int(np.argmax(abs(corr)));d=xc[:,i]@xc[:,i]
    beta=float(xc[:,i]@yc/d) if d else 0.
    return dict(channel=i,train_corr=float(corr[i]),beta=beta,intercept=float(y.mean()-beta*x[:,i].mean()))


def movement(row):
    def one(f):
        u=f['uci'];dx=abs(ord(u[2])-ord(u[0]));dy=abs(int(u[3])-int(u[1]))
        return [int(f['actor'].lower()==p) for p in 'pnbrqk']+[int(f['victim'].lower()==p) for p in '.pnbrqk']+[dx,dy,int(len(u)==5)]
    a,b=map(one,row['facts']);return [x-y for x,y in zip(a,b)]


def run(bpath,cpath,hpath,receipt):
    old={r['case']:r for r in load_archive(receipt) if 'paths' in r}
    h,_=load(hpath,'readout');rec=recover(bpath,cpath,hpath);rows=[]
    for path,kind in ((bpath,'b'),(cpath,'c')):
        data,_=load(path,kind)
        for r in data['records']:
            if r['case'] not in old:continue
            o=old[r['case']];require(o['pair']==r['pair'] and o['split']==r['split'],'JOIN')
            a,b=[c['activation'] for c in r['children']];k=a['meta'][0];require(k==b['meta'][0],'BUCKET')
            coef=rec['buckets'][str(k)]['coefficients'];head=h['groups'][str(k)]
            for t in (a,b):require(all(t[key]==v for key,v in infer_tail(t['fc0'],coef,head).items()),'TAIL')
            p,n=interactions(a,b,coef,head)
            rows.append(dict(case=r['case'],family=r['family'],split=r['split'],bucket=k,reply_delta=o['facts'][0]['reply_count']-o['facts'][1]['reply_count'],movement=movement(o),transform=np.subtract(a['transform'],b['transform']).tolist(),ac1=np.subtract(a['ac1'],b['ac1']).tolist(),pairs=p,coalitions=n))
    require(len(rows)==len(old)==len({r['case'] for r in rows}),'COVERAGE')
    models={};scores=[];edge_models={}
    for k in range(8):
        t=[r for r in rows if r['bucket']==k and r['split']=='train'];q=[r for r in rows if r['bucket']==k and r['split']!='train']
        if len(t)<20:continue
        require(not {r['family'] for r in t}&{r['family'] for r in q},'FAMILY')
        y=[r['reply_delta'] for r in t];m={v:fit([r[v] for r in t],y) for v in ('transform','ac1','movement')};m['mean']=float(np.mean(y));models[str(k)]=m
        for r in q:
            z={v:m[v]['intercept']+m[v]['beta']*r[v][m[v]['channel']] for v in ('transform','ac1','movement')};z['mean']=m['mean']
            scores.append(dict(case=r['case'],family=r['family'],split=r['split'],bucket=k,target=r['reply_delta'],pred=z))
        def ranking(rs):
            sums=np.zeros((15,15))
            for r in rs:
                for p in r['pairs']:sums[p['i'],p['j']]+=p['abs_sum']/p['n']
            return sorted(((float(sums[i,j]/len(rs)),i,j) for i in range(15) for j in range(i+1,15)),key=lambda x:(-x[0],x[1],x[2]))
        top=ranking(t)[:5];e=dict(train=len(t),top=top)
        for split in ('test','external_test'):
            s=[r for r in q if r['split']==split]
            if s:
                other=ranking(s);keys={(i,j) for _,i,j in top};e[split]=dict(n=len(s),overlap=len(keys&{(i,j) for _,i,j in other[:5]}),selected_mean=float(np.mean([v for v,i,j in other if (i,j) in keys])),all_mean=float(np.mean([v for v,_,_ in other])))
        edge_models[str(k)]=e
    return dict(schema='c3x-channel-structure-v1',models=models,edge_models=edge_models,scores=scores,rows=[{k:v for k,v in r.items() if k not in ('movement','transform','ac1')} for r in rows],scope='signed reply-count linear screening, train-selected channels; uniform-context pair second differences, not Shapley-Taylor; exposed archive, no learned concept or causal claim')


def main():
    p=argparse.ArgumentParser();p.add_argument('b');p.add_argument('c');p.add_argument('h');p.add_argument('receipt');p.add_argument('--output',required=True);a=p.parse_args()
    r=run(a.b,a.c,a.h,a.receipt)
    with Path(a.output).open('x',encoding='utf-8') as f:json.dump(r,f,separators=(',',':'),allow_nan=False)
if __name__=='__main__':main()
