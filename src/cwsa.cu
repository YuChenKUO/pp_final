// Simulated annealing search for binary constant-weight codes: find M words of length n,
// weight w, pairwise Hamming distance >= d (a lower bound A(n,d,w) >= M).
//
// Cost = sum over pairs of max(0, d - dist)/2  (0 <=> valid code; duplicates are penalised too).
// Move = in one word, swap a 1-bit with a 0-bit (keeps weight w).
// GPU: one warp per independent walk, lanes split the O(M) delta evaluation.
//
// -share K [-shareall] [-shareevery N] (needs -pt): share partial structure between walks, see cwsa_cpu.cpp.
// Usage: ./cwsa n d w M [-walks 4096] [-iters 1e7] [-T0 1.0] [-T1 0.05] [-seed 1] [-cpu] [-o code.txt]
#include <algorithm>
#include <cctype>
#include <chrono>
#include <cmath>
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

// ponytail: words/conf live in global memory (L1/L2-cached). Next steps: shared-memory words,
// several candidate moves per step, caching the per-j pen deltas instead of recomputing on accept.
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

// ---------------------------------------------------------------------------------------------
// Bit-swap tabu search (Rosin, arXiv 2603.00174): each step pick a conflicting pair (x, y), scan
// all w*(n-w) swaps of both words, take the best non-tabu one (aspiration if it beats the walk's
// best), forbid touching the two swapped bits of that word for rand(5..15) steps, restart after
// `restart` steps without improvement.
// GPU: one block per walk. Only words at distance <= d from the moved word can change penalty
// (a swap moves a distance by at most 2), so the block first builds that "near" list in shared
// memory, then threads split the swaps and argmin is a single 64-bit atomicMin on
// (delta, random tie-break, move id).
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
};

// Host side of -share: one sharing round over walks [g0, g1), on copies of the device arrays W (walks x M
// words), C (conflicts per word) and cost. The walks' best / bestW are left alone (the kernel refreshes
// them). Same procedure as cwsa_cpu.cpp's shareRound.
static void setWord(const Params& p, uint64_t* w, int* c, int& cur, int i, uint64_t nw) {
    uint64_t old = w[i];
    int delta = 0;
    for (int j = 0; j < p.M; j++)
        if (j != i) {
            int dj = pen(nw, w[j], p.d) - pen(old, w[j], p.d);
            c[j] += dj;
            delta += dj;
        }
    w[i] = nw;
    c[i] += delta;
    cur += delta;
}

static void shareRound(const Params& p, std::vector<uint64_t>& W, std::vector<int>& C, std::vector<int>& cur,
                       const std::vector<float>& Tw, int g0, int g1, int K, std::mt19937_64& rng,
                       long long& tried, long long& taken) {
    int n = g1 - g0, nd = std::max(1, n / 4), M = p.M;
    std::vector<int> ord(n);
    for (int i = 0; i < n; i++) ord[i] = g0 + i;
    std::sort(ord.begin(), ord.end(), [&](int a, int b) { return cur[a] < cur[b]; });
    std::unordered_map<uint64_t, int> freq;
    for (int e = 0; e < nd; e++)
        for (int j = 0; j < M; j++)
            if (C[(size_t)ord[e] * M + j] == 0) freq[W[(size_t)ord[e] * M + j]]++;
    std::vector<std::pair<int, uint64_t>> fw;
    for (auto& [x, c] : freq) fw.push_back({c, x});
    std::sort(fw.rbegin(), fw.rend());
    std::vector<uint64_t> pool;  // top-scored words, mutually compatible (donors can disagree)
    for (auto& [c, x] : fw) {
        bool ok = true;
        for (uint64_t y : pool)
            if (popc(x ^ y) < p.d) {
                ok = false;
                break;
            }
        if (ok) pool.push_back(x);
        if ((int)pool.size() >= 4 * K) break;
    }
    if ((int)pool.size() < K) return;
    for (int e = nd; e < n; e++) {
        int r = ord[e];
        uint64_t* w = &W[(size_t)r * M];
        int* c = &C[(size_t)r * M];
        std::shuffle(pool.begin(), pool.end(), rng);
        std::vector<uint64_t> in;
        for (uint64_t x : pool) {
            if ((int)in.size() == K) break;
            if (std::find(w, w + M, x) == w + M) in.push_back(x);
        }
        if (in.empty()) continue;
        std::vector<int> pos(M);
        for (int j = 0; j < M; j++) pos[j] = j;
        std::partial_sort(pos.begin(), pos.begin() + in.size(), pos.end(),
                          [&](int a, int b) { return c[a] > c[b]; });
        int before = cur[r];
        std::vector<uint64_t> old(in.size());
        for (size_t q = 0; q < in.size(); q++) {
            old[q] = w[pos[q]];
            setWord(p, w, c, cur[r], pos[q], in[q]);
        }
        int delta = cur[r] - before;
        tried++;
        if (delta <= 0 || std::uniform_real_distribution<double>(0, 1)(rng) < exp(-delta / Tw[r])) {
            taken++;
        } else {
            for (size_t q = in.size(); q-- > 0;) setWord(p, w, c, cur[r], pos[q], old[q]);
        }
    }
}

