// CPU port of cwsa.cu: same search methods and command line, run on host threads instead of a GPU.
// It exists as the baseline for judging what the GPU buys: every kernel of cwsa.cu is the same
// algorithm here, with "one block/warp per walk" becoming "one host thread works through whole walks".
//
// Usage: ./cwsa_cpu n d w M [-walks 64] [-threads min(cores,4)] [-iters 1e7] [-T0 1.0] [-T1 0.05] [-seed 1]
//        [-tabu] [-restart R] [-pt Tmin Tmax] [-dcore secs] [-dtheta 0.9] [-dgpu secs] [-noreseed] [-nogood
//        F]
//        [-share K [-shareall] [-shareevery N]]
//        [-scan] [-lns K] [-init file] [-keep K] [-time secs] [-o code.txt]
// -nogood F (needs -pt): a backbone MCQ proves dead is kept as a nogood; walks holding at least a
// fraction F of it restart from the -init seed, and later backbones that contain a nogood skip MCQ.
// -share K (needs -pt): every N chunks (-shareevery, default 50) the best quarter of a group are donors; the
// conflict-free words they hold, ranked by how many donors hold them, give a pool of mutually compatible
// words, and every other walk swaps K pool words in for its K most conflicted words (Metropolis at its
// own temperature). Groups are the PT ladders, or all walks with -shareall.
// -dgpu is the time given to the pool clique heuristic (named after the GPU flag); -weight and
// -exchange are not ported (-weight was a negative result, -exchange is the k<=2 case of -lns).
#include <algorithm>
#include <atomic>
#include <cctype>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <future>
#include <memory>
#include <random>
#include <string>
#include <thread>
#include <unordered_map>
#include <vector>

struct Params {
    int n, d, w, M;
    long long iters;
    float T0, T1;
};

static inline uint64_t xs(uint64_t& s) {
    s ^= s << 13;
    s ^= s >> 7;
    s ^= s << 17;
    return s;
}
static inline float urand(uint64_t& s) { return (xs(s) >> 40) * (1.0f / 16777216.0f); }
static inline int popc(uint64_t x) { return __builtin_popcountll(x); }
static inline int ctz(uint64_t x) { return __builtin_ctzll(x); }
static inline int pen(uint64_t a, uint64_t b, int d) {
    int t = d - popc(a ^ b);
    return t > 0 ? t >> 1 : 0;
}
static inline int penD(int dist, int d) { return dist < d ? (d - dist) >> 1 : 0; }
static inline int kthBit(uint64_t x, int k) {
    while (k--) x &= x - 1;
    return ctz(x);
}
static inline uint64_t mask(int n) { return n == 64 ? ~0ull : (1ull << n) - 1; }
static inline uint64_t randWord(uint64_t& s, int n, int w) {
    uint64_t x = 0;
    while (popc(x) < w) x |= 1ull << (xs(s) % n);
    return x;
}
static inline uint64_t propose(uint64_t x, uint64_t& s, int n, int w) {
    int a = kthBit(x, xs(s) % w), b = kthBit(~x & mask(n), xs(s) % (n - w));
    return x ^ (1ull << a) ^ (1ull << b);
}
// Prefer words that are in conflict; give up after a few tries (cheap, unbiased enough).
static inline int pickWord(const int* conf, int M, uint64_t& s) {
    int i = 0;
    for (int t = 0; t < 8; t++) {
        i = xs(s) % M;
        if (conf[i]) break;
    }
    return i;
}
static inline float temp(const Params& p, long long t) {
    return p.T0 * powf(p.T1 / p.T0, (float)t / p.iters);
}
static inline uint64_t seedFor(uint64_t seed, int walk) {
    uint64_t s = (seed + 1) * 0x9E3779B97F4A7C15ull ^ (walk + 1) * 0xBF58476D1CE4E5B9ull;
    for (int i = 0; i < 8; i++) xs(s);
    return s ? s : 1;
}
// Uniformly random index j with c[j] > 0 (reservoir sampling); 0 if there is none.
static inline int pickConflict(const int* c, int M, uint64_t& s) {
    int pick = 0, k = 0;
    for (int j = 0; j < M; j++)
        if (c[j] > 0 && xs(s) % ++k == 0) pick = j;
    return pick;
}

static void parFor(int n, int threads, const std::function<void(int)>& f) {
    std::atomic<int> next{0};
    auto work = [&] {
        for (int i; (i = next++) < n;) f(i);
    };
    std::vector<std::thread> ts;
    for (int t = 1; t < std::min(threads, n); t++) ts.emplace_back(work);
    work();
    for (auto& t : ts) t.join();
}

using Clock = std::chrono::steady_clock;

// Exact maximum clique solvers (copied from cwsa.cu)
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

// ---------------------------------------------------------------------------------------------
// Walks. One struct per walk, holding what the GPU keeps in global memory per walk.
struct Walk {
    std::vector<uint64_t> w, bw;  // current code; lowest-cost code so far (only with -dcore)
    std::vector<int> c, tabu;  // per-word conflict count; tabu[word * n + bit] = step until which it is taboo
    uint64_t rng;
    int cur, best;
    long long lastImp;
};

// Start source for (re)starts: nothing (random words) or a code whose first `k` words are kept.
struct Seed {
    std::vector<uint64_t> w;
    int k = 0;
};

static void recompute(const Params& p, Walk& k) {
    k.c.assign(p.M, 0);
    int sum = 0;
    for (int j = 0; j < p.M; j++) {
        for (int i = 0; i < p.M; i++)
            if (i != j) k.c[j] += pen(k.w[j], k.w[i], p.d);
        sum += k.c[j];
    }
    k.cur = sum / 2;
}

