// Simulated annealing search for binary constant-weight codes: find M words of length n,
// weight w, pairwise Hamming distance >= d (a lower bound A(n,d,w) >= M).
//
// Cost = sum over pairs of max(0, d - dist)/2  (0 <=> valid code; duplicates are penalised too).
// Move = in one word, swap a 1-bit with a 0-bit (keeps weight w).
// GPU: one warp per independent walk, lanes split the O(M) delta evaluation.
//
// Usage: ./cwsa n d w M [-walks 4096] [-iters 1e7] [-T0 1.0] [-T1 0.05] [-seed 1] [-cpu] [-o code.txt]
//   search:  [-tabu] [-restart R] [-weight] [-pt Tmin Tmax] [-time secs]
//   seeding: [-init code.txt] [-keep K]
//   D-core:  [-dcore period] [-dtheta 0.9] [-dgpu secs (0 = no GPU pool heuristic)] [-noreseed]
//            [-dcore-adaptive] reuse infeasibility proofs and release blockers from repeated backbones
//            ablations: [-dcore-reseed-only] build the backbone and reseed from it, without pool
//            enumeration or completion; [-dcore-single] backbone = largest legal subcode of the
//            single lowest-cost walk snapshot instead of the multi-walk consensus;
//            [-dcore-single-matched] as -dcore-single, then drop random words until the backbone
//            is no larger than the consensus backbone of the same round, so both variants shrink
//            on the same theta schedule and differ only in which words are fixed
//   kernel variants (throughput work, same search; see benchmarks/throughput):
//            [-ptk 0|1|2|3] PT kernel: 0 = annealKernel, 1 = ptWarpKernel, 2 = ptBlockKernel,
//            3 = ptSmemKernel (words + conflict bitmask in shared memory); default 0 for M < 1024, else 2
//            [-ptb T] threads per walk for -ptk 2/3 (default 128 for M < 2048, else 256)
//            [-tb T] threads per walk for -tabu (default 256)   [-check] print CHECK <hash of all walks'
//            words, conflicts, costs>
//            [-nearcap K] tabu near-list entries kept in shared memory per list (default 512; the
//            rest spill to global memory, so any K gives the same search, only speed differs)
//            [-noslice] tabu: per-entry move scan instead of the (exact, faster) bit-sliced one
//            [-noquick] D-core: always run the GPU pool heuristic, even when a small exact search
//            (1e5 nodes) has already settled the pool
//            [-mwis secs] D-core: give pools above 2000 words (up to -mwiscap N, default 60000) to an
//            MIS iterated local search on a host thread for up to secs, instead of only reseeding
//   hand-off: [-elite FILE] on failure, write the largest legal subcode (>= M-1 words) of the best
//            walk snapshots, e.g. as a new starting code for -lns
//   no walks: [-complete (with -init backbone: pool enumeration + clique/MIS completion to M)] [-scan]
//   [-exchange] [-lns K] [-rand-repair r0 (with -init and -time: random removal of r words + D-core
//   completion, r grows after each proof and shrinks after an oversized pool; no walks, no consensus)]
//   fixed work: [-deterministic] [-dcore-iters N] [-pool-iters N] [-mis-iters N] [-dcore-overlap]
//            -dcore-overlap: the host clique/MWIS of a round runs beside the walks and its result is
//            applied at the next D-core trigger (waiting there if needed), so runs stay repeatable
//   [-clique-budget N] node budget of D-core's host clique search (default 1e7); also prints the
//            nodes each round used
//   dual checkpoints: -deterministic -checkpoint-iters N -checkpoint-seconds S
// RESULT includes walk_cost, completion_deficit or code_size, depending on the search mode.
// best and bestEver are retained for legacy consumers.
// SIGTERM (the benchmark deadline) stops the search early; RESULT is still printed.
#include <algorithm>
#include <atomic>
#include <cctype>
#include <chrono>
#include <cmath>
#include <csignal>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <future>
#include <map>
#include <numeric>
#include <random>
#include <string>
#include <vector>

#include "code_io.h"
#include "dcore.h"
#include "work_budget.h"

// Set by SIGTERM (the benchmark deadline): stop searching, including D-core pool and clique
// searches, then print RESULT and exit normally.
static_assert(std::atomic<bool>::is_always_lock_free, "stop flag must be signal-safe");
static std::atomic<bool> gStop{false};
using SearchClock = std::chrono::steady_clock;

#define CK(x)                                                                                  \
    do {                                                                                       \
        cudaError_t e_ = (x);                                                                  \
        if (e_ != cudaSuccess) {                                                               \
            fprintf(stderr, "CUDA %s at %s:%d\n", cudaGetErrorString(e_), __FILE__, __LINE__); \
            exit(1);                                                                           \
        }                                                                                      \
    } while (0)

struct Params {
    int n, d, w, M;
    long long iters;
    float T0, T1;
};

#define HD __host__ __device__ inline
HD uint64_t xs(uint64_t& s) {
    s ^= s << 13;
    s ^= s >> 7;
    s ^= s << 17;
    return s;
}
HD float urand(uint64_t& s) { return (xs(s) >> 40) * (1.0f / 16777216.0f); }
HD int popc(uint64_t x) {
#ifdef __CUDA_ARCH__
    return __popcll(x);
#else
    return __builtin_popcountll(x);
#endif
}
HD int ctz(uint64_t x) {
#ifdef __CUDA_ARCH__
    return __ffsll((long long)x) - 1;
#else
    return __builtin_ctzll(x);
#endif
}
HD int pen(uint64_t a, uint64_t b, int d) {
    int t = d - popc(a ^ b);
    return t > 0 ? t >> 1 : 0;
}
HD int kthBit(uint64_t x, int k) {
    while (k--) x &= x - 1;
    return ctz(x);
}
HD uint64_t mask(int n) { return n == 64 ? ~0ull : (1ull << n) - 1; }
HD uint64_t randWord(uint64_t& s, int n, int w) {
    uint64_t x = 0;
    while (popc(x) < w) x |= 1ull << (xs(s) % n);
    return x;
}
HD uint64_t propose(uint64_t x, uint64_t& s, int n, int w) {
    int a = kthBit(x, xs(s) % w), b = kthBit(~x & mask(n), xs(s) % (n - w));
    return x ^ (1ull << a) ^ (1ull << b);
}
// Prefer words that are in conflict; give up after a few tries (cheap, unbiased enough).
HD int pickWord(const int* conf, int M, uint64_t& s) {
    int i = 0;
    for (int t = 0; t < 8; t++) {
        i = xs(s) % M;
        if (conf[i]) break;
    }
    return i;
}
HD float temp(const Params& p, long long t) { return p.T0 * powf(p.T1 / p.T0, (float)t / p.iters); }
HD uint64_t seedFor(uint64_t seed, int walk) {
    uint64_t s = (seed + 1) * 0x9E3779B97F4A7C15ull ^ (walk + 1) * 0xBF58476D1CE4E5B9ull;
    for (int i = 0; i < 8; i++) xs(s);
    return s ? s : 1;
}

__device__ int warpSum(int v) {
    for (int o = 16; o; o >>= 1) v += __shfl_xor_sync(~0u, v, o);
    return v;
}

__global__ void initKernel(Params p, int walks, uint64_t* W, int* C, uint64_t* rng, int* cost,
                           uint64_t seed) {
    int walk = (blockIdx.x * blockDim.x + threadIdx.x) >> 5, lane = threadIdx.x & 31;
    if (walk >= walks) return;
    uint64_t* w = W + (size_t)walk * p.M;
    int* c = C + (size_t)walk * p.M;
    uint64_t s = seedFor(seed, walk * 32 + lane);
    for (int j = lane; j < p.M; j += 32) w[j] = randWord(s, p.n, p.w);
    __syncwarp();
    int local = 0;
    for (int j = lane; j < p.M; j += 32) {
        int cj = 0;
        for (int k = 0; k < p.M; k++)
            if (k != j) cj += pen(w[j], w[k], p.d);
        c[j] = cj;
        local += cj;
    }
    local = warpSum(local);
    if (lane == 0) {
        cost[walk] = local / 2;
        rng[walk] = s;
    }
}

// Words/conf live in global memory (L1/L2-cached). 2026-11-27, RTX 4090: caching the per-j pen
// deltas (ptWarpKernel) gave nothing, since PT is cache/latency bound; block-per-walk (ptBlockKernel)
// wins for M >= ~1000. Numbers and scripts: benchmarks/throughput/README.md.
__global__ void annealKernel(Params p, int walks, uint64_t* W, int* C, uint64_t* rng, int* cost, long long t0,
                             int steps, int* found, const float* Tw, int* bestArr, uint64_t* bestW) {
    // Tw (parallel tempering, -pt): a fixed temperature per walk instead of the annealing schedule,
    // and the moved word is a uniformly random conflicting one (exact warp-wide pick).
    int walk = (blockIdx.x * blockDim.x + threadIdx.x) >> 5, lane = threadIdx.x & 31;
    if (walk >= walks) return;
    uint64_t* w = W + (size_t)walk * p.M;
    int* c = C + (size_t)walk * p.M;
    uint64_t s = rng[walk];
    int cur = cost[walk];
    int best = bestArr ? bestArr[walk] : 0;  // -pt with -dcore: keep each walk's best code in bestW
    for (int step = 0; step < steps && cur > 0; step++) {
        // lane 0 reads the flag and broadcasts it so the warp never diverges around the shuffles
        if ((step & 1023) == 0 && found && __shfl_sync(~0u, lane == 0 ? *(volatile int*)found : -1, 0) >= 0)
            break;
        int i = 0;
        uint64_t nw = 0;
        float u = 0;
        if (Tw) {
            unsigned r = __shfl_sync(~0u, lane == 0 ? (unsigned)xs(s) : 0u, 0);
            unsigned long long key = ~0ull;
            for (int j = lane; j < p.M; j += 32)
                if (c[j] > 0) {
                    unsigned long long k =
                        (unsigned long long)((r ^ (unsigned)j * 0x9E3779B9u) * 0x85EBCA6Bu) << 32 | j;
                    key = k < key ? k : key;
                }
            for (int o = 16; o; o >>= 1) {
                unsigned long long other = __shfl_xor_sync(~0u, key, o);
                key = other < key ? other : key;
            }
            if (lane == 0) {
                i = key == ~0ull ? 0 : (int)(key & 0xFFFFFFFFu);
                nw = propose(w[i], s, p.n, p.w);
                u = urand(s);
            }
        } else if (lane == 0) {
            i = pickWord(c, p.M, s);
            nw = propose(w[i], s, p.n, p.w);
            u = urand(s);
        }
        i = __shfl_sync(~0u, i, 0);
        nw = __shfl_sync(~0u, nw, 0);
        u = __shfl_sync(~0u, u, 0);
        uint64_t old = w[i];
        int delta = 0;
        for (int j = lane; j < p.M; j += 32)
            if (j != i) delta += pen(nw, w[j], p.d) - pen(old, w[j], p.d);
        delta = warpSum(delta);
        if (delta <= 0 || u < __expf(-delta / (Tw ? Tw[walk] : temp(p, t0 + step)))) {
            for (int j = lane; j < p.M; j += 32)
                if (j != i) c[j] += pen(nw, w[j], p.d) - pen(old, w[j], p.d);
            if (lane == 0) {
                w[i] = nw;
                c[i] += delta;
            }
            cur += delta;
            __syncwarp();
            if (bestArr && cur < best) {
                best = cur;
                if (bestW)
                    for (int j = lane; j < p.M; j += 32) bestW[(size_t)walk * p.M + j] = w[j];
                __syncwarp();
            }
        }
    }
    if (lane == 0) {
        if (bestArr) bestArr[walk] = best;
        rng[walk] = s;
        cost[walk] = cur;
        if (cur == 0 && found) atomicCAS(found, -1, walk);
    }
}

// Penalty change of word y when x loses bit fa and gains bit fb (d0 = dist(x, y)). A swap moves a
// distance by -2, 0 or +2, so only y with d0 <= d (d even) can change; the result is -1, 0 or +1.
__device__ inline int swapDp(uint64_t y, int d0, uint64_t fa, uint64_t fb, int d) {
    int d1 = d0 + ((y & fa) ? 1 : -1) + ((y & fb) ? -1 : 1);
    return (d1 < d ? (d - d1) >> 1 : 0) - (d0 < d ? (d - d0) >> 1 : 0);
}

// -pt, warp per walk (same trajectory as annealKernel with Tw): one fused pass over the words computes
// the delta and remembers in registers which words' penalty changes (bit `it` of chg for j = it*32 +
// lane, sign in neg), so an accepted move only touches those c[j]. Needs M <= 4096.
__global__ void ptWarpKernel(Params p, int walks, uint64_t* W, int* C, uint64_t* rng, int* cost, int steps,
                             int* found, const float* Tw, int* bestArr, uint64_t* bestW) {
    int walk = (blockIdx.x * blockDim.x + threadIdx.x) >> 5, lane = threadIdx.x & 31;
    if (walk >= walks) return;
    uint64_t* w = W + (size_t)walk * p.M;
    int* c = C + (size_t)walk * p.M;
    uint64_t s = rng[walk];
    int cur = cost[walk];
    int best = bestArr ? bestArr[walk] : 0;
    const float T = Tw[walk];
    for (int step = 0; step < steps && cur > 0; step++) {
        if ((step & 1023) == 0 && found && __shfl_sync(~0u, lane == 0 ? *(volatile int*)found : -1, 0) >= 0)
            break;
        unsigned r = __shfl_sync(~0u, lane == 0 ? (unsigned)xs(s) : 0u, 0);
        unsigned long long key = ~0ull;
        for (int j = lane; j < p.M; j += 32)
            if (c[j] > 0) {
                unsigned long long k =
                    (unsigned long long)((r ^ (unsigned)j * 0x9E3779B9u) * 0x85EBCA6Bu) << 32 | j;
                key = k < key ? k : key;
            }
        for (int o = 16; o; o >>= 1) {
            unsigned long long other = __shfl_xor_sync(~0u, key, o);
            key = other < key ? other : key;
        }
        int i = 0;
        uint64_t nw = 0;
        float u = 0;
        if (lane == 0) {
            i = key == ~0ull ? 0 : (int)(key & 0xFFFFFFFFu);
            nw = propose(w[i], s, p.n, p.w);
            u = urand(s);
        }
        i = __shfl_sync(~0u, i, 0);
        nw = __shfl_sync(~0u, nw, 0);
        u = __shfl_sync(~0u, u, 0);
        uint64_t old = w[i], fa = old & ~nw, fb = nw & ~old;
        uint64_t chg0 = 0, chg1 = 0, neg0 = 0, neg1 = 0;
        int delta = 0;
        // branchless: dp is 0 by itself for d0 > d; only j == i needs masking
        int it = 0, j = lane;
        for (; it < 64 && j < p.M; it++, j += 32) {
            uint64_t y = w[j];
            int dp = j == i ? 0 : swapDp(y, popc(old ^ y), fa, fb, p.d);
            delta += dp;
            chg0 |= (uint64_t)(dp != 0) << it;
            neg0 |= (uint64_t)(dp < 0) << it;
        }
        for (; j < p.M; it++, j += 32) {
            uint64_t y = w[j];
            int dp = j == i ? 0 : swapDp(y, popc(old ^ y), fa, fb, p.d);
            delta += dp;
            chg1 |= (uint64_t)(dp != 0) << (it - 64);
            neg1 |= (uint64_t)(dp < 0) << (it - 64);
        }
        delta = warpSum(delta);
        if (delta <= 0 || u < __expf(-delta / T)) {
            for (uint64_t m = chg0; m; m &= m - 1) {
                int it = ctz(m);
                c[it * 32 + lane] += (neg0 >> it & 1) ? -1 : 1;
            }
            for (uint64_t m = chg1; m; m &= m - 1) {
                int it = ctz(m);
                c[(it + 64) * 32 + lane] += (neg1 >> it & 1) ? -1 : 1;
            }
            if (lane == 0) {
                w[i] = nw;
                c[i] += delta;
            }
            cur += delta;
            __syncwarp();
            if (bestArr && cur < best) {
                best = cur;
                if (bestW)
                    for (int j = lane; j < p.M; j += 32) bestW[(size_t)walk * p.M + j] = w[j];
                __syncwarp();
            }
        }
    }
    if (lane == 0) {
        if (bestArr) bestArr[walk] = best;
        rng[walk] = s;
        cost[walk] = cur;
        if (cur == 0 && found) atomicCAS(found, -1, walk);
    }
}

