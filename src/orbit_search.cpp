// Constant-weight code search on the orbit graph of a prescribed automorphism group (the approach of
// Dzoba, arXiv:2610.24025): the code is a union of orbits of a permutation group, so the search picks
// whole orbits instead of single words.
//
// Group: x -> a*x + b (mod p) on points 0..p-1 with a in the subgroup of order k of Z_p^* (k = 1: shifts
// only, k = 2: dihedral, ...); points p..n-1 are fixed. Vertices: orbits whose words are pairwise >= d apart;
// two orbits are compatible when all their words are. The search is a tabu search for a maximum-weight clique
// (weight = orbit size) in the compatibility graph.
//
// Usage: ./orbit_search n d w p k [-target M] [-time secs] [-seed S] [-threads T] [-o code.txt]
// Output code.txt is in cwsa format, so src/verify.py checks it.
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <thread>
#include <vector>

typedef uint64_t u64;
static inline int popc(u64 x) { return __builtin_popcountll(x); }
static double secs() {
    static auto t0 = std::chrono::steady_clock::now();
    return std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
}
static u64 rngState = 88172645463325252ull;
static inline u64 xs() {
    rngState ^= rngState << 13;
    rngState ^= rngState >> 7;
    rngState ^= rngState << 17;
    return rngState;
}

int n, d, w, p, k, G, nbytes;
std::vector<u64>
    tbl;  // tbl[(g * nbytes + i) * 256 + byte] = image of that byte of a word under group element g

static inline u64 applyG(int g, u64 x) {
    u64 y = 0;
    const u64* t = &tbl[(size_t)g * nbytes * 256];
    for (int i = 0; i < nbytes; i++) y |= t[i * 256 + ((x >> (8 * i)) & 255)];
    return y;
}

static bool isPrime(int q) {
    if (q < 2) return false;
    for (int i = 2; i * i <= q; i++)
        if (q % i == 0) return false;
    return true;
}

static std::vector<std::vector<int>> buildGroup() {
    int r = 0;
    for (int c = 2; c < p && !r; c++) {  // primitive root of p
        int ord = 1;
        long long v = c;
        while (v != 1) v = v * c % p, ord++;
        if (ord == p - 1) r = c;
    }
    std::vector<int> as;
    long long step = 1;
    for (int i = 0; i < (p - 1) / k; i++) step = step * r % p;  // r^((p-1)/k) has order k
    long long a = 1;
    for (int i = 0; i < k; i++, a = a * step % p) as.push_back((int)a);
    std::vector<std::vector<int>> perms;
    for (int a2 : as)
        for (int b = 0; b < p; b++) {
            std::vector<int> pm(n);
            for (int x = 0; x < n; x++) pm[x] = x < p ? (int)((long long)a2 * x + b) % p : x;
            perms.push_back(pm);
        }
    return perms;
}

struct Graph {
    int V = 0, W = 0;           // vertices, 64-bit words per row
    std::vector<u64> rep;       // canonical word of each orbit
    std::vector<int> size;      // orbit size = weight
    std::vector<u64> imgs;      // imgs[v * G + g] = image of rep[v] under g
    std::vector<u64> conflict;  // conflict[v * W + u/64] bit u: orbits v and u are not compatible
};