// (Re)start a walk. Without a seed code: M random words. With one: its first K words, then each
// remaining word is the least-penalty of CAND random candidates (Echols' seeding).
static void restart(const Params& p, const Seed& sd, Walk& k) {
    const int CAND = 128;
    k.w.resize(p.M);
    if (sd.k == 0) {
        for (auto& x : k.w) x = randWord(k.rng, p.n, p.w);
    } else {
        for (int j = 0; j < sd.k; j++) k.w[j] = sd.w[j];
        for (int j = sd.k; j < p.M; j++) {
            uint64_t bx = 0;
            int bp = 1 << 30, ties = 0;
            for (int q = 0; q < CAND; q++) {
                uint64_t x = randWord(k.rng, p.n, p.w);
                int pj = 0;
                for (int i = 0; i < j; i++) pj += pen(x, k.w[i], p.d);
                if (pj < bp || (pj == bp && xs(k.rng) % ++ties == 0)) {
                    if (pj < bp) ties = 1;
                    bp = pj;
                    bx = x;
                }
            }
            k.w[j] = bx;
        }
        xs(k.rng);  // next restart gets a different fill
    }
    recompute(p, k);
    k.tabu.assign((size_t)p.M * p.n, 0);
}

static void initWalk(const Params& p, const Seed& sd, Walk& k, uint64_t seed, int id, bool keepBest) {
    k.rng = seedFor(seed, id);
    restart(p, sd, k);
    k.best = k.cur;
    k.lastImp = 0;
    if (keepBest) k.bw = k.w;
}

// -pt with -dcore: restart a walk from the seed code and forget its best so the elite rotates.
static void reseedWalk(const Params& p, const Seed& sd, Walk& k) {
    restart(p, sd, k);
    k.best = k.cur;
    k.bw = k.w;
}

// Simulated annealing / parallel tempering steps. Tw: fixed temperature of this walk (-pt), and the
// moved word is a uniformly random conflicting one; else the annealing schedule and pickWord.
static void annealSteps(const Params& p, Walk& k, long long t0, int steps, const float* Tw, bool track,
                        bool snap, std::atomic<int>& found, int id) {
    uint64_t& s = k.rng;
    for (int step = 0; step < steps && k.cur > 0; step++) {
        if ((step & 1023) == 0 && found.load(std::memory_order_relaxed) >= 0) break;
        int i = Tw ? pickConflict(k.c.data(), p.M, s) : pickWord(k.c.data(), p.M, s);
        uint64_t nw = propose(k.w[i], s, p.n, p.w), old = k.w[i];
        float u = urand(s);
        int delta = 0;
        for (int j = 0; j < p.M; j++)
            if (j != i) delta += pen(nw, k.w[j], p.d) - pen(old, k.w[j], p.d);
        if (delta <= 0 || u < expf(-delta / (Tw ? *Tw : temp(p, t0 + step)))) {
            for (int j = 0; j < p.M; j++)
                if (j != i) k.c[j] += pen(nw, k.w[j], p.d) - pen(old, k.w[j], p.d);
            k.w[i] = nw;
            k.c[i] += delta;
            k.cur += delta;
            if (track && k.cur < k.best) {
                k.best = k.cur;
                if (snap) k.bw = k.w;
            }
        }
    }
    if (k.cur == 0) {
        int expect = -1;
        found.compare_exchange_strong(expect, id);
    }
}

// Replace word i of walk k by nw, keeping c and cur exact (the same update as an accepted anneal move).
static void setWord(const Params& p, Walk& k, int i, uint64_t nw) {
    uint64_t old = k.w[i];
    int delta = 0;
    for (int j = 0; j < p.M; j++)
        if (j != i) {
            int dj = pen(nw, k.w[j], p.d) - pen(old, k.w[j], p.d);
            k.c[j] += dj;
            delta += dj;
        }
    k.w[i] = nw;
    k.c[i] += delta;
    k.cur += delta;
}

// One sharing round over walks [g0, g1): see -share at the top of the file.
static void shareRound(const Params& p, std::vector<Walk>& W, const std::vector<float>& Tw, int g0, int g1,
                       int K, std::mt19937_64& rng, long long& tried, long long& taken) {
    int n = g1 - g0, nd = std::max(1, n / 4);
    std::vector<int> ord(n);
    for (int i = 0; i < n; i++) ord[i] = g0 + i;
    std::sort(ord.begin(), ord.end(), [&](int a, int b) { return W[a].cur < W[b].cur; });
    std::unordered_map<uint64_t, int> freq;
    for (int e = 0; e < nd; e++)
        for (int j = 0; j < p.M; j++)
            if (W[ord[e]].c[j] == 0) freq[W[ord[e]].w[j]]++;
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
        Walk& k = W[ord[e]];
        std::shuffle(pool.begin(), pool.end(), rng);
        std::vector<uint64_t> in;
        for (uint64_t x : pool) {
            if ((int)in.size() == K) break;
            if (std::find(k.w.begin(), k.w.end(), x) == k.w.end()) in.push_back(x);
        }
        if (in.empty()) continue;
        std::vector<int> pos(p.M);
        for (int j = 0; j < p.M; j++) pos[j] = j;
        std::partial_sort(pos.begin(), pos.begin() + in.size(), pos.end(),
                          [&](int a, int b) { return k.c[a] > k.c[b]; });
        int before = k.cur;
        std::vector<uint64_t> old(in.size());
        for (size_t q = 0; q < in.size(); q++) {
            old[q] = k.w[pos[q]];
            setWord(p, k, pos[q], in[q]);
        }
        int delta = k.cur - before;
        tried++;
        if (delta <= 0 || std::uniform_real_distribution<double>(0, 1)(rng) < exp(-delta / Tw[ord[e]])) {
            taken++;
            if (k.cur < k.best) {
                k.best = k.cur;
                if (!k.bw.empty()) k.bw = k.w;
            }
        } else {
            for (size_t q = in.size(); q-- > 0;) setWord(p, k, pos[q], old[q]);
        }
    }
}