// -pt, block per walk (-ptb threads) with the walk's words and a conflict bitmask (bit j <=> c[j] > 0)
// in shared memory: the pick scans M/32 mask words instead of M conflict counts, the delta pass reads
// shared instead of L2. Same trajectory as annealKernel. Needs M <= 64 * blockDim.x and
// 8*M + 4*ceil(M/32) bytes of shared memory; W is written back at the end of every launch.
__global__ void ptSmemKernel(Params p, int walks, uint64_t* W, int* C, uint64_t* rng, int* cost, int steps,
                             int* found, const float* Tw, int* bestArr, uint64_t* bestW) {
    extern __shared__ uint64_t sw[];       // [M]
    unsigned* cb = (unsigned*)(sw + p.M);  // [NB]
    int walk = blockIdx.x, tid = threadIdx.x, lane = tid & 31;
    uint64_t* w = W + (size_t)walk * p.M;
    int* c = C + (size_t)walk * p.M;
    const int NB = (p.M + 31) >> 5;
    __shared__ uint64_t s, snw;
    __shared__ unsigned long long key;
    __shared__ int stop, si, dsum[2];
    __shared__ unsigned r;
    __shared__ float su;
    for (int j = tid; j < p.M; j += blockDim.x) sw[j] = w[j];
    for (int q = tid; q < NB; q += blockDim.x) cb[q] = 0;
    __syncthreads();
    for (int j = tid; j < p.M; j += blockDim.x)
        if (c[j] > 0) atomicOr(&cb[j >> 5], 1u << (j & 31));
    int cur = cost[walk], best = bestArr ? bestArr[walk] : 0;  // kept identically by every thread
    const float T = Tw[walk];
    if (tid == 0) s = rng[walk];
    __syncthreads();
    for (int step = 0; step < steps && cur > 0; step++) {
        int par = step & 1;
        if (tid == 0) {
            stop = (step & 1023) == 0 && found && *(volatile int*)found >= 0;
            r = (unsigned)xs(s);
            key = ~0ull;
            dsum[par] = 0;
        }
        __syncthreads();
        if (stop) break;
        unsigned long long k = ~0ull;
        for (int q = tid; q < NB; q += blockDim.x)
            for (unsigned m = cb[q]; m; m &= m - 1) {
                int j = q * 32 + __ffs(m) - 1;
                unsigned long long kk =
                    (unsigned long long)((r ^ (unsigned)j * 0x9E3779B9u) * 0x85EBCA6Bu) << 32 | j;
                k = kk < k ? kk : k;
            }
        for (int o = 16; o; o >>= 1) {
            unsigned long long other = __shfl_xor_sync(~0u, k, o);
            k = other < k ? other : k;
        }
        if (lane == 0 && k != ~0ull) atomicMin(&key, k);
        __syncthreads();
        if (tid == 0) {
            si = key == ~0ull ? 0 : (int)(key & 0xFFFFFFFFu);
            snw = propose(sw[si], s, p.n, p.w);
            su = urand(s);
        }
        __syncthreads();
        int i = si;
        uint64_t nw = snw, old = sw[i], fa = old & ~nw, fb = nw & ~old;
        float u = su;
        uint64_t chg = 0, neg = 0;
        int delta = 0;
        for (int it = 0, j = tid; j < p.M; it++, j += blockDim.x) {
            uint64_t y = sw[j];
            int dp = j == i ? 0 : swapDp(y, popc(old ^ y), fa, fb, p.d);
            delta += dp;
            chg |= (uint64_t)(dp != 0) << it;
            neg |= (uint64_t)(dp < 0) << it;
        }
        delta = warpSum(delta);
        if (lane == 0 && delta) atomicAdd(&dsum[par], delta);
        __syncthreads();
        delta = dsum[par];
        if (delta <= 0 || u < __expf(-delta / T)) {
            for (uint64_t m = chg; m; m &= m - 1) {
                int it = ctz(m), j = it * blockDim.x + tid, dd = (neg >> it & 1) ? -1 : 1;
                int v = c[j] + dd;
                c[j] = v;
                if ((v > 0) != (v - dd > 0)) {
                    if (v > 0)
                        atomicOr(&cb[j >> 5], 1u << (j & 31));
                    else
                        atomicAnd(&cb[j >> 5], ~(1u << (j & 31)));
                }
            }
            if (tid == 0) {
                sw[i] = nw;
                int v = c[i] + delta;
                c[i] = v;
                if ((v > 0) != (v - delta > 0)) {
                    if (v > 0)
                        atomicOr(&cb[i >> 5], 1u << (i & 31));
                    else
                        atomicAnd(&cb[i >> 5], ~(1u << (i & 31)));
                }
            }
            cur += delta;
            if (bestArr && cur < best) {
                best = cur;
                __syncthreads();
                if (bestW)
                    for (int j = tid; j < p.M; j += blockDim.x) bestW[(size_t)walk * p.M + j] = sw[j];
            }
        }
    }
    __syncthreads();
    for (int j = tid; j < p.M; j += blockDim.x) w[j] = sw[j];
    if (tid == 0) {
        if (bestArr) bestArr[walk] = best;
        rng[walk] = s;
        cost[walk] = cur;
        if (cur == 0 && found) atomicCAS(found, -1, walk);
    }
}

// -pt, block of 128 threads per walk, same fused pass and same trajectory (thread 0 owns the RNG).
// Needs M <= 4096 (32 words per thread, one bit each in chg/neg).
__global__ void ptBlockKernel(Params p, int walks, uint64_t* W, int* C, uint64_t* rng, int* cost, int steps,
                              int* found, const float* Tw, int* bestArr, uint64_t* bestW) {
    int walk = blockIdx.x, tid = threadIdx.x, lane = tid & 31;
    uint64_t* w = W + (size_t)walk * p.M;
    int* c = C + (size_t)walk * p.M;
    __shared__ uint64_t s, snw;
    __shared__ unsigned long long key;
    __shared__ int stop, si, dsum[2];
    __shared__ unsigned r;
    __shared__ float su;
    int cur = cost[walk], best = bestArr ? bestArr[walk] : 0;  // kept identically by every thread
    const float T = Tw[walk];
    if (tid == 0) s = rng[walk];
    for (int step = 0; step < steps && cur > 0; step++) {
        int par = step & 1;
        if (tid == 0) {
            stop = (step & 1023) == 0 && found && *(volatile int*)found >= 0;
            r = (unsigned)xs(s);
            key = ~0ull;
            dsum[par] = 0;
        }
        __syncthreads();
        if (stop) break;
        unsigned long long k = ~0ull;
        for (int j = tid; j < p.M; j += blockDim.x)
            if (c[j] > 0) {
                unsigned long long kk =
                    (unsigned long long)((r ^ (unsigned)j * 0x9E3779B9u) * 0x85EBCA6Bu) << 32 | j;
                k = kk < k ? kk : k;
            }
        for (int o = 16; o; o >>= 1) {
            unsigned long long other = __shfl_xor_sync(~0u, k, o);
            k = other < k ? other : k;
        }
        if (lane == 0 && k != ~0ull) atomicMin(&key, k);
        __syncthreads();
        if (tid == 0) {
            si = key == ~0ull ? 0 : (int)(key & 0xFFFFFFFFu);
            snw = propose(w[si], s, p.n, p.w);
            su = urand(s);
        }
        __syncthreads();
        int i = si;
        uint64_t nw = snw, old = w[i], fa = old & ~nw, fb = nw & ~old;
        float u = su;
        uint64_t chg = 0, neg = 0;
        int delta = 0;
        for (int it = 0, j = tid; j < p.M; it++, j += blockDim.x) {
            uint64_t y = w[j];
            int dp = j == i ? 0 : swapDp(y, popc(old ^ y), fa, fb, p.d);
            delta += dp;
            chg |= (uint64_t)(dp != 0) << it;
            neg |= (uint64_t)(dp < 0) << it;
        }
        delta = warpSum(delta);
        if (lane == 0 && delta) atomicAdd(&dsum[par], delta);
        __syncthreads();
        delta = dsum[par];
        if (delta <= 0 || u < __expf(-delta / T)) {
            for (uint64_t m = chg; m; m &= m - 1) {
                int it = ctz(m);
                c[it * blockDim.x + tid] += (neg >> it & 1) ? -1 : 1;
            }
            if (tid == 0) {
                w[i] = nw;
                c[i] += delta;
            }
            cur += delta;
            if (bestArr && cur < best) {
                best = cur;
                __syncthreads();
                if (bestW)
                    for (int j = tid; j < p.M; j += blockDim.x) bestW[(size_t)walk * p.M + j] = w[j];
            }
        }
    }
    __syncthreads();
    if (tid == 0) {
        if (bestArr) bestArr[walk] = best;
        rng[walk] = s;
        cost[walk] = cur;
        if (cur == 0 && found) atomicCAS(found, -1, walk);
    }
}

// ---------------------------------------------------------------------------------------------
// Bit-swap tabu search (Rosin, arXiv 2603.00174): each step pick a conflicting pair (x, y), scan
// all w*(n-w) swaps of both words, take the best non-tabu one (aspiration if it beats the walk's
// best), forbid touching the two swapped bits of that word for rand(5..15) steps, restart after
// `restart` steps without improvement.
// GPU: one block per walk. Only words at distance <= d from the moved word can change penalty
// (a swap moves a distance by at most 2), so the block first builds that "near" list in shared
// memory, then threads split the swaps and argmin is a single 64-bit atomicMin on
// (delta, random tie-break, move id). Near lists hold a few hundred words, so shared memory keeps
// only -nearcap entries per list (the rest spill to global) instead of M, and the swap scan uses bit
// slices of the list (popcounts over 32 entries at a time). Both are exact: 2026-11-27 they took
// tabu from 2.7 to 18 M steps/s at M=3731 (benchmarks/throughput/README.md).
// ponytail: tabu is per (word, bit), slightly stricter than Rosin's exact reverse-move rule.
struct Walks {
    uint64_t* W;
    int* C;
    int* tabu;
    uint64_t* rng;
    int* cost;
    int* best;
    long long* lastImp;
    const uint64_t* seedW;
    int seedK;        // optional starting code (e.g. the current record)
    int* omega;       // -weight: per-word conflict weights, else nullptr
    uint64_t* bestW;  // -dcore: each walk's lowest-cost code so far, else nullptr
    // tabu near lists: the first nearCap entries of each list live in shared memory, the rest (rare)
    // in these per-walk global arrays [walks][2][M] (nullptr when nearCap == M)
    int nearCap;
    int slice;  // tabu: bit-sliced move scan (exact; -noslice turns it off)
    uint64_t* gNearW;
    unsigned short* gNearI;
    unsigned char* gNearD;
};

// (Re)start a walk. Without a seed code: M random words. With one: its first K words, then each
// remaining word is the least-penalty of blockDim.x random candidates (Echols' seeding, done in
// parallel); different walks get different fills.
__device__ void blockRestart(const Params& p, const Walks& st, uint64_t* w, int* c, int* tb, int* om,
                             uint64_t& s, int* curOut) {
    __shared__ int sum;
    __shared__ unsigned long long bestKey;
    __shared__ uint64_t cand[128];  // Echols-style fill uses 128 candidates whatever -tb is
    if (st.seedK == 0) {
        if (threadIdx.x == 0)
            for (int j = 0; j < p.M; j++) w[j] = randWord(s, p.n, p.w);
    } else {
        uint64_t ls = seedFor(s, threadIdx.x);
        for (int j = threadIdx.x; j < st.seedK; j += blockDim.x) w[j] = st.seedW[j];
        __syncthreads();
        for (int j = st.seedK; j < p.M; j++) {
            if (threadIdx.x == 0) bestKey = ~0ull;
            __syncthreads();
            if (threadIdx.x < 128) {
                uint64_t x = randWord(ls, p.n, p.w);
                cand[threadIdx.x] = x;
                unsigned long long pj = 0;
                for (int k = 0; k < j; k++) pj += pen(x, w[k], p.d);
                atomicMin(&bestKey, pj << 32 | (xs(ls) & 0xFFFFFF00ull) | threadIdx.x);
            }
            __syncthreads();
            if (threadIdx.x == 0) w[j] = cand[bestKey & 127];
            __syncthreads();
        }
        __syncthreads();
        if (threadIdx.x == 0) xs(s);  // next restart gets a different fill
    }
    if (threadIdx.x == 0) sum = 0;
    __syncthreads();
    int local = 0;
    for (int j = threadIdx.x; j < p.M; j += blockDim.x) {
        int cj = 0;
        for (int k = 0; k < p.M; k++)
            if (k != j) cj += pen(w[j], w[k], p.d);
        c[j] = cj;
        local += cj;
    }
    if (tb)  // nullptr for -pt, which has no tabu memory
        for (int j = threadIdx.x; j < p.M * p.n; j += blockDim.x) tb[j] = 0;
    if (om)
        for (int j = threadIdx.x; j < p.M; j += blockDim.x) om[j] = 1;
    atomicAdd(&sum, local);
    __syncthreads();
    if (threadIdx.x == 0) *curOut = sum / 2;
    __syncthreads();
}

__global__ void tabuInit(Params p, Walks st, uint64_t seed) {
    int walk = blockIdx.x;
    __shared__ uint64_t s;
    __shared__ int cur;
    if (threadIdx.x == 0) s = seedFor(seed, walk);
    __syncthreads();
    blockRestart(p, st, st.W + (size_t)walk * p.M, st.C + (size_t)walk * p.M,
                 st.tabu ? st.tabu + (size_t)walk * p.M * p.n : nullptr,
                 st.omega ? st.omega + (size_t)walk * p.M : nullptr, s, &cur);
    if (threadIdx.x == 0) {
        st.rng[walk] = s;
        st.cost[walk] = st.best[walk] = cur;
        st.lastImp[walk] = 0;
    }
    if (st.bestW)
        for (int j = threadIdx.x; j < p.M; j += blockDim.x)
            st.bestW[(size_t)walk * p.M + j] = st.W[(size_t)walk * p.M + j];
}

// -pt with -dcore: restart the walks with mask[walk] != 0 from st.seedW (the backbone), and forget
// their best so the elite rotates (the PT kernel has no restart mechanism of its own).
__global__ void reseedKernel(Params p, Walks st, const int* mask) {
    int walk = blockIdx.x;
    if (!mask[walk]) return;
    __shared__ uint64_t s;
    __shared__ int cur;
    if (threadIdx.x == 0) s = st.rng[walk];
    __syncthreads();
    blockRestart(p, st, st.W + (size_t)walk * p.M, st.C + (size_t)walk * p.M,
                 st.tabu ? st.tabu + (size_t)walk * p.M * p.n : nullptr,
                 st.omega ? st.omega + (size_t)walk * p.M : nullptr, s, &cur);
    if (threadIdx.x == 0) {
        st.rng[walk] = s;
        st.cost[walk] = st.best[walk] = cur;
    }
    if (st.bestW)
        for (int j = threadIdx.x; j < p.M; j += blockDim.x)
            st.bestW[(size_t)walk * p.M + j] = st.W[(size_t)walk * p.M + j];
}

// Collect words at distance <= d from x (excluding index self) into the near list: entry k goes to
// shared memory (nw, ni, nd) if k < cap, else to the global overflow (gw, gi, gd) at the same index.
__device__ void buildNear(const Params& p, const uint64_t* w, int self, uint64_t x, uint64_t* nw,
                          unsigned short* ni, unsigned char* nd, int cap, uint64_t* gw, unsigned short* gi,
                          unsigned char* gd, int* cnt) {
    for (int j = threadIdx.x; j < p.M; j += blockDim.x) {
        int dist = popc(x ^ w[j]);
        if (j != self && dist <= p.d) {
            int k = atomicAdd(cnt, 1);
            if (k < cap) {
                nw[k] = w[j];
                ni[k] = j;
                nd[k] = (unsigned char)dist;
            } else {
                gw[k] = w[j];
                gi[k] = j;
                gd[k] = (unsigned char)dist;
            }
        }
    }
}

__device__ inline int penD(int dist, int d) { return dist < d ? (d - dist) >> 1 : 0; }

