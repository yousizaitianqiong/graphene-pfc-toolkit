#ifndef POLYGR_DETERMINISTIC_RNG_H
#define POLYGR_DETERMINISTIC_RNG_H

#include <stdint.h>

typedef struct {
    uint64_t seed;
    uint64_t counter;
} PolygrRng;

static inline uint64_t polygr_mix64(uint64_t value) {
    value += UINT64_C(0x9e3779b97f4a7c15);
    value = (value ^ (value >> 30)) * UINT64_C(0xbf58476d1ce4e5b9);
    value = (value ^ (value >> 27)) * UINT64_C(0x94d049bb133111eb);
    return value ^ (value >> 31);
}

static inline void polygr_rng_seed(PolygrRng *rng, uint64_t seed) {
    rng->seed = seed;
    rng->counter = 0;
}

static inline uint64_t polygr_rng_reserve(PolygrRng *rng, uint64_t count) {
    uint64_t start = rng->counter;
    rng->counter += count;
    return start;
}

static inline double polygr_rng_at(const PolygrRng *rng, uint64_t index) {
    uint64_t bits = polygr_mix64(rng->seed + index);
    return (double)(bits >> 11) * (1.0 / 9007199254740992.0);
}

static inline double polygr_rng_next(PolygrRng *rng) {
    uint64_t index = polygr_rng_reserve(rng, 1);
    return polygr_rng_at(rng, index);
}

#endif
