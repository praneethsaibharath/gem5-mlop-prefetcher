#!/usr/bin/env python3
"""Run one-factor experiments sequentially; isolate benchmark working files."""
import argparse
import hashlib
import json
import re
import subprocess
import time
from pathlib import Path

p=argparse.ArgumentParser()
p.add_argument('--gem5', required=True, type=Path)
p.add_argument('--workload', required=True, type=Path, nargs='+')
p.add_argument('--out', required=True, type=Path)
p.add_argument('--suite', choices=['baseline','lookahead','entries','epoch','degree','threshold','priority','training','latency','retention'], default='baseline')
p.add_argument('--warmup', type=int, default=10000000)
p.add_argument('--roi', type=int, default=50000000)
p.add_argument('--timeout', type=int, default=0, help='Wall seconds/run; 0 means no timeout')
a=p.parse_args()
kit=Path(__file__).resolve().parents[1]
gem5=a.gem5.expanduser().resolve()
if not gem5.is_file(): p.error('gem5 binary missing')
def sha256_file(path):
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):
            digest.update(chunk)
    return digest.hexdigest()

def git_info(*args):
    r=subprocess.run(['git','-C',str(gem5.parent),*args],capture_output=True,text=True)
    return r.stdout.strip() if r.returncode==0 else None

provenance={'gem5_binary':str(gem5),'gem5_sha256':sha256_file(gem5),
            'git_commit':git_info('rev-parse','HEAD'),
            'git_description':git_info('describe','--tags','--always','--dirty'),
            'git_status':git_info('status','--short'),
            'kit_source_sha256':{str(f.relative_to(kit)):sha256_file(f)
                 for folder in ['src','configs'] for f in (kit/folder).glob('*')
                 if f.is_file()}}
plans=[('none',['--prefetcher','none']),('bop',['--prefetcher','bop']),('mlop',['--prefetcher','mlop'])]
variations={
 'baseline':[],
 'lookahead':[(f'H{x}',['--lookaheads',str(x)]) for x in [1,2,4,8]],
 'entries':[(f'E{x}',['--entries',str(x)]) for x in [32,64,128,512]],
 'epoch':[(f'T{x}',['--epoch',str(x)]) for x in [125,250,1000,2000]],
 'degree':[(f'D{x}',['--degree',str(x)]) for x in [1,2,4,8]],
 'threshold':[(f'S{x}',['--min-score',str(x)]) for x in [5,20,50]],
 'priority':[('reverse',['--reverse-priority'])],
 'retention':[(f'keep{pct}',['--score-decay-shift',str(shift)]) for pct,shift in [(25,2),(50,1)]],
 'training':[('pfhit',['--train','miss-pfhit']),('all',['--train','all'])],
 'latency':[(f'L{x}',['--pf-latency',str(x)]) for x in [2,4,8]],
}
plans += [('mlop_'+label,['--prefetcher','mlop']+opts) for label,opts in variations[a.suite]]
a.out=a.out.expanduser().resolve()
# Never place outputs inside a workload cwd: recursive copying would result.
workloads=[]
seen=set()
for path in a.workload:
    path=path.expanduser().resolve()
    w=json.loads(path.read_text())
    name=w['name']
    if not re.fullmatch(r'[A-Za-z0-9_.-]+',name) or name in seen:
        p.error('Workload names must be unique and contain only letters, numbers, _, ., -')
    seen.add(name)
    cwd=Path(w['cwd']).expanduser().resolve()
    binary=Path(w['binary']).expanduser().resolve()
    if not cwd.is_dir() or not binary.is_file(): p.error(f'Invalid paths in {path}')
    if a.out==cwd or cwd in a.out.parents: p.error('Output directory must be outside workload cwd')
    workloads.append((path,w,cwd,binary))
if a.out.exists(): p.error('Output directory exists; choose a new path to preserve earlier results')
a.out.mkdir(parents=True)
(a.out/'provenance.json').write_text(json.dumps(provenance,indent=2))
failures=[]
for path,w,cwd,binary in workloads:
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    for label,options in plans:
        run=a.out/w['name']/label
        run.mkdir(parents=True)
        work=run/'work'
        work.mkdir()
        # Copy benchmark inputs AND writable working files; reflinks save disk
        # where supported. Symlink targets must themselves be safe/read-only.
        subprocess.run(['cp','-a','--reflink=auto',str(cwd)+'/.',str(work)],check=True)
        local=dict(w,cwd=str(work),binary=str(binary))
        # Remap absolute stdin if it originally lived inside the source cwd.
        if local.get('stdin') and Path(local['stdin']).is_absolute():
            try: local['stdin']=str(work/Path(local['stdin']).relative_to(cwd))
            except ValueError: pass
        workload_file=run/'workload.json'
        workload_file.write_text(json.dumps(local,indent=2))
        simout=run/'m5out'
        command=[str(gem5),'--outdir='+str(simout),str(kit/'configs/mlop_se.py'),
                 '--workload',str(workload_file),'--warmup',str(a.warmup),'--roi',str(a.roi)]+options
        record={'label':label,'workload':w['name'],'workload_sha256':digest,
                'source_workload':str(path),'command':command,'suite':a.suite}
        (run/'invocation.json').write_text(json.dumps(record,indent=2))
        print(f'RUN {w["name"]}/{label}',flush=True)
        started=time.monotonic()
        with (run/'gem5.log').open('w') as log:
            try:
                result=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,
                    timeout=a.timeout or None)
                record['returncode']=result.returncode
            except subprocess.TimeoutExpired:
                record['returncode']='timeout'
        record['wall_seconds']=time.monotonic()-started
        (run/'invocation.json').write_text(json.dumps(record,indent=2))
        if record['returncode']!=0: failures.append(str(run))
if failures:
    raise SystemExit('Some runs failed; logs retained:\n'+'\n'.join(failures))
print('All subprocesses completed. Collect stats next; collector also verifies ROI completion.')
