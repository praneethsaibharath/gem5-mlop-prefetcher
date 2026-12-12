#!/usr/bin/env python3
"""Plot actual collected data only; no invented example performance."""
import argparse
import csv
import math
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

p=argparse.ArgumentParser(); p.add_argument('csv',type=Path)
p.add_argument('--out',type=Path,required=True); a=p.parse_args()
with a.csv.open() as f: rows=[r for r in csv.DictReader(f) if r['valid']=='True']
if not rows: p.error('No valid results to plot')
a.out.mkdir(parents=True,exist_ok=True)
plt.rcParams.update({'figure.dpi':140,'axes.spines.top':False,'axes.spines.right':False})
for workload in sorted({r['workload'] for r in rows}):
    subset=[r for r in rows if r['workload']==workload]
    for key,label,reference in [('speedup','IPC / no-prefetch IPC',1),
                                ('mpki','L1D demand misses / 1,000 instructions',None),
                                ('prefetches_per_ki','Issued prefetches / 1,000 instructions',None),
                                ('useful_per_issued','Useful events / issued prefetches (window ratio)',None)]:
        chosen=[r for r in subset if r.get(key) and math.isfinite(float(r[key]))]
        if not chosen: continue
        fig,ax=plt.subplots(figsize=(max(6,len(chosen)*0.85),4))
        ax.bar([r['variant'] for r in chosen],[float(r[key]) for r in chosen],color='#296c9c')
        if reference: ax.axhline(reference,color='#b44b36',linestyle='--',linewidth=1)
        ax.set_ylabel(label); ax.set_title(workload)
        ax.tick_params(axis='x',rotation=35)
        ax.grid(axis='y',alpha=.2); ax.set_axisbelow(True)
        fig.tight_layout()
        for ext in ('png','pdf'): fig.savefig(a.out/f'{workload}_{key}.{ext}')
        plt.close(fig)
# Geometric mean only for variants with a complete matched workload set.
workloads={r['workload'] for r in rows if r['variant']=='none' and r.get('speedup')}
means=[]
for variant in sorted({r['variant'] for r in rows}):
    group=[r for r in rows if r['variant']==variant and r.get('speedup')]
    if workloads and {r['workload'] for r in group}==workloads and len(group)==len(workloads):
        means.append((variant,math.exp(sum(math.log(float(r['speedup'])) for r in group)/len(group))))
if len(workloads)>1 and means:
    fig,ax=plt.subplots(figsize=(max(6,len(means)*.85),4))
    ax.bar([x[0] for x in means],[x[1] for x in means],color='#24836b')
    ax.axhline(1,color='gray',linestyle='--'); ax.set_ylabel('Geometric mean IPC speedup')
    ax.set_title(f'Matched workload set ({len(workloads)} workloads)')
    ax.tick_params(axis='x',rotation=35); fig.tight_layout()
    for ext in ('png','pdf'): fig.savefig(a.out/f'geomean_speedup.{ext}')
    plt.close(fig)
print(a.out)
