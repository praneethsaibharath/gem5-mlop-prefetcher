"""Single-core X86 O3, classic caches, syscall emulation; gem5 v24.1.0.3.
Run via gem5.opt, not the host Python interpreter.
"""
import argparse
import json
from pathlib import Path
import m5
from m5.objects import (
    System, SrcClockDomain, VoltageDomain, AddrRange, X86O3CPU, Cache,
    L2XBar, SystemXBar, MemCtrl, DDR3_1600_8x8, SEWorkload, Process, Root,
    MLOPPrefetcher, BOPPrefetcher,
)
from m5.params import NULL

p = argparse.ArgumentParser()
p.add_argument('--workload', required=True, type=Path)
p.add_argument('--prefetcher', choices=['none', 'bop', 'mlop'], default='mlop')
p.add_argument('--warmup', type=int, default=10000000)
p.add_argument('--roi', type=int, default=50000000)
p.add_argument('--entries', type=int, default=256)
p.add_argument('--lookaheads', type=int, default=16)
p.add_argument('--epoch', type=int, default=500)
p.add_argument('--max-offset', type=int, default=63)
p.add_argument('--min-score', type=int, default=1)
p.add_argument('--degree', type=int, default=16)
p.add_argument('--reverse-priority', action='store_true')
p.add_argument('--score-decay-shift', type=int, choices=[0, 1, 2], default=0)
p.add_argument('--train', choices=['miss', 'miss-pfhit', 'all'], default='miss')
p.add_argument('--queue-size', type=int, default=32)
p.add_argument('--pf-latency', type=int, default=1)
a = p.parse_args()
if a.warmup < 0 or a.roi <= 0:
    p.error('warmup must be >= 0; roi must be > 0')
w = json.loads(a.workload.read_text())
binary = Path(w['binary']).expanduser().resolve()
cwd = Path(w['cwd']).expanduser().resolve()
if not binary.is_file() or not cwd.is_dir():
    p.error('Workload binary/cwd must exist; use absolute paths')
if not all(isinstance(x, str) for x in w.get('args', [])):
    p.error('args must be an array of strings, not a shell command')

system = System()
system.clk_domain = SrcClockDomain(clock='2GHz', voltage_domain=VoltageDomain())
system.mem_mode = 'timing'
system.mem_ranges = [AddrRange('8GiB')]
system.cache_line_size = 64
system.cpu = X86O3CPU()
system.cpu.icache = Cache(size='32KiB', assoc=8, tag_latency=2,
    data_latency=2, response_latency=2, mshrs=16, tgts_per_mshr=20,
    prefetcher=NULL)
system.cpu.dcache = Cache(size='32KiB', assoc=8, tag_latency=2,
    data_latency=2, response_latency=2, mshrs=16, tgts_per_mshr=20,
    prefetcher=NULL)
# Base::observeAccess checks prefetch_on_pf_hit before prefetch_on_access.
# Therefore 'all' MUST set prefetch_on_pf_hit=False.
common = dict(on_miss=a.train != 'all', on_read=True, on_write=True,
    on_data=True, on_inst=False, prefetch_on_access=a.train == 'all',
    prefetch_on_pf_hit=a.train == 'miss-pfhit', use_virtual_addresses=False,
    queue_size=a.queue_size, latency=a.pf_latency,
    queue_filter=True, queue_squash=True, cache_snoop=False,
    throttle_control_percentage=0)
if a.prefetcher == 'mlop':
    system.cpu.dcache.prefetcher = MLOPPrefetcher(
        amt_entries=a.entries, lookaheads=a.lookaheads,
        epoch_accesses=a.epoch, max_offset=a.max_offset, min_score=a.min_score,
        degree=a.degree, reverse_priority=a.reverse_priority,
        score_decay_shift=a.score_decay_shift,
        same_region=True, **common)
elif a.prefetcher == 'bop':
    system.cpu.dcache.prefetcher = BOPPrefetcher(degree=1, **common)

