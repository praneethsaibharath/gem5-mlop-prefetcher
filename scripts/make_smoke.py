#!/usr/bin/env python3
import json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
binary=root/'workloads/stream'
if not binary.is_file():
    raise SystemExit('Compile workloads/stream.c first (see README)')
w={'name':'stream_stride8','binary':str(binary),'cwd':str(root/'workloads'),
   'args':['8'],'env':['OMP_NUM_THREADS=1','OMP_THREAD_LIMIT=1']}
(root/'workloads/smoke.json').write_text(json.dumps(w,indent=2))
print(root/'workloads/smoke.json')
