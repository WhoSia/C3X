"""Run the fixed offline research portfolio with explicit inputs and a local receipt.
No downloads, installs, remote writes, engine searches, or arbitrary shell commands.
"""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys

BASE = 'research/active/inspector/'
LOCKS = {
    'b': '3c412699f4e3b92b834f52a09c3d6e3ffa95253d7e2a4384ad5c966e887ded4d',
    'c': 'bdeaa14c37b9a1ea5f825843c2f1f18890ceebe4d8b26c22d1cd24005bd024a8',
    'readout': '0750a70cce0da50297292ebfeee698a86280d900cb0d2f68d3eac141cd76b01e',
    'contrast': '3816062d4199cea17ea0611eb4094aee60b051d11c37918bb9356b11d5f080fd',
    'indices': 'ced9cfd2d7e05463f7d0e804d2506de502511f44dbbe0cad2c4e0da790fb624b',
}
STAGES = (
    ('arithmetic', 'inspector.py', ('b','c','readout'), ('inspector.py',), 'c3x-sf16-inspector-v1'),
    ('fc1', 'recover_fc1.py', ('b','c','readout'), ('inspector.py','recover_fc1.py'), 'c3x-sf16-fc1-recovery-v1'),
    ('group_cv', 'group_cv_probes.py', ('b','c','contrast','indices'), ('inspector.py','kernel_controls.py','group_cv_probes.py'), 'c3x-group-cv-probes-v1'),
    ('reply_profiles', 'reply_profiles.py', ('contrast',), ('reply_profiles.py',), 'c3x-reply-profiles-v1'),
)


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''): h.update(chunk)
    return h.hexdigest()


def preflight(inputs):
    result = {}
    for k, expected in LOCKS.items():
        p = inputs.get(k)
        if p is None or not p.is_file():
            result[k] = dict(status='HOLD_MISSING')
            continue
        try: digest = sha(p)
        except OSError:
            result[k] = dict(status='FAILED_READ'); continue
        result[k] = dict(status='VERIFIED' if digest == expected else 'FAILED_SHA',sha256=digest)
    return result


def read_prior(path, digest):
    if not re.fullmatch(r'[0-9a-f]{64}', digest or ''):
        raise ValueError('PRIOR_DIGEST_REQUIRED')
    with path.open('rb') as f: raw=f.read(1024*1024+1)
    if len(raw)>1024*1024 or hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError('PRIOR_RECEIPT_SHA')
    d=json.loads(raw)
    if d.get('schema')!='c3x-lab-run-v1' or not isinstance(d.get('stages'),list):
        raise ValueError('PRIOR_SCHEMA')
    stages={r['stage']:r for r in d['stages']}
    if len(stages)!=len(d['stages']):raise ValueError('PRIOR_DUPLICATE_STAGE')
    return dict(root=path.resolve().parent,digest=digest,inputs=d['inputs'],stages=stages)


def historical(prior, name, keys, sources, schema, checks):
    if prior is None:return None,'NO_PRIOR'
    row=prior['stages'].get(name,{})
    if row.get('status') not in ('EXECUTED','REUSED_HISTORICAL'):return None,'NO_SUCCESSFUL_PRIOR'
    if row.get('schema')!=schema or row.get('required_inputs')!=list(keys) or row.get('source_sha256')!=sources:
        return None,'SOURCE_OR_CONTRACT_CHANGED'
    if any(prior['inputs'].get(k)!=checks[k] for k in keys):return None,'INPUT_CHANGED'
    # Fixed filenames only; never follow a receipt-supplied path or execute its code.
    try:
        p=prior['root']/(name+'.json'); log=prior['root']/(name+'.log')
        with p.open('rb') as f: raw=f.read(32*1024*1024+1)
        with log.open('rb') as f: logs=f.read(4*1024*1024+1)
        if len(raw)>32*1024*1024 or len(logs)>4*1024*1024:return None,'PRIOR_SIZE'
        if hashlib.sha256(raw).hexdigest()!=row.get('result_sha256') or hashlib.sha256(logs).hexdigest()!=row.get('log_sha256') or json.loads(raw).get('schema')!=schema:
            return None,'PRIOR_RESULT_INVALID'
    except (OSError,ValueError,AttributeError):return None,'PRIOR_RESULT_INVALID'
    origin=row.get('origin_receipt_sha256',prior['digest'])
    if not isinstance(origin,str) or not re.fullmatch(r'[0-9a-f]{64}',origin):return None,'PRIOR_ORIGIN_INVALID'
    return (raw,logs,origin),'UNCHANGED_HISTORICAL_EVIDENCE'


