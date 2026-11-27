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
//   [-exchange] [-lns K]
// Last line: RESULT found=0|1 best=<final cost> bestEver=<lowest cost reached> moves=<per walk> secs=<s>
// SIGTERM (the benchmark deadline) stops the search early; RESULT is still printed.
#include <algorithm>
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
#include <random>
#include <string>
#include <unordered_map>
#include <vector>

#include "code_io.h"

// Set by SIGTERM (the benchmark deadline): stop searching, including D-core pool and clique
// searches, then print RESULT and exit normally.
static volatile std::sig_atomic_t gStop = 0;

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
        if ((step & 1023) == 0 && __shfl_sync(~0u, lane == 0 ? *(volatile int*)found : -1, 0) >= 0) break;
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
        if (cur == 0) atomicCAS(found, -1, walk);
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
        if ((step & 1023) == 0 && __shfl_sync(~0u, lane == 0 ? *(volatile int*)found : -1, 0) >= 0) break;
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
        if (cur == 0) atomicCAS(found, -1, walk);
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
            stop = (step & 1023) == 0 && *(volatile int*)found >= 0;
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
        if (cur == 0) atomicCAS(found, -1, walk);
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
            stop = (step & 1023) == 0 && *(volatile int*)found >= 0;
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
        if (cur == 0) atomicCAS(found, -1, walk);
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
            stop = cur == 0 || ((step & 255) == 0 && *(volatile int*)found >= 0);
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
            for (int e = 0; e < nNear[0]; e++)
                if (NEAR_D(0, e) < p.d && xs(s) % ++k == 0) pick = NEAR_I(0, e);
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
        if (key == ~0ull) continue;  // every move tabu
        int m = key & 0xFFFFFF, rank = (int)(key >> 40) - (1 << 20);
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
        if (cur == 0) atomicCAS(found, -1, walk);
    }
}
#undef NEAR_W
#undef NEAR_I
#undef NEAR_D

// ---------------------------------------------------------------------------------------------
// Maximality scan (-scan): enumerate all C(n,w) weight-w words and collect the ones at distance
// >= d from every word of a given code. Any such word extends the code for free. Thread i starts
// at the (i*chunk)-th combination in numeric (= colex) order, unranked with the combinatorial
// number system, then steps with Gosper's hack. The code sits in shared memory.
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