struct Near {
    uint64_t w;
    int idx, dist;
};

// Collect words at distance <= d from x (excluding index self).
static void buildNear(const Params& p, const std::vector<uint64_t>& w, int self, uint64_t x,
                      std::vector<Near>& out) {
    out.clear();
    for (int j = 0; j < p.M; j++) {
        int dist = popc(x ^ w[j]);
        if (j != self && dist <= p.d) out.push_back({w[j], j, dist});
    }
}

// Bit-swap tabu search (Rosin, arXiv 2603.00174): each step pick a conflicting pair (x, y), scan
// all w*(n-w) swaps of both words, take the best non-tabu one (aspiration if it beats the walk's
// best), forbid touching the two swapped bits of that word for rand(5..15) steps, restart after
// `restartAfter` steps without improvement. Only words at distance <= d from the moved word can
// change penalty (a swap moves a distance by at most 2), so the scan runs over the "near" lists.
// Ties between equally good moves are broken uniformly at random.
static void tabuSteps(const Params& p, Walk& k, long long t0, int steps, int restartAfter, const Seed& sd,
                      bool snap, std::atomic<int>& found, int id) {
    thread_local std::vector<Near> near[2];
    uint64_t& s = k.rng;
    for (int step = 0; step < steps; step++) {
        long long t = t0 + step;
        if (k.cur == 0 || ((step & 255) == 0 && found.load(std::memory_order_relaxed) >= 0)) break;
        if (t - k.lastImp > restartAfter) {
            restart(p, sd, k);
            k.lastImp = t;
            if (k.cur < k.best) {
                k.best = k.cur;
                if (snap) k.bw = k.w;
            }
            continue;
        }
        int who[2] = {pickConflict(k.c.data(), p.M, s), -1};
        uint64_t word[2] = {k.w[who[0]], 0};
        buildNear(p, k.w, who[0], word[0], near[0]);
        int pick = -1, cnt = 0;  // partner: a random word in conflict with x, if any
        for (auto& e : near[0])
            if (e.dist < p.d && xs(s) % ++cnt == 0) pick = e.idx;
        who[1] = pick;
        int nsel = pick >= 0 ? 2 : 1;
        if (nsel == 2) {
            word[1] = k.w[pick];
            buildNear(p, k.w, pick, word[1], near[1]);
        }
        int bestDelta = 1 << 30, bsel = 0, bpb = 0, bqb = 0, ties = 0;
        for (int sel = 0; sel < nsel; sel++) {
            int ones[64], zeros[64], a = 0, b = 0;
            for (int bit = 0; bit < p.n; bit++) (word[sel] >> bit & 1 ? ones[a++] : zeros[b++]) = bit;
            const int* tw = k.tabu.data() + (size_t)who[sel] * p.n;
            for (int pi = 0; pi < a; pi++)
                for (int qi = 0; qi < b; qi++) {
                    int pb = ones[pi], qb = zeros[qi], delta = 0;
                    for (auto& e : near[sel]) {
                        int d1 = e.dist + ((e.w >> pb & 1) ? 1 : -1) + ((e.w >> qb & 1) ? -1 : 1);
                        delta += penD(d1, p.d) - penD(e.dist, p.d);
                    }
                    bool tabu = tw[pb] > t || tw[qb] > t;
                    if (tabu && k.cur + delta >= k.best) continue;
                    if (delta < bestDelta) ties = 0;
                    if (delta <= bestDelta && xs(s) % ++ties == 0) {
                        bestDelta = delta;
                        bsel = sel;
                        bpb = pb;
                        bqb = qb;
                    }
                }
        }
        if (bestDelta == 1 << 30) continue;  // every move tabu
        int i = who[bsel], delta = 0;
        for (auto& e : near[bsel]) {
            int d1 = e.dist + ((e.w >> bpb & 1) ? 1 : -1) + ((e.w >> bqb & 1) ? -1 : 1);
            int dp = penD(d1, p.d) - penD(e.dist, p.d);
            k.c[e.idx] += dp;
            delta += dp;
        }
        k.w[i] = word[bsel] ^ (1ull << bpb) ^ (1ull << bqb);
        k.c[i] += delta;
        int ten = 5 + xs(s) % 11;
        k.tabu[(size_t)i * p.n + bpb] = k.tabu[(size_t)i * p.n + bqb] = (int)(t + ten);
        k.cur += delta;
        if (k.cur < k.best) {
            k.best = k.cur;
            k.lastImp = t;
            if (snap) k.bw = k.w;
        }
    }
    if (k.cur == 0) {
        int expect = -1;
        found.compare_exchange_strong(expect, id);
    }
}

