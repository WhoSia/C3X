"""Original offline archive audit; no external code, engine or live integration."""
import argparse, hashlib, json, math, zipfile
from pathlib import Path
ARCHIVE='817f2a5cb652196ceb6c6e02d449b64b7f999e3e6b8d082b9128f2bd2d3086eb'
RESULT='17a39ec385b27edb39635bba2543086030a58e62616441561c8d71e0178b5770'

def digest(b):return hashlib.sha256(b).hexdigest()
def require(ok,message):
    if not ok:raise ValueError(message)
def curve(x,k):return 100/(1+math.exp(-k*max(-4000,min(4000,x))))
def auc(pairs):
    positive=[x for x,y in pairs if y==1];negative=[x for x,y in pairs if y==0]
    if not positive or not negative:return None
    return sum(float(x>y)+0.5*float(x==y) for x in positive for y in negative)/(len(positive)*len(negative))
def audit(path):
    require(digest(path.read_bytes())==ARCHIVE,'archive mismatch')
    with zipfile.ZipFile(path) as z:
        require(z.testzip() is None,'CRC failure');raw=z.read('R61_RESULTS.json');lock=json.loads(z.read('R61_PREDICTIONS_LOCK.json'))
    require(digest(raw)==RESULT,'result mismatch')
    require(all('label' not in r and 'judge' not in r for r in lock['held']),'held lock leak')
    rows=json.loads(raw)['rows'];require(len(rows)==36,'denominator')
    output={}
    for split in ('calibration','held'):
        subset=[r for r in rows if r['split']==split];require(len(subset)==18,'split drift')
        resolved=[r for r in subset if r['label'] is not None]
        pairs={key:[(r['features'][key],r['label']) for r in resolved] for key in ('geometry','pv_nonmembership','shallow_gap')}
        for name,k in [('logistic_A',.00368208),('logistic_B',math.log(10)/800)]:
            pairs[name]=[(curve(r['shallow']['open']['cp'],k)-curve(r['shallow']['restricted']['cp'],k),r['label']) for r in resolved]
        negative=[r for r in subset if any(r['judge'][d]['gap']<0 for d in ('10','12'))]
        unresolved=[r for r in subset if r['label'] is None]
        require(all(r['label'] is None for r in negative),'negative gap silently admitted')
        output[split]={'rows':18,'resolved':len(resolved),'costly':sum(r['label']==1 for r in resolved),'low':sum(r['label']==0 for r in resolved),'negative_gap_rows':len(negative),'other_unresolved':len(unresolved)-len(negative),'auc':{k:auc(v) for k,v in pairs.items()},'admit_min':min(len(r['admit']) for r in subset),'admit_max':max(len(r['admit']) for r in subset)}
    examples={str(start):curve(start,.00368208)-curve(start-100,.00368208) for start in (100,500,1000)}
    return {'scope':'retrospective R61 diagnostic; no new searches, no refitting, one exposed FEN','archive_sha256':ARCHIVE,'result_sha256':RESULT,'splits':output,'same_100cp_loss_percentage_point_examples':examples,'new_native_searches':0,'limitations':'AUROC based on one low-cost label per split; unresolved excluded, not independent games; logistic transformations are not calibrated WDL or exact regret'}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    a.out.write_text(json.dumps(audit(a.archive),indent=2,sort_keys=True)+'\n')
    print(a.out.read_text())
