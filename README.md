# Multi-Lookahead Offset Prefetching (MLOP) in gem5

**Computer Architecture | C++17 | Python | gem5 v24.1.0.3 | x86 | SPEC CPU2017**

An academic team project on L1 data-cache prefetching, exploring the trade-offs between instruction throughput, cache misses, predictor capacity and prefetch request volume. MLOP learns multiple offsets at different lookahead levels rather than relying on a single best offset.

## Reported experimental highlights

| Metric | MCF | LBM |
|---|---:|---:|
| IPC speedup vs. no prefetcher | **1.263×** | **2.367×** |
| IPC improvement vs. no prefetcher | 26.29% | 136.68% |
| L1 demand MPKI reduction vs. no prefetcher | 38.68% | 77.32% |

- **36.62% fewer issued prefetch requests** on MCF at degree 4 instead of 16, retaining 99.06% of default MLOP IPC.
- **87.5% reduction in configured Access Map Table (AMT) entries** (256 to 32), with IPC losses of only 0.61% on MCF and 0.45% on LBM.
- **42 main simulation runs** reported across two SPEC CPU2017 workloads, using 10 million warmup instructions and 50 million measured instructions per run.

These results come from the team project report, *MLOP Implementation and Evaluation in gem5* (CS2201). The [results directory](results/) contains CSV transcriptions of its tables, not raw simulator statistics. The report's measured instruction windows are not official SPEC scores or full-program runtime measurements.

## Architecture

The supplied implementation uses a 64-bit access map for each aligned 4 KiB memory region (64 cache lines of 64 bytes), with recent-access history and configurable LRU-managed AMT capacity.

```mermaid
flowchart TD
    A[x86 O3 CPU] --> B[L1 data cache miss]
    B --> C[Predict using previously selected offsets]
    C --> D[Filter duplicates and region crossings]
    D --> E[Prioritized prefetch queue]
    B --> F[Access map and recent history]
    F --> G[Per-lookahead offset scoring]
    G --> H[Select winners at epoch boundary]
    H --> C
```

Lookahead counts local training accesses, not CPU cycles. The default predictor evaluates 126 nonzero offsets across 16 lookahead levels, chooses one winner per level every 500 qualifying training callbacks, and prioritizes lower lookahead levels.

## Experimental setup

| Component | Configuration |
|---|---|
| Simulator | gem5 v24.1.0.3 |
| CPU | Single-core X86O3CPU, 2 GHz, syscall emulation |
| L1 I/D caches | 32 KiB each, 8-way, 64-byte lines |
| L2 cache | 512 KiB, 8-way |
| Main memory | 8 GiB DDR3-1600 |
| Prefetch placement | L1D, physical-address read/write misses |
| Default predictor | 256 AMT entries, 16 lookaheads, degree 16, epoch 500 |
| Prefetch queue | 32 entries, latency parameter 1 cycle |
| Baselines | No prefetcher and Best-Offset Prefetching (BOP) |
| Workloads | SPEC CPU2017 MCF and LBM |

## Baseline performance

| Workload | Prefetcher | IPC | L1 demand MPKI | Issued prefetches |
|---|---|---:|---:|---:|
| MCF | None | 1.4735 | 2.505 | 0 |
| MCF | BOP | 1.6918 | 1.516 | 66,283 |
| MCF | MLOP | 1.8608 | 1.536 | 361,835 |
| LBM | None | 0.0672 | 96.154 | 0 |
| LBM | BOP | 0.0991 | 53.331 | 2,141,723 |
| LBM | MLOP | 0.1590 | 21.808 | 6,149,578 |

[Baseline CSV](results/baseline_results.csv) · [Experiment data and methodology](results/README.md)

## Design-space exploration