int main(int argc, char** argv) {
    if (argc < 6) {
        fprintf(stderr, "usage: %s n d w p k [-target M] [-time secs] [-seed S] [-threads T] [-o code.txt]\n",
                argv[0]);
        return 2;
    }
    n = atoi(argv[1]), d = atoi(argv[2]), w = atoi(argv[3]), p = atoi(argv[4]), k = atoi(argv[5]);
    int target = 1 << 30, threads = 2;
    double limit = 60;
    const char* out = "orbit_code.txt";
    for (int a = 6; a < argc; a++) {
        if (!strcmp(argv[a], "-target"))
            target = atoi(argv[++a]);
        else if (!strcmp(argv[a], "-time"))
            limit = atof(argv[++a]);
        else if (!strcmp(argv[a], "-seed"))
            rngState ^= strtoull(argv[++a], 0, 10) * 0x9E3779B97F4A7C15ull;
        else if (!strcmp(argv[a], "-threads"))
            threads = std::max(1, atoi(argv[++a]));
        else if (!strcmp(argv[a], "-o"))
            out = argv[++a];
    }
    if (n > 64 || p > n || !isPrime(p) || (p - 1) % k) {
        fprintf(stderr, "need n <= 64, p prime <= n, k dividing p-1\n");
        return 2;
    }
    for (int i = 0; i < 20; i++) xs();
    auto perms = buildGroup();
    G = (int)perms.size();
    nbytes = (n + 7) / 8;
    tbl.assign((size_t)G * nbytes * 256, 0);
    for (int g = 0; g < G; g++)
        for (int i = 0; i < nbytes; i++)
            for (int b = 0; b < 256; b++) {
                u64 y = 0;
                for (int j = 0; j < 8 && 8 * i + j < n; j++)
                    if (b >> j & 1) y |= 1ull << perms[g][8 * i + j];
                tbl[((size_t)g * nbytes + i) * 256 + b] = y;
            }
    printf("A(%d,%d,%d), group of order %d (p=%d, k=%d)\n", n, d, w, G, p, k);

    // Vertices: the canonical (smallest) word of each orbit, if the orbit is a valid code by itself.
    Graph gr;
    u64 words = 0;
    for (u64 x = (1ull << w) - 1; x < (n == 64 ? ~0ull : 1ull << n);) {
        words++;
        bool canon = true;
        for (int g = 0; g < G && canon; g++) canon = applyG(g, x) >= x;
        if (canon) {
            std::vector<u64> im(G);
            bool ok = true;
            for (int g = 0; g < G; g++) {
                im[g] = applyG(g, x);
                if (im[g] != x && popc(im[g] ^ x) < d) ok = false;
            }
            if (ok) {
                std::vector<u64> s = im;
                std::sort(s.begin(), s.end());
                gr.rep.push_back(x);
                gr.size.push_back((int)(std::unique(s.begin(), s.end()) - s.begin()));
                gr.imgs.insert(gr.imgs.end(), im.begin(), im.end());
            }
        }
        u64 c = x & -x, r = x + c;
        x = (((r ^ x) >> 2) / c) | r;
    }
    int V = gr.V = (int)gr.rep.size(), W = gr.W = (V + 63) / 64;
    printf("%llu words scanned, %d valid orbits (%.1fs)\n", (unsigned long long)words, V, secs());
    {
        std::vector<int> sz(gr.size);
        std::sort(sz.begin(), sz.end());
        for (size_t i = 0; i < sz.size();) {
            size_t j = i;
            while (j < sz.size() && sz[j] == sz[i]) j++;
            printf("  %zu orbits of size %d\n", j - i, sz[i]);
            i = j;
        }
    }
    fflush(stdout);

    gr.conflict.assign((size_t)V * W, 0);
    std::vector<std::thread> th;
    for (int t = 0; t < threads; t++)
        th.emplace_back([&, t]() {
            for (int v = t; v < V; v += threads) {
                u64 x = gr.rep[v];
                for (int u = 0; u < V; u++) {
                    bool bad = (u == v);
                    const u64* im = &gr.imgs[(size_t)u * G];
                    for (int g = 0; g < G && !bad; g++) bad = popc(x ^ im[g]) < d;
                    if (bad) gr.conflict[(size_t)v * W + u / 64] |= 1ull << (u % 64);
                }
            }
        });
    for (auto& t : th) t.join();
    long long edges = 0;
    for (u64 x : gr.conflict) edges += popc(x);
    printf("conflict graph built, %.1f%% of pairs compatible (%.1fs)\n",
           100.0 * (1.0 - (double)(edges - V) / ((double)V * (V - 1))), secs());
    fflush(stdout);

    // Tabu search for a maximum-weight clique of the compatibility graph.
    std::vector<int> conf(V, 0), tabu(V, 0), cur, bestSet;
    std::vector<char> inC(V, 0);
    int curW = 0, bestW = 0;
    long long it = 0, lastImp = 0;
    auto addV = [&](int v) {
        inC[v] = 1, cur.push_back(v), curW += gr.size[v];
        for (int j = 0; j < W; j++)
            for (u64 b = gr.conflict[(size_t)v * W + j]; b; b &= b - 1) conf[j * 64 + __builtin_ctzll(b)]++;
    };
    auto dropV = [&](int v) {
        inC[v] = 0, curW -= gr.size[v];
        cur.erase(std::find(cur.begin(), cur.end(), v));
        for (int j = 0; j < W; j++)
            for (u64 b = gr.conflict[(size_t)v * W + j]; b; b &= b - 1) conf[j * 64 + __builtin_ctzll(b)]--;
    };
    double lastPrint = 0;
    std::vector<int> cand;
    while (secs() < limit && bestW < target) {
        it++;
        cand.clear();
        for (int v = 0; v < V; v++)
            if (!inC[v] && conf[v] == 0 && tabu[v] <= it) cand.push_back(v);
        if (!cand.empty()) {  // add the heaviest free orbit (random among ties)
            int bw = 0, ties = 0, pick = -1;
            for (int v : cand)
                if (gr.size[v] > bw)
                    bw = gr.size[v], ties = 1, pick = v;
                else if (gr.size[v] == bw && xs() % ++ties == 0)
                    pick = v;
            addV(pick);
        } else {
            for (int v = 0; v < V; v++)
                if (!inC[v] && conf[v] == 1 && tabu[v] <= it) cand.push_back(v);
            if (!cand.empty()) {  // swap: best weight gain among up to 50 sampled candidates
                int v = -1, u = -1, bg = -(1 << 30);
                for (int q = 0; q < 50; q++) {
                    int c1 = cand[xs() % cand.size()], c2 = -1;
                    for (int c : cur)
                        if (gr.conflict[(size_t)c1 * W + c / 64] >> (c % 64) & 1) c2 = c;
                    int gain = gr.size[c1] - gr.size[c2];
                    if (gain > bg) bg = gain, v = c1, u = c2;
                }
                dropV(u);
                tabu[u] = (int)(it + 7 + xs() % 10);
                addV(v);
            } else if (!cur.empty()) {
                int u = cur[xs() % cur.size()];
                dropV(u);
                tabu[u] = (int)(it + 7 + xs() % 10);
            }
        }
        if (curW > bestW) {
            bestW = curW, bestSet = cur, lastImp = it;
            printf("  best weight %d (%zu orbits) at %.1fs, iteration %lld\n", bestW, bestSet.size(), secs(),
                   it);
            fflush(stdout);
        }
        if (it - lastImp > 20000) {  // stagnation: restart from the empty clique
            while (!cur.empty()) dropV(cur.back());
            lastImp = it;
        }
        if (secs() - lastPrint > 15) {
            lastPrint = secs();
            printf("  %.0fs: iteration %lld, current %d, best %d\n", lastPrint, it, curW, bestW);
            fflush(stdout);
        }
    }

    std::vector<u64> code;
    for (int v : bestSet) {
        std::vector<u64> s(&gr.imgs[(size_t)v * G], &gr.imgs[(size_t)v * G] + G);
        std::sort(s.begin(), s.end());
        s.erase(std::unique(s.begin(), s.end()), s.end());
        code.insert(code.end(), s.begin(), s.end());
    }
    int worst = 99;  // independent check of the expanded code
    for (size_t i = 0; i < code.size(); i++) {
        if (popc(code[i]) != w) worst = -1;
        for (size_t j = i + 1; j < code.size(); j++) worst = std::min(worst, popc(code[i] ^ code[j]));
    }
    if ((int)code.size() != bestW || worst < d) {
        printf("BUG: %zu words (weight %d), min distance %d\n", code.size(), bestW, worst);
        return 3;
    }
    FILE* f = fopen(out, "w");
    fprintf(f, "# n=%d d=%d w=%d M=%zu  (one word per line: positions of the 1s, 0-based)\n", n, d, w,
            code.size());
    for (u64 x : code)
        for (u64 y = x; y; y &= y - 1) fprintf(f, "%d%c", __builtin_ctzll(y), (y & (y - 1)) ? ' ' : '\n');
    fclose(f);
    printf("RESULT M=%zu iterations=%lld secs=%.1f (min distance %d), written to %s\n", code.size(), it,
           secs(), worst, out);
    return 0;
}
