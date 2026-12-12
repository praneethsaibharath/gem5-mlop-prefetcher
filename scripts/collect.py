#!/usr/bin/env python3
"""Parse only completed measured windows; retain raw counters and validity."""
import argparse
import csv
import json
import math
from pathlib import Path

def read_stats(path):
    blocks=[]; current=None
    for line in path.read_text().splitlines():
        if 'Begin Simulation Statistics' in line:
            current={}
        elif 'End Simulation Statistics' in line:
            if current is not None: blocks.append(current)
            current=None
        elif current is not None:
            cells=line.split()
            if len(cells)>=2:
                try: current[cells[0]]=float(cells[1])
                except ValueError: pass
    if not blocks: raise ValueError('No complete stats block')
    return blocks[-1]

def number(stats,name,required=False):
    x=stats.get(name)
    if x is None or not math.isfinite(x):
        if required: raise ValueError('Missing/nonfinite statistic: '+name)
        return None
    return x

def collect(root):
    rows=[]
    for invocation in sorted(root.rglob('invocation.json')):
        run=invocation.parent
        inv=json.loads(invocation.read_text())
        row={'workload':inv['workload'],'variant':inv['label'],'valid':False,
             'reason':'','workload_sha256':inv['workload_sha256'],'run':str(run)}
        try:
            if inv['returncode']!=0: raise ValueError('Simulator failed or timed out')
            meta=json.loads((run/'m5out/run_metadata.json').read_text())
            if not meta['complete']: raise ValueError('Incomplete ROI')
            s=read_stats(run/'m5out/stats.txt')
            inst=int(meta['measured_instructions'])
            cycles=number(s,'system.cpu.numCycles',True)
            if inst<=0 or cycles<=0: raise ValueError('Nonpositive instruction/cycle count')
            misses=number(s,'system.cpu.dcache.demandMisses::total',True)
            # Require requested window up to a small commit-boundary overshoot.
            requested=meta['options']['roi']
            if not requested<=inst<=requested+32: raise ValueError('Unexpected instruction window length')
            row.update(valid=True,instructions=inst,cycles=cycles,ipc=inst/cycles,
                demand_misses=misses,mpki=1000*misses/inst,
                warmup=meta['options']['warmup'],roi=requested,
                training=meta['options']['train'])
            for name in ('pfIssued','pfUseful','pfUnused','pfLate','pfHitInMSHR'):
                row[name]=number(s,'system.cpu.dcache.prefetcher.'+name)
            for name in ('trainingAccesses','completedEpochs','generatedCandidates','winnerChanges','distinctWinners'):
                row[name]=number(s,'system.cpu.dcache.prefetcher.mlop.'+name)
            epochs=row['completedEpochs']
            for name,avg in [('winnerChanges','avg_winner_changes_per_epoch'),('distinctWinners','avg_distinct_winners_per_epoch')]:
                row[avg]=row[name]/epochs if epochs and row[name] is not None else None
            row['score_decay_shift']=meta['options'].get('score_decay_shift',0)
            if inv['label']=='none': row['pfIssued']=0
            row['prefetches_per_ki']=1000*row['pfIssued']/inst if row['pfIssued'] is not None else None
            row['useful_per_issued']=row['pfUseful']/row['pfIssued'] if row['pfIssued'] and row['pfUseful'] is not None else None
        except (ValueError,KeyError,OSError) as e:
            row['valid']=False; row['reason']=str(e)
        rows.append(row)
    base={r['workload']:r for r in rows if r['variant']=='none' and r['valid']}
    for row in rows:
        if not row['valid']: continue
        b=base.get(row['workload'])
        if b and all(row[k]==b[k] for k in ['workload_sha256','warmup','roi']):
            row['speedup']=row['ipc']/b['ipc']
            row['miss_reduction']=1-row['mpki']/b['mpki'] if b['mpki'] else None
        else:
            row['reason']='No matching valid baseline; normalization omitted'
    return rows

def main():
    p=argparse.ArgumentParser(); p.add_argument('results',type=Path)
    p.add_argument('--csv',type=Path,required=True); a=p.parse_args()
    rows=collect(a.results)
    if not rows: p.error('No invocation.json files found')
    fields=['workload','variant','valid','reason','instructions','cycles','ipc','speedup',
            'demand_misses','mpki','miss_reduction','pfIssued','pfUseful','pfUnused',
            'prefetches_per_ki','useful_per_issued','pfLate','pfHitInMSHR',
            'trainingAccesses','completedEpochs','generatedCandidates','winnerChanges','distinctWinners',
            'avg_winner_changes_per_epoch','avg_distinct_winners_per_epoch','score_decay_shift','warmup','roi',
            'training','workload_sha256','run']
    a.csv.parent.mkdir(parents=True,exist_ok=True)
    with a.csv.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields); writer.writeheader(); writer.writerows(rows)
    print(f'{sum(r["valid"] for r in rows)}/{len(rows)} valid runs -> {a.csv}')
    for r in rows:
        if r['reason']: print(r['workload'],r['variant'],r['reason'])
if __name__=='__main__': main()