| Experiment | Reported finding | Data |
|---|---|---|
| Prefetch degree | Degree 4 saved 36.62% of MCF requests but reduced LBM IPC by 16.94% | [CSV](results/degree_sweep.csv) |
| Lookahead depth | Reducing 16 levels to 8 lowered IPC by 1.65% on MCF and 14.44% on LBM | [CSV](results/lookahead_sweep.csv) |
| AMT capacity | 32 entries retained over 99% of default IPC on both workloads | [CSV](results/amt_sweep.csv) |
| Learning epoch | 1,000 accesses improved MCF IPC by 1.23% with 2.63% more requests | [CSV](results/epoch_sweep.csv) |
| Score retention | Retaining 50% of scores improved MCF IPC by 0.62% but reduced LBM IPC by 2.43% | [CSV](results/score_retention.csv) |
| Memory models | Separate synthetic stride study: increasing lookahead from 1 to 16 reduced execution time by 3.87% on HBM, 3.06% on DDR4 and 7.69% on NVM | [CSV](results/memory_comparison.csv) |

Each main sweep changes one parameter at a time; the capacity and degree reductions are not a jointly tested configuration. Issued prefetch counts are not DRAM bandwidth, and AMT entry counts are not synthesized area. The memory models differ in both latency and bandwidth.

## Implementation scope and reproducibility

The repository contains the supplied paper-based implementation kit, tests, experiment scripts and report-derived results. It is not the paper authors' reference implementation or an exact DPC3 reproduction.

**Version distinction:** The uploaded core uses full score reset at epoch boundaries. The team's report additionally describes 25% and 50% score-retention variants and a separate HBM/DDR4/NVM experiment; those extensions are not included in this implementation kit. The published CSV results have not been independently reproduced with the exact uploaded source revision.

The kit's [validation record](VALIDATION.md) documents standalone C++ tests, sanitizer checks, Python parser tests and installer checks. A full gem5 build and benchmark execution of this exact kit have not been verified. See [model choices](MODEL_CHOICES.md) for the assumptions and limitations. Licensed SPEC binaries and input data are not included.

## Repository guide

| Path | Purpose |
|---|---|
| [src/](src/) | C++ predictor core and gem5 adapter, Python SimObject |
| [configs/](configs/) | x86 O3 simulation configuration |
| [scripts/](scripts/) | Installation, experiment automation, statistics collection and plotting |
| [tests/](tests/) | Core and parser regression tests |
| [workloads/](workloads/) | Synthetic workload and SPEC invocation template |
| [results/](results/) | Seven CSV files with report-derived results |

## Reference

Mehran Shakerinava, Mohammad Bakhshalipour, Pejman Lotfi-Kamran and Hamid Sarbazi-Azad, *Multi-Lookahead Offset Prefetching*, Third Data Prefetching Championship (DPC3), ISCA 2019.

---

# Build and experiment guide

The following sections retain the original kit's setup and experiment instructions. They describe how to run new experiments, not how the report's results were independently verified.

## Files

| File | Purpose |
|---|---|
| src/mlop_core.hh | Algorithm, independent of Gem5 |
| src/mlop.hh, src/mlop.cc | Gem5 Queued prefetcher adapter |
| src/MLOPPrefetcher.py | Parameters and SimObject declaration |
| configs/mlop_se.py | Complete X86 O3 machine and measurement window |
| scripts/install.py | Checks API, installs files, registers build sources |
| scripts/doctor.sh | Read-only setup inventory |
| scripts/run_experiments.py | Runs baseline and one-factor variations |
| scripts/collect.py | Validates runs and exports CSV |
| scripts/plot.py | Actual measured results to PNG and PDF graphs |
| workloads/stream.c | Small functional smoke-test program |
| workloads/spec.example.json | Template for your SPEC command |
| tests/ | Core and parser regression tests |

## Milestone 0 — Recover your existing installation

Use the terminal where you originally ran Gem5: Ubuntu, WSL Ubuntu, or SSH to your
Linux lab server. These commands are **not Windows PowerShell commands**.
Extract the ZIP, then:

```bash
cd /absolute/path/to/mlop_gem5_kit
bash scripts/doctor.sh
```

If your installation is on a server, run this there. This assistant's workspace does
not reveal installations on your laptop or lab server.

Once you find your Gem5 root (the directory containing `SConstruct`):

```bash
bash scripts/doctor.sh /absolute/path/to/gem5
```

Record the tag/commit, ISA/build directory, whether the existing experiment uses SE
or full-system mode, and whether it uses classic caches or Ruby. `config.ini` and the
old launch command are useful evidence. Do not delete or reinstall a working setup.
If the bounded home search misses it, inspect your known `/opt`, project, or lab path.

