/* C caller for the stream-stats and paired-stream-diff C ABI libraries.
 * Build: clang -O2 -std=c11 -Wall -Wextra -Werror -o c_caller c_caller.c
 * Run:   ./c_caller <libstream_stats.so> <libpaired_stream_diff.so>
 * Reference values are computed independently in C below. */
#include <dlfcn.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

typedef uint64_t (*fold_fn)(uint64_t, uint64_t);
typedef uint64_t (*mix_fn)(uint64_t);
typedef uint64_t (*pair_fn)(int64_t, int64_t);

static const uint64_t BASIS = 14695981039346656037ULL;
static const uint64_t PRIME = 1099511628211ULL;

static uint64_t ref_fold(uint64_t acc, uint64_t x) { return (acc ^ x) * PRIME; }

static uint64_t ref_mix(uint64_t x) {
    uint64_t z = x;
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

static uint64_t ref_gap(int64_t a, int64_t b) {
    if (a >= b) return (uint64_t)a - (uint64_t)b;
    return (uint64_t)b - (uint64_t)a;
}

static uint64_t rng_state = 0x9e3779b97f4a7c15ULL;
static uint64_t next_rand(void) {
    rng_state ^= rng_state << 13;
    rng_state ^= rng_state >> 7;
    rng_state ^= rng_state << 17;
    return rng_state;
}

int main(int argc, char **argv) {
    if (argc != 3) { fprintf(stderr, "usage: c_caller <libstream_stats.so> <libpaired_stream_diff.so>\n"); return 64; }
    void *h1 = dlopen(argv[1], RTLD_NOW);
    void *h2 = dlopen(argv[2], RTLD_NOW);
    if (!h1 || !h2) { fprintf(stderr, "dlopen failed: %s\n", dlerror()); return 2; }
    fold_fn fold = (fold_fn)dlsym(h1, "stream_stats_fold");
    mix_fn mix = (mix_fn)dlsym(h1, "stream_stats_mix");
    pair_fn score = (pair_fn)dlsym(h2, "paired_diff_score");
    pair_fn gap = (pair_fn)dlsym(h2, "paired_abs_gap");
    int checks = 0, passed = 0;
    if (!fold || !mix || !score || !gap) { fprintf(stderr, "dlsym failed\n"); return 2; }

    checks++; if (fold(BASIS, 97) == 12638187200555641996ULL) passed++; else printf("FAIL fold vector\n");
    checks++; if (mix(1) == 6238072747940578789ULL) passed++; else printf("FAIL mix vector\n");
    checks++; if (mix(42) == 12058926934050108962ULL) passed++; else printf("FAIL mix 42\n");
    checks++; if (score(5, 5) == 0) passed++; else printf("FAIL score equal\n");
    checks++; if (score(5, 7) == 11822319689431554760ULL) passed++; else printf("FAIL score 5,7\n");
    checks++; if (gap(-3, 10) == 13 && gap(10, -3) == 13) passed++; else printf("FAIL gap\n");

    int fold_ok = 0, mix_ok = 0, score_ok = 0, gap_ok = 0;
    const int N = 20000;
    for (int i = 0; i < N; i++) {
        uint64_t a = next_rand(), x = next_rand();
        if (fold(a, x) == ref_fold(a, x)) fold_ok++;
        if (mix(x) == ref_mix(x)) mix_ok++;
        int64_t p = (int64_t)next_rand(), q = (int64_t)next_rand();
        if (i % 10 == 0) q = p;
        if (score(p, q) == (ref_mix((uint64_t)p) ^ ref_mix((uint64_t)q))) score_ok++;
        if (gap(p, q) == ref_gap(p, q)) gap_ok++;
    }
    /* extreme signed values */
    int64_t ext[] = {INT64_MIN, INT64_MAX, -1, 0, 1};
    int ext_ok = 0, ext_n = 0;
    for (int i = 0; i < 5; i++) for (int j = 0; j < 5; j++) {
        ext_n++;
        if (gap(ext[i], ext[j]) == ref_gap(ext[i], ext[j]) &&
            score(ext[i], ext[j]) == (ref_mix((uint64_t)ext[i]) ^ ref_mix((uint64_t)ext[j]))) ext_ok++;
    }
    checks += 4; passed += (fold_ok == N) + (mix_ok == N) + (score_ok == N) + (gap_ok == N);
    checks++; passed += (ext_ok == ext_n);
    printf("random fold %d/%d, mix %d/%d, pair score %d/%d, pair gap %d/%d, extremes %d/%d\n",
           fold_ok, N, mix_ok, N, score_ok, N, gap_ok, N, ext_ok, ext_n);
    printf("c-caller: %d/%d checks passed\n", passed, checks);
    dlclose(h1); dlclose(h2);
    return passed == checks ? 0 : 1;
}
