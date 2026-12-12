/* Sanity workload; not SPEC and not evidence for paper-level performance. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
static volatile uint64_t data[4 * 1024 * 1024];
int main(int argc, char **argv) {
    unsigned stride = argc > 1 ? (unsigned)strtoul(argv[1], 0, 10) : 8;
    if (!stride || stride > 1024) return 2;
    for (unsigned i=0; i<4*1024*1024; ++i) data[i]=i;
    uint64_t sum=0;
    for (unsigned pass=0; pass<128; ++pass)
        for(unsigned i=0; i<4*1024*1024; i+=stride) sum += data[i];
    printf("%llu\n", (unsigned long long)sum);
    return 0;
}