**Checkpoint:** you know where the existing code and simulator binary live.

## Milestone 1 — Choose a source tree and set two paths

Throughout this guide, set these once with YOUR actual absolute paths:

```bash
export KIT=/absolute/path/to/mlop_gem5_kit
export GEM5=/absolute/path/to/gem5
```

If your existing tree matches the target interface, install there after saving your
existing work. A new Git branch is useful:

```bash
cd "$GEM5"
git status --short
git switch -c mlop-study
```

Do not run `git reset --hard` or discard your existing modifications.

If your existing version is incompatible, an isolated pinned checkout is the
repeatable alternative; it does not change the old installation:

```bash
git clone --branch v24.1.0.3 --depth 1 https://github.com/gem5/gem5.git "$HOME/gem5-mlop-v24"
export GEM5="$HOME/gem5-mlop-v24"
```

Only if build tools are missing, on Ubuntu 22.04/24.04:

```bash
sudo apt update
sudo apt install build-essential git m4 scons python3-dev python3-venv \
  zlib1g-dev pkg-config libprotobuf-dev protobuf-compiler \
  libgoogle-perftools-dev libboost-all-dev libhdf5-dev
```

This kit uses a pinned older release intentionally. Current Gem5 documentation may
show newer interfaces and dependency requirements. Keep source/API and build target
consistent; don't assume a newer version is automatically a drop-in replacement.

**Checkpoint:** one explicit Gem5 source tree, without losing the previous setup.

## Milestone 2 — Install and compile

```bash
python3 "$KIT/scripts/install.py" "$GEM5"
cd "$GEM5"
scons build/X86/gem5.opt -j2
```

Use `-j1` if memory is tight. Raise it only if you have enough RAM; building with all
host cores can run out of memory. If you already use `build/ALL/gem5.opt`, rebuilding
that target is also an option, and use its path in later commands.

The installer adds four files under `src/mem/cache/prefetch/` and appends this block
to that directory's `SConscript`:

```python
SimObject('MLOPPrefetcher.py', sim_objects=['MLOPPrefetcher'])
Source('mlop.cc')
```

It keeps `SConscript.before_mlop_kit` and refuses to overwrite differing MLOP source
files. Inspect modifications with `git diff` and `git status --short`.

Optional fast unit checks, before the long build:

```bash
g++ -std=c++17 -O2 -Wall -Wextra -Werror "$KIT/tests/test_core.cc" -o /tmp/mlop_core_test
/tmp/mlop_core_test
python3 -m unittest discover -s "$KIT/tests" -p 'test_*.py' -v
```

**Checkpoint:** the rebuilt simulator contains `MLOPPrefetcher`.

## Milestone 3 — Run a cheap smoke test before SPEC

The compile command below assumes an X86 Linux host/WSL. On a non-X86 host use an
X86 Linux cross-compiler; the guest executable must match the simulated ISA.

```bash
gcc -O2 -static -fno-tree-vectorize -march=x86-64 \
  "$KIT/workloads/stream.c" -o "$KIT/workloads/stream"
python3 "$KIT/scripts/make_smoke.py"
python3 "$KIT/scripts/run_experiments.py" \
  --gem5 "$GEM5/build/X86/gem5.opt" \
  --workload "$KIT/workloads/smoke.json" \
  --out "$HOME/mlop-results/smoke-01" \
  --suite baseline --warmup 100000 --roi 1000000
```

This runs three separate simulations: no prefetcher, built-in BOP, MLOP.
The measured window may still be in program initialization: this is a functional
smoke test, **not a meaningful streaming speedup claim**.

A direct single-run command, useful for debugging, is:

```bash
"$GEM5/build/X86/gem5.opt" --outdir="$HOME/mlop-results/direct-smoke" \
  "$KIT/configs/mlop_se.py" --workload "$KIT/workloads/smoke.json" \
  --prefetcher mlop --warmup 100000 --roi 1000000
```

For the experiment runner, inspect:

- `<out>/stream_stride8/mlop/gem5.log`
- `<out>/stream_stride8/mlop/m5out/run_metadata.json`: `complete` must be `true`.
- `config.ini`: the L1D prefetcher must be MLOPPrefetcher, correct parameters.
- `stats.txt`: `system.cpu.dcache.prefetcher.mlop.trainingAccesses` and
  `completedEpochs` should be positive on a sufficiently long miss stream.