__global__ void tabuKernel(Params p, int walks, Walks st, long long t0, int steps, int restart, int* found) {
    int walk = blockIdx.x, tid = threadIdx.x;
    uint64_t* w = st.W + (size_t)walk * p.M;
    int* c = st.C + (size_t)walk * p.M;
    int* tb = st.tabu + (size_t)walk * p.M * p.n;
    // -weight (NuMVC/SWCC-style breakout): moves are ranked by sum dpen * (om[x] + om[y]); whenever
    // the chosen move does not lower that weighted cost, every conflicting word's weight grows by 1,
    // and all weights decay (x0.3) once their mean exceeds 10. Found / aspiration use the real cost.
    // Status 2026-10-19: worse than plain tabu on the recover-10-words tests (bestEver 7-15 vs 1-9)
    // and on A(16,4,4)=140; bumping on nearly every forced tabu move inflates weights too fast.
    // ponytail: om[y] is gathered from global memory in the move scan; stage it in shared if it shows.
    int* om = st.omega ? st.omega + (size_t)walk * p.M : nullptr;
    __shared__ int bump, ox[2], dsum, forget, improved;
    uint64_t* bw = st.bestW ? st.bestW + (size_t)walk * p.M : nullptr;
    __shared__ unsigned long long sumW;
    extern __shared__ unsigned char smem[];
    const int NC = st.nearCap;
    uint64_t* nearW = (uint64_t*)smem;                          // [2][NC]
    unsigned short* nearI = (unsigned short*)(nearW + 2 * NC);  // [2][NC]
    unsigned char* nearD = (unsigned char*)(nearI + 2 * NC);    // [2][NC]
    // bit slices of the near lists (st.slice): H[(sel * n + b) * NQ + q] bit l <=> entry 32q + l has
    // bit b set; LT[sel * NQ + q] bit l <=> that entry is at distance < d
    const int NQ = (NC + 31) >> 5;
    unsigned* H = (unsigned*)(smem + ((22 * (size_t)NC + 3) & ~(size_t)3));  // [2][n][NQ]
    unsigned* LT = H + 2 * p.n * NQ;                                         // [2][NQ]
    const int lane = tid & 31;
    // overflow entries k >= NC of list sel: g*[sel * M + k]
    uint64_t* gW = st.gNearW ? st.gNearW + (size_t)walk * 2 * p.M : nullptr;
    unsigned short* gI = st.gNearI ? st.gNearI + (size_t)walk * 2 * p.M : nullptr;
    unsigned char* gD = st.gNearD ? st.gNearD + (size_t)walk * 2 * p.M : nullptr;
#define NEAR_W(sel, e) ((e) < NC ? nearW[(sel) * NC + (e)] : gW[(sel) * p.M + (e)])
#define NEAR_I(sel, e) ((e) < NC ? nearI[(sel) * NC + (e)] : gI[(sel) * p.M + (e)])
#define NEAR_D(sel, e) ((e) < NC ? nearD[(sel) * NC + (e)] : gD[(sel) * p.M + (e)])
    __shared__ uint64_t s, key;
    __shared__ int cur, best, stop, doRestart, who[2], nNear[2], ones[2][64], zeros[2][64];
    __shared__ uint64_t word[2];
    __shared__ unsigned r;
    __shared__ long long lastImp;
    if (tid == 0) {
        s = st.rng[walk];
        cur = st.cost[walk];
        best = st.best[walk];
        lastImp = st.lastImp[walk];
        bump = 0;
        sumW = 0;
        improved = 0;
    }
    __syncthreads();
    if (om)
        for (int j = tid; j < p.M; j += blockDim.x) atomicAdd(&sumW, (unsigned long long)om[j]);
    __syncthreads();
    const int S = p.w * (p.n - p.w);
    for (int step = 0; step < steps; step++) {
        long long t = t0 + step;
        if (improved) {  // snapshot the new best code (w is stable here: only written at step end)
            if (bw)
                for (int j = tid; j < p.M; j += blockDim.x) bw[j] = w[j];
            __syncthreads();
            if (tid == 0) improved = 0;
            __syncthreads();
        }
        if (tid == 0) {
            stop = cur == 0 || ((step & 255) == 0 && found && *(volatile int*)found >= 0);
            doRestart = !stop && t - lastImp > restart;
            nNear[0] = nNear[1] = 0;
            key = ~0ull;
            dsum = 0;
            forget = om && sumW > 10ull * p.M;  // decided by one thread: sumW changes during the step
            r = (unsigned)xs(s);
        }
        __syncthreads();
        if (stop) break;
        if (doRestart) {
            blockRestart(p, st, w, c, tb, om, s, &cur);
            if (tid == 0) {
                lastImp = t;
                if (cur < best) {
                    best = cur;
                    improved = 1;
                }
                sumW = p.M;
                bump = 0;
            }
            __syncthreads();
            continue;
        }
        if (forget) {
            __syncthreads();
            if (tid == 0) sumW = 0;
            __syncthreads();
            for (int j = tid; j < p.M; j += blockDim.x) {
                om[j] = max(1, om[j] * 3 / 10);
                atomicAdd(&sumW, (unsigned long long)om[j]);
            }
            __syncthreads();
        }
        // x = a uniformly random conflicting word (exact, unlike pickWord's sampling: with few
        // conflicts, sampling mostly picks clean words and the forced tabu move damages them)
        for (int j = tid; j < p.M; j += blockDim.x)
            if (c[j] > 0) {
                if (bump) {
                    om[j]++;
                    atomicAdd(&sumW, 1ull);
                }
                atomicMin((unsigned long long*)&key,
                          (unsigned long long)((r ^ (unsigned)j * 0x9E3779B9u) * 0x85EBCA6Bu) << 32 | j);
            }
        __syncthreads();
        if (tid == 0) {
            who[0] = (int)(key & 0xFFFFFFFFu);
            word[0] = w[who[0]];
            key = ~0ull;
            bump = 0;
            r = (unsigned)xs(s);
        }
        __syncthreads();
        buildNear(p, w, who[0], word[0], nearW, nearI, nearD, NC, gW, gI, gD, &nNear[0]);
        __syncthreads();
        if (tid == 0) {  // partner: a random word in conflict with x, if any
            int k = 0, pick = -1;
            unsigned partnerSeed = found ? 0 : (unsigned)xs(s);
            unsigned bestRank = 0;
            for (int e = 0; e < nNear[0]; e++) {
                if (NEAR_D(0, e) >= p.d) continue;
                int candidate = NEAR_I(0, e);
                // The near list is written in atomic order. Rank by codeword index when replaying.
                if (found) {
                    if (xs(s) % ++k == 0) pick = candidate;
                } else {
                    unsigned rank = (partnerSeed ^ (unsigned)candidate * 0x9E3779B9u) * 0x85EBCA6Bu;
                    if (pick < 0 || rank < bestRank) {
                        pick = candidate;
                        bestRank = rank;
                    }
                }
            }
            who[1] = pick;
            if (pick >= 0) word[1] = w[pick];
        }
        __syncthreads();
        int nsel = who[1] >= 0 ? 2 : 1;
        if (nsel == 2)
            buildNear(p, w, who[1], word[1], nearW + NC, nearI + NC, nearD + NC, NC, gW ? gW + p.M : nullptr,
                      gI ? gI + p.M : nullptr, gD ? gD + p.M : nullptr, &nNear[1]);
        if (tid < nsel) {
            int a = 0, b = 0;
            for (int bit = 0; bit < p.n; bit++)
                if (word[tid] >> bit & 1)
                    ones[tid][a++] = bit;
                else
                    zeros[tid][b++] = bit;
            if (om) ox[tid] = om[who[tid]];
        }
        __syncthreads();
        // Bit-sliced scan. Every near entry has d0 <= d (d even), so swapping bits p (1 -> 0) and
        // q (0 -> 1) of x changes its penalty by +1 iff y_p = 0, y_q = 1, by -1 iff y_p = 1, y_q = 0
        // and d0 < d, else 0: delta = popc(~H_p & H_q) - popc(H_p & ~H_q & LT), the same value as the
        // per-entry loop below, in ceil(near/32) words. Lists that spilled past NC keep the loop.
        const bool sl = st.slice && !om;
        if (sl) {
            for (int sel = 0; sel < nsel; sel++) {
                const int ns = nNear[sel];
                if (ns > NC) continue;
                for (int q = tid >> 5; q < (ns + 31) >> 5; q += blockDim.x >> 5) {
                    int e = q * 32 + lane;
                    uint64_t y = e < ns ? nearW[sel * NC + e] : 0;
                    unsigned lt = __ballot_sync(~0u, e < ns && nearD[sel * NC + e] < p.d);
                    if (lane == 0) LT[sel * NQ + q] = lt;
                    for (int b = 0; b < p.n; b++) {
                        unsigned hb = __ballot_sync(~0u, (y >> b) & 1);
                        if (lane == (b & 31)) H[(sel * p.n + b) * NQ + q] = hb;
                    }
                }
            }
            __syncthreads();
        }
        for (int m = tid; m < nsel * S; m += blockDim.x) {
            int sel = m / S, k = m % S;
            int pb = ones[sel][k / (p.n - p.w)], qb = zeros[sel][k % (p.n - p.w)];
            int delta = 0, wdelta = 0;
            if (sl && nNear[sel] <= NC) {
                const unsigned* Hp = H + (sel * p.n + pb) * NQ;
                const unsigned* Hq = H + (sel * p.n + qb) * NQ;
                const unsigned* L = LT + sel * NQ;
                for (int q = 0, nq = (nNear[sel] + 31) >> 5; q < nq; q++)
                    delta += __popc(~Hp[q] & Hq[q]) - __popc(Hp[q] & ~Hq[q] & L[q]);
            } else {
                // shared part, then the (rare) global spill: two loops keep the hot one branch-free
                const uint64_t* nw = nearW + sel * NC;
                const unsigned char* nd = nearD + sel * NC;
                const unsigned short* ni = nearI + sel * NC;
                const int ne = nNear[sel], ns = min(ne, NC);
                for (int e = 0; e < ns; e++) {
                    int d0 = nd[e];
                    int d1 = d0 + ((nw[e] >> pb & 1) ? 1 : -1) + ((nw[e] >> qb & 1) ? -1 : 1);
                    int dp = penD(d1, p.d) - penD(d0, p.d);
                    delta += dp;
                    if (om && dp) wdelta += dp * (ox[sel] + om[ni[e]]);
                }
                for (int e = NC; e < ne; e++) {
                    uint64_t y = gW[sel * p.M + e];
                    int d0 = gD[sel * p.M + e];
                    int d1 = d0 + ((y >> pb & 1) ? 1 : -1) + ((y >> qb & 1) ? -1 : 1);
                    int dp = penD(d1, p.d) - penD(d0, p.d);
                    delta += dp;
                    if (om && dp) wdelta += dp * (ox[sel] + om[gI[sel * p.M + e]]);
                }
            }
            const int* tw = tb + (size_t)who[sel] * p.n;
            bool tabu = tw[pb] > t || tw[qb] > t;
            if (tabu && cur + delta >= best) continue;
            int rank = om ? max(-(1 << 20) + 1, min(wdelta, (1 << 23) - (1 << 20) - 1)) : delta;
            unsigned h = (r ^ (unsigned)m * 0x9E3779B9u) * 0x85EBCA6Bu;
            atomicMin((unsigned long long*)&key,
                      (unsigned long long)(rank + (1 << 20)) << 40 | (unsigned long long)(h >> 16) << 24 | m);
        }
        __syncthreads();
        unsigned long long chosen = key;
        __syncthreads();                // All threads read key before the next step can reset it.
        if (chosen == ~0ull) continue;  // every move tabu
        int m = chosen & 0xFFFFFF, rank = (int)(chosen >> 40) - (1 << 20);
        int sel = m / S, k = m % S;
        int pb = ones[sel][k / (p.n - p.w)], qb = zeros[sel][k % (p.n - p.w)];
        for (int e = tid; e < nNear[sel]; e += blockDim.x) {
            uint64_t y = NEAR_W(sel, e);
            int d0 = NEAR_D(sel, e);
            int d1 = d0 + ((y >> pb & 1) ? 1 : -1) + ((y >> qb & 1) ? -1 : 1);
            int dp = penD(d1, p.d) - penD(d0, p.d);
            c[NEAR_I(sel, e)] += dp;
            if (dp) atomicAdd(&dsum, dp);
        }
        __syncthreads();
        if (tid == 0) {
            int i = who[sel], delta = dsum;  // real (unweighted) change of the chosen move
            if (om && rank >= 0) bump = 1;
            w[i] = word[sel] ^ (1ull << pb) ^ (1ull << qb);
            c[i] += delta;
            int ten = 5 + xs(s) % 11;
            tb[(size_t)i * p.n + pb] = tb[(size_t)i * p.n + qb] = (int)(t + ten);
            cur += delta;
            if (cur < best) {
                best = cur;
                lastImp = t;
                improved = 1;
            }
        }
        __syncthreads();
    }
    if (improved && bw)
        for (int j = tid; j < p.M; j += blockDim.x) bw[j] = w[j];
    if (tid == 0) {
        st.rng[walk] = s;
        st.cost[walk] = cur;
        st.best[walk] = best;
        st.lastImp[walk] = lastImp;
        if (cur == 0 && found) atomicCAS(found, -1, walk);
    }
}
#undef NEAR_W
#undef NEAR_I
#undef NEAR_D

// ---------------------------------------------------------------------------------------------
// Maximality scan (-scan): enumerate all C(n,w) weight-w words and collect the ones at distance
// >= d from every word of a given code. Any such word extends the code for free. Thread i starts
// at the (i*chunk)-th combination in numeric (= colex) order, unranked with the combinatorial
// number system, then steps with Gosper's hack. The code can be cached in shared memory.
__device__ uint64_t unrank(unsigned long long r, int n, int w, const unsigned long long* C) {
    uint64_t x = 0;  // C[a*65+b] = binom(a, b), saturated
    for (int k = w; k >= 1; k--) {
        int c = k - 1;
        while (c + 1 < n && C[(c + 1) * 65 + k] <= r) c++;
        x |= 1ull << c;
        r -= C[c * 65 + k];
    }
    return x;
}

template <bool CacheCode>
__global__ void scanKernel(int n, int w, int d, const uint64_t* code, int M, unsigned long long total,
                           unsigned long long chunk, const unsigned long long* C, uint64_t* out,
                           unsigned long long* nOut, unsigned cap, unsigned long long offset) {
    extern __shared__ uint64_t sc[];
    if constexpr (CacheCode) {
        for (int j = threadIdx.x; j < M; j += blockDim.x) sc[j] = code[j];
        __syncthreads();
        code = sc;
    }
    unsigned long long start = offset + (blockIdx.x * (unsigned long long)blockDim.x + threadIdx.x) * chunk;
    if (start >= total) return;
    uint64_t x = unrank(start, n, w, C);
    int last = 0;  // code word that rejected the previous x: consecutive x differ in a few bits, so
                   // it usually rejects this one too (only reorders the test, same accepted set)
    for (unsigned long long k = 0; k < chunk && start + k < total; k++) {
        bool ok = M == 0 || popc(x ^ code[last]) >= d;
        for (int j = 0; j < M && ok; j++)
            if (popc(x ^ code[j]) < d) {
                ok = false;
                last = j;
            }
        if (ok) {
            unsigned long long slot = atomicAdd(nOut, 1ull);
            if (slot < cap) out[slot] = x;
        }
        uint64_t c = x & (0 - x), r = x + c;  // Gosper's hack: next larger word with w bits
        x = (((r ^ x) >> 2) / c) | r;
    }
}

// Conflict profile (-exchange): like scanKernel, but keep every word with at most 2 conflicts in
// the code, together with the indices of the code words it conflicts with (-1 = none).
struct Near2 {
    uint64_t x;
    int c1, c2;
};

__global__ void profileKernel(int n, int w, int d, const uint64_t* code, int M, unsigned long long total,
                              unsigned long long chunk, const unsigned long long* C, Near2* out,
                              unsigned long long* nOut, unsigned cap) {
    extern __shared__ uint64_t sc[];
    for (int j = threadIdx.x; j < M; j += blockDim.x) sc[j] = code[j];
    __syncthreads();
    unsigned long long start = (blockIdx.x * (unsigned long long)blockDim.x + threadIdx.x) * chunk;
    if (start >= total) return;
    uint64_t x = unrank(start, n, w, C);
    for (unsigned long long k = 0; k < chunk && start + k < total; k++) {
        int c1 = -1, c2 = -1, cnt = 0;
        for (int j = 0; j < M && cnt <= 2; j++)
            if (popc(x ^ sc[j]) < d) {
                if (cnt == 0)
                    c1 = j;
                else
                    c2 = j;
                cnt++;
            }
        if (cnt <= 2) {
            unsigned long long slot = atomicAdd(nOut, 1ull);
            if (slot < cap) out[slot] = {x, c1, c2};
        }
        uint64_t c = x & (0 - x), r = x + c;
        x = (((r ^ x) >> 2) / c) | r;
    }
}

// Conflict profile up to K <= KMAX conflicts (-lns): word + indices of the code words it conflicts with.
#define KMAX 6
struct NearK {
    uint64_t x;
    unsigned short c[KMAX];
    int cnt;
};

__global__ void profileKKernel(int n, int w, int d, const uint64_t* code, int M, int K,
                               unsigned long long total, unsigned long long chunk,
                               const unsigned long long* C, NearK* out, unsigned long long* nOut,
                               unsigned cap, unsigned long long offset) {
    extern __shared__ uint64_t sc[];
    for (int j = threadIdx.x; j < M; j += blockDim.x) sc[j] = code[j];
    __syncthreads();
    unsigned long long start = offset + (blockIdx.x * (unsigned long long)blockDim.x + threadIdx.x) * chunk;
    if (start >= total) return;
    uint64_t x = unrank(start, n, w, C);
    for (unsigned long long k = 0; k < chunk && start + k < total; k++) {
        NearK e;
        e.x = x;
        e.cnt = 0;
        for (int j = 0; j < M && e.cnt <= K; j++)
            if (popc(x ^ sc[j]) < d) {
                if (e.cnt < KMAX) e.c[e.cnt] = (unsigned short)j;
                e.cnt++;
            }
        if (e.cnt >= 1 && e.cnt <= K) {
            unsigned long long slot = atomicAdd(nOut, 1ull);
            if (slot < cap) out[slot] = e;
        }
        uint64_t c = x & (0 - x), r = x + c;
        x = (((r ^ x) >> 2) / c) | r;
    }
}

// -lns repair limits, the same as D-core's exact completion (pool <= 2000, 1e7 nodes). Measured
// 2026-11-27: LNS pools average 8-47 words and no tested budget (2e5..1e7) was ever exhausted, so
// the budget does not change time to success; see benchmarks/throughput/README.md.
static const size_t kLnsPoolCap = 2000;
static const long long kLnsBudget = 10000000;

// Maximum clique with greedy-colouring bounds and bitsets (Tomita & Seki's MCQ), for the dense
// compatibility graphs of difference-core pools (hundreds of words, cliques of ~100).
struct ColorClique {
    int n, W;
    std::vector<uint64_t> adj;  // n rows of W words
    std::vector<int> best, cur;
    long long budget;
    std::chrono::steady_clock::time_point deadline;
    bool expired() const { return gStop || std::chrono::steady_clock::now() >= deadline; }
    ColorClique(const std::vector<uint64_t>& pool, int d, long long b,
                std::chrono::steady_clock::time_point end = std::chrono::steady_clock::time_point::max())
        : n((int)pool.size()), W((n + 63) / 64), budget(b), deadline(end) {
        adj.assign((size_t)n * W, 0);
        for (int i = 0; i < n; i++) {
            if (expired()) return;
            for (int j = 0; j < n; j++)
                if (i != j && popc(pool[i] ^ pool[j]) >= d) adj[(size_t)i * W + j / 64] |= 1ull << (j % 64);
        }
        std::vector<uint64_t> P(W, 0);
        for (int i = 0; i < n; i++) P[i / 64] |= 1ull << (i % 64);
        expand(P);
    }
    void expand(std::vector<uint64_t> P) {
        if (--budget < 0 || expired()) return;
        std::vector<int> order, color;  // greedy colouring of P: color[i] bounds cliques among order[0..i]
        std::vector<uint64_t> Q = P;
        for (int k = 1;; k++) {
            if (expired()) return;
            std::vector<uint64_t> Qk = Q;
            bool any = false;
            for (int b = 0; b < W; b++)
                while (Qk[b]) {
                    int v = b * 64 + ctz(Qk[b]);
                    any = true;
                    Qk[b] &= Qk[b] - 1;
                    Q[v / 64] &= ~(1ull << (v % 64));
                    for (int c = 0; c < W; c++) Qk[c] &= ~adj[(size_t)v * W + c];
                    order.push_back(v);
                    color.push_back(k);
                }
            if (!any) break;
        }
        for (int i = (int)order.size() - 1; i >= 0; i--) {
            if ((int)cur.size() + color[i] <= (int)best.size() || budget < 0 || expired()) return;
            int v = order[i];
            cur.push_back(v);
            std::vector<uint64_t> NP(W);
            bool empty = true;
            for (int c = 0; c < W; c++) {
                NP[c] = P[c] & adj[(size_t)v * W + c];
                empty &= !NP[c];
            }
            if (empty) {
                if (cur.size() > best.size()) best = cur;
            } else
                expand(NP);
            cur.pop_back();
            P[v / 64] &= ~(1ull << (v % 64));
        }
    }
};