// ---------------------------------------------------------------------------------------------
// Exhaustive enumeration of all C(n,w) weight-w words (-scan, -lns, difference-core pools). Each
// piece of the range starts at its r-th combination in numeric (= colex) order, unranked with the
// combinatorial number system, then steps with Gosper's hack.
static const std::vector<unsigned long long>& binomTable() {
    static std::vector<unsigned long long> Cb;
    if (Cb.empty()) {
        Cb.assign(65 * 65, 0);
        for (int a = 0; a <= 64; a++) {
            Cb[a * 65] = 1;
            for (int b = 1; b <= a; b++) {
                unsigned long long s2 = Cb[(a - 1) * 65 + b - 1] + Cb[(a - 1) * 65 + b];
                Cb[a * 65 + b] = s2 < Cb[(a - 1) * 65 + b] ? ~0ull : s2;  // saturate
            }
        }
    }
    return Cb;
}

static uint64_t unrank(unsigned long long r, int n, int w) {
    const auto& C = binomTable();
    uint64_t x = 0;
    for (int k = w; k >= 1; k--) {
        int c = k - 1;
        while (c + 1 < n && C[(c + 1) * 65 + k] <= r) c++;
        x |= 1ull << c;
        r -= C[c * 65 + k];
    }
    return x;
}

// Calls f(thread, x) for every weight-w word. Returns false if `deadline` passed first.
static bool enumerate(int n, int w, int threads, Clock::time_point deadline,
                      const std::function<void(int, uint64_t)>& f) {
    unsigned long long total = binomTable()[n * 65 + w];
    const int pieces = threads * 64;
    unsigned long long chunk = (total + pieces - 1) / pieces;
    std::atomic<int> next{0}, tid{0};
    std::atomic<bool> timedOut{false};
    auto work = [&] {
        int me = tid++;
        for (int pc; !timedOut && (pc = next++) < pieces;) {
            unsigned long long start = pc * chunk;
            if (start >= total) return;
            uint64_t x = unrank(start, n, w);
            for (unsigned long long k = 0; k < chunk && start + k < total; k++) {
                if ((k & 0xFFFF) == 0xFFFF && Clock::now() > deadline) {
                    timedOut = true;
                    return;
                }
                f(me, x);
                uint64_t c = x & (0 - x), r = x + c;  // Gosper's hack: next larger word with w bits
                x = (((r ^ x) >> 2) / c) | r;
            }
        }
    };
    std::vector<std::thread> ts;
    for (int t = 1; t < threads; t++) ts.emplace_back(work);
    work();
    for (auto& t : ts) t.join();
    return !timedOut;
}

// All weight-w words at distance >= d from every word of `code`. Returns false if the scan is too
// large, runs past `deadline`, or more than `cap` words are free.
static bool cpuFreeWords(const Params& p, const std::vector<uint64_t>& code, unsigned cap, int threads,
                         Clock::time_point deadline, std::vector<uint64_t>& freeW) {
    if (binomTable()[p.n * 65 + p.w] > 2e11) return false;
    std::vector<std::vector<uint64_t>> part(threads);
    bool done = enumerate(p.n, p.w, threads, deadline, [&](int t, uint64_t x) {
        for (uint64_t y : code)
            if (popc(x ^ y) < p.d) return;
        if (part[t].size() <= cap) part[t].push_back(x);
    });
    freeW.clear();
    for (auto& v : part) freeW.insert(freeW.end(), v.begin(), v.end());
    std::sort(freeW.begin(), freeW.end());
    return done && freeW.size() <= cap;
}

// Conflict profile up to K <= KMAX conflicts (-lns): word + indices of the code words it conflicts with.
#define KMAX 6
struct NearK {
    uint64_t x;
    unsigned short c[KMAX];
    int cnt;
};

// ---------------------------------------------------------------------------------------------
// Clique heuristic for difference-core pools: choose k of the N pool words with no conflicts. A
// walk keeps the chosen set S (k pool indices), membership bits, and cc[i] = #words of S that pool
// word i conflicts with. A step swaps a conflicting u in S for the v outside S with the best delta
// cc[v] - conf(u,v) - cc[u] (tabu: a removed word may not return for 10..19 steps, unless it beats
// the walk's best), then updates every cc[i] from the bit rows of u and v.
struct PoolWalk {
    std::vector<int> S, cc, tabu;
    std::vector<uint64_t> in;
    uint64_t rng;
    int cost, best;
};

static inline bool confBit(const std::vector<uint64_t>& conf, int W, int i, int j) {
    return conf[(size_t)i * W + j / 64] >> (j % 64) & 1;
}

static void poolInit(int N, int W, int k, const std::vector<uint64_t>& conf, PoolWalk& pw, uint64_t seed,
                     int walk) {
    pw.S.assign(k, 0);
    pw.in.assign(W, 0);
    pw.tabu.assign(N, 0);
    pw.cc.assign(N, 0);
    uint64_t s = seedFor(seed, walk);
    int m = 0;
    for (int tries = 0; m < k && tries < 20 * N; tries++) {  // randomized greedy: compatible words first
        int i = xs(s) % N;
        if (pw.in[i / 64] >> (i % 64) & 1) continue;
        bool ok = true;
        for (int b = 0; b < W && ok; b++) ok = !(conf[(size_t)i * W + b] & pw.in[b]);
        if (ok) {
            pw.in[i / 64] |= 1ull << (i % 64);
            pw.S[m++] = i;
        }
    }
    while (m < k) {  // then fill
        int i = xs(s) % N;
        if (!(pw.in[i / 64] >> (i % 64) & 1)) {
            pw.in[i / 64] |= 1ull << (i % 64);
            pw.S[m++] = i;
        }
    }
    pw.rng = s;
    int sum = 0;
    for (int i = 0; i < N; i++) {
        int c = 0;
        for (int b = 0; b < W; b++) c += popc(conf[(size_t)i * W + b] & pw.in[b]);
        pw.cc[i] = c;
        if (pw.in[i / 64] >> (i % 64) & 1) sum += c;
    }
    pw.cost = pw.best = sum / 2;
}

