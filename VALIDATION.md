# Validation record

Date: 2026-11-07.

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

Not performed:

- Full Gem5 compilation/linking.
- Instantiation or execution of this configuration in a Gem5 binary.
- SPEC execution, correctness validation, or performance measurement.
- Reproduction of DPC3 or the authors' reference implementation.

The supplied smoke procedure is the next required integration test. Do not interpret
standalone tests as proof of full simulator compatibility or benchmark speedup.