- `generatedCandidates` is before queue filtering. `pfIssued` counts actually issued
  requests. These values are not supposed to be identical.

For a short debug run, put `--debug-flags=HWPrefetch` before the config script.
Do not enable verbose tracing for long performance runs.

**Checkpoint:** code compiles, configuration starts, windows finish, and prefetches issue.

## Milestone 4 — Recover the EXACT SPEC invocation

Do not guess arguments from the benchmark name. SPEC benchmarks differ in inputs,
working directories, environment variables, and stdin use.

For SPEC CPU2017, activate the EXISTING installation:

```bash
export SPEC_ROOT=/absolute/path/to/spec2017
cd "$SPEC_ROOT"
source shrc
command -v runcpu
command -v specinvoke
ls config
find "$SPEC_ROOT/benchspec/CPU" -name speccmds.cmd -print | head -n 20
```

Choose an existing run directory containing `speccmds.cmd`:

```bash
cd /absolute/path/to/chosen/SPEC/run_directory
specinvoke -n
specinvoke -nn
```

`-n` prints workload commands without executing them; `-nn` additionally exposes
working directory and environment setup. Read this output; do not blindly execute it.

If no run directory exists and the benchmark has already been built, a CPU2017
example setup command is:

```bash
cd "$SPEC_ROOT"
runcpu --config=YOUR_EXISTING_CONFIG.cfg --action=runsetup \
  --size=ref --tune=base --iterations=1 505.mcf_r
```

Replace the config label with the installed configuration, then find its generated
run directory and inspect `specinvoke -n`. This step depends on your installed SPEC
configuration; it is not supplied by the kit.

For CPU2006, use its existing `runspec` workflow and the command in that suite's run
directory. Do not use CPU2017 benchmark names in CPU2006. This SE setup runs one
single-threaded executable invocation at a time, not the SPEC harness inside Gem5.

Check the executable:

```bash
file /absolute/path/to/the/SPEC/executable
readelf -l /absolute/path/to/the/SPEC/executable
```

It must be an X86 Linux executable for this machine configuration. A dynamically
linked executable may need a compatible guest loader/libraries or a suitable SE
filesystem setup. If an existing Gem5 config already handles this, preserve that
support. Unsupported syscalls/instructions can require a different SPEC build or
full-system setup; don't treat those errors as MLOP bugs.

Create your own workload JSON by copying `workloads/spec.example.json`. For example,
if the actual command is `.../mcf_r_base.LABEL inp.in`, use:

```json
{
  "name": "505_mcf_r_ref",
  "binary": "/actual/path/to/mcf_r_base.LABEL",
  "cwd": "/actual/path/to/that/run_directory",
  "args": ["inp.in"],
  "stdin": null,
  "env": ["OMP_NUM_THREADS=1", "OMP_THREAD_LIMIT=1"]
}
```

If a command has `< input.txt`, put `"stdin": "input.txt"`; do NOT add `<` to `args`.
If it has `> output.txt`, stdout is already redirected to `benchmark.stdout` by the
config. Keep any benchmark-specific output filename ARGUMENT in `args`.
Transfer required environment settings from YOUR setup. Multiple commands in a SPEC
run should become separate named workload JSONs if each represents a distinct input.

The runner copies the working directory separately for every simulation, using
Linux copy-on-write cloning where available. This prevents one benchmark's generated
files from affecting another variant. Check disk capacity; avoid pointing `cwd` at
the entire SPEC installation. Symlinks/absolute output paths can escape the copy,
so use a clean run directory and relative writable output filenames. Absolute input
arguments may still refer to the original read-only input files.

**Checkpoint:** your JSON faithfully records the existing SPEC command and inputs.

## Milestone 5 — Establish the baseline comparison

```bash
python3 "$KIT/scripts/run_experiments.py" \
  --gem5 "$GEM5/build/X86/gem5.opt" \
  --workload "$KIT/workloads/my_spec.json" \
  --out "$HOME/mlop-results/spec-baseline-01" \
  --suite baseline --warmup 10000000 --roi 50000000
```