// (Re)start a walk. Without a seed code: M random words. With one: its first K words, then each
// remaining word is the least-penalty of blockDim.x random candidates (Echols' seeding, done in
// parallel); different walks get different fills.
__device__ void blockRestart(const Params& p, const Walks& st, uint64_t* w, int* c, int* tb, int* om,
                             uint64_t& s, int* curOut) {
    __shared__ int sum;
    __shared__ unsigned long long bestKey;
    __shared__ uint64_t cand[256];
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
            uint64_t x = randWord(ls, p.n, p.w);
            cand[threadIdx.x] = x;
            unsigned long long pj = 0;
            for (int k = 0; k < j; k++) pj += pen(x, w[k], p.d);
            atomicMin(&bestKey, pj << 32 | (xs(ls) & 0xFFFFFF00ull) | threadIdx.x);
            __syncthreads();
            if (threadIdx.x == 0) w[j] = cand[bestKey & 255];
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
                 st.tabu + (size_t)walk * p.M * p.n, st.omega ? st.omega + (size_t)walk * p.M : nullptr, s,
                 &cur);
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
                 st.tabu + (size_t)walk * p.M * p.n, st.omega ? st.omega + (size_t)walk * p.M : nullptr, s,
                 &cur);
    if (threadIdx.x == 0) {
        st.rng[walk] = s;
        st.cost[walk] = st.best[walk] = cur;
    }
    if (st.bestW)
        for (int j = threadIdx.x; j < p.M; j += blockDim.x)
            st.bestW[(size_t)walk * p.M + j] = st.W[(size_t)walk * p.M + j];
}

