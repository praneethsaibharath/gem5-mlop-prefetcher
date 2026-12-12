#include "../src/mlop_core.hh"
#include <cassert>
#include <iostream>
#include <random>

using namespace mlop_study;
int main() {
    Config c;
    c.epoch = 1000;
    Core core(c);
    for (auto x : {2, 5, 6, 9, 10}) core.train(x);
    // Measure increments caused by current 13, independently of old scores.
    uint32_t old[16][127]{};
    for (unsigned h=1; h<=16; ++h)
        for (int d=-63; d<=63; ++d) old[h-1][d+63]=core.score(h,d);
    core.train(13);
    const int src[] = {2,5,6,9,10};
    for (unsigned h=1; h<=16; ++h) {
        for (int d=-63; d<=63; ++d) {
            unsigned expected = 0;
            for (unsigned i=0; i<5; ++i)
                if (d==13-src[i] && 5-i>=h) expected=1;
            assert(core.score(h,d)-old[h-1][d+63] == expected);
        }
    }
    // Reverse stream learns negative offsets; dedup keeps earliest priority.
    c.epoch=32;
    Core reverse(c);
    for (int x=63; x>=32; --x) reverse.train(x);
    assert(reverse.selected()[0] == -1);
    auto predicted=reverse.predict(32,UINT64_MAX,false);
    assert(!predicted.empty() && predicted[0].line==31);
    for (unsigned i=0;i<predicted.size();++i)
        for (unsigned j=i+1;j<predicted.size();++j)
            assert(predicted[i].line!=predicted[j].line);
    assert(reverse.predict(0,UINT64_MAX,false).empty());
    // LRU eviction removes previous region and ordering state.
    c.entries=1; c.epoch=1000;
    Core evict(c);
    evict.train(1); evict.train(64+2); evict.train(3);
    assert(evict.score(1,2)==0);
    // Security domain is part of the key.
    Core secure(c);
    secure.train(1,false); secure.train(2,true);
    assert(secure.score(1,1)==0);
    // Repeated recent position masks the bit, including an older occurrence.
    c.entries=256;
    Core repeated(c);
    for (auto x : {5,8,5}) repeated.train(x);
    auto before=repeated.score(2,4);
    repeated.train(9);
    assert(repeated.score(2,4)==before);
    // Scores remain nested at every prefix of a random event stream.
    c.epoch=100000;
    Core random(c);
    std::mt19937 rng(17);
    for(unsigned n=0;n<2000;++n) {
        random.train(rng()%512);
        for(unsigned h=2;h<=16;++h)
            for(int d=-63;d<=63;++d)
                assert(random.score(h,d)<=random.score(h-1,d));
    }
    // Epoch clears counters but preserves learned winners.
    c.epoch=8;
    Core window(c);
    for(unsigned x=0;x<8;++x) window.train(x);
    assert(window.selected()[0]==1 && window.score(1,1)==0);
    assert(window.predict(UINT64_MAX,UINT64_MAX,false).empty());
    assert(window.predict(63,UINT64_MAX,true).empty());
    // At the first boundary, a stream of 14 lines gives offset +1 score 13.
    for (unsigned shift=0; shift<=2; ++shift) {
        Config retention;
        retention.epoch=14;
        retention.lookaheads=1;
        retention.decayShift=shift;
        Core learner(retention);
        for (unsigned x=0; x<14; ++x) learner.train(x);
        assert(learner.selected()[0]==1);
        assert(learner.score(1,1)==(shift ? 13u >> shift : 0u));
        assert(learner.winnerChanges()==1 && learner.distinctWinners()==1);
        for (unsigned x=14; x<28; ++x) learner.train(x);
        assert(learner.selected()[0]==1 && learner.winnerChanges()==0);
    }
    uint32_t saturated=std::numeric_limits<uint32_t>::max()-1;
    Core::incrementScore(saturated);
    Core::incrementScore(saturated);
    assert(saturated==std::numeric_limits<uint32_t>::max());
    bool badShift=false;
    try { Config invalid; invalid.decayShift=3; Core rejected(invalid); }
    catch (const std::invalid_argument&) { badShift=true; }
    assert(badShift);
    // Cold start never emits unsupported guesses.
    Core cold(c);
    assert(cold.predict(10,UINT64_MAX).empty());
    bool threw=false;
    try { c.lookaheads=0; Core invalid(c); } catch(const std::invalid_argument&) {
        threw=true;
    }
    assert(threw);
    std::cout << "PASS: score increments, nested lookaheads, negative offsets, "
                 "dedup, bounds, eviction, security, repeats, epochs, startup\n";
}
