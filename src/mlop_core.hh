// MLOP research implementation, not the authors' reference code.
// Standalone algorithm shared by the gem5 adapter and unit tests.
#ifndef MLOP_STUDY_CORE_HH
#define MLOP_STUDY_CORE_HH

#include <algorithm>
#include <array>
#include <cstdint>
#include <deque>
#include <limits>
#include <stdexcept>
#include <vector>

namespace mlop_study {

struct Config {
    unsigned entries = 256;
    unsigned lookaheads = 16;
    unsigned epoch = 500;
    unsigned maxOffset = 63;
    unsigned minScore = 1;
    unsigned degree = 16;
    bool reversePriority = false;
    unsigned decayShift = 0; // 0: reset; 1: retain half; 2: retain quarter
};

struct Candidate { uint64_t line; int priority; int offset; unsigned level; };

class Core {
    struct Entry {
        bool valid = false;
        bool secure = false;
        uint64_t tag = 0, map = 0, touched = 0;
        std::deque<unsigned> recent; // newest first; repeated visits retained
    };
    Config cfg;
    std::vector<Entry> entries;
    std::vector<std::array<uint32_t, 127>> scores;
    std::vector<int> winners;
    uint64_t clock = 0;
    unsigned inEpoch = 0;
    unsigned lastWinnerChanges = 0;
    unsigned lastDistinctWinners = 0;

    Entry &lookup(uint64_t tag, bool secure) {
        for (auto &e : entries) {
            if (e.valid && e.tag == tag && e.secure == secure) {
                e.touched = ++clock;
                return e;
            }
        }
        auto it = std::find_if(entries.begin(), entries.end(),
                              [](const Entry &e) { return !e.valid; });
        if (it == entries.end()) {
            it = std::min_element(entries.begin(), entries.end(),
                [](const Entry &a, const Entry &b) {
                    return a.touched < b.touched;
                });
        }
        *it = Entry{};
        it->valid = true;
        it->secure = secure;
        it->tag = tag;
        it->touched = ++clock;
        return *it;
    }

    void finishEpoch() {
        lastWinnerChanges = 0;
        for (unsigned h = 0; h < cfg.lookaheads; ++h) {
            unsigned best = 0;
            int chosen = 0;
            // Explicit tie rule: smaller magnitude first, then positive.
            for (unsigned magnitude = 1; magnitude <= cfg.maxOffset;
                 ++magnitude) {
                for (int sign : {1, -1}) {
                    const int d = sign * static_cast<int>(magnitude);
                    const unsigned value = scores[h][d + 63];
                    if (value >= cfg.minScore && value > best) {
                        best = value;
                        chosen = d;
                    }
                }
            }
            if (winners[h] != chosen) ++lastWinnerChanges;
            winners[h] = chosen; // zero means disabled, not offset zero
            if (cfg.decayShift == 0) {
                scores[h].fill(0);
            } else {
                for (auto &value : scores[h])
                    value >>= cfg.decayShift;
            }
        }
        lastDistinctWinners = 0;
        for (auto it = winners.begin(); it != winners.end(); ++it)
            if (*it != 0 && std::find(winners.begin(), it, *it) == it)
                ++lastDistinctWinners;
        inEpoch = 0;
    }

  public:
    explicit Core(Config c) : cfg(c) {
        if (!c.entries || c.lookaheads < 1 || c.lookaheads > 16 ||
            !c.epoch || c.maxOffset < 1 || c.maxOffset > 63 ||
            !c.minScore || c.minScore > c.epoch ||
            !c.degree || c.degree > 16 || c.decayShift > 2)
            throw std::invalid_argument("invalid MLOP parameters");
        entries.resize(c.entries);
        scores.resize(c.lookaheads);
        for (auto &row : scores) row.fill(0);
        winners.assign(c.lookaheads, 0);
    }

    // Returns true at an epoch boundary. Map persists across epochs.
    bool train(uint64_t line, bool secure = false) {
        Entry &e = lookup(line >> 6, secure);
        const unsigned pos = line & 63;
        uint64_t eligible = e.map;
        for (unsigned h = 0; h < cfg.lookaheads; ++h) {
            if (h) {
                // Not enough local history to claim h+1 accesses of warning.
                if (e.recent.size() < h) break;
                eligible &= ~(uint64_t{1} << e.recent[h - 1]);
            }
            for (unsigned s = 0; s < 64; ++s) {
                if (!(eligible & (uint64_t{1} << s))) continue;
                const int d = static_cast<int>(pos) - static_cast<int>(s);
                if (!d || d < -static_cast<int>(cfg.maxOffset) ||
                          d > static_cast<int>(cfg.maxOffset)) continue;
                auto &value = scores[h][d + 63];
                incrementScore(value);
            }
        }
        // Insert only AFTER scoring. Repeats are intentionally not collapsed.
        e.map |= uint64_t{1} << pos;
        e.recent.push_front(pos);
        while (e.recent.size() > cfg.lookaheads - 1) e.recent.pop_back();
        if (++inEpoch == cfg.epoch) {
            finishEpoch();
            return true;
        }
        return false;
    }

    // Predict from already-selected winners. No unsigned wraparound.
    // sameRegion is a declared modeling policy, not a paper requirement.
    std::vector<Candidate> predict(uint64_t line, uint64_t maxLine,
                                  bool sameRegion = true) const {
        std::vector<Candidate> out;
        for (unsigned n = 0; n < cfg.lookaheads; ++n) {
            const unsigned h = cfg.reversePriority ? cfg.lookaheads - 1 - n : n;
            const int d = winners[h];
            if (!d) continue;
            uint64_t target;
            if (d < 0) {
                if (line < static_cast<uint64_t>(-d)) continue;
                target = line - static_cast<uint64_t>(-d);
            } else {
                if (line > maxLine ||
                    static_cast<uint64_t>(d) > maxLine - line) continue;
                target = line + static_cast<uint64_t>(d);
            }
            if (target > maxLine) continue;
            if (sameRegion && (target >> 6) != (line >> 6)) continue;
            if (std::any_of(out.begin(), out.end(),
                [target](const Candidate &c) { return c.line == target; }))
                continue;
            out.push_back({target, static_cast<int>(cfg.lookaheads - n),
                           d, h + 1});
            if (out.size() == cfg.degree) break;
        }
        return out;
    }

    static void incrementScore(uint32_t &value) {
        if (value < std::numeric_limits<uint32_t>::max()) ++value;
    }
    unsigned winnerChanges() const { return lastWinnerChanges; }
    unsigned distinctWinners() const { return lastDistinctWinners; }

    uint32_t score(unsigned level, int d) const {
        return scores.at(level - 1).at(d + 63);
    }
    const std::vector<int> &selected() const { return winners; }
};
} // namespace mlop_study
#endif
