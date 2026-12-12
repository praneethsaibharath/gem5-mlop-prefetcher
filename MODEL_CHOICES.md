# Research semantics and explicit implementation choices

## Mechanism retained from the paper

- 64-bit map for 64 adjacent lines; map bits record prior training accesses, not cache residency.
- 256 AMT entries by default, per prefetcher/core.
- 16 lookahead levels; store the last 15 access positions per entry.
- For level X, mask the most recent X-1 positions before testing sources A-k.
- Each nonzero supported offset whose source remains gets one point at that level.
- 500 qualifying training callbacks per evaluation period.
- Best offset per level; lower lookaheads get earlier priority.
- Default placement L1D, default training on demand misses.

## Declared choices where the short paper is incomplete

| Topic | This kit's behavior |
|---|---|
| Candidate offsets | All nonzero integers in [-63,+63], configurable maximum |
| AMT organization | Fully associative, LRU replacement, region+security tag |
| Region | Aligned 64-line physical-address region |
| Repeat history | Keep repeated positions in recent-order deque; masking a recent occurrence clears that map bit even if older visits also exist |
| Old map bits | Persist until entry replacement; recent deque retains only H-1 positions |
| Epoch | Per-prefetcher global count of qualifying callbacks; region histories persist |
| Counter reset / retention | Select winners first; shift 0 clears scores, shift 1 retains half, shift 2 retains one quarter (integer truncation) |
| Ties | Smaller absolute offset wins; positive wins equal-magnitude tie |
| Zero scores | No prefetch at that level; default minimum winning score 1 |
| Startup | No MLOP requests until first completed learning period |
| Boundary event | Predict with old winners, then train; new winners apply on next callback |
| Duplicates | Keep a target once, at its highest chosen priority |
| Degree | At most 16 unique targets per callback, configurable |
| Region crossing | Suppressed in supplied configuration |
| Security | Separate map histories per secure bit; global learned scores/winners |
| Cache/queue filtering | Gem5 queue_filter and queue_squash true; cache_snoop false |
| Generic throttling | Disabled, so it does not silently change the candidate policy |
| Virtual addresses | Disabled; no MMU-connected prefetch translation needed |
| Learning timing | Functionally computed in callback; request latency configurable; no extra cycles modeled for score decay |
| Checkpoints | Core metadata not serialized; supplied workflow does not use checkpoints |

Score increments saturate at the maximum unsigned 32-bit value. Winner changes count each level, including transitions to or from disabled; distinct winners exclude offset zero. The collector reports per-epoch averages. Retained scores represent weighted evidence across epochs rather than only the current epoch.

The source uses convenient C++ containers and 32-bit counters. Their software memory
footprint is NOT the paper's hardware storage budget. A packed hardware estimate must
include tags, map bits, recent positions, replacement metadata, counters and winners.
Do not claim this exact configurable implementation fits the paper's <12 KB budget
without a separate bit accounting, especially when increasing entries or score widths.

## Known interpretation limits

Lookahead is local access order within a region, not global CPU cycles. It does not
promise a specific lead time. The bitmap loses occurrence multiplicity. Clearing a
recent bit can hide an older occurrence of the same line; this follows the paper's
bitmap masking description rather than inventing full timestamp history.

Scores are nested (score[k][X+1] <= score[k][X]) within each learning window. One
source old enough for X can score all lower lookaheads too. Offset zero is never
learned. Training happens before inserting current position; predictions use A+k,
learning tests prior A-k.

Strict miss-only learning is the initial paper-aligned interpretation. It can lose
training events when prefetching succeeds; `--train miss-pfhit` is an explicitly
separate experiment. Gem5's built-in BOP normally enables prefetch-hit notifications;
our default comparison overrides this to use the same miss-only policy. If reporting
BOP with its usual event policy, label that baseline separately.

This implementation does not add an accurate hardware score-update pipeline,
checkpoint persistence, multicore SPEC mixes, or DPC3 traces. Those are follow-on
engineering tasks, not hidden features of the supplied code.
