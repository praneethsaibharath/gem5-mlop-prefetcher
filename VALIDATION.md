# Validation record

## Completed academic project experiments

The team project report, *MLOP Implementation and Evaluation in gem5* (CS2201), documents:

- Integration and rebuilding of gem5 v24.1.0.3 with an L1D MLOP prefetcher.
- 42 completed main simulation windows across SPEC CPU2017 MCF and LBM: 10 million warmup instructions and 50 million measured instructions per run.
- Comparisons against no prefetching and BOP, including IPC, L1 demand MPKI and issued prefetch requests.
- Parameter sweeps of degree, lookahead levels, AMT capacity and learning epoch length.
- Full score reset, 25% and 50% score retention experiments.
- A separate synthetic stride experiment comparing HBM, DDR4 and NVM memory models.

The [results directory](results/) contains the report's numerical summaries. These are not official SPEC scores or full-program correctness checks. The team did not attempt an exact reproduction of the paper's full DPC3 evaluation.

## Implementation kit validation (original record, 2026-11-07)

Passed in the authoring environment:

- C++17 standalone core compiled with `-Wall -Wextra -Werror`.
- Core executed with AddressSanitizer and UndefinedBehaviorSanitizer; leak detection
  disabled because this execution host does not support LeakSanitizer under ptrace.
- Verified precise score increments for the 2,5,6,9,10 -> 13 teaching trace.
- Verified nested scores over 2,000 pseudorandom accesses, negative offsets,
  deduplication, underflow/overflow suppression, region limits, eviction, security
  separation, repeated-position masking, epoch reset, and empty startup.
- Python files passed compilation/syntax checks.
- Three stats-parser regression tests passed: last complete stats block and
  normalization, failed/incomplete/missing-stat handling, and absent-baseline handling.
- Installer exercised against the downloaded v24.1.0.3 queued.hh and SConscript:
  normal install, repeat install without duplicate registration, and refusal to
  overwrite a different MLOP implementation.
- Collector and plotting entry points executed against temporary synthetic unit-test
  fixtures, producing four PNG/PDF chart pairs. These fixtures were discarded and
  are NOT experimental performance results.
- API/source review used pinned Gem5 v24.1.0.3 files for callback arguments,
  SimObject registration, parameters, event filtering, stats names, X86 walker
  wiring, and relative instruction-stop scheduling.

These checks refer to the original implementation kit, not the subsequently modified repository.

## Score-retention extension (2026-12-12)

The repository now reconstructs the documented experimental mechanism: winner selection before score decay; full reset, half and quarter retention; saturating 32-bit counters; and statistics for winner changes and distinct nonzero winners. Regression tests were added for integer truncation (13 to 6 or 3), default reset, stable winners, saturation and invalid shifts. The experiment runner and collector expose the new policy and statistics.

## Reproducibility status

The team's reported simulations and the original kit's validation are distinct evidence. The updated source has not yet been independently rebuilt and executed in gem5, and the new regression tests have not yet been executed. Exact equivalence to the team's original experimental source and reproduction of its reported numbers have not been established. The separate memory-model configuration is not included in this repository revision.

To verify the updated implementation, follow the quick-start commands in [README.md](README.md), run the standalone tests, rebuild gem5, and execute the retention suite using the original workload inputs and measurement windows.