These instruction counts are practical starting values, **not the paper's simulation
protocol**. Warmup executes on O3 and can be slow. No functional fast-forward,
checkpoint restore, SimPoint selection, or CPU switch is used here.

The window is the next N committed instructions after warmup, not an automatically
identified algorithmic region of interest. First inspect whether it covers real work
rather than initialization. For publishable benchmark-wide claims, use representative
regions/SimPoints or complete validated runs and report the methodology. This kit's
first window alone does not represent every phase of SPEC.

The three configurations use the same CPU, hierarchy, line size, workload and window.
L1I and L2 prefetching are disabled. The BOP baseline is Gem5's built-in implementation
with degree 1 and the same miss-only training event policy as our default MLOP; it is
not a fully retuned/storage-matched DPC3 BOP reproduction.

Runs stop at the instruction limit, so full benchmark output may not be produced.
Separately validate the benchmark build and invocation using an appropriate complete
run/output comparison. A truncated instruction-window run is not a SPEC correctness
validation or an official SPEC score.

**Checkpoint:** three comparable completed runs, with no claimed improvement yet.

## Milestone 6 — Extract numbers and draw graphs

Create a plotting environment once:

```bash
python3 -m venv "$KIT/.venv"
"$KIT/.venv/bin/python" -m pip install matplotlib
```

Then:

```bash
python3 "$KIT/scripts/collect.py" "$HOME/mlop-results/spec-baseline-01" \
  --csv "$HOME/mlop-results/spec-baseline-01/results.csv"
"$KIT/.venv/bin/python" "$KIT/scripts/plot.py" \
  "$HOME/mlop-results/spec-baseline-01/results.csv" \
  --out "$HOME/mlop-results/spec-baseline-01/graphs"
```

For the smoke test, use its output path instead. Only completed measured windows
are included. Failed/incomplete runs retain a reason in the CSV. Missing mandatory
stats are errors, not fabricated zero values. Keep the console, CSV, metadata,
config.ini, stats.txt, and source/build version with your report.

Metrics:

| Metric | Calculation | Meaning |
|---|---|---|
| IPC | measured committed instructions / CPU cycles | Higher is better |
| Speedup | IPC with prefetcher / no-prefetch IPC | 1.10 means 10% more IPC |
| MPKI | 1000 x L1D demand misses / instructions | Lower usually helps |
| Net miss reduction | 1 - MPKI(prefetch) / MPKI(none) | May be negative due to pollution |
| Issued prefetches / KI | 1000 x pfIssued / instructions | Traffic proxy, not DRAM bandwidth |
| Useful / issued | pfUseful / pfIssued | Window usefulness ratio; interpret boundaries |

Statistics reset preserves warmed caches and MLOP history. A prefetch issued before
the reset can be used after it, and one issued near the end may be used later. Thus
`pfUseful/pfIssued` is NOT a perfectly matched cohort accuracy and can exceed 1 in
small windows. Longer windows reduce boundary effects. `pfUnused` counts unused
prefetched lines evicted during the window, not every inaccurate prediction.

Do NOT call net miss reduction the exact paper's coverage metric. Do NOT call
Gem5 `pfLate` a measurement of demand waiting for an outstanding prefetch: in the
pinned source it sums prefetch hits in cache/MSHR/write buffer. For exact demand-late
coverage, add dedicated demand-arrival tracking. DRAM bandwidth also needs the memory
controller byte counters and measured simulated time; issued prefetches alone are
not a bandwidth measurement.

Graphs: per-workload speedup, MPKI, prefetch traffic proxy and usefulness ratio,
in both PNG and PDF. When multiple workloads have a complete matched result set,
the script additionally computes geometric-mean speedup. No bars are invented for
missing or failed runs.

**Checkpoint:** a table and graphs made from YOUR simulation outputs.

## Milestone 7 — Change one idea at a time

Use a new output directory for each suite; the runner refuses to overwrite results.

```bash
python3 "$KIT/scripts/run_experiments.py" \
  --gem5 "$GEM5/build/X86/gem5.opt" \
  --workload "$KIT/workloads/my_spec.json" \
  --out "$HOME/mlop-results/lookahead-01" \
  --suite lookahead --warmup 10000000 --roi 50000000
```

