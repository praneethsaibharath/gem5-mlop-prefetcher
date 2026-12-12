from m5.objects.Prefetcher import QueuedPrefetcher
from m5.params import Param


class MLOPPrefetcher(QueuedPrefetcher):
    type = "MLOPPrefetcher"
    cxx_class = "gem5::prefetch::MLOP"
    cxx_header = "mem/cache/prefetch/mlop.hh"

    amt_entries = Param.Unsigned(256, "Fully associative LRU AMT entries")
    lookaheads = Param.Unsigned(16, "Lookahead levels, 1..16")
    epoch_accesses = Param.Unsigned(500, "Training callbacks per score window")
    max_offset = Param.Unsigned(63, "Test all nonzero offsets in [-M,+M]")
    min_score = Param.Unsigned(1, "Minimum winning score; 1 disables zero scores")
    degree = Param.Unsigned(16, "Maximum unique targets per callback, 1..16")
    same_region = Param.Bool(True, "Keep targets within current 64-line region")
    reverse_priority = Param.Bool(False, "Experimental: highest lookahead first")
    score_decay_shift = Param.Unsigned(0, "Epoch score policy: 0 reset, 1 half, 2 quarter")

    on_miss = True
    on_read = True
    on_write = True
    on_data = True
    on_inst = False
    prefetch_on_access = False
    prefetch_on_pf_hit = False
    use_virtual_addresses = False
    throttle_control_percentage = 0