def run(root, inputs, output, timeout=120, *, prior=None):
    if not 1 <= timeout <= 300: raise ValueError('TIMEOUT_RANGE')
    root, output = root.resolve(), output.resolve()
    inputs = {k:p.resolve() for k,p in inputs.items() if p is not None}
    output.mkdir(parents=False, exist_ok=False)
    checks = preflight(inputs); stages = []
    for name, script, keys, sources, schema in STAGES:
        r = dict(stage=name, required_inputs=list(keys)); stages.append(r)
        bad = [k for k in keys if checks[k]['status'].startswith('FAILED')]
        missing = [k for k in keys if checks[k]['status']=='HOLD_MISSING']
        if bad or missing:
            r.update(status='FAILED_INPUT' if bad else 'HOLD_INPUT', failed_inputs=bad, missing_inputs=missing); continue
        try:
            r['source_sha256'] = {BASE+s:sha(root/BASE/s) for s in sources}
        except OSError:
            r.update(status='HOLD_SOURCE'); continue
        dest, log = output/(name+'.json'), output/(name+'.log')
        cached, reason = historical(prior,name,keys,r['source_sha256'],schema,checks)
        r['selection_reason']=reason
        if cached is not None:
            raw,logs,origin=cached
            with dest.open('xb') as f:f.write(raw)
            with log.open('xb') as f:f.write(logs)
            r.update(status='REUSED_HISTORICAL',result=dest.name,result_sha256=sha(dest),log_sha256=sha(log),schema=schema,prior_receipt_sha256=prior['digest'],origin_receipt_sha256=origin)
            continue
        cmd = [sys.executable, str(root/BASE/script), *[str(inputs[k]) for k in keys], '--output', str(dest)]
        try:
            env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
            with log.open('xb') as f:
                p = subprocess.run(cmd, cwd=root, env=env, stdout=f, stderr=subprocess.STDOUT, timeout=timeout, check=False)
            r['exit_code'] = p.returncode
            if p.returncode != 0: r['status']='FAILED_EXECUTION'; continue
            data = json.loads(dest.read_text(encoding='utf-8'))
            if data.get('schema') != schema: raise ValueError('RESULT_SCHEMA')
            r.update(status='EXECUTED', result=dest.name, result_sha256=sha(dest), schema=schema)
        except subprocess.TimeoutExpired: r.update(status='FAILED_TIMEOUT')
        except (OSError, ValueError, AttributeError) as e: r.update(status='FAILED_RESULT', error=type(e).__name__)
        finally:
            if log.is_file(): r['log_sha256']=sha(log)
    report=dict(schema='c3x-lab-run-v1', scope='offline replay and exposed-cohort diagnostics; historical reuse is not reexecution or environment parity; execution is not scientific claim acceptance',python=sys.version.split()[0],inputs=checks,stages=stages,native_search='NOT_RUN')
    with (output/'receipt.json').open('x',encoding='utf-8') as f: json.dump(report,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in LOCKS: p.add_argument('--'+k,type=Path)
    p.add_argument('--output-dir',type=Path,required=True);p.add_argument('--timeout',type=int,default=120)
    p.add_argument('--prior-receipt',type=Path);p.add_argument('--prior-sha');a=p.parse_args()
    if bool(a.prior_receipt)!=bool(a.prior_sha):p.error('prior receipt and SHA are required together')
    prior=read_prior(a.prior_receipt,a.prior_sha) if a.prior_receipt else None
    report=run(Path(__file__).resolve().parents[1],{k:getattr(a,k) for k in LOCKS},a.output_dir,a.timeout,prior=prior)
    print(json.dumps({r['stage']:r['status'] for r in report['stages']},sort_keys=True))
    return 1 if any(r['status'].startswith('FAILED') for r in report['stages']) else 2 if any(r['status'].startswith('HOLD') for r in report['stages']) else 0

if __name__=='__main__':raise SystemExit(main())
