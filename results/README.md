# Experimental results

These CSV files transcribe the published tables in the team project report, *MLOP Implementation and Evaluation in gem5* (CS2201_C_GN11_X6.pdf). They are report-derived summaries, not raw gem5 statistics or newly executed simulations. Numeric precision follows the report; percentages are in percentage units, not fractions.

| File | Report tables | Pages |
|---|---|---|
| baseline_results.csv | III–IV | 3–4 |
| degree_sweep.csv | V | 4 |
| lookahead_sweep.csv | VI | 4 |
| amt_sweep.csv | VII | 5 |
| epoch_sweep.csv | VIII | 5–6 |
| score_retention.csv | IX–X | 6 |
| memory_comparison.csv | XI–XII | 7 |

Main experiments use gem5 v24.1.0.3, single-core x86 O3, SPEC CPU2017 MCF and LBM, 10M warmup instructions and 50M measured instructions. Default MLOP: degree 16, 16 lookahead levels, 256 AMT entries, 500 training accesses per epoch, full score reset. Sweeps change one parameter at a time. Default rows recur across tables; these are not additional runs. The report describes 42 main runs.

`requests` counts issued prefetches, not DRAM transactions. `mpki` is L1 data demand misses per thousand instructions. Score retention changes are relative to full reset; winner changes are averaged per epoch across 16 levels. The memory comparison uses a separate synthetic stride workload and compares 1 versus 16 lookahead levels, not BOP versus MLOP. Memory models differ in latency and bandwidth. Results are limited to the measured windows; they are not official SPEC scores.