// -mwis: maximum independent set of the pool's conflict graph (= maximum clique of its compatibility
// graph) by iterated local search with (1,2)-swaps, after Andrade, Resende & Werneck (J. Heuristics
// 2012), the local search inside KaMIS and CHILS. Unlike ColorClique it proves nothing, but it scales
// to pools of tens of thousands of words. Stops at `target` words, after `secs`, or on gStop.
struct MisResult {
    std::vector<int> best;
    long long iters = 0;
    double buildSecs = 0;
    bool built = false;
};
static MisResult misILS(const std::vector<uint64_t>& pool, int d, int target, double secs, uint64_t seed,
                        size_t edgeCap, long long iterationLimit = -1) {
    using clk = std::chrono::steady_clock;
    auto t0 = clk::now();
    auto el = [&] { return std::chrono::duration<double>(clk::now() - t0).count(); };
    MisResult R;
    int N = (int)pool.size();
    std::vector<std::vector<int>> adj(N);  // conflict lists: dist < d
    size_t edges = 0;
    for (int i = 0; i < N && !gStop; i++) {
        for (int j = i + 1; j < N; j++)
            if (popc(pool[i] ^ pool[j]) < d) {
                adj[i].push_back(j);
                adj[j].push_back(i);
            }
        edges += adj[i].size();
        if (edges > edgeCap) return R;
    }
    if (gStop) return R;
    R.built = true;
    R.buildSecs = el();
    auto ok = [&](int u, int v) { return popc(pool[u] ^ pool[v]) >= d; };
    std::vector<char> inS(N, 0), locked(N, 0);
    std::vector<int> tight(N, 0), sol, sPos(N, -1), fre, fPos(N, -1);
    uint64_t s = seed | 1;
    auto rnd = [&](int m) { return (int)(xs(s) % (uint64_t)m); };
    auto fAdd = [&](int v) { fPos[v] = (int)fre.size(), fre.push_back(v); };
    auto fDel = [&](int v) {
        int b = fre.back();
        fre[fPos[v]] = b, fPos[b] = fPos[v], fre.pop_back(), fPos[v] = -1;
    };
    std::vector<int> log;  // +v+1 inserted, -(v+1) removed, since the last perturbation
    auto ins = [&](int v) {
        if (fPos[v] >= 0) fDel(v);
        inS[v] = 1, sPos[v] = (int)sol.size(), sol.push_back(v);
        for (int u : adj[v]) {
            if (tight[u]++ == 0 && fPos[u] >= 0) fDel(u);
        }
        log.push_back(v + 1);
    };
    auto del = [&](int v) {
        int b = sol.back();
        sol[sPos[v]] = b, sPos[b] = sPos[v], sol.pop_back(), sPos[v] = -1, inS[v] = 0;
        for (int u : adj[v])
            if (--tight[u] == 0 && !inS[u]) fAdd(u);
        if (tight[v] == 0) fAdd(v);
        log.push_back(-(v + 1));
    };
    for (int v = 0; v < N; v++) fAdd(v);
    // greedy start: low conflict degree first
    std::vector<int> ord(N);
    for (int i = 0; i < N; i++) ord[i] = i;
    std::sort(ord.begin(), ord.end(), [&](int a, int b) { return adj[a].size() < adj[b].size(); });
    for (int v : ord)
        if (!inS[v] && tight[v] == 0) ins(v);
    std::vector<int> L;
    // local search to a (1,2)-swap optimum; locked (just forced-in) words are not swapped out
    auto localSearch = [&]() {
        for (bool imp = true; imp && !gStop;) {
            imp = false;
            while (!fre.empty()) ins(fre[rnd((int)fre.size())]);
            for (int k = 0, m = (int)sol.size(), off = m ? rnd(m) : 0; k < m && !imp; k++) {
                int x = sol[(off + k) % m];
                if (locked[x]) continue;
                L.clear();
                for (int u : adj[x])
                    if (tight[u] == 1) L.push_back(u);
                for (size_t a = 0; a < L.size() && !imp; a++)
                    for (size_t b = a + 1; b < L.size(); b++)
                        if (ok(L[a], L[b])) {
                            del(x), ins(L[a]), ins(L[b]);
                            imp = true;
                            break;
                        }
            }
        }
    };
    localSearch();
    R.best = sol;
    while ((int)R.best.size() < target && !gStop &&
           (iterationLimit >= 0 ? R.iters < iterationLimit : el() < secs)) {
        R.iters++;
        int before = (int)sol.size();
        log.clear();
        int k = 1;  // force in 1 word, sometimes more (prob 1/2^i for i+1)
        while (k < 4 && rnd(2 * before + 1) == 0) k++;
        std::vector<int> forced;
        for (int t = 0; t < k && (int)sol.size() < N; t++) {
            int v;
            do v = rnd(N);
            while (inS[v]);
            for (int u : adj[v])
                if (inS[u]) del(u);
            ins(v);
            locked[v] = 1, forced.push_back(v);
        }
        localSearch();
        for (int v : forced) locked[v] = 0;
        int now = (int)sol.size();
        if (now > (int)R.best.size()) R.best = sol;
        int dl = before - now, db = (int)R.best.size() - now;
        if (dl > 0 && rnd(1 + dl * db) != 0) {  // usually undo a worse result
            std::vector<int> lg;
            lg.swap(log);
            for (int i = (int)lg.size() - 1; i >= 0; i--) lg[i] > 0 ? del(lg[i] - 1) : ins(-lg[i] - 1);
        }
    }
    for (size_t a = 0; a < R.best.size(); a++)  // cheap self-check: the result must be independent
        for (size_t b = a + 1; b < R.best.size(); b++)
            if (!ok(R.best[a], R.best[b])) {
                fprintf(stderr, "misILS: internal error, words %d and %d conflict\n", R.best[a], R.best[b]);
                std::abort();
            }
    return R;
}

// ---------------------------------------------------------------------------------------------
// GPU clique heuristic for difference-core pools: choose k of the N pool words with no conflicts.
// One block per walk keeps the chosen set S (k pool indices), membership bits, and cc[i] = #words
// of S that pool word i conflicts with. A step swaps a conflicting u in S for the v outside S with
// the best delta cc[v] - conf(u,v) - cc[u] (tabu: a removed word may not return for 10..19 steps,
// unless it beats the walk's best), then updates every cc[i] from the bit rows of u and v.
struct PoolWalks {
    int* S;
    uint64_t* in;
    int* cc;
    int* tabu;
    int* cost;
    int* best;
    uint64_t* rng;
};

__device__ inline bool confBit(const uint64_t* conf, int W, int i, int j) {
    return conf[(size_t)i * W + j / 64] >> (j % 64) & 1;
}

__global__ void poolInit(int N, int W, int k, const uint64_t* conf, PoolWalks pw, uint64_t seed) {
    int walk = blockIdx.x;
    int* S = pw.S + (size_t)walk * k;
    uint64_t* in = pw.in + (size_t)walk * W;
    int* cc = pw.cc + (size_t)walk * N;
    int* tb = pw.tabu + (size_t)walk * N;
    __shared__ int sum;
    for (int b = threadIdx.x; b < W; b += blockDim.x) in[b] = 0;
    for (int i = threadIdx.x; i < N; i += blockDim.x) tb[i] = 0;
    __syncthreads();
    if (threadIdx.x == 0) {  // randomized greedy: take compatible words first, then fill
        uint64_t s = seedFor(seed, walk);
        int m = 0;
        for (int tries = 0; m < k && tries < 20 * N; tries++) {
            int i = xs(s) % N;
            if (in[i / 64] >> (i % 64) & 1) continue;
            bool ok = true;
            for (int b = 0; b < W && ok; b++) ok = !(conf[(size_t)i * W + b] & in[b]);
            if (ok) {
                in[i / 64] |= 1ull << (i % 64);
                S[m++] = i;
            }
        }
        while (m < k) {
            int i = xs(s) % N;
            if (!(in[i / 64] >> (i % 64) & 1)) {
                in[i / 64] |= 1ull << (i % 64);
                S[m++] = i;
            }
        }
        pw.rng[walk] = s;
        sum = 0;
    }
    __syncthreads();
    int local = 0;
    for (int i = threadIdx.x; i < N; i += blockDim.x) {
        int c = 0;
        for (int b = 0; b < W; b++) c += popc(conf[(size_t)i * W + b] & in[b]);
        cc[i] = c;
        if (in[i / 64] >> (i % 64) & 1) local += c;
    }
    atomicAdd(&sum, local);
    __syncthreads();
    if (threadIdx.x == 0) pw.cost[walk] = pw.best[walk] = sum / 2;
}

__global__ void poolStep(int N, int W, int k, const uint64_t* conf, PoolWalks pw, long long t0, int steps,
                         int* found) {
    int walk = blockIdx.x, tid = threadIdx.x;
    int* S = pw.S + (size_t)walk * k;
    uint64_t* in = pw.in + (size_t)walk * W;
    int* cc = pw.cc + (size_t)walk * N;
    int* tb = pw.tabu + (size_t)walk * N;
    __shared__ unsigned long long key;
    __shared__ int cur, best, stop, pos, u;
    __shared__ unsigned r;
    __shared__ uint64_t s;
    if (tid == 0) {
        cur = pw.cost[walk];
        best = pw.best[walk];
        s = pw.rng[walk];
    }
    __syncthreads();
    for (int step = 0; step < steps; step++) {
        long long t = t0 + step;
        if (tid == 0) {
            stop = cur == 0 || ((step & 63) == 0 && found && *(volatile int*)found >= 0);
            key = ~0ull;
            r = (unsigned)xs(s);
        }
        __syncthreads();
        if (stop) break;
        for (int q = tid; q < k; q += blockDim.x)  // u = random conflicting member of S
            if (cc[S[q]] > 0)
                atomicMin(&key,
                          (unsigned long long)((r ^ (unsigned)q * 0x9E3779B9u) * 0x85EBCA6Bu) << 32 | q);
        __syncthreads();
        if (tid == 0) {
            pos = key == ~0ull ? 0 : (int)(key & 0xFFFFFFFFu);
            u = S[pos];
            key = ~0ull;
            r = (unsigned)xs(s);
        }
        __syncthreads();
        for (int v = tid; v < N; v += blockDim.x) {
            if (in[v / 64] >> (v % 64) & 1) continue;
            int delta = cc[v] - (int)confBit(conf, W, u, v) - cc[u];
            if (tb[v] > t && cur + delta >= best) continue;
            unsigned h = (r ^ (unsigned)v * 0x9E3779B9u) * 0x85EBCA6Bu;
            atomicMin(&key, (unsigned long long)(delta + (1 << 20)) << 40 |
                                (unsigned long long)(h >> 16) << 24 | v);
        }
        __syncthreads();
        unsigned long long chosen = key;
        __syncthreads();  // all have read key before thread 0 resets it at the top of the next step
        if (chosen == ~0ull) continue;
        int v = (int)(chosen & 0xFFFFFF), delta = (int)(chosen >> 40) - (1 << 20);
        for (int i = tid; i < N; i += blockDim.x)
            cc[i] += (int)confBit(conf, W, i, v) - (int)confBit(conf, W, i, u);
        __syncthreads();
        if (tid == 0) {
            S[pos] = v;
            in[u / 64] &= ~(1ull << (u % 64));
            in[v / 64] |= 1ull << (v % 64);
            tb[u] = (int)(t + 10 + xs(s) % 10);
            cur += delta;
            if (cur < best) best = cur;
        }
        __syncthreads();
    }
    if (tid == 0) {
        pw.cost[walk] = cur;
        pw.best[walk] = best;
        pw.rng[walk] = s;
        if (cur == 0 && found) atomicCAS(found, -1, walk);
    }
}

// Run the pool heuristic on `walks` blocks for up to `secs`; on success `sel` holds k pool indices.
static bool gpuPoolClique(const std::vector<uint64_t>& pool, int d, int k, double secs, int walks,
                          uint64_t seed, std::vector<int>& sel, int& bestCost, long long moveLimit = -1) {
    int N = (int)pool.size(), W = (N + 63) / 64;
    bestCost = -1;
    if (k <= 0 || k > N) return false;
    std::vector<uint64_t> conf((size_t)N * W, 0);
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++)
            if (i != j && popc(pool[i] ^ pool[j]) < d) conf[(size_t)i * W + j / 64] |= 1ull << (j % 64);
    uint64_t* dConf;
    int* dFound;
    PoolWalks pw;
    CK(cudaMalloc(&dConf, 8 * conf.size()));
    CK(cudaMalloc(&pw.S, sizeof(int) * walks * k));
    CK(cudaMalloc(&pw.in, 8ull * walks * W));
    CK(cudaMalloc(&pw.cc, sizeof(int) * walks * N));
    CK(cudaMalloc(&pw.tabu, sizeof(int) * walks * N));
    CK(cudaMalloc(&pw.cost, sizeof(int) * walks));
    CK(cudaMalloc(&pw.best, sizeof(int) * walks));
    CK(cudaMalloc(&pw.rng, 8 * walks));
    CK(cudaMalloc(&dFound, 4));
    CK(cudaMemcpy(dConf, conf.data(), 8 * conf.size(), cudaMemcpyHostToDevice));
    CK(cudaMemset(dFound, 0xff, 4));
    poolInit<<<walks, 128>>>(N, W, k, dConf, pw, seed);
    CK(cudaGetLastError());
    auto t0 = std::chrono::steady_clock::now();
    int f = -1;
    std::vector<int> hb(walks);
    for (long long moves = 0; f < 0 && !gStop;) {
        constexpr int batch = 5000;
        int steps = moveLimit >= 0 ? static_cast<int>(std::min<long long>(batch, moveLimit - moves)) : batch;
        poolStep<<<walks, 128>>>(N, W, k, dConf, pw, moves, steps, moveLimit >= 0 ? nullptr : dFound);
        CK(cudaGetLastError());
        moves += steps;
        if (moveLimit >= 0) {
            CK(cudaMemcpy(hb.data(), pw.cost, sizeof(int) * walks, cudaMemcpyDeviceToHost));
            auto winner = std::find(hb.begin(), hb.end(), 0);
            if (winner != hb.end()) f = static_cast<int>(winner - hb.begin());
            if (moves >= moveLimit) break;
        } else {
            CK(cudaMemcpy(&f, dFound, sizeof(int), cudaMemcpyDeviceToHost));
            if (std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count() > secs) break;
        }
    }
    CK(cudaMemcpy(hb.data(), pw.best, sizeof(int) * walks, cudaMemcpyDeviceToHost));
    bestCost = *std::min_element(hb.begin(), hb.end());
    if (f >= 0) {
        sel.resize(k);
        CK(cudaMemcpy(sel.data(), pw.S + (size_t)f * k, sizeof(int) * k, cudaMemcpyDeviceToHost));
    }
    cudaFree(dConf);
    cudaFree(pw.S);
    cudaFree(pw.in);
    cudaFree(pw.cc);
    cudaFree(pw.tabu);
    cudaFree(pw.cost);
    cudaFree(pw.best);
    cudaFree(pw.rng);
    cudaFree(dFound);
    return f >= 0;
}

// Same algorithm, one walk, sequential: the CPU baseline.
static long long cpuAnneal(const Params& p, uint64_t seed, std::vector<uint64_t>& w) {
    uint64_t s = seedFor(seed, 0);
    w.resize(p.M);
    std::vector<int> c(p.M, 0);
    for (auto& x : w) x = randWord(s, p.n, p.w);
    int cur = 0;
    for (int j = 0; j < p.M; j++) {
        for (int k = 0; k < p.M; k++)
            if (k != j) c[j] += pen(w[j], w[k], p.d);
        cur += c[j];
    }
    cur /= 2;
    long long t = 0;
    for (; t < p.iters && cur > 0; t++) {
        int i = pickWord(c.data(), p.M, s);
        uint64_t nw = propose(w[i], s, p.n, p.w), old = w[i];
        float u = urand(s);
        int delta = 0;
        for (int j = 0; j < p.M; j++)
            if (j != i) delta += pen(nw, w[j], p.d) - pen(old, w[j], p.d);
        if (delta <= 0 || u < expf(-delta / temp(p, t))) {
            for (int j = 0; j < p.M; j++)
                if (j != i) c[j] += pen(nw, w[j], p.d) - pen(old, w[j], p.d);
            w[i] = nw;
            c[i] += delta;
            cur += delta;
        }
    }
    return cur == 0 ? t : -1;
}

static bool verify(const Params& p, const std::vector<uint64_t>& w) {
    for (auto x : w)
        if (popc(x) != p.w || (x & ~mask(p.n))) return false;
    for (size_t i = 0; i < w.size(); i++)
        for (size_t j = i + 1; j < w.size(); j++)
            if (popc(w[i] ^ w[j]) < p.d) return false;
    return true;
}

// Read a code. Brouwer's files are 0/1 strings (char k = bit k) or "$BASE=16" + hex words;
// cwsa's own output is a "#" header + lines of 1-positions. Returns empty if not a valid code.
static std::vector<uint64_t> readCode(const char* path, const Params& p) {
    try {
        return readCodeFile(path, p.n, p.d, p.w);
    } catch (const std::exception& error) {
        fprintf(stderr, "%s: %s\n", path, error.what());
        return {};
    }
}

struct CoreResult {  // one difference-core round, solved on a host thread
    std::vector<uint64_t> B, pool;
    std::vector<int> clique;
    std::chrono::steady_clock::time_point finishedAt;
    bool exact = false;
    bool mis = false;  // -mwis: solved by misILS (a heuristic), not ColorClique
    long long misIters = 0;
    double misBuild = 0;
    double t = 0, theta = 0;
    int ne = 0, c0 = 0, c1 = 0;
    long long nodes = -1;  // ColorClique nodes used, printed with -clique-budget
};

enum class PoolScan { complete, spaceLimit, poolLimit, timeLimit };

static const char* poolScanStatus(PoolScan status) {
    switch (status) {
        case PoolScan::complete:
            return "complete";
        case PoolScan::spaceLimit:
            return "search space exceeds scan limit";
        case PoolScan::poolLimit:
            return "candidate count exceeds pool limit";
        case PoolScan::timeLimit:
            return "scan interrupted by time limit or stop request";
    }
    return "unknown";
}

// All weight-w words at distance >= d from every word of `code` (GPU scan of all C(n,w) words).
// A failed or interrupted scan leaves no pool for the completion solver.
static PoolScan gpuFreeWords(const Params& p, const std::vector<uint64_t>& code, unsigned cap,
                             std::vector<uint64_t>& freeW, SearchClock::time_point deadline) {
    freeW.clear();
    auto stopped = [&] { return gStop || SearchClock::now() >= deadline; };
    if (stopped()) return PoolScan::timeLimit;
    static std::vector<unsigned long long> Cb;
    if (Cb.empty()) {
        Cb.assign(65 * 65, 0);
        for (int a = 0; a <= 64; a++) {
            Cb[a * 65] = 1;
            for (int b = 1; b <= a; b++) {
                unsigned long long s2 = Cb[(a - 1) * 65 + b - 1] + Cb[(a - 1) * 65 + b];
                Cb[a * 65 + b] = s2 < Cb[(a - 1) * 65 + b] ? ~0ull : s2;
            }
        }
    }
    unsigned long long total = Cb[p.n * 65 + p.w];
    if (total > 2e11) return PoolScan::spaceLimit;
    if (code.empty() && total > cap) return PoolScan::poolLimit;
    const int threads = 256, blocks = 4096;
    constexpr unsigned long long lanes = (unsigned long long)threads * blocks;
    int maxSmem;
    CK(cudaDeviceGetAttribute(&maxSmem, cudaDevAttrMaxSharedMemoryPerBlockOptin, 0));
    size_t codeBytes = code.size() * sizeof(uint64_t);
    bool cacheCode = codeBytes <= (size_t)std::min(maxSmem, 96 * 1024);
    uint64_t *dCode, *dOut;
    unsigned long long* dC;
    unsigned long long* dN;
    CK(cudaMalloc(&dCode, 8 * code.size() + 8));
    CK(cudaMalloc(&dOut, 8ull * cap));
    CK(cudaMalloc(&dC, 8 * Cb.size()));
    CK(cudaMalloc(&dN, sizeof(*dN)));
    if (!code.empty()) CK(cudaMemcpy(dCode, code.data(), 8 * code.size(), cudaMemcpyHostToDevice));
    CK(cudaMemcpy(dC, Cb.data(), 8 * Cb.size(), cudaMemcpyHostToDevice));
    CK(cudaMemset(dN, 0, sizeof(*dN)));
    unsigned long long n = 0;
    unsigned long long chunk = cacheCode ? (total + lanes - 1) / lanes : 4;
    if (cacheCode && codeBytes > 0) {
        CK(cudaFuncSetAttribute(scanKernel<true>, cudaFuncAttributeMaxDynamicSharedMemorySize,
                                (int)codeBytes));
    }
    if (!cacheCode)
        printf("pool enum: %zu backbone words in global memory, scanning in batches\n", code.size());
    for (unsigned long long offset = 0; offset < total && n <= cap && !stopped(); offset += lanes * chunk) {
        if (cacheCode) {
            scanKernel<true><<<blocks, threads, codeBytes>>>(p.n, p.w, p.d, dCode, (int)code.size(), total,
                                                             chunk, dC, dOut, dN, cap, offset);
        } else {
            scanKernel<false><<<blocks, threads>>>(p.n, p.w, p.d, dCode, (int)code.size(), total, chunk, dC,
                                                   dOut, dN, cap, offset);
        }
        CK(cudaGetLastError());
        CK(cudaMemcpy(&n, dN, sizeof(n), cudaMemcpyDeviceToHost));
    }
    PoolScan status = stopped() ? PoolScan::timeLimit : n > cap ? PoolScan::poolLimit : PoolScan::complete;
    if (status == PoolScan::complete) {
        freeW.resize(n);
        if (!freeW.empty()) CK(cudaMemcpy(freeW.data(), dOut, 8 * freeW.size(), cudaMemcpyDeviceToHost));
        std::sort(freeW.begin(), freeW.end());  // the D-core pool in a fixed order, not the atomics' order
    }
    cudaFree(dCode);
    cudaFree(dOut);
    cudaFree(dC);
    cudaFree(dN);
    return status;
}

