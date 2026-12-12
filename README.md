# Multi-Lookahead Offset Prefetching (MLOP) in gem5

**Computer Architecture | C++17 | Python | gem5 v24.1.0.3 | x86 | SPEC CPU2017**

An academic team project on L1 data-cache prefetching, exploring the trade-offs between instruction throughput, cache misses, predictor capacity and prefetch request volume. MLOP learns multiple offsets at different lookahead levels rather than relying on a single best offset.

[Reference paper (PDF)](https://dpc3.compas.cs.stonybrook.edu/pdfs/Multi_lookahead.pdf) · [Project documentation](docs/) · [Experimental results](results/)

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

**Version distinction:** The uploaded core now supports the report's score-retention mechanism: shift 0 resets scores, shift 1 retains half, and shift 2 retains one quarter after winner selection. The extension was reconstructed from the team's documented algorithm, not copied from the original experimental source. The separate HBM/DDR4/NVM configuration is not included. The CSV results have not been independently reproduced with this exact revision.

The original implementation kit documented standalone C++ tests, sanitizer checks, Python parser tests and installer checks. A full gem5 build and benchmark execution of this exact kit have not been verified. See [model choices](MODEL_CHOICES.md) for the assumptions and limitations. Licensed SPEC binaries and input data are not included.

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

## Quick start: check and reproduce results

Run these commands in Linux or WSL Ubuntu. The simulation steps require a compatible gem5 v24.1.0.3 source tree, build dependencies and an x86 Linux host.

### 1. Clone the repository and inspect reported results

```bash
git clone https://github.com/praneethsaibharath/gem5-mlop-prefetcher.git
cd gem5-mlop-prefetcher
export KIT="$PWD"
cat results/baseline_results.csv
cat results/degree_sweep.csv
cat results/amt_sweep.csv
```

All seven report-derived tables are available in [results/](results/).

### 2. Run the standalone tests

```bash
g++ -std=c++17 -O2 -Wall -Wextra -Werror tests/test_core.cc -o /tmp/mlop_core_test
/tmp/mlop_core_test
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

### 3. Install MLOP and build gem5

```bash
git clone --branch v24.1.0.3 --depth 1 https://github.com/gem5/gem5.git "$HOME/gem5-mlop-v24"
export GEM5="$HOME/gem5-mlop-v24"
python3 "$KIT/scripts/install.py" "$GEM5"
cd "$GEM5"
scons build/X86/gem5.opt -j2
```

If gem5 is already installed, set GEM5 to that compatible source tree instead of cloning again. See the [gem5 build documentation](https://www.gem5.org/documentation/general_docs/building) for dependencies.

### 4. Run a synthetic smoke test

```bash
cd "$KIT"
gcc -O2 -static -fno-tree-vectorize -march=x86-64 workloads/stream.c -o workloads/stream
python3 scripts/make_smoke.py
export OUT="$HOME/mlop-results/smoke-01"
python3 scripts/run_experiments.py --gem5 "$GEM5/build/X86/gem5.opt" \
  --workload workloads/smoke.json --out "$OUT" \
  --suite baseline --warmup 100000 --roi 1000000
```

Use a fresh output directory for each run. This compares no prefetching, BOP and MLOP on a synthetic workload; it does not reproduce the reported SPEC results.

### 5. Collect results and generate graphs

```bash
python3 scripts/collect.py "$OUT" --csv "$OUT/results.csv"
cat "$OUT/results.csv"
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-plot.txt
.venv/bin/python scripts/plot.py "$OUT/results.csv" --out "$OUT/graphs"
```

Only completed, valid measurement windows should be compared. The CSVs already in this repository are report summaries and are not direct inputs to the kit's plotting script.

### 6. Optional: run SPEC experiments

With a licensed SPEC CPU2017 installation and compatible x86 Linux executables, copy the [workload template](workloads/spec.example.json) and edit the binary, working directory and arguments to match your actual invocation. Save separate JSON files for MCF and LBM.

```bash
python3 scripts/run_experiments.py --gem5 "$GEM5/build/X86/gem5.opt" \
  --workload /path/to/mcf.json /path/to/lbm.json \
  --out "$HOME/mlop-results/spec-baseline-01" \
  --suite baseline --warmup 10000000 --roi 50000000
python3 scripts/collect.py "$HOME/mlop-results/spec-baseline-01" \
  --csv "$HOME/mlop-results/spec-baseline-01/results.csv"
```

For parameter sweeps, use a fresh output directory and change `--suite` to `degree`, `lookahead`, `entries`, `epoch` or `retention`. Repeat Step 5 with the new output directory (reuse the plotting environment if already created).

Use `--suite retention` to compare full reset, 25% retention and 50% retention (alongside the existing baselines). For a direct MLOP run, pass `--score-decay-shift 0`, `1` or `2` to the configuration script. Rebuild gem5 after installing the changed sources. The installer intentionally refuses to overwrite a differing existing MLOP implementation; use a fresh compatible checkout or manually review and merge the changed files first. The separate memory-model extension is not included. Exact reproduction of the reported results is not established. See [MODEL_CHOICES.md](MODEL_CHOICES.md).