static void poolStep(int N, int W, int k, const std::vector<uint64_t>& conf, PoolWalk& pw, long long t0,
                     int steps, std::atomic<int>& found, int id) {
    uint64_t& s = pw.rng;
    for (int step = 0; step < steps; step++) {
        long long t = t0 + step;
        if (pw.cost == 0 || ((step & 63) == 0 && found.load(std::memory_order_relaxed) >= 0)) break;
        int pos = 0, cnt = 0;  // u = random conflicting member of S
        for (int q = 0; q < k; q++)
            if (pw.cc[pw.S[q]] > 0 && xs(s) % ++cnt == 0) pos = q;
        int u = pw.S[pos], bv = -1, bd = 1 << 30, ties = 0;
        for (int v = 0; v < N; v++) {
            if (pw.in[v / 64] >> (v % 64) & 1) continue;
            int delta = pw.cc[v] - (int)confBit(conf, W, u, v) - pw.cc[u];
            if (pw.tabu[v] > t && pw.cost + delta >= pw.best) continue;
            if (delta < bd) ties = 0;
            if (delta <= bd && xs(s) % ++ties == 0) {
                bd = delta;
                bv = v;
            }
        }
        if (bv < 0) continue;
        for (int i = 0; i < N; i++) pw.cc[i] += (int)confBit(conf, W, i, bv) - (int)confBit(conf, W, i, u);
        pw.S[pos] = bv;
        pw.in[u / 64] &= ~(1ull << (u % 64));
        pw.in[bv / 64] |= 1ull << (bv % 64);
        pw.tabu[u] = (int)(t + 10 + xs(s) % 10);
        pw.cost += bd;
        if (pw.cost < pw.best) pw.best = pw.cost;
    }
    if (pw.cost == 0) {
        int expect = -1;
        found.compare_exchange_strong(expect, id);
    }
}

// Run the pool heuristic on `walks` walks for up to `secs`; on success `sel` holds k pool indices.
static bool cpuPoolClique(const std::vector<uint64_t>& pool, int d, int k, double secs, int walks,
                          uint64_t seed, int threads, std::vector<int>& sel, int& bestCost) {
    int N = (int)pool.size(), W = (N + 63) / 64;
    bestCost = -1;
    if (k <= 0 || k > N) return false;
    std::vector<uint64_t> conf((size_t)N * W, 0);
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++)
            if (i != j && popc(pool[i] ^ pool[j]) < d) conf[(size_t)i * W + j / 64] |= 1ull << (j % 64);
    std::vector<PoolWalk> pw(walks);
    std::atomic<int> found{-1};
    parFor(walks, threads, [&](int i) { poolInit(N, W, k, conf, pw[i], seed, i); });
    auto t0 = Clock::now();
    for (long long t = 0; found < 0; t += 5000) {
        parFor(walks, threads, [&](int i) { poolStep(N, W, k, conf, pw[i], t, 5000, found, i); });
        if (std::chrono::duration<double>(Clock::now() - t0).count() > secs) break;
    }
    bestCost = 1 << 30;
    for (auto& x : pw) bestCost = std::min(bestCost, x.best);
    if (found >= 0) sel = pw[found].S;
    return found >= 0;
}