struct SearchOptions {
    Params params{};
    WorkBudget work;
    int walks = 4096;
    int restart = 1000000;
    uint64_t seed = 1;
    bool cpu = false, tabu = false, scan = false, exchange = false, weight = false;
    int lnsK = 0;
    int ptk = -1, ptb = -1, tb = 256, nearCap = 512;  // ptk and ptb depend on M by default
    bool check = false, slice = true, dquick = true;
    double dperiod = 0, dtheta = 0.9, dgpu = 3, mwis = 0;
    int mwisCap = 60000;
    long long cliqueBudget = 0;  // 0: the default 1e7 nodes, without printing nodes per round
    bool pt = false, noreseed = false, adaptiveCore = false, dcoreOverlap = false;
    bool dcoreReseedOnly = false, dcoreSingle = false;  // ablations of completion and consensus
    bool dcoreSingleMatched = false;                    // -dcore-single with the consensus backbone's size
    float ptMin = 0.1f, ptMax = 1.5f;
    const char* out = "code.txt";
    const char* init = nullptr;
    double limit = 1e30;
    long long checkpointIters = 0;
    double checkpointSeconds = 0;
    int keep = 1 << 30;
    const char* eliteOut = nullptr;
    bool complete = false;
    int randRepair = 0;  // -rand-repair r0: no-walk baseline, random removal + D-core completion
};

struct SearchTimer {
    SearchClock::time_point start = SearchClock::now();

    double operator()() const { return std::chrono::duration<double>(SearchClock::now() - start).count(); }

    SearchClock::time_point deadline(double seconds, bool deterministic) const {
        if (deterministic) return SearchClock::time_point::max();
        return start + std::chrono::duration_cast<SearchClock::duration>(
                           std::chrono::duration<double>(std::min(seconds, 1e9)));
    }
};

static void reportCheckpoints(const SearchOptions& options, long long completed, double elapsed,
                              bool exhausted = false) {
    if (options.checkpointIters)
        printf("CHECKPOINT work_done=%lld search_seconds=%.9f exhausted=%d\n", completed, elapsed, exhausted);
}

static bool parseSearchOptions(int argc, char** argv, SearchOptions& options) {
    if (argc < 5) {
        fprintf(stderr,
                "usage: %s n d w M [-walks W] [-iters I] [-T0 t] [-T1 t] [-tabu] [-restart R] [-seed s] "
                "[-cpu] [-o file]\n  (full option list in the comment at the top of cwsa.cu)\n",
                argv[0]);
        return false;
    }
    auto& p = options.params;
    p = {atoi(argv[1]), atoi(argv[2]), atoi(argv[3]), atoi(argv[4]), 10000000LL, 1.0f, 0.05f};
    bool timeOption = false, workOption = false, itersOption = false, checkpointOption = false;
    for (int a = 5; a < argc; a++) {
        const char* valued[] = {"-walks",
                                "-iters",
                                "-T0",
                                "-T1",
                                "-seed",
                                "-dcore",
                                "-dtheta",
                                "-dgpu",
                                "-ptk",
                                "-ptb",
                                "-tb",
                                "-mwis",
                                "-mwiscap",
                                "-nearcap",
                                "-lns",
                                "-rand-repair",
                                "-restart",
                                "-o",
                                "-init",
                                "-time",
                                "-keep",
                                "-threads",
                                "-elite",
                                "-dcore-iters",
                                "-pool-iters",
                                "-mis-iters",
                                "-checkpoint-iters",
                                "-checkpoint-seconds"};
        int needed = !strcmp(argv[a], "-pt") ? 2 : 0;
        for (const char* option : valued)
            if (!strcmp(argv[a], option)) needed = 1;
        if (a + needed >= argc) {
            fprintf(stderr, "missing value for %s\n", argv[a]);
            return false;
        }
        if (!strcmp(argv[a], "-walks"))
            options.walks = atoi(argv[++a]);
        else if (!strcmp(argv[a], "-iters")) {
            p.iters = parseWorkCount(argv[++a]);
            itersOption = true;
        } else if (!strcmp(argv[a], "-checkpoint-iters")) {
            options.checkpointIters = parseWorkCount(argv[++a]);
            checkpointOption = true;
        } else if (!strcmp(argv[a], "-checkpoint-seconds")) {
            options.checkpointSeconds = atof(argv[++a]);
            checkpointOption = true;
        } else if (!strcmp(argv[a], "-T0"))
            p.T0 = atof(argv[++a]);
        else if (!strcmp(argv[a], "-T1"))
            p.T1 = atof(argv[++a]);
        else if (!strcmp(argv[a], "-seed"))
            options.seed = strtoull(argv[++a], 0, 10);
        else if (!strcmp(argv[a], "-cpu"))
            options.cpu = true;
        else if (!strcmp(argv[a], "-tabu"))
            options.tabu = true;
        else if (!strcmp(argv[a], "-dcore")) {
            options.tabu = true;
            options.dperiod = atof(argv[++a]);
        } else if (!strcmp(argv[a], "-deterministic"))
            options.work.deterministic = true;
        else if (!strcmp(argv[a], "-dcore-iters")) {
            options.work.coreEvery = parseWorkCount(argv[++a]);
            options.tabu = workOption = true;
            if (options.work.coreEvery < 1) {
                fprintf(stderr, "need -dcore-iters >= 1\n");
                return false;
            }
        } else if (!strcmp(argv[a], "-pool-iters")) {
            options.work.poolMoves = parseWorkCount(argv[++a]);
            workOption = true;
        } else if (!strcmp(argv[a], "-mis-iters")) {
            options.work.misIterations = parseWorkCount(argv[++a]);
            workOption = true;
        } else if (!strcmp(argv[a], "-dtheta"))
            options.dtheta = atof(argv[++a]);
        else if (!strcmp(argv[a], "-dgpu"))
            options.dgpu = atof(argv[++a]);
        else if (!strcmp(argv[a], "-ptk"))
            options.ptk = atoi(argv[++a]);
        else if (!strcmp(argv[a], "-ptb"))
            options.ptb = atoi(argv[++a]);
        else if (!strcmp(argv[a], "-tb"))
            options.tb = atoi(argv[++a]);
        else if (!strcmp(argv[a], "-mwis"))
            options.mwis = atof(argv[++a]);
        else if (!strcmp(argv[a], "-mwiscap"))
            options.mwisCap = atoi(argv[++a]);
        else if (!strcmp(argv[a], "-noquick"))
            options.dquick = false;
        else if (!strcmp(argv[a], "-noslice"))
            options.slice = false;
        else if (!strcmp(argv[a], "-nearcap"))
            options.nearCap = atoi(argv[++a]);
        else if (!strcmp(argv[a], "-check"))
            options.check = true;
        else if (!strcmp(argv[a], "-noreseed"))
            options.noreseed = true;
        else if (!strcmp(argv[a], "-dcore-overlap"))
            options.dcoreOverlap = true;
        else if (!strcmp(argv[a], "-clique-budget"))
            options.cliqueBudget = parseWorkCount(argv[++a]);
        else if (!strcmp(argv[a], "-dcore-reseed-only"))
            options.dcoreReseedOnly = true;
        else if (!strcmp(argv[a], "-dcore-single"))
            options.dcoreSingle = true;
        else if (!strcmp(argv[a], "-dcore-single-matched"))
            options.dcoreSingle = options.dcoreSingleMatched = true;
        else if (!strcmp(argv[a], "-dcore-adaptive"))
            options.adaptiveCore = true;
        else if (!strcmp(argv[a], "-pt")) {
            options.pt = true;
            options.ptMin = atof(argv[++a]);
            options.ptMax = atof(argv[++a]);
        } else if (!strcmp(argv[a], "-weight"))
            options.tabu = options.weight = true;
        else if (!strcmp(argv[a], "-scan"))
            options.scan = true;
        else if (!strcmp(argv[a], "-exchange"))
            options.scan = options.exchange = true;
        else if (!strcmp(argv[a], "-lns")) {
            options.scan = true;
            options.lnsK = std::min(KMAX, atoi(argv[++a]));
        } else if (!strcmp(argv[a], "-rand-repair"))
            options.randRepair = atoi(argv[++a]);
        else if (!strcmp(argv[a], "-restart"))
            options.restart = (int)atof(argv[++a]);
        else if (!strcmp(argv[a], "-o"))
            options.out = argv[++a];
        else if (!strcmp(argv[a], "-init"))
            options.init = argv[++a];
        else if (!strcmp(argv[a], "-time")) {
            options.limit = atof(argv[++a]);
            timeOption = true;
        } else if (!strcmp(argv[a], "-complete"))
            options.complete = true;
        else if (!strcmp(argv[a], "-elite"))
            options.eliteOut = argv[++a];
        else if (!strcmp(argv[a], "-keep"))
            options.keep = atoi(argv[++a]);
        else {
            fprintf(stderr, "unknown option %s\n", argv[a]);
            return false;
        }
    }
    if (options.pt) options.tabu = false;  // -pt -dcore: PT walks with the difference core on top
    if (options.work.deterministic && (timeOption || options.dperiod != 0)) {
        fprintf(stderr, "-deterministic uses -iters and -dcore-iters instead of -time and -dcore\n");
        return false;
    }
    if (options.randRepair && (options.randRepair < 1 || options.work.deterministic || !timeOption ||
                               options.complete || options.scan || !options.init)) {
        fprintf(stderr, "-rand-repair needs r0 >= 1, -init, -time, and no -deterministic/-complete/-scan\n");
        return false;
    }
    if (options.cliqueBudget < 0) {
        fprintf(stderr, "-clique-budget needs a positive node count\n");
        return false;
    }
    if ((options.dcoreReseedOnly || options.dcoreSingle) &&
        (options.adaptiveCore || options.noreseed || (options.dcoreReseedOnly && options.dcoreSingle))) {
        fprintf(stderr,
                "-dcore-reseed-only and -dcore-single are separate ablations; they exclude each other, "
                "-dcore-adaptive and -noreseed\n");
        return false;
    }
    if (options.dcoreOverlap && !options.work.deterministic) {
        fprintf(stderr, "-dcore-overlap needs -deterministic (timed D-core rounds already overlap)\n");
        return false;
    }
    if (checkpointOption) {
        // Tabu timestamps and LNS stamps are stored as signed 32-bit integers.
        p.iters = INT32_MAX - 32;
        if (!options.work.deterministic || itersOption || timeOption || options.cpu || options.complete ||
            (options.scan && !options.lnsK) || (!options.pt && !options.tabu && !options.lnsK) ||
            options.checkpointIters <= 0 || options.checkpointIters >= p.iters ||
            !(options.checkpointSeconds > 0) || !std::isfinite(options.checkpointSeconds)) {
            fprintf(stderr,
                    "dual checkpoints need -deterministic, positive -checkpoint-iters and "
                    "-checkpoint-seconds, and GPU walks or LNS without -iters/-time\n");
            return false;
        }
    }
    if ((workOption && !options.work.deterministic) || options.work.poolMoves < 0 ||
        options.work.poolMoves > INT32_MAX - 32 || options.work.misIterations < 0 || p.iters < 0 ||
        (options.work.deterministic && p.iters == 0)) {
        fprintf(stderr, "iteration budget options need -deterministic and valid iteration counts\n");
        return false;
    }
    bool usesTabuMoves = options.tabu && !options.cpu && !options.scan && !options.complete;
    if (options.work.deterministic && (usesTabuMoves || options.lnsK) && p.iters > INT32_MAX - 32) {
        fprintf(stderr, "tabu or LNS iteration count exceeds the supported range\n");
        return false;
    }
    // PT kernel by M (RTX 4090, 2048 walks, benchmarks/throughput/README.md): warp per walk while the
    // resident walks' words fit in L2, else a block per walk; all variants follow the same search.
    if (options.ptk < 0) options.ptk = options.pt && p.M >= 1024 ? 2 : 0;
    if (options.ptb < 0) options.ptb = p.M < 2048 ? 128 : 256;
    if (options.ptk < 0 || options.ptk > 3 || (options.ptk && !options.pt) ||
        (options.ptk == 1 && p.M > 4096) ||
        (options.ptk >= 2 &&
         (options.ptb < 32 || options.ptb > 1024 || options.ptb % 32 || p.M > 64 * options.ptb)) ||
        options.tb < 128 || options.tb > 1024 || options.tb % 32 || options.nearCap < 1) {
        fprintf(stderr,
                "need -ptk 0..3 with -pt; -ptk 1: M<=4096; -ptk 2/3: -ptb multiple of 32 in 32..1024, "
                "M<=64*ptb; -tb multiple of 32 in 128..1024; -nearcap >= 1\n");
        return false;
    }
    if (p.n < 2 || p.n > 64 || p.w < 1 || p.w >= p.n || p.d < 2 || (p.d & 1) || p.M < 2) {
        fprintf(stderr, "need 2<=n<=64, 1<=w<n, even d>=2, M>=2\n");
        return false;
    }
    if (!options.complete && !options.scan && !options.cpu && options.walks < 1) {
        fprintf(stderr, "need -walks >= 1\n");
        return false;
    }
    return true;
}

static int runCompletion(const SearchOptions& options, const SearchTimer& secs) {
    const Params& p = options.params;
    const auto& work = options.work;
    long long poolMoves = work.deterministic ? work.poolMoves : -1;
    long long misIterations = work.deterministic ? work.misIterations : -1;
    std::vector<uint64_t> code;
    // -complete: complete the -init code (a backbone, e.g. the words most lineages agree on) to M
    // words directly: enumerate the pool of words compatible with all of it on the GPU, then pick
    // M - |B| pairwise compatible pool words (GPU pool heuristic, then exact clique on the host for
    // pools <= 2000; MIS local search for larger pools). Prints which part completed the code.
    if (!options.init) {
        fprintf(stderr, "-complete needs -init backbone\n");
        return 2;
    }
    std::vector<uint64_t> backbone = readCode(options.init, p);
    if (backbone.empty() || !verify(Params{p.n, p.d, p.w, (int)backbone.size(), 0, 0, 0}, backbone)) {
        fprintf(stderr, "-complete: backbone missing or not a legal code\n");
        return 2;
    }
    int need = p.M - (int)backbone.size();
    std::vector<uint64_t> pool;
    auto deadline = secs.deadline(options.limit, work.deterministic);
    PoolScan scan = need <= 0 ? PoolScan::complete : gpuFreeWords(p, backbone, 1u << 22, pool, deadline);
    bool enumOk = scan == PoolScan::complete;
    printf("complete: backbone %zu, need %d, pool %zu, %.2fs\n", backbone.size(), need, pool.size(), secs());
    if (!enumOk) printf("complete: pool enumeration unavailable: %s\n", poolScanStatus(scan));
    fflush(stdout);
    std::vector<int> selected;
    const char* completionMethod = nullptr;
    int got = 0;
    if (need <= 0) {
        completionMethod = "backbone";
    } else if (enumOk && pool.size() <= 2000) {
        // a third of the time each: GPU pool heuristic, exact clique, then MIS local search when the
        // clique search ran out of budget (A(55,10,8) backbone 2392: clique stopped at 38 of 41).
        int gbest = -1;
        auto cqDeadline = secs.deadline(2 * options.limit / 3, work.deterministic);
        if (gpuPoolClique(pool, p.d, need, std::max(1.0, std::min(options.limit / 3, options.limit - secs())),
                          512, options.seed, selected, gbest, poolMoves)) {
            completionMethod = "gpu";
            got = need;
        } else {
            ColorClique cq(pool, p.d, 100000000, cqDeadline);
            got = (int)cq.best.size();
            bool exact = cq.budget >= 0 && !cq.expired();
            printf("complete: GPU pool search best cost %d; exact clique %d of %d (%s)\n", gbest, got, need,
                   exact ? "exact" : "budget hit, lower bound");
            if (got >= need) {
                selected.assign(cq.best.begin(), cq.best.begin() + need);
                completionMethod = "clique";
            } else if (!exact && (work.deterministic || options.limit - secs() > 1)) {
                // half of what is left, so the release rounds below still get time
                MisResult m = misILS(pool, p.d, need, (options.limit - secs()) / 2, options.seed, 200000000,
                                     misIterations);
                printf("complete: mwis %d of %d after %lld ILS iterations (graph build %.2fs)\n",
                       (int)m.best.size(), need, m.iters, m.buildSecs);
                got = std::max(got, (int)m.best.size());
                if ((int)m.best.size() >= need) {
                    selected.assign(m.best.begin(), m.best.begin() + need);
                    completionMethod = "mwis";
                }
            }
        }
    } else if (enumOk && (int)pool.size() <= options.mwisCap) {
        MisResult m = misILS(pool, p.d, need, std::max(0.0, (options.limit - secs()) / 2), options.seed,
                             200000000, misIterations);
        got = (int)m.best.size();
        printf("complete: mwis %d of %d after %lld ILS iterations (graph build %.2fs)\n", got, need, m.iters,
               m.buildSecs);
        if (got >= need) {
            selected.assign(m.best.begin(), m.best.begin() + need);
            completionMethod = "mwis";
        }
    } else if (enumOk) {
        printf("complete: pool too large (cap %d)\n", options.mwisCap);
    }
    // release rounds: when the pool cannot complete the backbone, free the R backbone words nearest
    // to a random pool word as well (a local destroy around the contested region) and complete
    // again with MIS local search, until time runs out.
    long long rounds = 0;
    int bestReleaseDeficit = need - got;
    std::vector<uint64_t> completionBackbone = backbone;
    if (!completionMethod && need > 0 && enumOk && !pool.empty()) {
        std::mt19937_64 rng(options.seed ^ 0x5eed);
        int releaseCount = std::min(static_cast<int>(backbone.size()), std::max(8, need / 2));
        while (!completionMethod && !gStop &&
               (work.deterministic ? rounds < p.iters : options.limit - secs() > 2)) {
            uint64_t reference = pool[rng() % pool.size()];
            auto releasedBackbone = releaseNearestWords(backbone, reference, releaseCount, rng);
            std::vector<uint64_t> releasedPool;
            int releasedNeed = p.M - (int)releasedBackbone.size();
            rounds++;
            if (gpuFreeWords(p, releasedBackbone, 1u << 22, releasedPool, deadline) != PoolScan::complete ||
                (int)releasedPool.size() > options.mwisCap)
                continue;
            MisResult m = misILS(releasedPool, p.d, releasedNeed, std::min(5.0, options.limit - secs()),
                                 options.seed + rounds, 20000000, misIterations);
            bestReleaseDeficit = std::min(bestReleaseDeficit, releasedNeed - (int)m.best.size());
            if ((int)m.best.size() >= releasedNeed) {
                completionBackbone = releasedBackbone;
                pool = releasedPool;
                selected.assign(m.best.begin(), m.best.begin() + releasedNeed);
                completionMethod = "release";
            }
        }
        printf("complete: %lld release rounds (R=%d), best deficit %d\n", rounds, releaseCount,
               bestReleaseDeficit);
    }
    if (!completionMethod) {
        int deficit = std::min(need - got, bestReleaseDeficit);
        printf("RESULT found=0 best=%d secs=%.2f completion_deficit=%d\n", deficit, secs(), deficit);
        return 1;
    }
    code = completionBackbone;
    for (int i : selected) code.push_back(pool[i]);
    code.resize(std::min(code.size(), (size_t)p.M));
    if (code.size() != static_cast<size_t>(p.M) || !verify(p, code)) {
        printf("BUG: completed code fails verification\n");
        return 3;
    }
    if (!writeCodeFile(options.out, p.n, p.d, p.w, code)) return 4;
    printf(
        "complete: backbone %zu + %d pool words  -> CODE COMPLETED by %s\nRESULT found=1 best=0 "
        "secs=%.2f completion_deficit=0 code_size=%zu\n",
        completionBackbone.size(), (int)selected.size(), completionMethod, secs(), code.size());
    printf("verified, written to %s\n", options.out);
    return 0;
}