// Collect words at distance <= d from x (excluding index self) into the near list.
__device__ void buildNear(const Params& p, const uint64_t* w, int self, uint64_t x, uint64_t* nw,
                          unsigned short* ni, unsigned char* nd, int* cnt) {
    for (int j = threadIdx.x; j < p.M; j += blockDim.x) {
        int dist = popc(x ^ w[j]);
        if (j != self && dist <= p.d) {
            int k = atomicAdd(cnt, 1);
            nw[k] = w[j];
            ni[k] = j;
            nd[k] = (unsigned char)dist;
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
    uint64_t* nearW = (uint64_t*)smem;                           // [2][M]
    unsigned short* nearI = (unsigned short*)(nearW + 2 * p.M);  // [2][M]
    unsigned char* nearD = (unsigned char*)(nearI + 2 * p.M);    // [2][M]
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
        buildNear(p, w, who[0], word[0], nearW, nearI, nearD, &nNear[0]);
        __syncthreads();
        if (tid == 0) {  // partner: a random word in conflict with x, if any
            int k = 0, pick = -1;
            for (int e = 0; e < nNear[0]; e++)
                if (nearD[e] < p.d && xs(s) % ++k == 0) pick = nearI[e];
            who[1] = pick;
            if (pick >= 0) word[1] = w[pick];
        }
        __syncthreads();
        int nsel = who[1] >= 0 ? 2 : 1;
        if (nsel == 2) buildNear(p, w, who[1], word[1], nearW + p.M, nearI + p.M, nearD + p.M, &nNear[1]);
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
        for (int m = tid; m < nsel * S; m += blockDim.x) {
            int sel = m / S, k = m % S;
            int pb = ones[sel][k / (p.n - p.w)], qb = zeros[sel][k % (p.n - p.w)];
            int delta = 0, wdelta = 0;
            const uint64_t* nw = nearW + sel * p.M;
            const unsigned char* nd = nearD + sel * p.M;
            const unsigned short* ni = nearI + sel * p.M;
            for (int e = 0; e < nNear[sel]; e++) {
                int d0 = nd[e];
                int d1 = d0 + ((nw[e] >> pb & 1) ? 1 : -1) + ((nw[e] >> qb & 1) ? -1 : 1);
                int dp = penD(d1, p.d) - penD(d0, p.d);
                delta += dp;
                if (om && dp) wdelta += dp * (ox[sel] + om[ni[e]]);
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
        const uint64_t* nw = nearW + sel * p.M;
        for (int e = tid; e < nNear[sel]; e += blockDim.x) {
            int d0 = nearD[sel * p.M + e];
            int d1 = d0 + ((nw[e] >> pb & 1) ? 1 : -1) + ((nw[e] >> qb & 1) ? -1 : 1);
            int dp = penD(d1, p.d) - penD(d0, p.d);
            c[nearI[sel * p.M + e]] += dp;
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
    for (unsigned long long k = 0; k < chunk && start + k < total; k++) {
        bool ok = true;
        for (int j = 0; j < M && ok; j++) ok = popc(x ^ sc[j]) >= d;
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
                               const unsigned long long* C, NearK* out, unsigned* nOut, unsigned cap) {
    extern __shared__ uint64_t sc[];
    for (int j = threadIdx.x; j < M; j += blockDim.x) sc[j] = code[j];
    __syncthreads();
    unsigned long long start = (blockIdx.x * (unsigned long long)blockDim.x + threadIdx.x) * chunk;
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

// Exact maximum independent set in the compatibility graph of `pool` (words at distance >= d are
// adjacent = compatible), i.e. a maximum clique. Simple branch and bound, fine for pools <= ~300.
static void maxClique(const std::vector<uint64_t>& pool, int d, std::vector<int>& cur, std::vector<int> cand,
                      std::vector<int>& best, long long& budget) {
    if (--budget < 0) return;
    if (cur.size() > best.size()) best = cur;
    while (!cand.empty()) {
        if (cur.size() + cand.size() <= best.size()) return;
        int v = cand.back();
        cand.pop_back();
        std::vector<int> next;
        for (int u : cand)
            if (popc(pool[u] ^ pool[v]) >= d) next.push_back(u);
        cur.push_back(v);
        maxClique(pool, d, cur, next, best, budget);
        cur.pop_back();
    }
}

// Maximum clique with greedy-colouring bounds and bitsets (Tomita & Seki's MCQ), for the dense
// compatibility graphs of difference-core pools (hundreds of words, cliques of ~100).
struct ColorClique {
    int n, W;
    std::vector<uint64_t> adj;  // n rows of W words
    std::vector<int> best, cur;
    long long budget;
    ColorClique(const std::vector<uint64_t>& pool, int d, long long b)
        : n((int)pool.size()), W((n + 63) / 64), budget(b) {
        adj.assign((size_t)n * W, 0);
        for (int i = 0; i < n; i++)
            for (int j = 0; j < n; j++)
                if (i != j && popc(pool[i] ^ pool[j]) >= d) adj[(size_t)i * W + j / 64] |= 1ull << (j % 64);
        std::vector<uint64_t> P(W, 0);
        for (int i = 0; i < n; i++) P[i / 64] |= 1ull << (i % 64);
        expand(P);
    }
    void expand(std::vector<uint64_t> P) {
        if (--budget < 0) return;
        std::vector<int> order, color;  // greedy colouring of P: color[i] bounds cliques among order[0..i]
        std::vector<uint64_t> Q = P;
        for (int k = 1;; k++) {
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
            if ((int)cur.size() + color[i] <= (int)best.size() || budget < 0) return;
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
        if (key == ~0ull) continue;
        int v = (int)(key & 0xFFFFFF), delta = (int)(key >> 40) - (1 << 20);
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
    for (long long t = 0; f < 0; t += 5000) {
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
    std::vector<uint64_t> w;
    FILE* f = fopen(path, "r");
    if (!f) {
        fprintf(stderr, "cannot open %s\n", path);
        return w;
    }
    char line[4096];
    bool hex = false, positions = false;
    int packed = 0;  // "$N=<n>" after $BASE=16: all words concatenated, ceil(n/4) hex digits each
    std::string stream;
    while (fgets(line, sizeof line, f)) {
        if (!strncmp(line, "$BASE=16", 8)) {
            hex = true;
            continue;
        }
        if (!strncmp(line, "$N=", 3)) {
            packed = (atoi(line + 3) + 3) / 4;
            continue;
        }
        if (packed) {
            for (char* q = line; *q; q++)
                if (isxdigit((unsigned char)*q)) stream += *q;
            continue;
        }
        if (line[0] == '#') {
            if (strstr(line, "n=")) positions = true;
            continue;
        }  // other '#' lines are comments
        if (strspn(line, " \t\r\n") == strlen(line)) continue;
        uint64_t x = 0;
        if (hex)
            x = strtoull(line, 0, 16);
        else if (positions)
            for (char *q = line, *e;; q = e) {
                long b = strtol(q, &e, 10);
                if (e == q) break;
                x |= 1ull << b;
            }
        else
            for (int k = 0; line[k] == '0' || line[k] == '1'; k++)
                if (line[k] == '1') x |= 1ull << k;
        w.push_back(x);
    }
    fclose(f);
    for (size_t k = 0; packed && k + packed <= stream.size(); k += packed)
        w.push_back(strtoull(stream.substr(k, packed).c_str(), 0, 16));
    if (!verify(p, w)) {
        fprintf(stderr, "%s is not a valid (%d,%d,%d) code\n", path, p.n, p.d, p.w);
        w.clear();
    }
    return w;
}

struct CoreResult {  // one difference-core round, solved on a host thread
    std::vector<uint64_t> B, pool;
    std::vector<int> clique;
    bool exact = false;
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
    cudaFree(dCode);
    cudaFree(dOut);
    cudaFree(dC);
    cudaFree(dN);
    return ok;
}

int main(int argc, char** argv) {
    if (argc < 5) {
        fprintf(stderr,
                "usage: %s n d w M [-walks W] [-iters I] [-T0 t] [-T1 t] [-tabu] [-restart R] [-seed s] "
                "[-cpu] [-o file]\n",
                argv[0]);
        return 2;
    }
    Params p{atoi(argv[1]), atoi(argv[2]), atoi(argv[3]), atoi(argv[4]), 10000000LL, 1.0f, 0.05f};
    int walks = 4096, restart = 1000000;
    uint64_t seed = 1;
    bool cpu = false, tabu = false, scan = false, exchange = false, weight = false;
    int lnsK = 0;
    double dperiod = 0, dtheta = 0.9, dgpu = 3, nogoodF = 0.9;
    bool nogood = false, shareAll = false;  // -nogood F, -share K (need -pt): see cwsa_cpu.cpp
    int shareK = 0, shareEvery = 50;
    bool pt = false;
    float ptMin = 0.1f, ptMax = 1.5f;
    const char* out = "code.txt";
    const char* init = nullptr;
    double limit = 1e30;
    int keep = 1 << 30;
    for (int a = 5; a < argc; a++) {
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
        else if (!strcmp(argv[a], "-share"))
            shareK = atoi(argv[++a]);
        else if (!strcmp(argv[a], "-shareall"))
            shareAll = true;
        else if (!strcmp(argv[a], "-shareevery"))
            shareEvery = std::max(1, atoi(argv[++a]));
        else if (!strcmp(argv[a], "-nogood"))
            nogood = true, nogoodF = atof(argv[++a]);
        else if (!strcmp(argv[a], "-dgpu"))
            dgpu = atof(argv[++a]);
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
        else if (!strcmp(argv[a], "-keep"))
            keep = atoi(argv[++a]);
        else {
            fprintf(stderr, "unknown option %s\n", argv[a]);
            return 2;
        }
    }
    if (pt) tabu = false;  // -pt -dcore: PT walks with the difference core on top
    if (p.n < 2 || p.n > 64 || p.w < 1 || p.w >= p.n || p.d < 2 || (p.d & 1) || p.M < 2) {
        fprintf(stderr, "need 2<=n<=64, 1<=w<n, even d>=2, M>=2\n");
        return 2;
    }
    printf("n=%d d=%d w=%d M=%d iters/walk=%lld T0=%g T1=%g seed=%llu\n", p.n, p.d, p.w, p.M, p.iters, p.T0,
           p.T1, (unsigned long long)seed);
    auto t0 = std::chrono::steady_clock::now();
    auto secs = [&] { return std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count(); };
    std::vector<uint64_t> code;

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
            profileKKernel<<<blocks, threads, 8 * M0>>>(p.n, p.w, p.d, dCode, M0, lnsK, total, chunk, dC, dK,
                                                        dN, capK);
            CK(cudaGetLastError());
            unsigned nK;
            CK(cudaMemcpy(&nK, dN, 4, cudaMemcpyDeviceToHost));
            if (nK > capK) {
                fprintf(stderr, "profile overflow: %u words with <= %d conflicts\n", nK, lnsK);
                return 2;
            }
            std::vector<NearK> all(nK), prof;
            CK(cudaMemcpy(all.data(), dK, sizeof(NearK) * nK, cudaMemcpyDeviceToHost));
            for (auto& e : all)
                if (!(e.cnt == 1 && e.x == base[e.c[0]])) prof.push_back(e);  // drop code words
            std::vector<std::vector<int>> byCode(M0);
            std::vector<int> hist(lnsK + 1, 0);
            for (int i = 0; i < (int)prof.size(); i++) {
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
            long long iters = 0, skipped = 0;
            while (secs() < limit) {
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
                if (pool.size() > 400) {
                    skipped++;
                    continue;
                }
                std::vector<int> cur, best, cand(pool.size());
                for (int i = 0; i < (int)pool.size(); i++) cand[i] = i;
                long long budget = 200000;
                maxClique(pool, p.d, cur, cand, best, budget);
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
                "lns: %lld iterations in %.1fs (%lld pools > 400 skipped), clique-|R| histogram: <0:%d "
                "=0:%d\n",
                iters, secs(), skipped, gainHist[0], gainHist[1]);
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
        // ponytail: greedy in found order; a max independent set over the free words could add more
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
        size_t smem = (size_t)2 * p.M * (8 + 2 + 1);
        if (tabu || pt) {  // -pt reuses the tabu walks' (seeded) initialisation
            int maxSmem;
            CK(cudaDeviceGetAttribute(&maxSmem, cudaDevAttrMaxSharedMemoryPerBlockOptin, 0));
            if (tabu && (p.M > 65535 ||
                         smem + 4096 > (size_t)maxSmem)) {  // only tabu keeps near lists in shared memory
                fprintf(stderr, "M=%d too large for the shared-memory near lists (%zu of %d bytes)\n", p.M,
                        smem, maxSmem);
                return 2;
            }
            CK(cudaMalloc(&st.tabu, sizeof(int) * walks * p.M * p.n));
            CK(cudaMalloc(&st.best, sizeof(int) * walks));
            CK(cudaMalloc(&st.lastImp, sizeof(long long) * walks));
            if (weight) CK(cudaMalloc(&st.omega, sizeof(int) * walks * p.M));
            if (dperiod > 0) CK(cudaMalloc(&st.bestW, sizeof(uint64_t) * walks * p.M));
            if (tabu)
                CK(cudaFuncSetAttribute(tabuKernel, cudaFuncAttributeMaxDynamicSharedMemorySize, (int)smem));
            tabuInit<<<walks, 128>>>(p, st, seed);
            if (tabu) {
                threads = 128;
                blocks = walks;
            }
        } else {
            initKernel<<<blocks, threads>>>(p, walks, W, C, rng, cost, seed);
        }
        CK(cudaGetLastError());
        const uint64_t* dSeed0 = st.seedW;  // the start code before any backbone replaces it
        const int seedK0 = st.seedK;
        std::vector<std::vector<uint64_t>> nogoods;  // sorted backbones MCQ proved cannot reach M words
        long long nogoodSkips = 0;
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
        long long ptTried = 0, ptSwapped = 0, shareTried = 0, shareTaken = 0;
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
        double lastPrint = 0, lastCore = 0;
        int hostBestEver = 1 << 30;  // -dcore resets walks' best, so remember the overall best here
        std::future<CoreResult> coreJob;
        std::vector<uint64_t> coreCode;  // set when the difference-core step completes a code itself
        uint64_t* dSeedB = nullptr;
        for (; t < p.iters && f < 0 && coreCode.empty() && secs() < limit; t += chunk) {
            if (tabu)
                tabuKernel<<<blocks, threads, smem>>>(p, walks, st, t, chunk, restart, found);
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
            if (pt && shareK > 0 && f < 0 && (t / chunk) % shareEvery == 0) {
                std::vector<uint64_t> hw((size_t)walks * p.M);
                std::vector<int> hcc((size_t)walks * p.M), hcost(walks);
                CK(cudaMemcpy(hw.data(), W, 8 * hw.size(), cudaMemcpyDeviceToHost));
                CK(cudaMemcpy(hcc.data(), C, 4 * hcc.size(), cudaMemcpyDeviceToHost));
                CK(cudaMemcpy(hcost.data(), cost, 4 * walks, cudaMemcpyDeviceToHost));
                if (shareAll)
                    shareRound(p, hw, hcc, hcost, hTw, 0, walks, shareK, ptRng, shareTried, shareTaken);
                else
                    for (int g = 0; g + PTL <= walks; g += PTL)
                        shareRound(p, hw, hcc, hcost, hTw, g, g + PTL, shareK, ptRng, shareTried, shareTaken);
                CK(cudaMemcpy(W, hw.data(), 8 * hw.size(), cudaMemcpyHostToDevice));
                CK(cudaMemcpy(C, hcc.data(), 4 * hcc.size(), cudaMemcpyHostToDevice));
                CK(cudaMemcpy(cost, hcost.data(), 4 * walks, cudaMemcpyHostToDevice));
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
                // A dead backbone stays dead when words are added, so any B containing a nogood is dead
                // too. Walks that still hold >= nogoodF of a dead B restart from the original seed.
                auto addNogood = [&](std::vector<uint64_t> B) {
                    std::sort(B.begin(), B.end());
                    std::vector<uint64_t> hw((size_t)walks * p.M);
                    std::vector<int> hb(walks), mask(walks, 0);
                    CK(cudaMemcpy(hw.data(), st.W, 8 * hw.size(), cudaMemcpyDeviceToHost));
                    CK(cudaMemcpy(hb.data(), st.best, sizeof(int) * walks, cudaMemcpyDeviceToHost));
                    int evicted = 0;
                    for (int i = 0; i < walks; i++) {
                        hostBestEver = std::min(hostBestEver, hb[i]);
                        size_t hit = 0;
                        for (int j = 0; j < p.M; j++)
                            hit += std::binary_search(B.begin(), B.end(), hw[(size_t)i * p.M + j]);
                        if (!B.empty() && hit >= nogoodF * B.size()) mask[i] = 1, evicted++;
                    }
                    if (evicted) {
                        const uint64_t* keepW = st.seedW;
                        int keepK = st.seedK;
                        st.seedW = dSeed0;
                        st.seedK = seedK0;
                        int* dMask;
                        CK(cudaMalloc(&dMask, sizeof(int) * walks));
                        CK(cudaMemcpy(dMask, mask.data(), sizeof(int) * walks, cudaMemcpyHostToDevice));
                        reseedKernel<<<walks, 128>>>(p, st, dMask);
                        CK(cudaGetLastError());
                        CK(cudaFree(dMask));
                        st.seedW = keepW;
                        st.seedK = keepK;
                    }
                    printf("  nogood #%zu (%zu words): %d walks restarted from the seed\n",
                           nogoods.size() + 1, B.size(), evicted);
                    nogoods.push_back(std::move(B));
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
                        R.exact ? " (exact)" : " (budget hit, lower bound)",
                        got >= need ? "  -> CODE COMPLETED"
                        : dead      ? "  -> backbone dead"
                                    : "");
                    fflush(stdout);
                    if (dead) {
                        dtheta = 1 - (1 - dtheta) / 2;
                        if (nogood && pt) addNogood(R.B);
                    } else if (coreCode.empty())
                        reseed(R.B);
                }
                if (!coreJob.valid() && coreCode.empty() && secs() - lastCore > dperiod) {
                    lastCore = secs();
                    std::vector<uint64_t> allW((size_t)walks * p.M);  // each walk's best code so far
                    CK(cudaMemcpy(allW.data(), st.bestW, 8 * allW.size(), cudaMemcpyDeviceToHost));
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
                    bool small = gpuFreeWords(p, R.B, 1u << 20, R.pool) && R.pool.size() <= 2000;
                    std::vector<int> sel;
                    int gbest = -1, needN = p.M - (int)R.B.size();
                    if (small && needN > 0 && dgpu > 0 &&
                        gpuPoolClique(R.pool, p.d, needN, dgpu, 512, seed + (uint64_t)(secs() * 1000), sel,
                                      gbest)) {
                        coreCode = R.B;
                        for (int i : sel) coreCode.push_back(R.pool[i]);
                        printf(
                            "  dcore %.1fs: theta %.3f, backbone %zu, need %d, pool %zu: GPU pool search "
                            "found it  -> CODE COMPLETED\n",
                            secs(), dtheta, R.B.size(), needN, R.pool.size());
                    } else if (small && needN > 0 && nogood && pt && [&] {
                                   std::vector<uint64_t> sb = R.B;
                                   std::sort(sb.begin(), sb.end());
                                   for (auto& g : nogoods)
                                       if (std::includes(sb.begin(), sb.end(), g.begin(), g.end()))
                                           return true;
                                   return false;
                               }()) {
                        nogoodSkips++;
                        dtheta = 1 - (1 - dtheta) / 2;
                        printf("  dcore %.1fs: backbone %zu contains a nogood, MCQ skipped (%lld skipped)\n",
                               secs(), R.B.size(), nogoodSkips);
                    } else if (small && needN > 0) {
                        if (dgpu > 0)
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
                    } else {
                        printf(
                            "  dcore %.1fs: theta %.3f, backbone %zu, pool %zu too large for exact clique, "
                            "reseeding\n",
                            secs(), dtheta, R.B.size(), R.pool.size());
                        if (!R.B.empty()) reseed(R.B);
                    }
                }
            }
        }
        double el = secs();
        CK(cudaMemcpy(hc.data(), cost, sizeof(int) * walks, cudaMemcpyDeviceToHost));
        int best = hc[0];
        for (int x : hc) best = x < best ? x : best;
        printf("gpu: %s, %d walks x %lld moves, %.2fs, %.3g moves/s\n", f >= 0 ? "FOUND" : "not found", walks,
               t, el, (double)t * walks / el);
        if (pt)
            printf("pt: %d ladders of %d, T %.3g..%.3g, swap acceptance %.1f%%\n", walks / PTL, PTL, ptMin,
                   ptMax, 100.0 * ptSwapped / std::max(1ll, ptTried));
        if (shareK > 0)
            printf("share: K=%d, groups %s, %lld imports tried, %lld accepted\n", shareK,
                   shareAll ? "all" : "ladder", shareTried, shareTaken);
        int bestEver = best;  // tabu walks wander, so also report the lowest cost any walk reached
        if (tabu) {
            std::vector<int> hb(walks);
            CK(cudaMemcpy(hb.data(), st.best, sizeof(int) * walks, cudaMemcpyDeviceToHost));
            for (int x : hb) bestEver = x < bestEver ? x : bestEver;
            bestEver = std::min(bestEver, hostBestEver);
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
