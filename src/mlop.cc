#include "mem/cache/prefetch/mlop.hh"
#include <limits>
#include "debug/HWPrefetch.hh"

namespace gem5 {
namespace prefetch {

MLOP::MLOPStats::MLOPStats(statistics::Group *parent)
    : statistics::Group(parent, "mlop"),
      ADD_STAT(trainingAccesses, statistics::units::Count::get(),
               "MLOP training callbacks"),
      ADD_STAT(completedEpochs, statistics::units::Count::get(),
               "MLOP completed learning windows"),
      ADD_STAT(generatedCandidates, statistics::units::Count::get(),
               "Unique MLOP candidates before gem5 queue filtering"),
      ADD_STAT(winnerChanges, statistics::units::Count::get(),
               "Sum of per-level winner changes at epoch boundaries"),
      ADD_STAT(distinctWinners, statistics::units::Count::get(),
               "Sum of distinct nonzero winning offsets at epoch boundaries")
{}

MLOP::MLOP(const MLOPPrefetcherParams &p)
    : Queued(p),
      core(mlop_study::Config{p.amt_entries, p.lookaheads,
           p.epoch_accesses, p.max_offset, p.min_score,
           p.degree, p.reverse_priority, p.score_decay_shift}),
      sameRegion(p.same_region), mlopStats(this)
{}

void
MLOP::calculatePrefetch(const PrefetchInfo &pfi,
                       std::vector<AddrPriority> &addresses,
                       const CacheAccessor &cache)
{
    // The base prefetcher filters training events using Python parameters.
    (void)cache;
    const uint64_t line = pfi.getAddr() >> lBlkSize;
    // Predict with PREVIOUS winners, then learn from the current event.
    for (const auto &c : core.predict(line,
            std::numeric_limits<Addr>::max() >> lBlkSize, sameRegion)) {
        const Addr target = static_cast<Addr>(c.line) << lBlkSize;
        addresses.emplace_back(target, c.priority);
        ++mlopStats.generatedCandidates;
        DPRINTF(HWPrefetch, "MLOP target=%#x offset=%d lookahead=%u\n",
                target, c.offset, c.level);
    }
    ++mlopStats.trainingAccesses;
    if (core.train(line, pfi.isSecure())) {
        ++mlopStats.completedEpochs;
        mlopStats.winnerChanges += core.winnerChanges();
        mlopStats.distinctWinners += core.distinctWinners();
    }
}
} // namespace prefetch
} // namespace gem5
