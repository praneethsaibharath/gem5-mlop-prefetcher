#ifndef __MEM_CACHE_PREFETCH_MLOP_HH__
#define __MEM_CACHE_PREFETCH_MLOP_HH__

#include "mem/cache/prefetch/queued.hh"
#include "mem/cache/prefetch/mlop_core.hh"
#include "params/MLOPPrefetcher.hh"

namespace gem5 {
namespace prefetch {

class MLOP : public Queued {
    mlop_study::Core core;
    const bool sameRegion;
    struct MLOPStats : public statistics::Group {
        explicit MLOPStats(statistics::Group *parent);
        statistics::Scalar trainingAccesses;
        statistics::Scalar completedEpochs;
        statistics::Scalar generatedCandidates;
        statistics::Scalar winnerChanges;
        statistics::Scalar distinctWinners;
    } mlopStats;

  public:
    explicit MLOP(const MLOPPrefetcherParams &p);
    void calculatePrefetch(const PrefetchInfo &pfi,
                           std::vector<AddrPriority> &addresses,
                           const CacheAccessor &cache) override;
};
} // namespace prefetch
} // namespace gem5
#endif
