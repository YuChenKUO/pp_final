# GPU kernel throughput

Tools for tuning `src/cwsa.cu` kernels without changing the search. Run from the repository root after `make bin/cwsa`.

| Script | What it does |
|---|---|
| `check.sh` | Runs the PT kernel variants with the same seed and `-iters`, then compares `-check` hashes (all walks' words, conflicts, costs). Equal hashes mean the same search. Exit 1 on a mismatch. |
| `bench.sh` | Steady-state throughput `walks·(I2−I1)/(t2−t1)`: start-up and initialisation cancel out. `GPU`, `WALKS`, `CASES=small`, `CONFIGS`, `BIN` are environment overrides. |

Kernel flags. Every flag changes only speed, never the search; defaults are the fastest measured choice (see "Optimisation round 2"):

| Flag | Meaning |
|---|---|
| (no `-ptk`/`-ptb`) | M < 1024: `-ptk 0`; 1024 ≤ M < 2048: `-ptk 2 -ptb 128`; M ≥ 2048: `-ptk 2 -ptb 256` |
| `-ptk 0` | `annealKernel`, warp per walk |
| `-ptk 1` | `ptWarpKernel`: warp per walk, one fused pass, only changed `c[j]` updated; M ≤ 4096 |
| `-ptk 2 -ptb T` | `ptBlockKernel`: T threads per walk, same fused pass; M ≤ 64·T |
| `-ptk 3 -ptb T` | `ptSmemKernel`: like 2, with words and a conflict bitmask in shared memory (no gain, kept for later work) |
| `-tb T` | threads per walk for `-tabu`/`-dcore` (default 256). Seeding still uses 128 candidates, so only speed changes |
| `-nearcap K` | tabu near-list entries per list kept in shared memory (default 512); longer lists spill to global memory |
| `-noslice` | tabu: per-entry move scan instead of the bit-sliced one |
| `-noquick` | D-core: always run the GPU pool heuristic, even when a 1e5-node exact search already settled the pool |
| `-check` | print `CHECK <hash>` before `RESULT`, and recompute the first 16 walks' conflicts and cost (prints `BUG` on a mismatch) |

Tabu cannot be checked by hash: its near lists are built with atomics, so repeated tabu runs differ already.

## Results 2026-11-27

RTX 4090 (GPU 0, idle at the time, shared machine), 2048 walks, single run per cell (about ±5 %). PT counts single-swap proposals; tabu counts steps, each scanning 2·w(n−w) swaps, so the two tables are not comparable with each other.

PT, M proposals/s:

| M | `-ptk 0` | `-ptk 1` | `-ptk 2 -ptb 64` | `-ptb 128` | `-ptb 256` |
|---:|---:|---:|---:|---:|---:|
| 353 | **546** | 506 | 394 | 431 | 303 |
| 777 | **283** | 254 | 264 | 270 | 238 |
| 1353 | 165 | 156 | **178** | 177 | 177 |
| 2517 | 87 | 93 | 104 | 109 | **111** |
| 3731 | 55 | 43 | 53 | 75 | **79** |

Tabu, M steps/s:

| M | `-tb 64`* | `-tb 128` | `-tb 256` |
|---:|---:|---:|---:|
| 353 | 30.7 | 32.0 | 32.5 |
| 1353 | 8.9 | 13.2 | **14.6** |
| 3731 | 1.5 | 2.7 | **3.8** |

\* measured before seeding was fixed at 128 candidates; `-tb` below 128 is now rejected.

Findings:

- Fusing the PT delta pass and skipping the accept rescan (`-ptk 1`) gives nothing. PT is cache and latency bound, not compute bound.
- For large M, block-per-walk wins for both methods. Fewer walks are resident at once, so their words and conflicts stay in the 72 MB L2. For small M, warp-per-walk PT is fastest.
- Neither method was tuned for large M. The headroom is similar (+45 % PT, +40 % tabu at M=3731), so the defaults were not tilted toward one method.
- Not yet measured on sm_86 (RTX 3090).

## LNS repair, 2026-11-27

Change: the `-lns` repair now uses D-core's `ColorClique` (greedy-colouring bound, bitsets) instead of the plain branch and bound `maxClique`, with D-core's limits (pool ≤ 2000, 1e7 nodes per call; was 400 and 2e5). The GPU profile is now sorted, as the CPU port already did, so a seed gives the same run every time, and the GPU and CPU builds now follow the same trajectory (same success iteration). Same algorithm: R selection and pool construction are unchanged; a repair is accepted only for a clique larger than |R|.

Both solvers were run on every pool of a 10 s A(34,8,7) run and a 20 s A(27,8,8) run (about 118k pools): they returned the same clique size every time.

Time to success, `-lns 6`, harness CLI, sorted profile (identical iteration count in every configuration of a seed):

| Case, seed | Iterations | old (maxClique 2e5, cap 400) | ColorClique 2e5 / 400 | ColorClique 1e6 / 2000 | ColorClique 1e7 / 2000 |
|---|---:|---:|---:|---:|---:|
| A(27,8,8) 775→776, 1 | 526 609 | 84.4 s (15 budget hits) | 67.1 s | 57.2 s | 58.0 s |
| A(27,8,8), 2 | 313 075 | 50.1 s (4) | 33.8 s | 34.3 s | 35.2 s |
| A(27,8,8), 3 | 177 025 | 28.5 s (8) | 22.4 s | 21.7 s | 23.9 s |
| A(34,8,7) 603→604, 1/2/3 | 2475 / 121 / 2860 | 0.5 / 0.2 / 0.4 s | same | 0.5 / 0.2 / 0.6 s | 0.5 / 0.2 / 0.6 s |

- Throughput on A(27,8,8): about 6.2k → 9.2k repairs/s (1.3–1.5× faster time to success).
- Pools are small: mean 8 (A(34,8,7)), 13 (A(35,14,14), A(49,10,8)), 23 (A(27,8,8)), 47 (A(63,10,7)). None exceeded 400, and ColorClique never exhausted any tested budget. Budgets 2e5–1e7 are therefore equal within noise; 1e7 was chosen to match D-core.
- Still different from D-core: candidate enumeration (conflict profile of the whole code vs words compatible with the backbone), and only D-core runs `gpuPoolClique` first. That heuristic is not worth adding to LNS: exact repair of a 10–50 word pool takes microseconds, below one kernel launch.
- Not tested: tiny-M, high-d cells (e.g. A(30,14,9)) where development runs saw pools above 400. The raised cap now lets those pools run instead of being skipped.
- Remaining cost: on A(35,14,14) LNS manages only about 100 repairs/s, because pool construction scans long `byCode` lists. This was not changed.

## Optimisation round 2, 2026-11-27

Same machine and method as above (RTX 4090 GPU 0, 2048 walks, steady state, one run per cell, about ±5 %). Rule for every change: the search must not change. PT is checked bit for bit by `check.sh`. Tabu is checked by `-check` (all incremental state recomputed) and, for the sliced scan, by a debug build that computed both deltas for every move (0 mismatches on M = 4, 164, 353, 777, 2517, 3731, d = 4–14).

### Tabu

ncu at M=3731 before: theoretical occupancy 8.3 %, because the near lists reserved 2·M entries (22·M bytes) of shared memory per block, so one block fit per SM. The lists actually hold at most about 360 words (seed codes: mean 100–320).

| M | old: 128 threads, lists sized M | + `-nearcap 512` | + bit-sliced scan | + 256 threads (**default**) | 512 threads |
|---:|---:|---:|---:|---:|---:|
| 353 | 31.8 | 31.4 | 59.7 | **63.3** | 43.0 |
| 777 | 22.9 | 22.8 | 37.2 | **42.7** | |
| 1193 | 11.7 | 13.3 | 26.3 | **30.7** | 26.6 |
| 2517 | 5.3 | 11.9 | 19.4 | **25.2** | |
| 3731 | 2.7 | 6.4 | 13.6 | **18.1** | 15.9 |

(M steps/s)

- `-nearcap`: entries beyond the cap go to a per-walk global buffer, so any cap gives the same search. The first version checked `e < cap` inside the hot loop and lost 17 % at small M; splitting the loop into a shared part and a spill part fixed that.
- Bit-sliced scan: every near entry has d0 ≤ d, so a swap changes its penalty by +1 iff y_p = 0, y_q = 1, and by −1 iff y_p = 1, y_q = 0, d0 < d. With one 32-entry bitmask per bit position (built with `__ballot_sync`), delta = popc(~H_p & H_q) − popc(H_p & ~H_q & LT): about 2·⌈near/32⌉ popcounts per move instead of about 300 loop iterations. `-weight` and spilled lists keep the loop.
- After these changes ncu shows SM throughput 82–87 %: tabu is now compute bound.

### PT

| M | `-ptk 0` | `-ptk 2 -ptb 128` | `-ptk 2 -ptb 256` | `-ptk 3 -ptb 128` | `-ptk 3 -ptb 256` | default |
|---:|---:|---:|---:|---:|---:|---:|
| 353 | **554** | 394 | 301 | 325 | 256 | 554 |
| 777 | **284** | 271 | 237 | 277 | 217 | 284 |
| 1037 | 203 | **212** | 202 | | | 212 |
| 1193 | 179 | 192 | 188 | **207** | 169 | 192 |
| 2517 | 85 | 108 | 108 | 108 | **110** | 108 |
| 3731 | 53 | 76 | 78 | 74 | **79** | 78 |

(M proposals/s)

- `-ptk 3` (words and a conflict bitmask in shared memory, so the pick reads M/32 words) gives at most +8 % (M=1193) and is slower at small M: rejected, kept behind the flag.
- ncu: `annealKernel` at M=353 reaches 30 % achieved occupancy. 2048 walks are only about 16 warps per SM, and the walk count is a method parameter. `ptBlockKernel` at M=3731 runs at 74 % SM throughput and 90 % occupancy.
- PT's step is one swap proposal whose delta needs the distance to all M words, so O(M) per step is the floor without per-walk distance tables (M² bytes per walk, too large). No further change measured above noise. Stopped here.
- Cutoffs chosen from the table: warp below M = 1024, 128 threads up to 2048, 256 above.

### D-core

Stage times per round (`dcore stages` lines in the output), 60 s runs at `-dcore 10`. Copy, elite/frequency and backbone take ≤ 0.03 s at M=3731 and ≤ 0.004 s at M=353, and are left unchanged.

| Stage | before | after |
|---|---:|---:|
| GPU pool heuristic (`-dgpu 3`) | 3 s per round, walks stopped | skipped in all 25 rounds measured: a 1e5-node exact search settled the pool in ≤ 0.6 ms |
| Pool enumeration, n=62 (C(62,8) ≈ 3.4·10⁹ words) | 1.38 s | 1.16 s; whole-code `-scan` 1.9 → 0.6 s |

- Quick exact check: if the exact search finishes within its budget, the GPU heuristic cannot change the outcome. A dead backbone is still dead. A completable one is still completed, by the host job, which runs the same exact search with 1e7 nodes as before. So the heuristic is skipped and the round continues as before. Pools the check cannot settle keep the old path. In the logs the pools were 0–120 words.
- Enumeration: `scanKernel` first tests the code word that rejected the previous candidate (consecutive Gosper words differ in a few bits). The accepted set is unchanged: same counts, 144 and 22 519 784 free words in two tests. The pool is now sorted on the host, so its order no longer depends on atomic scheduling. Before, it was the order the GPU happened to write; the greedy `-scan` extension now gives the same code every run.
- Per-chunk host work (PT temperature swaps: two small copies per 2000-step chunk) was not changed. nsys, PT at M=353, 8 s run: kernels take 7.52 s across 1052 chunks of about 7.1 ms each, so the gaps between chunks are about 1 % of the run.
- Effect in 60 s runs (same kernels in both, so only the D-core changes differ), steps per walk: PT+D-core M=353 12.4 M → 16.4 M (+32 %), M=3731 1.54 M → 2.02 M (+31 %); tabu+D-core M=353 1.64 M → 1.92 M (+17 %), M=3731 0.43 M → 0.46 M (+8 %).

### End to end, committed HEAD vs this tree

30 s runs with the harness options (`-dcore 10 -restart 20000`, 2048 walks, seed 1); steps per walk reached (single runs, stochastic):

| Method | M=353 | M=3731 |
|---|---:|---:|
| PT+D-core | 6.48 M → 8.13 M (1.25×) | 0.60 M → 1.04 M (1.75×) |
| tabu+D-core | 0.48 M → 0.95 M (2.0×) | 0.036 M → 0.24 M (6.7×) |

Not measured: RTX 3090 (sm_86 builds but was not run), the CPU port (`cwsa_cpu` keeps the old tabu scan), and success-rate effects (a faster search should not lose, but only a benchmark run can show it).

## CPU port status

Decision 2026-11-27: `cwsa_cpu` is not ported to the round 2 changes for now. Only its LNS matches the GPU build. Its tabu still uses the per-word delta scan and it has no D-core quick check, so `cpu_pt_dcore` results are behind the GPU implementation level and must not be compared with new GPU runs as equal-effort implementations.