// -rand-repair r0: the "re-solve around the start code" baseline, with no walks and no consensus.
// Each round removes r random words from the -init code (so |B| = L - r) and completes B to M words
// with D-core's completion pipeline: GPU pool enumeration (pool <= 2000), quick exact check (1e5
// nodes), GPU pool heuristic (-dgpu s), host clique search (-clique-budget, default 1e7). When a
// round proves its backbone dead (exact clique < need), r grows to r + max(1, r/2), like D-core
// raising theta after a proof; a pool over 2000 words (or an incomplete scan) shrinks r to 4r/5, so r
// settles where pools are still searched; a round whose search hits the budget keeps r.
static int runRandRepair(const SearchOptions& options, const SearchTimer& secs) {
    const Params& p = options.params;
    std::vector<uint64_t> base = readCode(options.init, p);
    if (base.empty() || !verify(Params{p.n, p.d, p.w, (int)base.size(), 0, 0, 0}, base)) {
        fprintf(stderr, "-rand-repair: -init code missing or not a legal code\n");
        return 2;
    }
    const int L = (int)base.size();
    const long long budget = options.cliqueBudget > 0 ? options.cliqueBudget : 10000000;
    auto deadline = secs.deadline(options.limit, false);
    std::mt19937_64 rng(options.seed);
    int r = std::min(options.randRepair, L - 1);
    long long rounds = 0, dead = 0, undecided = 0, large = 0;
    std::vector<int> idx(L);
    while (!gStop && secs() < options.limit) {
        rounds++;
        std::iota(idx.begin(), idx.end(), 0);
        for (int i = 0; i < r; i++) std::swap(idx[i], idx[i + rng() % (L - i)]);
        std::vector<char> removed(L, 0);
        for (int i = 0; i < r; i++) removed[idx[i]] = 1;
        std::vector<uint64_t> B, pool;
        for (int j = 0; j < L; j++)
            if (!removed[j]) B.push_back(base[j]);
        int need = p.M - (int)B.size();
        double t0 = secs();
        PoolScan scan = gpuFreeWords(p, B, 1u << 20, pool, deadline);
        if (gStop || SearchClock::now() >= deadline) break;
        if (scan != PoolScan::complete || pool.size() > 2000) {
            large++;
            int old = r;
            r = std::max(1, r * 4 / 5);
            printf("  rr %.1fs: r %d, backbone %zu, need %d, pool %s%zu, skipped (enum %.2fs)\n", secs(), old,
                   B.size(), need, scan == PoolScan::complete ? "" : ">", pool.size(), secs() - t0);
            continue;
        }
        std::vector<int> sel;
        const char* by = nullptr;
        bool exact = false;
        int got = 0;
        long long nodes = -1;
        ColorClique q(pool, p.d, 100000, deadline);
        if (q.expired()) break;
        if (q.budget >= 0) {  // settled by the quick exact check
            exact = true;
            got = (int)q.best.size();
            nodes = 100000 - q.budget;
            if (got >= need) sel.assign(q.best.begin(), q.best.begin() + need), by = "quick exact check";
        } else {
            int gbest = -1;
            uint64_t roundSeed = options.seed + static_cast<uint64_t>(secs() * 1000);
            if (options.dgpu > 0 &&
                gpuPoolClique(pool, p.d, need, std::min(options.dgpu, std::max(0.0, options.limit - secs())),
                              512, roundSeed, sel, gbest)) {
                by = "GPU pool heuristic";
                got = need;
            } else {
                if (gStop || SearchClock::now() >= deadline) break;
                ColorClique cq(pool, p.d, budget, deadline);
                if (cq.expired()) break;
                exact = cq.budget >= 0;
                got = (int)cq.best.size();
                nodes = budget - std::max(0ll, cq.budget);
                if (got >= need) sel.assign(cq.best.begin(), cq.best.begin() + need), by = "host clique";
            }
        }
        printf("  rr %.1fs: r %d, backbone %zu, need %d, pool %zu, clique %d (%s), nodes %lld, %.2fs%s\n",
               secs(), r, B.size(), need, pool.size(), got,
               by      ? "completed"
               : exact ? "exact"
                       : "budget hit",
               nodes, secs() - t0,
               by      ? "  -> CODE COMPLETED"
               : exact ? "  -> backbone dead"
                       : "");
        if (by) {
            std::vector<uint64_t> code = B;
            for (int i : sel) code.push_back(pool[i]);
            if ((int)code.size() != p.M || !verify(p, code)) {
                printf("BUG: rand-repair code fails verification\n");
                return 3;
            }
            if (!writeCodeFile(options.out, p.n, p.d, p.w, code)) return 4;
            printf("rr: completed by %s in round %lld, r %d\nRESULT found=1 best=0 secs=%.2f code_size=%zu\n",
                   by, rounds, r, secs(), code.size());
            printf("verified, written to %s\n", options.out);
            return 0;
        }
        if (exact) {
            dead++;
            r = std::min(r + std::max(1, r / 2), L - 1);
        } else {
            undecided++;
        }
        fflush(stdout);
    }
    printf("rr: %lld rounds in %.1fs (%lld dead, %lld undecided, %lld pools skipped), final r %d\n", rounds,
           secs(), dead, undecided, large, r);
    printf("RESULT found=0 best=1 secs=%.2f\n", secs());
    return 1;
}

static int runScan(const SearchOptions& options, const SearchTimer& secs) {
    Params p = options.params;
    std::vector<uint64_t> code;
    // Scan and repair modes use the seed size as the starting point.
    if (!options.init) {
        fprintf(stderr, "-scan needs -init file\n");
        return 2;
    }
    std::vector<uint64_t> base = readCode(options.init, p);
    if (base.empty()) return 2;
    int M0 = (int)base.size();
    std::vector<unsigned long long> Cb(65 * 65, 0);
    for (int a = 0; a <= 64; a++) {
        Cb[a * 65] = 1;
        for (int b = 1; b <= a; b++) {
            unsigned long long s2 = Cb[(a - 1) * 65 + b - 1] + Cb[(a - 1) * 65 + b];
            Cb[a * 65 + b] = s2 < Cb[(a - 1) * 65 + b] ? ~0ull : s2;  // saturate
        }
    }
    unsigned long long total = Cb[p.n * 65 + p.w];
    int maxSmem;
    CK(cudaDeviceGetAttribute(&maxSmem, cudaDevAttrMaxSharedMemoryPerBlockOptin, 0));
    if (total > 2e11 || (size_t)M0 * 8 > (size_t)maxSmem) {
        fprintf(stderr, "scan too large: C(%d,%d)=%llu words, code of %d words\n", p.n, p.w, total, M0);
        return 2;
    }
    const unsigned cap = 1u << 22;
    const int threads = 256, blocks = 4096;
    unsigned long long chunk =
        (total + (unsigned long long)threads * blocks - 1) / ((unsigned long long)threads * blocks);
    uint64_t *dCode, *dOut;
    unsigned long long* dC;
    unsigned long long* dN;
    CK(cudaMalloc(&dCode, 8 * M0));
    CK(cudaMalloc(&dOut, 8ull * cap));
    CK(cudaMalloc(&dC, 8 * Cb.size()));
    CK(cudaMalloc(&dN, sizeof(*dN)));
    CK(cudaMemcpy(dCode, base.data(), 8 * M0, cudaMemcpyHostToDevice));
    CK(cudaMemcpy(dC, Cb.data(), 8 * Cb.size(), cudaMemcpyHostToDevice));
    CK(cudaMemset(dN, 0, sizeof(*dN)));
    if (options.lnsK) {
        // LNS with exact repair: remove a set R of <= K code words chosen so that some words are
        // released together, pool = R + every profiled word whose conflict set is inside R, and
        // solve max clique on the pool. A clique of size |R|+1 is an improved code.
        const unsigned capK = 1u << 23;
        NearK* dK;
        CK(cudaMalloc(&dK, sizeof(NearK) * capK));
        CK(cudaFuncSetAttribute(profileKKernel, cudaFuncAttributeMaxDynamicSharedMemorySize, 8 * M0));
        auto expired = [&] { return gStop || (!options.work.deterministic && secs() >= options.limit); };
        auto timeout = [&] {
            reportCheckpoints(options, 0, secs());
            printf(
                "lns: time limit reached during initialization/profile/repair\nRESULT found=0 best=%d "
                "code_size=%d\n",
                M0, M0);
            return 1;
        };
        // Bound each GPU launch so the host can enforce the end-to-end deadline during profiling.
        constexpr unsigned profileBlocks = 64, profileThreads = 128;
        constexpr unsigned long long batchWords = profileBlocks * profileThreads;
        unsigned long long nK = 0;
        for (unsigned long long offset = 0; offset < total; offset += batchWords) {
            if (expired()) return timeout();
            profileKKernel<<<profileBlocks, profileThreads, 8 * M0>>>(p.n, p.w, p.d, dCode, M0, options.lnsK,
                                                                      total, 1, dC, dK, dN, capK, offset);
            CK(cudaGetLastError());
            CK(cudaMemcpy(&nK, dN, sizeof(nK), cudaMemcpyDeviceToHost));
            if (expired()) return timeout();
            if (nK > capK) break;
        }
        if (nK > capK) {
            fprintf(stderr, "profile overflow: %llu words with <= %d conflicts\n", nK, options.lnsK);
            return 2;
        }
        std::vector<NearK> all(nK), prof;
        CK(cudaMemcpy(all.data(), dK, sizeof(NearK) * nK, cudaMemcpyDeviceToHost));
        if (expired()) return timeout();
        for (auto& e : all)
            if (!(e.cnt == 1 && e.x == base[e.c[0]])) prof.push_back(e);  // drop code words
        // The GPU writes the profile in atomic order; sort so a seed gives the same run every time
        // (as the CPU port does).
        std::sort(prof.begin(), prof.end(), [](const NearK& a, const NearK& b) { return a.x < b.x; });
        std::vector<std::vector<int>> byCode(M0);
        std::vector<int> hist(options.lnsK + 1, 0);
        for (int i = 0; i < (int)prof.size(); i++) {
            if ((i & 1023) == 0 && expired()) return timeout();
            hist[prof[i].cnt]++;
            for (int k = 0; k < prof[i].cnt; k++) byCode[prof[i].c[k]].push_back(i);
        }
        printf("profile: %llu words in %.2fs, by #conflicts:", total, secs());
        for (int k = 1; k <= options.lnsK; k++) printf(" %d:%d", k, hist[k]);
        printf("\n");
        fflush(stdout);
        if (prof.empty()) {
            reportCheckpoints(options, 0, secs(), true);
            printf("RESULT found=0 best=%d code_size=%d\n", M0, M0);
            return 1;
        }
        std::mt19937_64 rng(options.seed);
        std::vector<int> stamp(prof.size(), -1), gainHist(4, 0);
        long long iters = 0, skipped = 0, budgetHit = 0;
        while (!expired() && (!options.work.deterministic || iters < p.iters) &&
               !(options.checkpointIters > 0 && iters >= options.checkpointIters &&
                 secs() >= options.checkpointSeconds)) {
            iters++;
            const NearK& u = prof[rng() % prof.size()];
            std::vector<int> R(u.c, u.c + u.cnt);
            for (int tries = 0; tries < 64 && (int)R.size() < options.lnsK; tries++) {
                const auto& lst = byCode[R[rng() % R.size()]];
                const NearK& v = prof[lst[rng() % lst.size()]];
                if (popc(v.x ^ u.x) < p.d) continue;
                std::vector<int> U = R;
                for (int k = 0; k < v.cnt; k++)
                    if (std::find(U.begin(), U.end(), (int)v.c[k]) == U.end()) U.push_back(v.c[k]);
                if ((int)U.size() <= options.lnsK) R = U;
            }
            std::vector<uint64_t> pool;
            for (int c : R) pool.push_back(base[c]);
            for (int c : R)
                for (int i : byCode[c]) {
                    if (stamp[i] == (int)iters) continue;
                    stamp[i] = (int)iters;
                    bool inside = true;
                    for (int k = 0; k < prof[i].cnt && inside; k++)
                        inside = std::find(R.begin(), R.end(), (int)prof[i].c[k]) != R.end();
                    if (inside) pool.push_back(prof[i].x);
                }
            if (pool.size() > kLnsPoolCap) {
                skipped++;
                continue;
            }
            auto deadline = secs.deadline(options.limit, options.work.deterministic);
            ColorClique cq(pool, p.d, kLnsBudget, deadline);  // the D-core completion solver
            if (expired()) break;            // deadline inside a repair: still report the counters below
            if (cq.budget < 0) budgetHit++;  // best is then only a lower bound, not a proof
            const std::vector<int>& best = cq.best;
            gainHist[std::min(3, std::max(0, (int)best.size() - (int)R.size() + 1))]++;
            if (best.size() > R.size()) {
                double foundAt = secs();
                code.clear();
                for (int j = 0; j < M0; j++)
                    if (std::find(R.begin(), R.end(), j) == R.end()) code.push_back(base[j]);
                for (int i : best) code.push_back(pool[i]);
                p.M = (int)code.size();
                if (!verify(p, code)) {
                    printf("BUG: LNS code fails verification\n");
                    return 3;
                }
                if (!writeCodeFile(options.out, p.n, p.d, p.w, code)) return 4;
                reportCheckpoints(options, iters, foundAt);
                printf(
                    "lns: %zu-for-%zu exchange after %lld iterations, %.1fs: code %d -> %d\nRESULT "
                    "found=1 best=%d code_size=%d\n",
                    R.size(), best.size(), iters, secs(), M0, p.M, p.M, p.M);
                printf("verified, written to %s\n", options.out);
                return 0;
            }
        }
        reportCheckpoints(options, iters, secs());
        printf(
            "lns: %lld iterations in %.1fs (%lld pools > %zu skipped, %lld hit the node budget), "
            "clique-|R| histogram: <0:%d =0:%d\n",
            iters, secs(), skipped, kLnsPoolCap, budgetHit, gainHist[0], gainHist[1]);
        printf("RESULT found=0 best=%d code_size=%d\n", M0, M0);
        return 1;
    }
    if (options.exchange) {
        // Exact k-for-(k+1) exchanges, k = 1, 2. A word whose conflict set S (within the code)
        // has |S| <= 2 can enter once S is removed. 1-for-2: two compatible words with the same
        // single conflict c. 2-for-3: three pairwise compatible words with conflicts inside
        // {c1,c2}; since 1-for-2 failed, each single-conflict bucket gives at most one of them,
        // so at least one must conflict with both c1 and c2 -> only pairs with such words.
        const unsigned cap2 = 1u << 23;
        Near2* dNear;
        CK(cudaMalloc(&dNear, sizeof(Near2) * cap2));
        CK(cudaFuncSetAttribute(profileKernel, cudaFuncAttributeMaxDynamicSharedMemorySize, 8 * M0));
        profileKernel<<<blocks, threads, 8 * M0>>>(p.n, p.w, p.d, dCode, M0, total, chunk, dC, dNear, dN,
                                                   cap2);
        CK(cudaGetLastError());
        unsigned long long nNear;
        CK(cudaMemcpy(&nNear, dN, sizeof(nNear), cudaMemcpyDeviceToHost));
        if (nNear > cap2) {
            fprintf(stderr, "profile overflow: %llu words with <= 2 conflicts\n", nNear);
            return 2;
        }
        std::vector<Near2> nb(nNear);
        CK(cudaMemcpy(nb.data(), dNear, sizeof(Near2) * nNear, cudaMemcpyDeviceToHost));
        if (options.work.deterministic)
            std::sort(nb.begin(), nb.end(), [](const Near2& a, const Near2& b) { return a.x < b.x; });
        std::vector<std::vector<uint64_t>> b1(M0);
        std::map<std::pair<int, int>, std::vector<uint64_t>> b2;
        size_t n0 = 0, n1 = 0;
        for (auto& e : nb) {
            if (e.c1 < 0)
                n0++;
            else if (e.c2 < 0) {
                if (e.x != base[e.c1]) {
                    b1[e.c1].push_back(e.x);
                    n1++;
                }
            }  // skip a code word itself
            else
                b2[{std::min(e.c1, e.c2), std::max(e.c1, e.c2)}].push_back(e.x);
        }
        int nonEmpty = 0;
        for (auto& b : b1) nonEmpty += !b.empty();
        printf(
            "profile: %llu words in %.2fs: %zu free, %zu with 1 conflict (%d code words), %zu with 2 "
            "(%zu pairs)\n",
            total, secs(), n0, n1, nonEmpty, nb.size() - n0 - n1, b2.size());
        auto ok = [&](uint64_t a, uint64_t b) { return popc(a ^ b) >= p.d; };
        auto emit = [&](std::vector<int> drop, std::vector<uint64_t> add, const char* kind) {
            code.clear();
            for (int j = 0; j < M0; j++)
                if (std::find(drop.begin(), drop.end(), j) == drop.end()) code.push_back(base[j]);
            for (auto x : add) code.push_back(x);
            p.M = (int)code.size();
            if (!verify(p, code)) {
                printf("BUG: exchanged code fails verification\n");
                return 3;
            }
            if (!writeCodeFile(options.out, p.n, p.d, p.w, code)) return 4;
            printf("%s exchange: code %d -> %d\nRESULT found=1 best=%d code_size=%d\n", kind, M0, p.M, p.M,
                   p.M);
            printf("verified, written to %s\n", options.out);
            return 0;
        };
        for (int c = 0; c < M0; c++)
            for (size_t i = 0; i < b1[c].size(); i++)
                for (size_t j = i + 1; j < b1[c].size(); j++)
                    if (ok(b1[c][i], b1[c][j])) return emit({c}, {b1[c][i], b1[c][j]}, "1-for-2");
        for (auto& [key, both] : b2) {
            std::vector<uint64_t> cand = both;
            cand.insert(cand.end(), b1[key.first].begin(), b1[key.first].end());
            cand.insert(cand.end(), b1[key.second].begin(), b1[key.second].end());
            for (size_t i = 0; i < both.size(); i++)  // the triangle contains a word of `both`
                for (size_t j = i + 1; j < cand.size(); j++) {
                    if (!ok(cand[i], cand[j])) continue;
                    for (size_t k = j + 1; k < cand.size(); k++)
                        if (ok(cand[i], cand[k]) && ok(cand[j], cand[k]))
                            return emit({key.first, key.second}, {cand[i], cand[j], cand[k]}, "2-for-3");
                }
        }
        printf(
            "no 1-for-2 or 2-for-3 exchange: the code is locally optimal for k <= 2\nRESULT found=0 "
            "best=%d code_size=%d\n",
            M0, M0);
        return 1;
    }
    CK(cudaFuncSetAttribute(scanKernel<true>, cudaFuncAttributeMaxDynamicSharedMemorySize, 8 * M0));
    scanKernel<true>
        <<<blocks, threads, 8 * M0>>>(p.n, p.w, p.d, dCode, M0, total, chunk, dC, dOut, dN, cap, 0);
    CK(cudaGetLastError());
    unsigned long long nFree;
    CK(cudaMemcpy(&nFree, dN, sizeof(nFree), cudaMemcpyDeviceToHost));
    if (options.work.deterministic && nFree > cap) {
        fprintf(stderr, "scan overflow: %llu free words exceed the %u-word deterministic scan capacity\n",
                nFree, cap);
        return 2;
    }
    std::vector<uint64_t> freeW(std::min<unsigned long long>(nFree, cap));
    if (!freeW.empty()) CK(cudaMemcpy(freeW.data(), dOut, 8 * freeW.size(), cudaMemcpyDeviceToHost));
    std::sort(freeW.begin(), freeW.end());  // atomics give a scheduling-dependent order
    // ponytail: greedy in numeric order; a max independent set over the free words could add more
    code = base;
    for (uint64_t x : freeW) {
        bool ok = true;
        for (int j = M0; j < (int)code.size() && ok; j++) ok = popc(x ^ code[j]) >= p.d;
        if (ok) code.push_back(x);
    }
    p.M = (int)code.size();
    printf("scan: %llu words in %.2fs, %llu free (cap %u), code %d -> %d\n", total, secs(), nFree, cap, M0,
           p.M);
    if (p.M == M0) {
        printf("RESULT found=0 best=%d code_size=%d\n", M0, M0);
        return 1;
    }
    if (!verify(p, code)) {
        printf("BUG: extended code fails verification\n");
        return 3;
    }
    if (!writeCodeFile(options.out, p.n, p.d, p.w, code)) return 4;
    printf("RESULT found=1 best=%d code_size=%d\n", p.M, p.M);
    printf("verified, written to %s\n", options.out);
    return 0;
}