system.l2bus = L2XBar()
system.l2cache = Cache(size='512KiB', assoc=8, tag_latency=12,
    data_latency=12, response_latency=12, mshrs=32, tgts_per_mshr=20,
    prefetcher=NULL)
system.membus = SystemXBar()
system.cpu.icache_port = system.cpu.icache.cpu_side
system.cpu.dcache_port = system.cpu.dcache.cpu_side
system.cpu.icache.mem_side = system.l2bus.cpu_side_ports
system.cpu.dcache.mem_side = system.l2bus.cpu_side_ports
system.l2cache.cpu_side = system.l2bus.mem_side_ports
system.l2cache.mem_side = system.membus.cpu_side_ports
system.system_port = system.membus.cpu_side_ports
system.cpu.createInterruptController()
system.cpu.interrupts[0].pio = system.membus.mem_side_ports
system.cpu.interrupts[0].int_requestor = system.membus.cpu_side_ports
system.cpu.interrupts[0].int_responder = system.membus.mem_side_ports
system.cpu.mmu.connectWalkerPorts(system.l2bus.cpu_side_ports,
                                  system.l2bus.cpu_side_ports)
system.mem_ctrl = MemCtrl()
system.mem_ctrl.dram = DDR3_1600_8x8()
system.mem_ctrl.dram.range = system.mem_ranges[0]
system.mem_ctrl.port = system.membus.mem_side_ports
system.workload = SEWorkload.init_compatible(str(binary))
process = Process()
process.executable = str(binary)
process.cmd = [str(binary)] + w.get('args', [])
process.cwd = str(cwd)
process.env = w.get('env', ['OMP_NUM_THREADS=1', 'OMP_THREAD_LIMIT=1'])
if w.get('stdin'):
    input_path = Path(w['stdin'])
    if not input_path.is_absolute():
        input_path = cwd / input_path
    if not input_path.is_file():
        p.error(f'stdin file missing: {input_path}')
    process.input = str(input_path)
out = Path(m5.options.outdir).resolve()
out.mkdir(parents=True, exist_ok=True)
process.output = str(out / 'benchmark.stdout')
process.errout = str(out / 'benchmark.stderr')
system.cpu.workload = process
system.cpu.createThreads()
root = Root(full_system=False, system=system)
m5.instantiate()
# Continuous O3 execution: no CPU switch and no checkpoint restoration.
# Statistics reset does not clear caches, MLOP maps, scores, or winners.
meta = {'workload': w, 'options': vars(a).copy(), 'complete': False}
meta['options']['workload'] = str(a.workload.resolve())
meta['measurement'] = 'fixed instruction window after timed O3 warmup'
def save():
    (out / 'run_metadata.json').write_text(json.dumps(meta, indent=2))
save()
if a.warmup:
    system.cpu.scheduleInstStop(0, a.warmup, 'MLOP_WARMUP_DONE')
    event = m5.simulate()
    if event.getCause() != 'MLOP_WARMUP_DONE':
        meta['exit_cause'] = event.getCause()
        meta['exit_code'] = event.getCode()
        meta['phase'] = 'warmup'
        save()
        raise RuntimeError('Workload stopped before warmup completed; inspect benchmark stderr')
m5.stats.reset()
start = system.cpu.totalInsts()
start_tick = m5.curTick()
system.cpu.scheduleInstStop(0, a.roi, 'MLOP_ROI_DONE')
event = m5.simulate()
m5.stats.dump()
meta.update(exit_cause=event.getCause(), exit_code=event.getCode(),
            measured_instructions=system.cpu.totalInsts()-start,
            measured_ticks=m5.curTick()-start_tick,
            complete=event.getCause() == 'MLOP_ROI_DONE', phase='roi')
save()
print(json.dumps(meta, indent=2))
if not meta['complete']:
    raise RuntimeError('Incomplete ROI: do not compare this run with full windows')