__global__ void scanKernel(int n, int w, int d, const uint64_t* code, int M, unsigned long long total,
                           unsigned long long chunk, const unsigned long long* C, uint64_t* out,
                           unsigned* nOut, unsigned cap) {
    extern __shared__ uint64_t sc[];
    for (int j = threadIdx.x; j < M; j += blockDim.x) sc[j] = code[j];
    __syncthreads();
    unsigned long long start = (blockIdx.x * (unsigned long long)blockDim.x + threadIdx.x) * chunk;
    if (start >= total) return;
    uint64_t x = unrank(start, n, w, C);
    int last = 0;  // code word that rejected the previous x: consecutive x differ in a few bits, so
                   // it usually rejects this one too (only reorders the test, same accepted set)
    for (unsigned long long k = 0; k < chunk && start + k < total; k++) {
        bool ok = M == 0 || popc(x ^ sc[last]) >= d;
        for (int j = 0; j < M && ok; j++)
            if (popc(x ^ sc[j]) < d) {
                ok = false;
                last = j;
            }
        if (ok) {
            unsigned slot = atomicAdd(nOut, 1);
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
                              unsigned* nOut, unsigned cap) {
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
            unsigned slot = atomicAdd(nOut, 1);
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
                               const unsigned long long* C, NearK* out, unsigned* nOut, unsigned cap,
                               unsigned long long offset) {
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
            unsigned slot = atomicAdd(nOut, 1);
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
                        size_t edgeCap) {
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
    while ((int)R.best.size() < target && !gStop && el() < secs) {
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
            stop = cur == 0 || ((step & 63) == 0 && *(volatile int*)found >= 0);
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
        if (cur == 0) atomicCAS(found, -1, walk);
    }
}

// Run the pool heuristic on `walks` blocks for up to `secs`; on success `sel` holds k pool indices.
static bool gpuPoolClique(const std::vector<uint64_t>& pool, int d, int k, double secs, int walks,
                          uint64_t seed, std::vector<int>& sel, int& bestCost) {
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
    for (long long t = 0; f < 0 && !gStop; t += 5000) {
        poolStep<<<walks, 128>>>(N, W, k, dConf, pw, t, 5000, dFound);
        CK(cudaMemcpy(&f, dFound, 4, cudaMemcpyDeviceToHost));
        if (std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count() > secs) break;
    }
    std::vector<int> hb(walks);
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

static void writeCode(const char* path, const Params& p, const std::vector<uint64_t>& w) {
    FILE* f = fopen(path, "w");
    fprintf(f, "# n=%d d=%d w=%d M=%d  (one word per line: positions of the 1s, 0-based)\n", p.n, p.d, p.w,
            p.M);
    for (auto x : w) {
        for (uint64_t y = x; y; y &= y - 1) fprintf(f, "%d%c", ctz(y), (y & (y - 1)) ? ' ' : '\n');
    }
    fclose(f);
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
    bool exact = false;
    bool mis = false;  // -mwis: solved by misILS (a heuristic), not ColorClique
    long long misIters = 0;
    double misBuild = 0;
    double t = 0, theta = 0;
    int ne = 0, c0 = 0, c1 = 0;
};

// All weight-w words at distance >= d from every word of `code` (GPU scan of all C(n,w) words).
// Returns false if the scan is too large or more than `cap` words are free.
static bool gpuFreeWords(const Params& p, const std::vector<uint64_t>& code, unsigned cap,
                         std::vector<uint64_t>& freeW) {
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
    if (total > 2e11 || code.size() * 8 > 96 * 1024) return false;
    const int threads = 256, blocks = 4096;
    unsigned long long chunk =
        (total + (unsigned long long)threads * blocks - 1) / ((unsigned long long)threads * blocks);
    uint64_t *dCode, *dOut;
    unsigned long long* dC;
    unsigned* dN;
    CK(cudaMalloc(&dCode, 8 * code.size() + 8));
    CK(cudaMalloc(&dOut, 8ull * cap));
    CK(cudaMalloc(&dC, 8 * Cb.size()));
    CK(cudaMalloc(&dN, 4));
    CK(cudaMemcpy(dCode, code.data(), 8 * code.size(), cudaMemcpyHostToDevice));
    CK(cudaMemcpy(dC, Cb.data(), 8 * Cb.size(), cudaMemcpyHostToDevice));
    CK(cudaMemset(dN, 0, 4));
    int sm = (int)(8 * code.size());
    CK(cudaFuncSetAttribute(scanKernel, cudaFuncAttributeMaxDynamicSharedMemorySize, sm));
    scanKernel<<<blocks, threads, sm>>>(p.n, p.w, p.d, dCode, (int)code.size(), total, chunk, dC, dOut, dN,
                                        cap);
    CK(cudaGetLastError());
    unsigned n;
    CK(cudaMemcpy(&n, dN, 4, cudaMemcpyDeviceToHost));
    bool ok = n <= cap;
    freeW.resize(std::min(n, cap));
    CK(cudaMemcpy(freeW.data(), dOut, 8 * freeW.size(), cudaMemcpyDeviceToHost));
    std::sort(freeW.begin(), freeW.end());  // the D-core pool in a fixed order, not the atomics' order
    cudaFree(dCode);
    cudaFree(dOut);
    cudaFree(dC);
    cudaFree(dN);
    return ok;
}

int main(int argc, char** argv) {
    std::signal(SIGTERM, [](int) { gStop = 1; });
    if (argc < 5) {
        fprintf(stderr,
                "usage: %s n d w M [-walks W] [-iters I] [-T0 t] [-T1 t] [-tabu] [-restart R] [-seed s] "
                "[-cpu] [-o file]\n  (full option list in the comment at the top of cwsa.cu)\n",
                argv[0]);
        return 2;
    }
    Params p{atoi(argv[1]), atoi(argv[2]), atoi(argv[3]), atoi(argv[4]), 10000000LL, 1.0f, 0.05f};
    int walks = 4096, restart = 1000000;
    uint64_t seed = 1;
    bool cpu = false, tabu = false, scan = false, exchange = false, weight = false;
    int lnsK = 0, ptk = -1, ptb = -1, tb = 256, nearCap = 512;  // ptk/ptb -1: chosen from M below
    bool check = false, slice = true, dquick = true;
    double dperiod = 0, dtheta = 0.9, dgpu = 3;
    double mwis = 0;                    // -mwis secs: MIS local search for pools too large for ColorClique
    int mwisCap = 60000;                // -mwiscap N: largest pool given to it
    bool pt = false, noreseed = false;  // -noreseed: D-core never restarts walks (ablation)
    float ptMin = 0.1f, ptMax = 1.5f;
    const char* out = "code.txt";
    const char* init = nullptr;
    double limit = 1e30;
    int keep = 1 << 30;
    const char* eliteOut = nullptr;  // -elite FILE: see the end of the GPU search
    bool complete = false;           // -complete: see "if (complete)" below
    for (int a = 5; a < argc; a++) {
        const char* valued[] = {"-walks",   "-iters",   "-T0",      "-T1",      "-seed", "-dcore",
                                "-dtheta",  "-dgpu",    "-ptk",     "-ptb",     "-tb",   "-mwis",
                                "-mwiscap", "-nearcap", "-lns",     "-restart", "-o",    "-init",
                                "-time",    "-keep",    "-threads", "-elite"};
        int needed = !strcmp(argv[a], "-pt") ? 2 : 0;
        for (const char* option : valued)
            if (!strcmp(argv[a], option)) needed = 1;
        if (a + needed >= argc) {
            fprintf(stderr, "missing value for %s\n", argv[a]);
            return 2;
        }
        if (!strcmp(argv[a], "-walks"))
            walks = atoi(argv[++a]);
        else if (!strcmp(argv[a], "-iters"))
            p.iters = (long long)atof(argv[++a]);
        else if (!strcmp(argv[a], "-T0"))
            p.T0 = atof(argv[++a]);
        else if (!strcmp(argv[a], "-T1"))
            p.T1 = atof(argv[++a]);
        else if (!strcmp(argv[a], "-seed"))
            seed = strtoull(argv[++a], 0, 10);
        else if (!strcmp(argv[a], "-cpu"))
            cpu = true;
        else if (!strcmp(argv[a], "-tabu"))
            tabu = true;
        else if (!strcmp(argv[a], "-dcore")) {
            tabu = true;
            dperiod = atof(argv[++a]);
        } else if (!strcmp(argv[a], "-dtheta"))
            dtheta = atof(argv[++a]);
        else if (!strcmp(argv[a], "-dgpu"))
            dgpu = atof(argv[++a]);
        else if (!strcmp(argv[a], "-ptk"))
            ptk = atoi(argv[++a]);
        else if (!strcmp(argv[a], "-ptb"))
            ptb = atoi(argv[++a]);
        else if (!strcmp(argv[a], "-tb"))
            tb = atoi(argv[++a]);
        else if (!strcmp(argv[a], "-mwis"))
            mwis = atof(argv[++a]);
        else if (!strcmp(argv[a], "-mwiscap"))
            mwisCap = atoi(argv[++a]);
        else if (!strcmp(argv[a], "-noquick"))
            dquick = false;
        else if (!strcmp(argv[a], "-noslice"))
            slice = false;
        else if (!strcmp(argv[a], "-nearcap"))
            nearCap = atoi(argv[++a]);
        else if (!strcmp(argv[a], "-check"))
            check = true;
        else if (!strcmp(argv[a], "-noreseed"))
            noreseed = true;
        else if (!strcmp(argv[a], "-pt")) {
            pt = true;
            ptMin = atof(argv[++a]);
            ptMax = atof(argv[++a]);
        } else if (!strcmp(argv[a], "-weight"))
            tabu = weight = true;
        else if (!strcmp(argv[a], "-scan"))
            scan = true;
        else if (!strcmp(argv[a], "-exchange"))
            scan = exchange = true;
        else if (!strcmp(argv[a], "-lns")) {
            scan = true;
            lnsK = std::min(KMAX, atoi(argv[++a]));
        } else if (!strcmp(argv[a], "-restart"))
            restart = (int)atof(argv[++a]);
        else if (!strcmp(argv[a], "-o"))
            out = argv[++a];
        else if (!strcmp(argv[a], "-init"))
            init = argv[++a];
        else if (!strcmp(argv[a], "-time"))
            limit = atof(argv[++a]);
        else if (!strcmp(argv[a], "-complete"))
            complete = true;
        else if (!strcmp(argv[a], "-elite"))
            eliteOut = argv[++a];
        else if (!strcmp(argv[a], "-keep"))
            keep = atoi(argv[++a]);
        else {
            fprintf(stderr, "unknown option %s\n", argv[a]);
            return 2;
        }
    }
    if (pt) tabu = false;  // -pt -dcore: PT walks with the difference core on top
    // PT kernel by M (RTX 4090, 2048 walks, benchmarks/throughput/README.md): warp per walk while the
    // resident walks' words fit in L2, else a block per walk; all variants follow the same search.
    if (ptk < 0) ptk = pt && p.M >= 1024 ? 2 : 0;
    if (ptb < 0) ptb = p.M < 2048 ? 128 : 256;
    if (ptk < 0 || ptk > 3 || (ptk && !pt) || (ptk == 1 && p.M > 4096) ||
        (ptk >= 2 && (ptb < 32 || ptb > 1024 || ptb % 32 || p.M > 64 * ptb)) || tb < 128 || tb > 1024 ||
        tb % 32 || nearCap < 1) {
        fprintf(stderr,
                "need -ptk 0..3 with -pt; -ptk 1: M<=4096; -ptk 2/3: -ptb multiple of 32 in 32..1024, "
                "M<=64*ptb; -tb multiple of 32 in 128..1024; -nearcap >= 1\n");
        return 2;
    }
    if (p.n < 2 || p.n > 64 || p.w < 1 || p.w >= p.n || p.d < 2 || (p.d & 1) || p.M < 2) {
        fprintf(stderr, "need 2<=n<=64, 1<=w<n, even d>=2, M>=2\n");
        return 2;
    }
    printf("n=%d d=%d w=%d M=%d iters/walk=%lld T0=%g T1=%g seed=%llu\n", p.n, p.d, p.w, p.M, p.iters, p.T0,
           p.T1, (unsigned long long)seed);
    auto t0 = std::chrono::steady_clock::now();
    auto secs = [&] { return std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count(); };
    std::vector<uint64_t> code;

    if (complete) {
        // -complete: complete the -init code (a backbone, e.g. the words most lineages agree on) to M
        // words directly: enumerate the pool of words compatible with all of it on the GPU, then pick
        // M - |B| pairwise compatible pool words (GPU pool heuristic, then exact clique on the host for
        // pools <= 2000; MIS local search for larger pools). Prints which part completed the code.
        if (!init) {
            fprintf(stderr, "-complete needs -init backbone\n");
            return 2;
        }
        std::vector<uint64_t> B = readCode(init, p);
        if (B.empty() || !verify(Params{p.n, p.d, p.w, (int)B.size(), 0, 0, 0}, B)) {
            fprintf(stderr, "-complete: backbone missing or not a legal code\n");
            return 2;
        }
        int need = p.M - (int)B.size();
        std::vector<uint64_t> pool;
        bool enumOk = need <= 0 || gpuFreeWords(p, B, 1u << 22, pool);
        printf("complete: backbone %zu, need %d, pool %zu%s, %.2fs\n", B.size(), need, pool.size(),
               enumOk ? "" : " (overflow)", secs());
        fflush(stdout);
        std::vector<int> sel;
        const char* how = nullptr;
        int got = 0;
        auto deadline = t0 + std::chrono::duration_cast<std::chrono::steady_clock::duration>(
                                 std::chrono::duration<double>(std::min(limit, 1e9)));
        if (need <= 0) {
            how = "backbone";
        } else if (enumOk && pool.size() <= 2000) {
            // a third of the time each: GPU pool heuristic, exact clique, then MIS local search when the
            // clique search ran out of budget (A(55,10,8) backbone 2392: clique stopped at 38 of 41).
            int gbest = -1;
            auto cqDeadline = t0 + std::chrono::duration_cast<std::chrono::steady_clock::duration>(
                                       std::chrono::duration<double>(std::min(2 * limit / 3, 1e9)));
            if (gpuPoolClique(pool, p.d, need, std::max(1.0, std::min(limit / 3, limit - secs())), 512, seed,
                              sel, gbest)) {
                how = "gpu";
                got = need;
            } else {
                ColorClique cq(pool, p.d, 100000000, cqDeadline);
                got = (int)cq.best.size();
                bool exact = cq.budget >= 0 && !cq.expired();
                printf("complete: GPU pool search best cost %d; exact clique %d of %d (%s)\n", gbest, got,
                       need, exact ? "exact" : "budget hit, lower bound");
                if (got >= need) {
                    sel.assign(cq.best.begin(), cq.best.begin() + need);
                    how = "clique";
                } else if (!exact && limit - secs() > 1) {
                    // half of what is left, so the release rounds below still get time
                    MisResult m = misILS(pool, p.d, need, (limit - secs()) / 2, seed, 200000000);
                    printf("complete: mwis %d of %d after %lld ILS iterations (graph build %.2fs)\n",
                           (int)m.best.size(), need, m.iters, m.buildSecs);
                    got = std::max(got, (int)m.best.size());
                    if ((int)m.best.size() >= need) {
                        sel.assign(m.best.begin(), m.best.begin() + need);
                        how = "mwis";
                    }
                }
            }
        } else if (enumOk && (int)pool.size() <= mwisCap) {
            MisResult m = misILS(pool, p.d, need, std::max(0.0, (limit - secs()) / 2), seed, 200000000);
            got = (int)m.best.size();
            printf("complete: mwis %d of %d after %lld ILS iterations (graph build %.2fs)\n", got, need,
                   m.iters, m.buildSecs);
            if (got >= need) {
                sel.assign(m.best.begin(), m.best.begin() + need);
                how = "mwis";
            }
        } else {
            printf("complete: pool too large (cap %d)\n", mwisCap);
        }
        // release rounds: when the pool cannot complete the backbone, free the R backbone words nearest
        // to a random pool word as well (a local destroy around the contested region) and complete
        // again with MIS local search, until time runs out.
        int rounds = 0, bestRel = need - got;
        std::vector<uint64_t> Bk = B;
        if (!how && need > 0 && enumOk && !pool.empty()) {
            std::mt19937_64 rng(seed ^ 0x5eed);
            int R = std::max(8, need / 2);
            while (!how && limit - secs() > 2) {
                uint64_t x = pool[rng() % pool.size()];
                std::vector<std::pair<int, int>> byDist;  // (distance to x + random tie-break, index)
                for (int i = 0; i < (int)B.size(); i++)
                    byDist.push_back(
                        {(2 * (p.w - __builtin_popcountll(B[i] & x))) * 1024 + (int)(rng() % 1024), i});
                std::nth_element(byDist.begin(), byDist.begin() + R, byDist.end());
                std::vector<char> drop(B.size(), 0);
                for (int k = 0; k < R; k++) drop[byDist[k].second] = 1;
                std::vector<uint64_t> B2, pool2;
                for (size_t i = 0; i < B.size(); i++)
                    if (!drop[i]) B2.push_back(B[i]);
                int need2 = p.M - (int)B2.size();
                rounds++;
                if (!gpuFreeWords(p, B2, 1u << 22, pool2) || (int)pool2.size() > mwisCap) continue;
                MisResult m =
                    misILS(pool2, p.d, need2, std::min(5.0, limit - secs()), seed + rounds, 20000000);
                bestRel = std::min(bestRel, need2 - (int)m.best.size());
                if ((int)m.best.size() >= need2) {
                    Bk = B2;
                    pool = pool2;
                    sel.assign(m.best.begin(), m.best.begin() + need2);
                    how = "release";
                }
            }
            printf("complete: %d release rounds (R=%d), best deficit %d\n", rounds, R, bestRel);
        }
        if (!how) {
            printf("RESULT found=0 best=%d secs=%.2f\n", std::min(need - got, bestRel), secs());
            return 1;
        }
        B = Bk;
        code = B;
        for (int i : sel) code.push_back(pool[i]);
        code.resize(std::min(code.size(), (size_t)p.M));
        if (!verify(p, code)) {
            printf("BUG: completed code fails verification\n");
            return 3;
        }
        writeCode(out, p, code);
        printf(
            "complete: backbone %zu + %d pool words  -> CODE COMPLETED by %s\nRESULT found=1 best=0 "
            "secs=%.2f\n",
            B.size(), (int)sel.size(), how, secs());
        printf("verified, written to %s\n", out);
        return 0;
    }
    if (scan) {  // extend the -init code with every word it can take for free (M argument is ignored)
        if (!init) {
            fprintf(stderr, "-scan needs -init file\n");
            return 2;
        }
        std::vector<uint64_t> base = readCode(init, p);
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
        unsigned* dN;
        CK(cudaMalloc(&dCode, 8 * M0));
        CK(cudaMalloc(&dOut, 8ull * cap));
        CK(cudaMalloc(&dC, 8 * Cb.size()));
        CK(cudaMalloc(&dN, 4));
        CK(cudaMemcpy(dCode, base.data(), 8 * M0, cudaMemcpyHostToDevice));
        CK(cudaMemcpy(dC, Cb.data(), 8 * Cb.size(), cudaMemcpyHostToDevice));
        CK(cudaMemset(dN, 0, 4));
        if (lnsK) {
            // LNS with exact repair: remove a set R of <= K code words chosen so that some words are
            // released together, pool = R + every profiled word whose conflict set is inside R, and
            // solve max clique on the pool. A clique of size |R|+1 is an improved code.
            const unsigned capK = 1u << 23;
            NearK* dK;
            CK(cudaMalloc(&dK, sizeof(NearK) * capK));
            CK(cudaFuncSetAttribute(profileKKernel, cudaFuncAttributeMaxDynamicSharedMemorySize, 8 * M0));
            auto expired = [&] { return gStop || secs() >= limit; };
            auto timeout = [&] {
                printf(
                    "lns: time limit reached during initialization/profile/repair\nRESULT found=0 best=%d\n",
                    M0);
                return 1;
            };
            // Bound each GPU launch so the host can enforce the end-to-end deadline during profiling.
            constexpr unsigned profileBlocks = 64, profileThreads = 128;
            constexpr unsigned long long batchWords = profileBlocks * profileThreads;
            unsigned nK = 0;
            for (unsigned long long offset = 0; offset < total; offset += batchWords) {
                if (expired()) return timeout();
                profileKKernel<<<profileBlocks, profileThreads, 8 * M0>>>(p.n, p.w, p.d, dCode, M0, lnsK,
                                                                          total, 1, dC, dK, dN, capK, offset);
                CK(cudaGetLastError());
                CK(cudaMemcpy(&nK, dN, 4, cudaMemcpyDeviceToHost));
                if (expired()) return timeout();
                if (nK > capK) break;
            }
            if (nK > capK) {
                fprintf(stderr, "profile overflow: %u words with <= %d conflicts\n", nK, lnsK);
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
            std::vector<int> hist(lnsK + 1, 0);
            for (int i = 0; i < (int)prof.size(); i++) {
                if ((i & 1023) == 0 && expired()) return timeout();
                hist[prof[i].cnt]++;
                for (int k = 0; k < prof[i].cnt; k++) byCode[prof[i].c[k]].push_back(i);
            }
            printf("profile: %llu words in %.2fs, by #conflicts:", total, secs());
            for (int k = 1; k <= lnsK; k++) printf(" %d:%d", k, hist[k]);
            printf("\n");
            fflush(stdout);
            if (prof.empty()) return 1;
            std::mt19937_64 rng(seed);
            std::vector<int> stamp(prof.size(), -1), gainHist(4, 0);
            long long iters = 0, skipped = 0, budgetHit = 0;
            while (secs() < limit && !gStop) {
                iters++;
                const NearK& u = prof[rng() % prof.size()];
                std::vector<int> R(u.c, u.c + u.cnt);
                for (int tries = 0; tries < 64 && (int)R.size() < lnsK; tries++) {
                    const auto& lst = byCode[R[rng() % R.size()]];
                    const NearK& v = prof[lst[rng() % lst.size()]];
                    if (popc(v.x ^ u.x) < p.d) continue;
                    std::vector<int> U = R;
                    for (int k = 0; k < v.cnt; k++)
                        if (std::find(U.begin(), U.end(), (int)v.c[k]) == U.end()) U.push_back(v.c[k]);
                    if ((int)U.size() <= lnsK) R = U;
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
                auto deadline = t0 + std::chrono::duration_cast<std::chrono::steady_clock::duration>(
                                         std::chrono::duration<double>(std::min(limit, 1e9)));
                ColorClique cq(pool, p.d, kLnsBudget, deadline);  // the D-core completion solver
                if (expired()) break;            // deadline inside a repair: still report the counters below
                if (cq.budget < 0) budgetHit++;  // best is then only a lower bound, not a proof
                const std::vector<int>& best = cq.best;
                gainHist[std::min(3, std::max(0, (int)best.size() - (int)R.size() + 1))]++;
                if (best.size() > R.size()) {
                    code.clear();
                    for (int j = 0; j < M0; j++)
                        if (std::find(R.begin(), R.end(), j) == R.end()) code.push_back(base[j]);
                    for (int i : best) code.push_back(pool[i]);
                    p.M = (int)code.size();
                    printf(
                        "lns: %zu-for-%zu exchange after %lld iterations, %.1fs: code %d -> %d\nRESULT "
                        "found=1 best=%d\n",
                        R.size(), best.size(), iters, secs(), M0, p.M, p.M);
                    if (!verify(p, code)) {
                        printf("BUG: LNS code fails verification\n");
                        return 3;
                    }
                    writeCode(out, p, code);
                    printf("verified, written to %s\n", out);
                    return 0;
                }
            }
            printf(
                "lns: %lld iterations in %.1fs (%lld pools > %zu skipped, %lld hit the node budget), "
                "clique-|R| histogram: <0:%d =0:%d\n",
                iters, secs(), skipped, kLnsPoolCap, budgetHit, gainHist[0], gainHist[1]);
            printf("RESULT found=0 best=%d\n", M0);
            return 1;
        }
        if (exchange) {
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
            unsigned nNear;
            CK(cudaMemcpy(&nNear, dN, 4, cudaMemcpyDeviceToHost));
            if (nNear > cap2) {
                fprintf(stderr, "profile overflow: %u words with <= 2 conflicts\n", nNear);
                return 2;
            }
            std::vector<Near2> nb(nNear);
            CK(cudaMemcpy(nb.data(), dNear, sizeof(Near2) * nNear, cudaMemcpyDeviceToHost));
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
                printf("%s exchange: code %d -> %d\nRESULT found=1 best=%d\n", kind, M0, p.M, p.M);
                if (!verify(p, code)) {
                    printf("BUG: exchanged code fails verification\n");
                    return 3;
                }
                writeCode(out, p, code);
                printf("verified, written to %s\n", out);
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
                "best=%d\n",
                M0);
            return 1;
        }
        CK(cudaFuncSetAttribute(scanKernel, cudaFuncAttributeMaxDynamicSharedMemorySize, 8 * M0));
        scanKernel<<<blocks, threads, 8 * M0>>>(p.n, p.w, p.d, dCode, M0, total, chunk, dC, dOut, dN, cap);
        CK(cudaGetLastError());
        unsigned nFree;
        CK(cudaMemcpy(&nFree, dN, 4, cudaMemcpyDeviceToHost));
        std::vector<uint64_t> freeW(std::min(nFree, cap));
        CK(cudaMemcpy(freeW.data(), dOut, 8 * freeW.size(), cudaMemcpyDeviceToHost));
        std::sort(freeW.begin(), freeW.end());  // atomics give a scheduling-dependent order
        // ponytail: greedy in numeric order; a max independent set over the free words could add more
        code = base;
        for (uint64_t x : freeW) {
            bool ok = true;
            for (int j = M0; j < (int)code.size() && ok; j++) ok = popc(x ^ code[j]) >= p.d;
            if (ok) code.push_back(x);
        }
        p.M = (int)code.size();
        printf("scan: %llu words in %.2fs, %u free (cap %u), code %d -> %d\n", total, secs(), nFree, cap, M0,
               p.M);
        printf("RESULT found=%d best=%d\n", p.M > M0, p.M);
        if (p.M == M0) return 1;
        if (!verify(p, code)) {
            printf("BUG: extended code fails verification\n");
            return 3;
        }
        writeCode(out, p, code);
        printf("verified, written to %s\n", out);
        return 0;
    }

    if (cpu) {
        long long t = cpuAnneal(p, seed, code);
        double el = secs();
        printf("cpu: %s after %lld moves, %.2fs, %.3g moves/s\n", t >= 0 ? "FOUND" : "not found",
               t >= 0 ? t : p.iters, el, (t >= 0 ? t : p.iters) / el);
        if (t < 0) return 1;
    } else {
        uint64_t *W, *rng;
        int *C, *cost, *found;
        CK(cudaMalloc(&W, sizeof(uint64_t) * walks * p.M));
        CK(cudaMalloc(&C, sizeof(int) * walks * p.M));
        CK(cudaMalloc(&rng, sizeof(uint64_t) * walks));
        CK(cudaMalloc(&cost, sizeof(int) * walks));
        CK(cudaMalloc(&found, sizeof(int)));
        CK(cudaMemset(found, 0xff, sizeof(int)));
        int threads = 256, blocks = (walks * 32 + threads - 1) / threads;
        Walks st{W, C, nullptr, rng, cost, nullptr, nullptr, nullptr, 0, nullptr, nullptr};
        if (init) {
            if (!tabu && !pt) {
                fprintf(stderr, "-init needs -tabu, -dcore or -pt\n");
                return 2;
            }
            std::vector<uint64_t> sw = readCode(init, p);
            if (sw.empty()) return 2;
            st.seedK = (int)std::min({sw.size(), (size_t)p.M, (size_t)keep});
            uint64_t* dsw;
            CK(cudaMalloc(&dsw, sizeof(uint64_t) * st.seedK));
            CK(cudaMemcpy(dsw, sw.data(), sizeof(uint64_t) * st.seedK, cudaMemcpyHostToDevice));
            st.seedW = dsw;
            printf("seed: %zu words from %s, keeping %d, adding %d\n", sw.size(), init, st.seedK,
                   p.M - st.seedK);
        }
        st.nearCap = std::min(p.M, nearCap);
        const size_t ptSmem = (size_t)8 * p.M + 4 * ((p.M + 31) / 32);  // -ptk 3
        st.slice = slice;
        size_t smem = ((size_t)2 * st.nearCap * (8 + 2 + 1) + 3) / 4 * 4 +
                      (slice ? (size_t)4 * (2 * p.n + 2) * ((st.nearCap + 31) / 32) : 0);
        if (tabu || pt) {  // -pt reuses the tabu walks' (seeded) initialisation
            int maxSmem;
            CK(cudaDeviceGetAttribute(&maxSmem, cudaDevAttrMaxSharedMemoryPerBlockOptin, 0));
            if (tabu && (p.M > 65535 ||
                         smem + 4096 > (size_t)maxSmem)) {  // only tabu keeps near lists in shared memory
                fprintf(stderr,
                        "M=%d / -nearcap %d too large for the shared-memory near lists (%zu of %d bytes)\n",
                        p.M, st.nearCap, smem, maxSmem);
                return 2;
            }
            if (tabu && st.nearCap < p.M) {
                CK(cudaMalloc(&st.gNearW, sizeof(uint64_t) * walks * 2 * p.M));
                CK(cudaMalloc(&st.gNearI, sizeof(unsigned short) * walks * 2 * p.M));
                CK(cudaMalloc(&st.gNearD, walks * 2 * p.M));
            }
            // tabu memory is walks*M*n ints (GBs at large M); PT never reads it
            if (tabu) CK(cudaMalloc(&st.tabu, sizeof(int) * walks * p.M * p.n));
            CK(cudaMalloc(&st.best, sizeof(int) * walks));
            CK(cudaMalloc(&st.lastImp, sizeof(long long) * walks));
            if (weight) CK(cudaMalloc(&st.omega, sizeof(int) * walks * p.M));
            if (dperiod > 0) CK(cudaMalloc(&st.bestW, sizeof(uint64_t) * walks * p.M));
            if (tabu)
                CK(cudaFuncSetAttribute(tabuKernel, cudaFuncAttributeMaxDynamicSharedMemorySize, (int)smem));
            if (pt && ptk == 3) {
                if (ptSmem + 1024 > (size_t)maxSmem) {
                    fprintf(stderr, "M=%d too large for -ptk 3 (%zu of %d bytes of shared memory)\n", p.M,
                            ptSmem, maxSmem);
                    return 2;
                }
                CK(cudaFuncSetAttribute(ptSmemKernel, cudaFuncAttributeMaxDynamicSharedMemorySize,
                                        (int)ptSmem));
            }
            tabuInit<<<walks, 128>>>(p, st, seed);
            if (tabu) {
                threads = tb;
                blocks = walks;
            }
        } else {
            initKernel<<<blocks, threads>>>(p, walks, W, C, rng, cost, seed);
        }
        CK(cudaGetLastError());
        std::vector<int> hc(walks);
        int f = -1, chunk = tabu || pt ? 2000 : 20000;
        // Parallel tempering: ladders of PTL walks with geometric temperatures ptMin..ptMax; after
        // every chunk, neighbouring temperatures of a ladder swap (only the temperature labels move)
        // with probability min(1, exp((1/T_k - 1/T_k+1) (E_k - E_k+1))), alternating even/odd pairs.
        const int PTL = std::min(32, walks);
        std::vector<float> ladder(PTL), hTw(walks);
        std::vector<int> atTemp(walks);  // atTemp[g*PTL + k] = walk holding temperature k in ladder g
        float* dTw = nullptr;
        std::mt19937_64 ptRng(seed);
        long long ptTried = 0, ptSwapped = 0;
        if (pt) {
            for (int k = 0; k < PTL; k++)
                ladder[k] = ptMin * powf(ptMax / ptMin, PTL > 1 ? (float)k / (PTL - 1) : 0.f);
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
        for (; t < p.iters && f < 0 && coreCode.empty() && secs() < limit && !gStop; t += chunk) {
            if (tabu)
                tabuKernel<<<blocks, threads, smem>>>(p, walks, st, t, chunk, restart, found);
            else if (pt && ptk == 1)
                ptWarpKernel<<<blocks, threads>>>(p, walks, W, C, rng, cost, chunk, found, dTw, st.best,
                                                  st.bestW);
            else if (pt && ptk == 2)
                ptBlockKernel<<<walks, ptb>>>(p, walks, W, C, rng, cost, chunk, found, dTw, st.best,
                                              st.bestW);
            else if (pt && ptk == 3)
                ptSmemKernel<<<walks, ptb, ptSmem>>>(p, walks, W, C, rng, cost, chunk, found, dTw, st.best,
                                                     st.bestW);
            else
                annealKernel<<<blocks, threads>>>(p, walks, W, C, rng, cost, t, chunk, found, dTw,
                                                  pt ? st.best : nullptr, pt ? st.bestW : nullptr);
            CK(cudaGetLastError());
            CK(cudaMemcpy(&f, found, sizeof(int), cudaMemcpyDeviceToHost));
            if (pt && f < 0) {
                CK(cudaMemcpy(hc.data(), cost, sizeof(int) * walks, cudaMemcpyDeviceToHost));
                for (int g = 0; g + PTL <= walks; g += PTL)
                    for (int k = (int)((t / chunk) & 1); k + 1 < PTL; k += 2) {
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
                printf("  t=%lld  best cost=%d  %.1fs  %.3g moves/s\n", t + chunk, best, lastPrint,
                       (double)(t + chunk) * walks / lastPrint);
                fflush(stdout);
            }
            if ((tabu || pt) && dperiod > 0 && f < 0) {
                // Difference core across walks (CHILS D-core / CMSA idea, new for code search):
                // words present in >= dtheta of the elite walks (lowest best cost, using each walk's
                // best snapshot) form a backbone B, made pairwise compatible greedily; a GPU scan gives
                // the pool of all words compatible with B, and an exact max clique (MCQ, on a host
                // thread so the GPU keeps searching) decides whether B extends to M words.
                // Proven-dead backbones raise theta; otherwise even walks restart from B with their
                // best forgotten (odd walks keep their trajectories for diversity).
                // ponytail: restarted walks may still move backbone words; freezing B would shrink
                // the move scan, add it if the core step proves useful.
                auto reseed = [&](const std::vector<uint64_t>& B) {
                    printf("  dcore %.1fs: reseed walks from backbone %zu\n", secs(), B.size());
                    if (dSeedB) cudaFree(dSeedB);
                    CK(cudaMalloc(&dSeedB, 8 * B.size()));
                    CK(cudaMemcpy(dSeedB, B.data(), 8 * B.size(), cudaMemcpyHostToDevice));
                    st.seedW = dSeedB;
                    st.seedK = (int)B.size();
                    if (pt) {  // restart the hotter half of every ladder from the backbone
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
                if (coreJob.valid() &&
                    coreJob.wait_for(std::chrono::seconds(0)) == std::future_status::ready) {
                    CoreResult R = coreJob.get();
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
                    if (R.mis)
                        printf("  dcore mwis: graph build %.2fs, %lld ILS iterations\n", R.misBuild,
                               R.misIters);
                    fflush(stdout);
                    if (dead)
                        dtheta = 1 - (1 - dtheta) / 2;
                    else if (coreCode.empty() && !noreseed)
                        reseed(R.B);
                }
                // no new round if its (uninterruptible) pool enumeration would end past -time
                if (!coreJob.valid() && coreCode.empty() && !gStop && secs() - lastCore > dperiod &&
                    secs() + lastEnum < limit) {
                    lastCore = secs();
                    double tc0 = secs();  // stage timing, printed as "dcore stages"
                    std::vector<uint64_t> allW((size_t)walks * p.M);  // each walk's best code so far
                    CK(cudaMemcpy(allW.data(), st.bestW, 8 * allW.size(), cudaMemcpyDeviceToHost));
                    double tc1 = secs();
                    CK(cudaMemcpy(hc.data(), st.best, sizeof(int) * walks, cudaMemcpyDeviceToHost));
                    for (int i = 0; i < walks; i++) hostBestEver = std::min(hostBestEver, hc[i]);
                    std::vector<int> order(walks);
                    for (int i = 0; i < walks; i++) order[i] = i;
                    std::sort(order.begin(), order.end(), [&](int a, int b) { return hc[a] < hc[b]; });
                    int ne = 0;
                    while (ne < walks / 2 && (ne < 8 || hc[order[ne]] <= hc[order[0]] + 1)) ne++;
                    std::unordered_map<uint64_t, int> freq;
                    for (int e = 0; e < ne; e++)
                        for (int j = 0; j < p.M; j++) freq[allW[(size_t)order[e] * p.M + j]]++;
                    std::vector<std::pair<int, uint64_t>> fw;
                    for (auto& [x, c] : freq)
                        if (c >= dtheta * ne) fw.push_back({c, x});
                    std::sort(fw.rbegin(), fw.rend());
                    double tc2 = secs();
                    CoreResult R;
                    R.t = secs();
                    R.theta = dtheta;
                    R.ne = ne;
                    R.c0 = hc[order[0]];
                    R.c1 = hc[order[ne - 1]];
                    for (auto& [c, x] : fw) {
                        bool ok = true;
                        for (auto y : R.B)
                            if (popc(x ^ y) < p.d) {
                                ok = false;
                                break;
                            }
                        if (ok) R.B.push_back(x);
                    }
                    double tc3 = secs();
                    bool enumOk = gpuFreeWords(p, R.B, 1u << 20, R.pool);
                    bool small = enumOk && R.pool.size() <= 2000;
                    bool misOk = !small && enumOk && mwis > 0 && (int)R.pool.size() <= mwisCap;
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
                    if (small && needN > 0 && dgpu > 0 && dquick) {
                        double tq = secs();
                        ColorClique q(R.pool, p.d, 100000);
                        quick = q.budget >= 0;
                        printf("  dcore stages: quick exact check %.4fs, %s\n", secs() - tq,
                               quick ? "settled, GPU pool search skipped" : "budget hit");
                    }
                    if (needN <= 0) {  // the backbone (pairwise compatible, weight w) is itself a code
                        coreCode.assign(R.B.begin(), R.B.begin() + p.M);
                        printf("  dcore %.1fs: backbone of %zu words is already a code  -> CODE COMPLETED\n",
                               secs(), R.B.size());
                    } else if (small && dgpu > 0 && !quick &&
                               gpuPoolClique(R.pool, p.d, needN,
                                             std::min(dgpu, std::max(0.0, limit - secs())), 512,
                                             seed + (uint64_t)(secs() * 1000), sel, gbest)) {
                        coreCode = R.B;
                        for (int i : sel) coreCode.push_back(R.pool[i]);
                        printf(
                            "  dcore %.1fs: theta %.3f, backbone %zu, need %d, pool %zu: GPU pool search "
                            "found it  -> CODE COMPLETED\n",
                            secs(), dtheta, R.B.size(), needN, R.pool.size());
                    } else if (small) {
                        if (dgpu > 0 && !quick)
                            printf(
                                "  dcore %.1fs: GPU pool search (%gs) best cost %d for need %d of pool %zu; "
                                "MCQ on host\n",
                                secs(), dgpu, gbest, needN, R.pool.size());
                        fflush(stdout);
                        int d = p.d;
                        coreJob = std::async(std::launch::async, [R, d]() mutable {
                            ColorClique cq(R.pool, d, 10000000);
                            R.clique = cq.best;
                            R.exact = cq.budget >= 0;
                            return R;
                        });
                    } else if (misOk && needN > 0) {
                        printf(
                            "  dcore %.1fs: theta %.3f, backbone %zu, need %d, pool %zu: MWIS search on "
                            "host\n",
                            secs(), dtheta, R.B.size(), needN, R.pool.size());
                        fflush(stdout);
                        int d = p.d;
                        double ms = std::min(mwis, std::max(0.0, limit - secs()));
                        uint64_t ms_seed = seed + (uint64_t)(secs() * 1000);
                        coreJob = std::async(std::launch::async, [R, d, needN, ms, ms_seed]() mutable {
                            MisResult m = misILS(R.pool, d, needN, ms, ms_seed, 200000000);
                            R.clique = m.best;
                            R.exact = false;
                            R.mis = true;
                            R.misIters = m.iters;
                            R.misBuild = m.buildSecs;
                            return R;
                        });
                    } else {
                        printf(
                            "  dcore %.1fs: theta %.3f, backbone %zu, pool %zu too large for exact clique, "
                            "%s\n",
                            secs(), dtheta, R.B.size(), R.pool.size(), noreseed ? "no reseed" : "reseeding");
                        if (!R.B.empty() && !noreseed) reseed(R.B);
                    }
                }
            }
        }
        // Past -time (or found): stop a pending host clique job the way SIGTERM does, instead of
        // waiting for its node budget when coreJob goes out of scope.
        gStop = 1;
        double el = secs();
        CK(cudaMemcpy(hc.data(), cost, sizeof(int) * walks, cudaMemcpyDeviceToHost));
        int best = hc[0];
        for (int x : hc) best = x < best ? x : best;
        printf("gpu: %s, %d walks x %lld moves, %.2fs, %.3g moves/s\n", f >= 0 ? "FOUND" : "not found", walks,
               t, el, (double)t * walks / el);
        if (pt)
            printf("pt: %d ladders of %d, T %.3g..%.3g, swap acceptance %.1f%%\n", walks / PTL, PTL, ptMin,
                   ptMax, 100.0 * ptSwapped / std::max(1ll, ptTried));
        // Tabu and PT walks wander, so also report the lowest cost any walk reached (st.best keeps
        // each walk's historical best; hostBestEver keeps what D-core reseeds reset).
        int bestEver = best;
        if (tabu || pt) {
            std::vector<int> hb(walks);
            CK(cudaMemcpy(hb.data(), st.best, sizeof(int) * walks, cudaMemcpyDeviceToHost));
            for (int x : hb) bestEver = x < bestEver ? x : bestEver;
            bestEver = std::min(bestEver, hostBestEver);
        }
        if (check) {  // -check: equal hashes <=> two kernel variants left every walk in the same state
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
        if (eliteOut && f < 0 && coreCode.empty()) {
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
            std::sort(ord.begin(), ord.end(), [&](int a, int b) { return ec[a] < ec[b]; });
            int tries = (int)std::max(1.0, std::min(64.0, 4e8 / ((double)p.M * p.M)));
            std::vector<uint64_t> bestCode;
            for (int e = 0; e < tries && e < walks; e++) {
                std::vector<uint64_t> c(aw.begin() + (size_t)ord[e] * p.M,
                                        aw.begin() + (size_t)(ord[e] + 1) * p.M);
                std::vector<int> cc(c.size(), 0);
                for (size_t i = 0; i < c.size(); i++)
                    for (size_t j = i + 1; j < c.size(); j++)
                        if (popc(c[i] ^ c[j]) < p.d) cc[i]++, cc[j]++;
                while (true) {
                    size_t bi = 0;
                    for (size_t i = 1; i < c.size(); i++)
                        if (cc[i] > cc[bi]) bi = i;
                    if (cc[bi] == 0) break;
                    for (size_t j = 0; j < c.size(); j++)
                        if (j != bi && popc(c[bi] ^ c[j]) < p.d) cc[j]--;
                    c[bi] = c.back();
                    cc[bi] = cc.back();
                    c.pop_back();
                    cc.pop_back();
                }
                if (c.size() > bestCode.size()) bestCode = c;
            }
            Params q = p;
            q.M = (int)bestCode.size();
            if (q.M >= p.M - 1 && verify(q, bestCode)) {
                writeCode(eliteOut, q, bestCode);
                printf("elite: legal code of %d words (from walk cost %d) written to %s\n", q.M, ec[ord[0]],
                       eliteOut);
            } else {
                printf("elite: largest legal subcode has %d words, not written\n", q.M);
            }
        }
        printf("RESULT found=%d best=%d bestEver=%d moves=%lld secs=%.2f%s\n", f >= 0 || !coreCode.empty(),
               best, bestEver, t, el, coreCode.empty() ? "" : " (completed by difference core)");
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
        if (!coreCode.empty())
            code = coreCode;
        else if (f < 0)
            return 1;
        else {
            code.resize(p.M);
            CK(cudaMemcpy(code.data(), W + (size_t)f * p.M, sizeof(uint64_t) * p.M, cudaMemcpyDeviceToHost));
        }
    }
    if (!verify(p, code)) {
        printf("BUG: reported code fails verification\n");
        return 3;
    }
    writeCode(out, p, code);
    printf("verified, written to %s\n", out);
    return 0;
}