Each suite includes no-prefetch, BOP, and default MLOP. Additional MLOP variants:

| Suite | Variants | Question |
|---|---|---|
| lookahead | H=1,2,4,8; default 16 | How much does multiple-lookahead selection help? |
| entries | AMT=32,64,128,512; default 256 | How much history capacity is useful? |
| epoch | 125,250,1000,2000; default 500 | Fast adaptation versus stable learning? |
| degree | 1,2,4,8; default 16 | Do extra candidate requests repay their traffic? |
| threshold | Minimum score 5,20,50; default 1 | Does rejecting weak winners help? |
| priority | Reverse lookahead order | Does urgent-first issue order matter? |
| training | Miss+prefetch-hit, all accesses | Does successful prefetching starve miss-only learning? |
| latency | 2,4,8 cycles; default 1 | Sensitivity to prefetch generation delay? |

Run collector and plotting commands against each suite's path.

Start with lookahead, then degree, then epoch. Do not launch a giant Cartesian
product until baseline behavior is understood. A fair fixed-degree control is an
additional direct run with `--lookaheads 16 --degree 1`; H=1 also changes history and
scoring capacity, so H=1 is not a pure storage-matched ablation.

Thresholds are counts per epoch. Changing epoch length with a fixed threshold also
changes its implied fraction; account for that when combining sweeps. Reversed
priority is an experimental hypothesis, not an assumed improvement. The latency
parameter delays request eligibility; it does not model an explicit pipelined scorer
or limit its processing throughput.

For multiple benchmarks pass multiple files after `--workload`. Select several
memory-sensitive and less-sensitive workloads. An improvement on one trace is not
a general improvement. Report regressions as well as gains.

**Checkpoint:** a controlled experiment, not just an edited constant.

## Milestone 8 — Make a defensible report

Include: Gem5 commit/build hash; paper-based policies; CPU/cache/memory settings;
SPEC version, binary build, input and command; instruction-window selection; warmup;
which events train MLOP; baseline settings; changed parameter; IPC, MPKI and traffic;
per-workload outcomes and geometric mean over a common workload set.

A defensible claim is: "In our stated Gem5 setup and measured windows, variant X
improved IPC by Y relative to baseline Z." Do not claim to reproduce the paper's
30% or 4% result without reproducing its workload/simulator/methodology.

## Common failures

| Symptom | First action |
|---|---|
| `MLOPPrefetcher` import error | Rebuild and invoke the same build you modified |
| `calculatePrefetch ... override` compile error | Check callback signature/version; don't guess API arguments |
| Build process `Killed` | Reduce `-j`; inspect RAM |
| Config fails before simulation | Confirm X86/SE/classic setup and absolute executable path |
| Loader/file missing | Check guest executable, cwd, input filenames, libraries |
| Unknown syscall/instruction | Check the SPEC binary's ISA/build; consider existing FS setup |
| Stops during warmup | Workload may finish early or fail; inspect metadata and benchmark.stderr |
| Zero issued prefetches | Check trainingAccesses, epochs, winners, region bounds and queue filtering |
| MLOP slower | Inspect traffic, weak scores, cache pollution, and measured program phase |
| Missing stats | Inspect exact names in stats.txt before changing collector mappings |

## Sources checked

- Attached paper: Shakerinava et al., *Multi-Lookahead Offset Prefetching*, DPC3 2019.
- Pinned Gem5 source: https://github.com/gem5/gem5/tree/v24.1.0.3
- Callback: https://github.com/gem5/gem5/blob/v24.1.0.3/src/mem/cache/prefetch/queued.hh
- Event filters/stat definitions: https://github.com/gem5/gem5/blob/v24.1.0.3/src/mem/cache/prefetch/base.cc
- Parameters: https://github.com/gem5/gem5/blob/v24.1.0.3/src/mem/cache/prefetch/Prefetcher.py
- CPU stop events: https://github.com/gem5/gem5/blob/v24.1.0.3/src/cpu/base.cc
- SPEC CPU2017 utility docs: https://www.spec.org/osg/cpu2017/Docs/utility.html
- Gem5 build guidance (current page; match requirements to chosen release): https://www.gem5.org/documentation/general_docs/building