int main(int argc, char** argv) {
    if (argc < 5) {
        fprintf(stderr, "usage: %s n d w M [options, see the top of src/cwsa_cpu.cpp]\n", argv[0]);
        return 2;
    }
    Params p{atoi(argv[1]), atoi(argv[2]), atoi(argv[3]), atoi(argv[4]), 10000000LL, 1.0f, 0.05f};
    int walks = 64, restartAfter = 1000000;
    int threads =
        std::clamp((int)std::thread::hardware_concurrency(), 1, 4);  // modest default: shared machines
    uint64_t seed = 1;
    bool tabu = false, scan = false, pt = false, noreseed = false, nogood = false, shareAll = false;
    int shareK = 0, shareEvery = 50;
    double nogoodF = 0.9;
    int lnsK = 0;
    double dperiod = 0, dtheta = 0.9, dgpu = 3;
    float ptMin = 0.1f, ptMax = 1.5f;
    const char* out = "code.txt";
    const char* init = nullptr;
    double limit = 1e30;
    int keep = 1 << 30;
    for (int a = 5; a < argc; a++) {
        if (!strcmp(argv[a], "-walks"))
            walks = atoi(argv[++a]);
        else if (!strcmp(argv[a], "-threads"))
            threads = std::max(1, atoi(argv[++a]));
        else if (!strcmp(argv[a], "-iters"))
            p.iters = (long long)atof(argv[++a]);
        else if (!strcmp(argv[a], "-T0"))
            p.T0 = atof(argv[++a]);
        else if (!strcmp(argv[a], "-T1"))
            p.T1 = atof(argv[++a]);
        else if (!strcmp(argv[a], "-seed"))
            seed = strtoull(argv[++a], 0, 10);
        else if (!strcmp(argv[a], "-tabu"))
            tabu = true;
        else if (!strcmp(argv[a], "-dcore")) {
            tabu = true;
            dperiod = atof(argv[++a]);
        } else if (!strcmp(argv[a], "-dtheta"))
            dtheta = atof(argv[++a]);
        else if (!strcmp(argv[a], "-noreseed"))
            noreseed =
                true;  // ablation: the D-core only tries to complete a code, walks never restart from B
        else if (!strcmp(argv[a], "-nogood"))
            nogood = true, nogoodF = atof(argv[++a]);
        else if (!strcmp(argv[a], "-share"))
            shareK = atoi(argv[++a]);
        else if (!strcmp(argv[a], "-shareall"))
            shareAll = true;
        else if (!strcmp(argv[a], "-shareevery"))
            shareEvery = std::max(1, atoi(argv[++a]));
        else if (!strcmp(argv[a], "-dgpu"))
            dgpu = atof(argv[++a]);
        else if (!strcmp(argv[a], "-pt")) {
            pt = true;
            ptMin = atof(argv[++a]);
            ptMax = atof(argv[++a]);
        } else if (!strcmp(argv[a], "-scan"))
            scan = true;
        else if (!strcmp(argv[a], "-lns")) {
            scan = true;
            lnsK = std::min(KMAX, atoi(argv[++a]));
        } else if (!strcmp(argv[a], "-restart"))
            restartAfter = (int)atof(argv[++a]);
        else if (!strcmp(argv[a], "-o"))
            out = argv[++a];
        else if (!strcmp(argv[a], "-init"))
            init = argv[++a];
        else if (!strcmp(argv[a], "-time"))
            limit = atof(argv[++a]);
        else if (!strcmp(argv[a], "-keep"))
            keep = atoi(argv[++a]);
        else {
            fprintf(stderr, "unknown or unported option %s\n", argv[a]);
            return 2;
        }
    }
    if (walks < 1) {
        fprintf(stderr, "need -walks >= 1\n");
        return 2;
    }
    if (pt) tabu = false;  // -pt -dcore: PT walks with the difference core on top
    if (p.n < 2 || p.n > 64 || p.w < 1 || p.w >= p.n || p.d < 2 || (p.d & 1) || p.M < 2) {
        fprintf(stderr, "need 2<=n<=64, 1<=w<n, even d>=2, M>=2\n");
        return 2;
    }
    printf("n=%d d=%d w=%d M=%d iters/walk=%lld T0=%g T1=%g seed=%llu threads=%d\n", p.n, p.d, p.w, p.M,
           p.iters, p.T0, p.T1, (unsigned long long)seed, threads);
    auto t0 = Clock::now();
    auto secs = [&] { return std::chrono::duration<double>(Clock::now() - t0).count(); };
    auto deadline = [&] {
        return t0 + std::chrono::duration_cast<Clock::duration>(
                        std::chrono::duration<double>(std::min(limit, 1e7)));
    };
    std::vector<uint64_t> code;

    if (scan) {  // extend the -init code with every word it can take for free (M argument is ignored)
        if (!init) {
            fprintf(stderr, "-scan needs -init file\n");
            return 2;
        }
        std::vector<uint64_t> base = readCode(init, p);
        if (base.empty()) return 2;
        int M0 = (int)base.size();
        unsigned long long total = binomTable()[p.n * 65 + p.w];
        if (total > 2e11) {
            fprintf(stderr, "scan too large: C(%d,%d)=%llu words, code of %d words\n", p.n, p.w, total, M0);
            return 2;
        }
        if (lnsK) {
            // LNS with exact repair: remove a set R of <= K code words chosen so that some words are
            // released together, pool = R + every profiled word whose conflict set is inside R, and
            // solve max clique on the pool. A clique of size |R|+1 is an improved code.
            const size_t capK = 1u << 23;
            std::vector<std::vector<NearK>> part(threads);
            std::atomic<size_t> nK{0};
            enumerate(p.n, p.w, threads, Clock::time_point::max(), [&](int t, uint64_t x) {
                NearK e;
                e.x = x;
                e.cnt = 0;
                for (int j = 0; j < M0 && e.cnt <= lnsK; j++)
                    if (popc(x ^ base[j]) < p.d) {
                        if (e.cnt < KMAX) e.c[e.cnt] = (unsigned short)j;
                        e.cnt++;
                    }
                if (e.cnt >= 1 && e.cnt <= lnsK && nK++ < capK) part[t].push_back(e);
            });
            if (nK > capK) {
                fprintf(stderr, "profile overflow: %zu words with <= %d conflicts\n", nK.load(), lnsK);
                return 2;
            }
            std::vector<NearK> prof;
            for (auto& v : part)
                for (auto& e : v)
                    if (!(e.cnt == 1 && e.x == base[e.c[0]])) prof.push_back(e);  // drop code words
            // The enumeration order is thread-dependent; sort so a seed gives the same run every time.
            std::sort(prof.begin(), prof.end(), [](const NearK& a, const NearK& b) { return a.x < b.x; });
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
        std::vector<uint64_t> freeW;
        const unsigned cap = 1u << 22;
        cpuFreeWords(p, base, cap, threads, Clock::time_point::max(), freeW);
        // ponytail: greedy in ascending order; a max independent set over the free words could add more
        code = base;
        for (uint64_t x : freeW) {
            bool ok = true;
            for (int j = M0; j < (int)code.size() && ok; j++) ok = popc(x ^ code[j]) >= p.d;
            if (ok) code.push_back(x);
        }
        p.M = (int)code.size();
        printf("scan: %llu words in %.2fs, %zu free (cap %u), code %d -> %d\n", total, secs(), freeW.size(),
               cap, M0, p.M);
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

    std::vector<Walk> W(walks);
    std::atomic<int> found{-1};
    Seed sd;  // start code of every (re)start: -init, later replaced by the difference-core backbone
    if (init) {
        if (!tabu && !pt) {
            fprintf(stderr, "-init needs -tabu, -dcore or -pt\n");
            return 2;
        }
        std::vector<uint64_t> sw = readCode(init, p);
        if (sw.empty()) return 2;
        sd.k = (int)std::min({sw.size(), (size_t)p.M, (size_t)keep});
        sd.w.assign(sw.begin(), sw.begin() + sd.k);
        printf("seed: %zu words from %s, keeping %d, adding %d\n", sw.size(), init, sd.k, p.M - sd.k);
    }
    const bool snap = dperiod > 0;  // each walk keeps its lowest-cost code for the difference core
    const Seed sd0 = sd;            // the start code before any backbone replaces it
    std::vector<std::vector<uint64_t>> nogoods;  // sorted backbones MCQ proved cannot reach M words
    long long nogoodSkips = 0;
    parFor(walks, threads, [&](int i) { initWalk(p, tabu || pt ? sd : Seed{}, W[i], seed, i, snap); });
    std::vector<int> hc(walks);
    int chunk = tabu || pt ? 2000 : 20000;
    // Parallel tempering: ladders of PTL walks with geometric temperatures ptMin..ptMax; after
    // every chunk, neighbouring temperatures of a ladder swap (only the temperature labels move)
    // with probability min(1, exp((1/T_k - 1/T_k+1) (E_k - E_k+1))), alternating even/odd pairs.
    const int PTL = std::min(32, walks);
    std::vector<float> ladder(PTL), hTw(walks);
    std::vector<int> atTemp(walks);  // atTemp[g*PTL + k] = walk holding temperature k in ladder g
    std::mt19937_64 ptRng(seed);
    long long ptTried = 0, ptSwapped = 0, shareTried = 0, shareTaken = 0;
    if (pt) {
        for (int k = 0; k < PTL; k++)
            ladder[k] = ptMin * powf(ptMax / ptMin, PTL > 1 ? (float)k / (PTL - 1) : 0.f);
        for (int i = 0; i < walks; i++) {
            atTemp[i] = i;
            hTw[i] = ladder[i % PTL];
        }
    }
    long long t = 0;
    double lastPrint = 0, lastCore = 0;
    int hostBestEver = 1 << 30;  // -dcore resets walks' best, so remember the overall best here
    std::future<CoreResult> coreJob;
    std::vector<uint64_t> coreCode;  // set when the difference-core step completes a code itself
    int f = -1;
    for (; t < p.iters && f < 0 && coreCode.empty() && secs() < limit; t += chunk) {
        parFor(walks, threads, [&](int i) {
            if (tabu)
                tabuSteps(p, W[i], t, chunk, restartAfter, sd, snap, found, i);
            else
                annealSteps(p, W[i], t, chunk, pt ? &hTw[i] : nullptr, true, snap, found, i);
        });
        f = found;
        for (int i = 0; i < walks; i++) hc[i] = W[i].cur;
        if (pt && f < 0) {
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
        }
        if (pt && shareK > 0 && f < 0 && (t / chunk) % shareEvery == 0) {
            if (shareAll)
                shareRound(p, W, hTw, 0, walks, shareK, ptRng, shareTried, shareTaken);
            else
                for (int g = 0; g + PTL <= walks; g += PTL)
                    shareRound(p, W, hTw, g, g + PTL, shareK, ptRng, shareTried, shareTaken);
            for (int i = 0; i < walks; i++) hc[i] = W[i].cur;
        }
        if (secs() - lastPrint > 2 || f >= 0) {
            int best = *std::min_element(hc.begin(), hc.end());
            lastPrint = secs();
            printf("  t=%lld  best cost=%d  %.1fs  %.3g moves/s\n", t + chunk, best, lastPrint,
                   (double)(t + chunk) * walks / lastPrint);
            fflush(stdout);
        }
        if ((tabu || pt) && dperiod > 0 && f < 0) {
            // Difference core across walks (CHILS D-core / CMSA idea, new for code search):
            // words present in >= dtheta of the elite walks (lowest best cost, using each walk's
            // best snapshot) form a backbone B, made pairwise compatible greedily; a scan gives
            // the pool of all words compatible with B, and an exact max clique (MCQ, on its own
            // thread so the walks keep searching) decides whether B extends to M words.
            // Proven-dead backbones raise theta; otherwise even walks restart from B with their
            // best forgotten (odd walks keep their trajectories for diversity).
            auto reseed = [&](const std::vector<uint64_t>& B) {
                for (int i = 0; i < walks; i++) hostBestEver = std::min(hostBestEver, W[i].best);
                if (noreseed) return;
                sd.w = B;
                sd.k = (int)B.size();
                if (pt) {  // restart the hotter half of every ladder from the backbone
                    parFor(walks, threads, [&](int i) {
                        if (hTw[i] >= ladder[PTL / 2]) reseedWalk(p, sd, W[i]);
                    });
                    return;
                }
                for (int i = 0; i < walks; i += 2) {
                    W[i].lastImp = -(1ll << 60);
                    W[i].best = 1 << 30;
                }
            };
            // A dead backbone stays dead when words are added, so any B containing a nogood is dead
            // too. Walks that still hold most of a dead B restart from the original seed.
            auto addNogood = [&](std::vector<uint64_t> B) {
                std::sort(B.begin(), B.end());
                for (int i = 0; i < walks; i++) hostBestEver = std::min(hostBestEver, W[i].best);
                int evicted = 0;
                for (int i = 0; i < walks; i++) {
                    size_t hit = 0;
                    for (uint64_t x : W[i].w) hit += std::binary_search(B.begin(), B.end(), x);
                    if (!B.empty() && hit >= nogoodF * B.size()) {
                        reseedWalk(p, sd0, W[i]);
                        evicted++;
                    }
                }
                printf("  nogood #%zu (%zu words): %d walks restarted from the seed\n", nogoods.size() + 1,
                       B.size(), evicted);
                nogoods.push_back(std::move(B));
            };
            if (coreJob.valid() && coreJob.wait_for(std::chrono::seconds(0)) == std::future_status::ready) {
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
                for (int i = 0; i < walks; i++) {
                    hc[i] = W[i].best;
                    hostBestEver = std::min(hostBestEver, hc[i]);
                }
                std::vector<int> order(walks);
                for (int i = 0; i < walks; i++) order[i] = i;
                std::sort(order.begin(), order.end(), [&](int a, int b) { return hc[a] < hc[b]; });
                int ne = 0;
                while (ne < walks / 2 && (ne < 8 || hc[order[ne]] <= hc[order[0]] + 1)) ne++;
                ne = std::max(ne, 1);
                std::unordered_map<uint64_t, int> freq;
                for (int e = 0; e < ne; e++)
                    for (uint64_t x : W[order[e]].bw) freq[x]++;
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
                bool small =
                    cpuFreeWords(p, R.B, 1u << 20, threads, deadline(), R.pool) && R.pool.size() <= 2000;
                std::vector<int> sel;
                int gbest = -1, needN = p.M - (int)R.B.size();
                if (needN <= 0) {
                    coreCode.assign(R.B.begin(), R.B.begin() + p.M);
                    printf("  dcore %.1fs: backbone of %zu words is already a code  -> CODE COMPLETED\n",
                           secs(), R.B.size());
                } else if (small && dgpu > 0 &&
                           cpuPoolClique(R.pool, p.d, needN, dgpu, std::max(walks, 2 * threads),
                                         seed + (uint64_t)(secs() * 1000), threads, sel, gbest)) {
                    coreCode = R.B;
                    for (int i : sel) coreCode.push_back(R.pool[i]);
                    printf(
                        "  dcore %.1fs: theta %.3f, backbone %zu, need %d, pool %zu: pool search "
                        "found it  -> CODE COMPLETED\n",
                        secs(), dtheta, R.B.size(), needN, R.pool.size());
                } else if (small && nogood && pt && [&] {
                               std::vector<uint64_t> sb = R.B;
                               std::sort(sb.begin(), sb.end());
                               for (auto& g : nogoods)
                                   if (std::includes(sb.begin(), sb.end(), g.begin(), g.end())) return true;
                               return false;
                           }()) {
                    nogoodSkips++;
                    dtheta = 1 - (1 - dtheta) / 2;
                    printf("  dcore %.1fs: backbone %zu contains a nogood, MCQ skipped (%lld skipped)\n",
                           secs(), R.B.size(), nogoodSkips);
                } else if (small) {
                    if (dgpu > 0)
                        printf(
                            "  dcore %.1fs: pool search (%gs) best cost %d for need %d of pool %zu; "
                            "MCQ on host\n",
                            secs(), dgpu, gbest, needN, R.pool.size());
                    fflush(stdout);
                    int d = p.d;
                    auto prom = std::make_shared<std::promise<CoreResult>>();
                    coreJob = prom->get_future();
                    // detached: a std::async future would make main wait for the MCQ at exit
                    std::thread([R, d, prom]() mutable {
                        ColorClique cq(R.pool, d, 10000000);
                        R.clique = cq.best;
                        R.exact = cq.budget >= 0;
                        prom->set_value(std::move(R));
                    }).detach();
                } else {
                    printf("  dcore %.1fs: theta %.3f, backbone %zu, pool %zu too large for exact clique%s\n",
                           secs(), dtheta, R.B.size(), R.pool.size(), noreseed ? "" : ", reseeding");
                    if (!R.B.empty()) reseed(R.B);
                }
            }
        }
    }
    double el = secs();
    for (int i = 0; i < walks; i++) hc[i] = W[i].cur;
    int best = *std::min_element(hc.begin(), hc.end());
    printf("cpu: %s, %d walks x %lld moves, %.2fs, %.3g moves/s\n", f >= 0 ? "FOUND" : "not found", walks, t,
           el, (double)t * walks / el);
    if (pt)
        printf("pt: %d ladders of %d, T %.3g..%.3g, swap acceptance %.1f%%\n", walks / PTL, PTL, ptMin, ptMax,
               100.0 * ptSwapped / std::max(1ll, ptTried));
    if (shareK > 0)
        printf("share: K=%d, groups %s, %lld imports tried, %lld accepted\n", shareK,
               shareAll ? "all" : "ladder", shareTried, shareTaken);
    int bestEver = std::min(best, hostBestEver);  // tabu walks wander, so also report the lowest cost reached
    for (auto& k : W) bestEver = std::min(bestEver, k.best);
    printf("RESULT found=%d best=%d bestEver=%d moves=%lld secs=%.2f%s\n", f >= 0 || !coreCode.empty(), best,
           bestEver, t, el, coreCode.empty() ? "" : " (completed by difference core)");
    {  // self-check: walk 0's incrementally maintained cost must match a recomputation
        long long re = 0;
        for (int i = 0; i < p.M; i++)
            for (int j = i + 1; j < p.M; j++) re += pen(W[0].w[i], W[0].w[j], p.d);
        for (auto x : W[0].w)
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
    else
        code = W[f].w;
    if (!verify(p, code)) {
        printf("BUG: reported code fails verification\n");
        return 3;
    }
    writeCode(out, p, code);
    printf("verified, written to %s\n", out);
    return 0;
}