static int runWalkSearch(const SearchOptions& options, const SearchTimer& secs) {
    const Params& p = options.params;
    const int walks = options.walks;
    const auto& work = options.work;
    const bool useCore = options.dperiod > 0 || work.coreEvery > 0;
    double dtheta = options.dtheta;
    std::vector<uint64_t> code;
    if (options.cpu) {
        long long t = cpuAnneal(p, options.seed, code);
        double el = secs();
        if (t >= 0) {
            if (code.size() != static_cast<size_t>(p.M) || !verify(p, code)) {
                fprintf(stderr, "BUG: reported code fails verification\n");
                return 3;
            }
            if (!writeCodeFile(options.out, p.n, p.d, p.w, code)) return 4;
            printf("verified, written to %s\n", options.out);
        }
        long long moves = t >= 0 ? t : p.iters;
        printf("cpu: %s after %lld moves, %.2fs, %.3g moves/s\n", t >= 0 ? "FOUND" : "not found", moves, el,
               moves / el);
        printf("RESULT found=%d best=%d moves=%lld secs=%.2f walk_cost=%d walks=1 dcore_rounds=0\n", t >= 0,
               t >= 0 ? 0 : -1, moves, el, t >= 0 ? 0 : -1);
        return t >= 0 ? 0 : 1;
    } else {
        uint64_t *W, *rng;
        int *C, *cost, *found;
        CK(cudaMalloc(&W, sizeof(uint64_t) * walks * p.M));
        CK(cudaMalloc(&C, sizeof(int) * walks * p.M));
        CK(cudaMalloc(&rng, sizeof(uint64_t) * walks));
        CK(cudaMalloc(&cost, sizeof(int) * walks));
        found = nullptr;
        if (!work.deterministic) {
            CK(cudaMalloc(&found, sizeof(int)));
            CK(cudaMemset(found, 0xff, sizeof(int)));
        }
        int threads = 256, blocks = (walks * 32 + threads - 1) / threads;
        Walks st{W, C, nullptr, rng, cost, nullptr, nullptr, nullptr, 0, nullptr, nullptr};
        if (options.init) {
            if (!options.tabu && !options.pt) {
                fprintf(stderr, "-init needs -tabu, -dcore or -pt\n");
                return 2;
            }
            std::vector<uint64_t> sw = readCode(options.init, p);
            if (sw.empty()) return 2;
            st.seedK = (int)std::min({sw.size(), (size_t)p.M, (size_t)options.keep});
            uint64_t* dsw;
            CK(cudaMalloc(&dsw, sizeof(uint64_t) * st.seedK));
            CK(cudaMemcpy(dsw, sw.data(), sizeof(uint64_t) * st.seedK, cudaMemcpyHostToDevice));
            st.seedW = dsw;
            printf("seed: %zu words from %s, keeping %d, adding %d\n", sw.size(), options.init, st.seedK,
                   p.M - st.seedK);
        }
        st.nearCap = std::min(p.M, options.nearCap);
        const size_t ptSmem = (size_t)8 * p.M + 4 * ((p.M + 31) / 32);  // -ptk 3
        st.slice = options.slice;
        size_t smem = ((size_t)2 * st.nearCap * (8 + 2 + 1) + 3) / 4 * 4 +
                      (options.slice ? (size_t)4 * (2 * p.n + 2) * ((st.nearCap + 31) / 32) : 0);
        if (options.tabu || options.pt) {  // -pt reuses the tabu walks' (seeded) initialisation
            int maxSmem;
            CK(cudaDeviceGetAttribute(&maxSmem, cudaDevAttrMaxSharedMemoryPerBlockOptin, 0));
            if (options.tabu &&
                (p.M > 65535 ||
                 smem + 4096 > (size_t)maxSmem)) {  // only tabu keeps near lists in shared memory
                fprintf(stderr,
                        "M=%d / -nearcap %d too large for the shared-memory near lists (%zu of %d bytes)\n",
                        p.M, st.nearCap, smem, maxSmem);
                return 2;
            }
            if (options.tabu && st.nearCap < p.M) {
                CK(cudaMalloc(&st.gNearW, sizeof(uint64_t) * walks * 2 * p.M));
                CK(cudaMalloc(&st.gNearI, sizeof(unsigned short) * walks * 2 * p.M));
                CK(cudaMalloc(&st.gNearD, walks * 2 * p.M));
            }
            // tabu memory is walks*M*n ints (GBs at large M); PT never reads it
            if (options.tabu) CK(cudaMalloc(&st.tabu, sizeof(int) * walks * p.M * p.n));
            CK(cudaMalloc(&st.best, sizeof(int) * walks));
            CK(cudaMalloc(&st.lastImp, sizeof(long long) * walks));
            if (options.weight) CK(cudaMalloc(&st.omega, sizeof(int) * walks * p.M));
            if (useCore) CK(cudaMalloc(&st.bestW, sizeof(uint64_t) * walks * p.M));
            if (options.tabu)
                CK(cudaFuncSetAttribute(tabuKernel, cudaFuncAttributeMaxDynamicSharedMemorySize, (int)smem));
            if (options.pt && options.ptk == 3) {
                if (ptSmem + 1024 > (size_t)maxSmem) {
                    fprintf(stderr, "M=%d too large for -ptk 3 (%zu of %d bytes of shared memory)\n", p.M,
                            ptSmem, maxSmem);
                    return 2;
                }
                CK(cudaFuncSetAttribute(ptSmemKernel, cudaFuncAttributeMaxDynamicSharedMemorySize,
                                        (int)ptSmem));
            }
            tabuInit<<<walks, 128>>>(p, st, options.seed);
            if (options.tabu) {
                threads = options.tb;
                blocks = walks;
            }
        } else {
            initKernel<<<blocks, threads>>>(p, walks, W, C, rng, cost, options.seed);
        }
        CK(cudaGetLastError());
        std::vector<int> hc(walks);
        int f = -1, chunk = options.tabu || options.pt ? 2000 : 20000;
        // Parallel tempering: ladders of PTL walks with geometric temperatures ptMin..ptMax; after
        // every chunk, neighbouring temperatures of a ladder swap (only the temperature labels move)
        // with probability min(1, exp((1/T_k - 1/T_k+1) (E_k - E_k+1))), alternating even/odd pairs.
        const int PTL = std::min(32, walks);
        std::vector<float> ladder(PTL), hTw(walks);
        std::vector<int> atTemp(walks);  // atTemp[g*PTL + k] = walk holding temperature k in ladder g
        float* dTw = nullptr;
        std::mt19937_64 ptRng(options.seed);
        long long ptTried = 0, ptSwapped = 0;
        if (options.pt) {
            for (int k = 0; k < PTL; k++)
                ladder[k] =
                    options.ptMin * powf(options.ptMax / options.ptMin, PTL > 1 ? (float)k / (PTL - 1) : 0.f);
            for (int i = 0; i < walks; i++) {
                atTemp[i] = i;
                hTw[i] = ladder[i % PTL];
            }
            CK(cudaMalloc(&dTw, sizeof(float) * walks));
            CK(cudaMemcpy(dTw, hTw.data(), sizeof(float) * walks, cudaMemcpyHostToDevice));
        }
        long long t = 0;
        double lastPrint = 0, lastCore = 0, lastEnum = 0;  // lastEnum: previous D-core pool enumeration time
        int hostBestEver = 1 << 30;  // -dcore resets walks' best, so remember the overall best here
        std::future<CoreResult> coreJob;
        std::vector<uint64_t> coreCode;  // set when the difference-core step completes a code itself
        uint64_t* dSeedB = nullptr;
        const auto coreDeadline = secs.deadline(options.limit, work.deterministic);
        long long dcoreRounds = 0;
        BackboneHistory backboneHistory;
        // Difference core across walks (CHILS D-core / CMSA idea, new for code search):
        // words present in >= dtheta of the elite walks (lowest best cost, using each walk's
        // best snapshot) form a backbone B, made pairwise compatible greedily; a GPU scan gives
        // the pool of all words compatible with B, and an exact max clique (MCQ, on a host
        // thread so the GPU keeps searching) decides whether B extends to M words.
        // Proven-dead backbones raise theta in the baseline. Adaptive rounds retain the proof for
        // later rounds. Other unsuccessful rounds may reseed some of the walks from B.
        // ponytail: restarted walks may still move backbone words; freezing B would shrink
        // the move scan, add it if the core step proves useful.
        auto reseed = [&](const std::vector<uint64_t>& B) {
            printf("  dcore %.1fs: reseed walks from backbone %zu\n", secs(), B.size());
            if (work.deterministic && t >= p.iters) return;
            if (dSeedB) CK(cudaFree(dSeedB));
            dSeedB = nullptr;
            if (!B.empty()) {
                CK(cudaMalloc(&dSeedB, 8 * B.size()));
                CK(cudaMemcpy(dSeedB, B.data(), 8 * B.size(), cudaMemcpyHostToDevice));
            }
            st.seedW = dSeedB;
            st.seedK = (int)B.size();
            if (options.pt) {  // restart the hotter half of every ladder from the backbone
                std::vector<int> hb(walks), mask(walks, 0);
                CK(cudaMemcpy(hb.data(), st.best, sizeof(int) * walks, cudaMemcpyDeviceToHost));
                for (int i = 0; i < walks; i++) hostBestEver = std::min(hostBestEver, hb[i]);
                for (int i = 0; i < walks; i++) mask[i] = hTw[i] >= ladder[PTL / 2];
                int* dMask;
                CK(cudaMalloc(&dMask, sizeof(int) * walks));
                CK(cudaMemcpy(dMask, mask.data(), sizeof(int) * walks, cudaMemcpyHostToDevice));
                reseedKernel<<<walks, 128>>>(p, st, dMask);
                CK(cudaGetLastError());
                CK(cudaFree(dMask));
                return;
            }
            std::vector<long long> li(walks);
            std::vector<int> hb(walks);
            CK(cudaMemcpy(li.data(), st.lastImp, 8 * walks, cudaMemcpyDeviceToHost));
            CK(cudaMemcpy(hb.data(), st.best, sizeof(int) * walks, cudaMemcpyDeviceToHost));
            for (int i = 0; i < walks; i++) hostBestEver = std::min(hostBestEver, hb[i]);
            for (int i = 0; i < walks; i += 2) {
                li[i] = -(1ll << 60);
                hb[i] = 1 << 30;
            }
            CK(cudaMemcpy(st.lastImp, li.data(), 8 * walks, cudaMemcpyHostToDevice));
            CK(cudaMemcpy(st.best, hb.data(), sizeof(int) * walks, cudaMemcpyHostToDevice));
        };
        auto applyCoreResult = [&](const CoreResult& R, bool allowReseed) {
            if (R.finishedAt > coreDeadline) return;
            int got = (int)R.clique.size(), need = p.M - (int)R.B.size();
            if (got >= need && need > 0) {
                coreCode = R.B;
                for (int i = 0; i < need; i++) coreCode.push_back(R.pool[R.clique[i]]);
            }
            bool dead = R.exact && got < need;
            printf(
                "  dcore %.1fs (started %.1fs): theta %.3f, %d elite (best %d..%d), backbone %zu, "
                "need %d, pool %zu, clique %d%s%s\n",
                secs(), R.t, R.theta, R.ne, R.c0, R.c1, R.B.size(), need, R.pool.size(), got,
                R.mis     ? " (mwis heuristic)"
                : R.exact ? " (exact)"
                          : " (budget hit, lower bound)",
                got >= need ? "  -> CODE COMPLETED"
                : dead      ? "  -> backbone dead"
                            : "");
            if (options.cliqueBudget > 0 && R.nodes >= 0) printf("  dcore clique nodes %lld\n", R.nodes);
            if (R.mis)
                printf("  dcore mwis: graph build %.2fs, %lld ILS iterations\n", R.misBuild, R.misIters);
            fflush(stdout);
            if (dead) {
                if (options.adaptiveCore)
                    backboneHistory.rememberImpossible(R.B);
                else
                    dtheta = 1 - (1 - dtheta) / 2;
            } else if (allowReseed && coreCode.empty() && !options.noreseed) {
                reseed(R.B);
            }
        };
        for (long long batch = 0; t < p.iters && f < 0 && coreCode.empty() && !gStop &&
                                  (work.deterministic || secs() < options.limit) &&
                                  !(options.checkpointIters > 0 && t >= options.checkpointIters &&
                                    secs() >= options.checkpointSeconds);
             ++batch) {
            int steps = work.batchSize(t, p.iters, chunk);
            if (t < options.checkpointIters)
                steps = static_cast<int>(std::min<long long>(steps, options.checkpointIters - t));
            if (options.tabu)
                tabuKernel<<<blocks, threads, smem>>>(p, walks, st, t, steps, options.restart, found);
            else if (options.pt && options.ptk == 1)
                ptWarpKernel<<<blocks, threads>>>(p, walks, W, C, rng, cost, steps, found, dTw, st.best,
                                                  st.bestW);
            else if (options.pt && options.ptk == 2)
                ptBlockKernel<<<walks, options.ptb>>>(p, walks, W, C, rng, cost, steps, found, dTw, st.best,
                                                      st.bestW);
            else if (options.pt && options.ptk == 3)
                ptSmemKernel<<<walks, options.ptb, ptSmem>>>(p, walks, W, C, rng, cost, steps, found, dTw,
                                                             st.best, st.bestW);
            else
                annealKernel<<<blocks, threads>>>(p, walks, W, C, rng, cost, t, steps, found, dTw,
                                                  options.pt ? st.best : nullptr,
                                                  options.pt ? st.bestW : nullptr);
            CK(cudaGetLastError());
            t += steps;
            if (work.deterministic) {
                // Finish the same batch on all walks, then choose its lowest-index winner.
                CK(cudaMemcpy(hc.data(), cost, sizeof(int) * walks, cudaMemcpyDeviceToHost));
                auto winner = std::find(hc.begin(), hc.end(), 0);
                if (winner != hc.end()) f = static_cast<int>(winner - hc.begin());
            } else {
                CK(cudaMemcpy(&f, found, sizeof(int), cudaMemcpyDeviceToHost));
            }
            if (options.pt && f < 0) {
                if (!work.deterministic)
                    CK(cudaMemcpy(hc.data(), cost, sizeof(int) * walks, cudaMemcpyDeviceToHost));
                for (int g = 0; g + PTL <= walks; g += PTL)
                    for (int k = (int)(batch & 1); k + 1 < PTL; k += 2) {
                        int a = atTemp[g + k], b = atTemp[g + k + 1];
                        double x = (1.0 / ladder[k] - 1.0 / ladder[k + 1]) * (hc[a] - hc[b]);
                        ptTried++;
                        if (x >= 0 || std::uniform_real_distribution<double>(0, 1)(ptRng) < exp(x)) {
                            std::swap(atTemp[g + k], atTemp[g + k + 1]);
                            hTw[a] = ladder[k + 1];
                            hTw[b] = ladder[k];
                            ptSwapped++;
                        }
                    }
                CK(cudaMemcpy(dTw, hTw.data(), sizeof(float) * walks, cudaMemcpyHostToDevice));
            }
            if (secs() - lastPrint > 2 || f >= 0) {
                CK(cudaMemcpy(hc.data(), cost, sizeof(int) * walks, cudaMemcpyDeviceToHost));
                int best = hc[0];
                for (int x : hc) best = x < best ? x : best;
                lastPrint = secs();
                printf("  t=%lld  best cost=%d  %.1fs  %.3g moves/s\n", t, best, lastPrint,
                       (double)(t)*walks / lastPrint);
                fflush(stdout);
            }
            if ((options.tabu || options.pt) && useCore && f < 0) {
                if (!work.deterministic && coreJob.valid() &&
                    coreJob.wait_for(std::chrono::seconds(0)) == std::future_status::ready)
                    applyCoreResult(coreJob.get(), !gStop);
                // In time mode, leave room for the next uninterruptible pool enumeration.
                bool coreDue = work.deterministic
                                   ? work.coreDue(t)
                                   : secs() - lastCore > options.dperiod && secs() + lastEnum < options.limit;
                if (work.deterministic && coreDue && coreJob.valid()) {
                    // -dcore-overlap: the previous round's result is due now, at a fixed step.
                    double tw = secs();
                    CoreResult due = coreJob.get();
                    printf("  dcore wait %.3fs\n", secs() - tw);
                    applyCoreResult(due, !gStop);
                }
                if (!coreJob.valid() && coreCode.empty() && !gStop && coreDue) {
                    ++dcoreRounds;
                    lastCore = secs();
                    double tc0 = secs();  // stage timing, printed as "dcore stages"
                    std::vector<uint64_t> allW((size_t)walks * p.M);  // each walk's best code so far
                    CK(cudaMemcpy(allW.data(), st.bestW, 8 * allW.size(), cudaMemcpyDeviceToHost));
                    double tc1 = secs();
                    CK(cudaMemcpy(hc.data(), st.best, sizeof(int) * walks, cudaMemcpyDeviceToHost));
                    for (int i = 0; i < walks; i++) hostBestEver = std::min(hostBestEver, hc[i]);
                    std::vector<int> order(walks);
                    for (int i = 0; i < walks; i++) order[i] = i;
                    std::sort(order.begin(), order.end(),
                              [&](int a, int b) { return hc[a] == hc[b] ? a < b : hc[a] < hc[b]; });
                    int ne = 0;
                    while (ne < walks / 2 && (ne < 8 || hc[order[ne]] <= hc[order[0]] + 1)) ne++;
                    ne = std::max(ne, 1);
                    if (options.dcoreSingle && !options.dcoreSingleMatched) ne = 1;
                    auto snapshot = [&](int elite) { return allW.data() + (size_t)order[elite] * p.M; };
                    auto candidates = consensusWords(ne, p.M, dtheta, snapshot);
                    double tc2 = secs();
                    CoreResult R;
                    R.t = secs();
                    R.theta = dtheta;
                    R.ne = ne;
                    R.c0 = hc[order[0]];
                    R.c1 = hc[order[ne - 1]];
                    R.B = options.dcoreSingle
                              ? legalSubcode(std::vector<uint64_t>(snapshot(0), snapshot(0) + p.M), p.d)
                              : compatibleBackbone(candidates, p.d);
                    if (options.dcoreSingleMatched) {
                        // Same size as this round's consensus backbone; the dropped words are random.
                        size_t target = compatibleBackbone(candidates, p.d).size();
                        if (R.B.size() > target) {
                            std::mt19937_64 rng(options.seed * 1000003ull + (uint64_t)dcoreRounds);
                            std::shuffle(R.B.begin(), R.B.end(), rng);
                            R.B.resize(target);
                        }
                        printf("  dcore single-matched: walk subcode trimmed to consensus size %zu\n",
                               target);
                    }
                    if (options.dcoreReseedOnly && (int)R.B.size() < p.M) {
                        // Ablation: keep the reseeding side effect, skip enumeration and completion.
                        printf("  dcore %.1fs: theta %.3f, backbone %zu, reseed only\n", secs(), dtheta,
                               R.B.size());
                        if (!R.B.empty()) reseed(R.B);
                        continue;
                    }
                    if (options.adaptiveCore &&
                        !backboneHistory.prepare(
                            R.B, p.d, [&] { return consensusWords(ne, p.M, 0.0, snapshot); },
                            [&] { return gStop || SearchClock::now() >= coreDeadline; }))
                        continue;
                    double tc3 = secs();
                    PoolScan scan = gpuFreeWords(p, R.B, 1u << 20, R.pool, coreDeadline);
                    if (scan != PoolScan::complete)
                        printf("  dcore: pool enumeration unavailable: %s\n", poolScanStatus(scan));
                    if (gStop || SearchClock::now() >= coreDeadline) break;
                    bool enumOk = scan == PoolScan::complete;
                    bool small = enumOk && R.pool.size() <= 2000;
                    bool misOk =
                        !small && enumOk && options.mwis > 0 && (int)R.pool.size() <= options.mwisCap;
                    double tc4 = secs();
                    lastEnum = tc4 - tc3;
                    printf("  dcore stages: copy %.3fs, elite+freq %.3fs, backbone %.3fs, pool enum %.3fs\n",
                           tc1 - tc0, tc2 - tc1, tc3 - tc2, tc4 - tc3);
                    std::vector<int> sel;
                    int gbest = -1, needN = p.M - (int)R.B.size();
                    // A small pool is often settled by the exact search in well under a millisecond;
                    // then the GPU heuristic (which blocks the walks for -dgpu seconds) cannot change
                    // the outcome, so skip it. The host job below still decides, as before.
                    bool quick = false;
                    if (small && needN > 0 && options.dgpu > 0 && options.dquick) {
                        double tq = secs();
                        ColorClique q(R.pool, p.d, 100000, coreDeadline);
                        if (q.expired()) break;
                        quick = q.budget >= 0;
                        printf("  dcore stages: quick exact check %.4fs, %s\n", secs() - tq,
                               quick ? "settled, GPU pool search skipped" : "budget hit");
                    }
                    // Iteration-based rounds run to completion before the next walk batch.
                    auto launch = work.deterministic && !options.dcoreOverlap ? std::launch::deferred
                                                                              : std::launch::async;
                    uint64_t roundSeed =
                        options.seed +
                        static_cast<uint64_t>(work.deterministic ? t : static_cast<long long>(secs() * 1000));
                    if (needN <= 0) {  // the backbone (pairwise compatible, weight w) is itself a code
                        coreCode.assign(R.B.begin(), R.B.begin() + p.M);
                        printf("  dcore %.1fs: backbone of %zu words is already a code  -> CODE COMPLETED\n",
                               secs(), R.B.size());
                    } else if (small && options.dgpu > 0 && !quick &&
                               gpuPoolClique(R.pool, p.d, needN,
                                             std::min(options.dgpu, std::max(0.0, options.limit - secs())),
                                             512, roundSeed, sel, gbest,
                                             work.deterministic ? work.poolMoves : -1)) {
                        if (gStop || SearchClock::now() >= coreDeadline) break;
                        coreCode = R.B;
                        for (int i : sel) coreCode.push_back(R.pool[i]);
                        printf(
                            "  dcore %.1fs: theta %.3f, backbone %zu, need %d, pool %zu: GPU pool search "
                            "found it  -> CODE COMPLETED\n",
                            secs(), dtheta, R.B.size(), needN, R.pool.size());
                    } else if (small) {
                        if (options.dgpu > 0 && !quick)
                            printf(
                                "  dcore %.1fs: GPU pool search (%gs) best cost %d for need %d of pool %zu; "
                                "MCQ on host\n",
                                secs(), options.dgpu, gbest, needN, R.pool.size());
                        fflush(stdout);
                        int d = p.d;
                        long long budget = options.cliqueBudget > 0 ? options.cliqueBudget : 10000000;
                        coreJob = std::async(launch, [R, d, coreDeadline, budget]() mutable {
                            ColorClique cq(R.pool, d, budget, coreDeadline);
                            R.clique = cq.best;
                            R.exact = cq.budget >= 0 && !cq.expired();
                            R.nodes = budget - std::max(0ll, cq.budget);
                            R.finishedAt = SearchClock::now();
                            return R;
                        });
                    } else if (misOk && needN > 0) {
                        printf(
                            "  dcore %.1fs: theta %.3f, backbone %zu, need %d, pool %zu: MWIS search on "
                            "host\n",
                            secs(), dtheta, R.B.size(), needN, R.pool.size());
                        fflush(stdout);
                        int d = p.d;
                        double ms = std::min(options.mwis, std::max(0.0, options.limit - secs()));
                        long long misIterations = work.deterministic ? work.misIterations : -1;
                        coreJob = std::async(launch, [R, d, needN, ms, roundSeed, misIterations]() mutable {
                            MisResult m = misILS(R.pool, d, needN, ms, roundSeed, 200000000, misIterations);
                            R.clique = m.best;
                            R.exact = false;
                            R.mis = true;
                            R.misIters = m.iters;
                            R.misBuild = m.buildSecs;
                            R.finishedAt = SearchClock::now();
                            return R;
                        });
                    } else {
                        if (enumOk)
                            printf(
                                "  dcore %.1fs: theta %.3f, backbone %zu, pool %zu too large for exact "
                                "clique, %s\n",
                                secs(), dtheta, R.B.size(), R.pool.size(),
                                options.noreseed ? "no reseed" : "reseeding");
                        if (!R.B.empty() && !options.noreseed) reseed(R.B);
                    }
                    if (work.deterministic && !options.dcoreOverlap && coreJob.valid())
                        applyCoreResult(coreJob.get(), !gStop);
                }
            }
        }
        // Drain the last host job after cancellation. Only results finished before the cutoff are eligible.
        const auto stoppedAt = SearchClock::now();
        const auto coreCutoff = std::min(stoppedAt, coreDeadline);
        gStop = true;
        if (work.deterministic && options.dcoreOverlap) {
            // A pending round would only apply at the next trigger, which never comes.
            if (coreJob.valid()) coreJob.get();
        } else if (auto last = collectCoreAtCutoff(coreJob, coreCutoff); last && f < 0 && coreCode.empty()) {
            applyCoreResult(*last, false);
        }
        double el = std::chrono::duration<double>(stoppedAt - secs.start).count();
        CK(cudaMemcpy(hc.data(), cost, sizeof(int) * walks, cudaMemcpyDeviceToHost));
        int best = hc[0];
        for (int x : hc) best = x < best ? x : best;
        if (options.pt)
            printf("pt: %d ladders of %d, T %.3g..%.3g, swap acceptance %.1f%%\n", walks / PTL, PTL,
                   options.ptMin, options.ptMax, 100.0 * ptSwapped / std::max(1ll, ptTried));
        // Tabu and PT walks wander, so also report the lowest cost any walk reached (st.best keeps
        // each walk's historical best; hostBestEver keeps what D-core reseeds reset).
        int bestEver = best;
        if (options.tabu || options.pt) {
            std::vector<int> hb(walks);
            CK(cudaMemcpy(hb.data(), st.best, sizeof(int) * walks, cudaMemcpyDeviceToHost));
            for (int x : hb) bestEver = x < bestEver ? x : bestEver;
            bestEver = std::min(bestEver, hostBestEver);
        }
        if (options
                .check) {  // -check: equal hashes <=> two kernel variants left every walk in the same state
            std::vector<uint64_t> aw((size_t)walks * p.M);
            std::vector<int> ac((size_t)walks * p.M);
            CK(cudaMemcpy(aw.data(), W, 8 * aw.size(), cudaMemcpyDeviceToHost));
            CK(cudaMemcpy(ac.data(), C, 4 * ac.size(), cudaMemcpyDeviceToHost));
            uint64_t h = 1469598103934665603ull;
            for (auto x : aw) h = (h ^ x) * 1099511628211ull;
            for (auto x : ac) h = (h ^ (uint32_t)x) * 1099511628211ull;
            for (auto x : hc) h = (h ^ (uint32_t)x) * 1099511628211ull;
            printf("CHECK %016llx\n", (unsigned long long)h);
            // incremental state of the first walks must match a recomputation (catches kernel bugs
            // even where runs are not repeatable, e.g. tabu)
            for (int k = 0; k < std::min(walks, 16); k++) {
                const uint64_t* wk = aw.data() + (size_t)k * p.M;
                long long sum = 0;
                for (int i = 0; i < p.M; i++) {
                    int ci = 0;
                    for (int j = 0; j < p.M; j++)
                        if (j != i) ci += pen(wk[i], wk[j], p.d);
                    sum += ci;
                    if (ci != ac[(size_t)k * p.M + i] || popc(wk[i]) != p.w) {
                        printf("BUG: walk %d word %d conflicts %d but recomputed %d\n", k, i,
                               ac[(size_t)k * p.M + i], ci);
                        return 3;
                    }
                }
                if (sum / 2 != hc[k]) {
                    printf("BUG: walk %d cost %d but recomputed %lld\n", k, hc[k], sum / 2);
                    return 3;
                }
            }
        }
        if (options.eliteOut && f < 0 && coreCode.empty()) {
            // -elite FILE: the search failed, but its best walks hold near-codes of M words with few
            // conflicts. Delete the most conflicting word until the rest is legal and write the
            // largest result (usually M-1 words: as large as the record, but a different code), so a
            // following repair step (LNS) can start from new structure instead of the same record.
            bool snap = st.bestW != nullptr;
            std::vector<uint64_t> aw((size_t)walks * p.M);
            std::vector<int> ec(walks);
            CK(cudaMemcpy(aw.data(), snap ? st.bestW : W, 8 * aw.size(), cudaMemcpyDeviceToHost));
            CK(cudaMemcpy(ec.data(), snap ? st.best : cost, 4 * walks, cudaMemcpyDeviceToHost));
            std::vector<int> ord(walks);
            for (int i = 0; i < walks; i++) ord[i] = i;
            std::sort(ord.begin(), ord.end(),
                      [&](int a, int b) { return ec[a] == ec[b] ? a < b : ec[a] < ec[b]; });
            int tries = (int)std::max(1.0, std::min(64.0, 4e8 / ((double)p.M * p.M)));
            std::vector<uint64_t> bestCode;
            for (int e = 0; e < tries && e < walks; e++) {
                auto first = aw.begin() + (size_t)ord[e] * p.M;
                auto candidate = legalSubcode(std::vector<uint64_t>(first, first + p.M), p.d);
                if (candidate.size() > bestCode.size()) bestCode = std::move(candidate);
            }
            Params q = p;
            q.M = (int)bestCode.size();
            if (q.M >= p.M - 1 && verify(q, bestCode)) {
                if (!writeCodeFile(options.eliteOut, q.n, q.d, q.w, bestCode)) return 4;
                printf("elite: legal code of %d words (from walk cost %d) written to %s\n", q.M, ec[ord[0]],
                       options.eliteOut);
            } else {
                printf("elite: largest legal subcode has %d words, not written\n", q.M);
            }
        }
        {  // self-check: walk 0's incrementally maintained cost must match a recomputation
            std::vector<uint64_t> w0(p.M);
            CK(cudaMemcpy(w0.data(), W, sizeof(uint64_t) * p.M, cudaMemcpyDeviceToHost));
            long long re = 0;
            for (int i = 0; i < p.M; i++)
                for (int j = i + 1; j < p.M; j++) re += pen(w0[i], w0[j], p.d);
            for (auto x : w0)
                if (popc(x) != p.w) re = -1;
            if (re != hc[0]) {
                printf("BUG: walk 0 cost %d but recomputed %lld\n", hc[0], re);
                return 3;
            }
        }
        bool completedByCore = !coreCode.empty();
        bool solved = f >= 0 || completedByCore;
        if (solved) {
            if (!coreCode.empty()) {
                code = std::move(coreCode);
            } else {
                code.resize(p.M);
                CK(cudaMemcpy(code.data(), W + (size_t)f * p.M, sizeof(uint64_t) * p.M,
                              cudaMemcpyDeviceToHost));
            }
            if (code.size() != static_cast<size_t>(p.M) || !verify(p, code)) {
                fprintf(stderr, "BUG: reported code fails verification\n");
                return 3;
            }
            if (!writeCodeFile(options.out, p.n, p.d, p.w, code)) return 4;
            printf("verified, written to %s\n", options.out);
        }
        printf("gpu: %s, %d walks x %lld moves, %.2fs, %.3g moves/s\n", solved ? "FOUND" : "not found", walks,
               t, el, (double)t * walks / el);
        reportCheckpoints(options, t, el);
        printf(
            "RESULT found=%d best=%d bestEver=%d moves=%lld secs=%.2f walk_cost=%d walks=%d "
            "dcore_rounds=%lld%s\n",
            solved, best, bestEver, t, el, best, walks, dcoreRounds,
            completedByCore ? " (completed by difference core)" : "");
        return solved ? 0 : 1;
    }
}

int main(int argc, char** argv) {
    std::signal(SIGTERM, [](int) { gStop = 1; });
    SearchOptions options;
    if (!parseSearchOptions(argc, argv, options)) return 2;
    const Params& p = options.params;
    printf("n=%d d=%d w=%d M=%d iters/walk=%lld T0=%g T1=%g seed=%llu\n", p.n, p.d, p.w, p.M, p.iters, p.T0,
           p.T1, (unsigned long long)options.seed);
    if (options.work.deterministic)
        printf("fixed work: iters=%lld dcore_interval=%lld pool_moves=%lld mis_iterations=%lld\n", p.iters,
               options.work.coreEvery, options.work.poolMoves, options.work.misIterations);
    SearchTimer timer;
    if (options.complete) return runCompletion(options, timer);
    if (options.randRepair) return runRandRepair(options, timer);
    if (options.scan) return runScan(options, timer);
    return runWalkSearch(options, timer);
}
