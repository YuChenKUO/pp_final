# Camera-ready plan (due 2026-12-18 23:59)

Sources: meta-review (AC WStQ, Accept/Poster) and the post-rebuttal comments of y25N, 8Pak, D5Ez and TQNf.
The main text must still end on page 10. As of 2026-12-15 the Conclusion ends exactly on page 10, so every
addition below needs a matching cut.

## 1. Done in `docs/paper.tex` (2026-12-15)

- [x] Bounds wording. The 56 triples are counted as improvements at the time of submission, not against the
  11-26 table. 55 were added to the table as Hu records (emails 10-20, 11-22, 11-30), and 18 are still the
  best known on 12-15. Appendix Prior = the value each code replaced. A(58,10,8) corrected to 2926 → 2927
  (2936 only tied Wu).
- [x] Reproduction (E1) and open-target (E1b) results added to Sec. 6 (AC request 1).
- [x] Sec. 6 states the push count from the table's source note: 73 codes added in three submissions
  (32 + 8 + 33), covering 55 triples. New appendix table `tab:new-bounds`: 9 E1/E1b codes that exceed the
  12-15 table, all passing `src/verify.py` (not submitted to the maintainer, by decision); with the 18
  current Hu records, our codes are the best known for 24 triples. The future-work sentence of the
  Conclusion was dropped to stay within 10 pages.
- [x] Conclusion states D-core's scope: PT+D-core only matches plain tabu; recommend the portfolio (AC request 3).
- [x] `\submissionfalse`, author block, `Workload Distribution` section before the references.

## 2. Still to write (no new runs)

- [x] Student IDs, emails, and the Workload Distribution text (2026-12-18).
- [x] (2026-12-18, measured B3 instead of the estimate: 13× tabu vs. the bit-sliced port; NUMA slower, PT unchanged) AC request 2: put the analytic CPU bound next to 67×/31× (Abstract, contributions, Sec. 5.2):
  "an equally optimized CPU port could narrow this to about 15–23× (tabu) and 11× (PT)". If B3 runs, replace
  it with the measured numbers.
- [x] (2026-12-18) Tabu explanation (8Pak asked for it): 193 of 216 walk successes come within 10 s, before the first
  D-core round; D-core completes 49 of 265 tabu successes vs. 82 of 255 for PT; reseed rates 61 % on (10,7) vs.
  13 % on (10,8); 8 % vs. 23 % at 10^7 vs. 10^6 nodes. Sec. 5.3 / 5.5.
- [x] (2026-12-18, text only) D-core example: A(29,8,7), 338 → proved dead ×5 → θ 0.997, 284 words, 68 found among 331 (rDgz, AC
  "dense"). Sec. 4, ideally a small figure.
- [x] (2026-12-18; pairing effect was already there) Sec. 7: why n ≤ 64; pairing effect on (10,7) (33 vs. 25).
- [x] (2026-12-18, rerun rows; B1/B2/B4 never ran) Table 4: add the RTX 4090 rerun of B2/B3 (PT 67/46, 65/47; tabu 64/55, 64/52) and, after B2 below, the
  node-budget rows.

## 3. Experiments

Status 2026-12-15 17:00: B1 plan committed and pushed (`benchmarks/echols/camera_ready/B1_PLAN.md`, 5b3066a)
before any B1 trial. **No run started**: no RTX 4090 is idle (Murphy GPUs 0 and 3 run the user's DGCG jobs,
GPU 2 another user's job, GPU 1 another user's vLLM server; all meow1 4090s are taken by other users).
Start with `benchmarks/echols/camera_ready/run.sh <B1|B2|B4> <gpu-uuid> <cpus> <local-outdir> [shard nshards]`
once GPUs free up. B3 (user allowed CPU runs, 17:05): running on ws6 (2× Xeon Platinum 8352V, idle) since 17:08, `/tmp/ernestii26-b3/b3.csv` via `docs/results/cpu-scaling/optimized.py`, ETA about 19:00; tar the results to `/data1/ernestii26/cw-results/b3-ws6` when done. GPU runs: later, per the user. Proposed paper text
for all items is in `docs/camera_ready_paper_text.md`.

Times assume dedicated RTX 4090s, one pair (two processes) per GPU, 300-s trials. Trials stop when solved,
so real time is about 60–70 % of the worst case shown.

| # | Run | Answers | Worst case, 1 GPU | 3 GPUs | Priority |
|---|---|---|---|---|---|
| B1 | Plain tabu vs. PT+D-core, paired, **new seeds 6–10**, all 107 primary targets. Gives (i) portfolio (302, seeds 6–10) vs. plain tabu and (ii) the (10,7)/(10,8) engine reversal on new seeds | y25N (no confirmatory portfolio vs. tabu), TQNf Q2 (when to pick PT+D-core) | 535 pairs ≈ 45 h | ≈ 10–15 h | P1 |
| B2 | Node-budget ablation rerun on 4090s: PT and tabu × 10^5 / 10^7 vs. 10^6, 19 (10,8) targets × 5 seeds | TQNf W5 (single GPU model); rebuttal marked it "pending"; C2 relies on tabu 10^7 | 4 × 95 pairs ≈ 32 h | ≈ 7–11 h | P1 |
| B3 | CPU baseline with bit slicing and NUMA placement (code: §4), 12 throughput targets on the 2×36-core Xeon Platinum 8352V, 16/72 cores, 3 repeats | TQNf Q3 and AC (unresolved) | CPU only, ≈ 2–3 h of runs | – | P1 |
| B4 | tabu+D-core vs. tabu+D-core without reseeding, 17 (10,7) targets × 5 seeds | 8Pak Q1 (reseeding not tested directly) | 85 pairs ≈ 7 h | ≈ 2–3 h | P2 |

- B1 counts as confirmatory only if a plan naming the two hypotheses and the Holm family is committed
  **before** the run starts. The portfolio arm (seeds 6–10) already exists; it is matched to B1 by target
  and seed, not run concurrently, so say so in the paper.
- Total GPU time ≈ 85 h worst case (≈ 55 h expected). With 3 dedicated 4090s that is about one day of
  wall time, so B1 and B2 must start by 12/16 to leave 12/17 for writing.
- Execution goes to session cw-97 (see memory: review workflow). Run on local disks, not NFS; no runs on
  ws1–ws6.

## 4. Code changes

| # | Change | Files | Notes |
|---|---|---|---|
| C1 ✅ | Bit-sliced move evaluation in the CPU tabu port: 64 near-list entries per `uint64_t` slice, Δcost = Σ `popcnt(~H_p & H_q) - popcnt(H_p & ~H_q & LT)` (same formula as the GPU, width 64 instead of 32) | `src/cwsa_cpu.cpp` | check against the full recomputation, as for the GPU kernels |
| C2 ✅ | NUMA: threads on socket s own the walks allocated and first-touched on s; compare with `numactl --cpunodebind/--membind` | `src/cwsa_cpu.cpp`, run script | PT too |
| C3 ✅ | already existed as `-noreseed`; new method `dcore_b1m_noreseed` | `benchmarks/echols/benchmark.py` | |
| C4 ✅ | B1/B2/B4 driver `benchmarks/echols/camera_ready/run.sh` (B2 uses the existing `dcore`, `pt_dcore` = 10^7 and `_b1e5` methods) | `benchmarks/echols/camera_ready/` | |

Do not change the main GPU kernels (for example 128 threads at small M): every reported run would have to be
redone. Keep it as future work in the paper.

## 5. Code release (due with the camera-ready)

- [x] README: a "Reproduce the paper" section with build commands (`make`, `make bin/cwsa_cpu`,
  `make bin/echols_seed`), and one command per table and figure: Table 1 / Fig. 1 throughput and scaling,
  Table 2 Echols baseline, Table 3 paired runs, Table 4 ablations, Sec. 5.6 portfolio, Sec. 6 reproduction.
  Point each to its analysis script in `docs/results/` (`pairs_analysis.py`, `ablation_analysis.py`,
  `ablation_ded_analysis.py`, …).
- [x] README: "Hardware and environment" table:
  - GPUs: RTX 4090 (throughput, profiling, dedicated pairs, reruns), RTX 3090 (main paired runs), and RTX
    2080 Ti / 3080 / 4060 Ti / 5090 (original ablations).
  - CPUs: 2× Xeon Platinum 8352V (CPU port scaling), Xeon Silver 4316 and Gold 6230 (hosts of the paired
    runs), Xeon Silver 4514Y (Echols baseline).
  - Software: Ubuntu 24.04, NVIDIA driver 610.43.02, CUDA `TODO version`, g++ 13.3 (`-O3 -mpopcnt`),
    Python 3.12, Nsight Compute / Systems `TODO versions`.
  - Build targets: sm_75/86/89/120.
- [x] (README already marks them "original environment only"; result paths now come from `$CW_RESULTS`) Mark or remove the scripts that only work in the original lab environment (`after.sh`, `after_reset.sh`,
  `at_midnight.sh`, `night_hi.sh`, `quota_guard.sh`), and remove hard-coded home paths and host names.
- [x] Include the 56 certificates and the 9 new codes (`results/found/`, listed in `docs/results/lower-bounds.csv` and `new-records.csv`); `scripts/verify_paper_bounds.sh` verifies all 65.
- [x] No LICENSE (decided 2026-12-18). Echols' code stays under its MIT license in `third_party/`.
- [x] Fix the stale README text ("41 improved parameter entries", "benchmark eligibility … not yet frozen").

## 6. Timeline

- 12/15–16: commit the B1 plan, start B1 and B2; write C1–C2 and run B3 on 12/16 night; section 2 writing.
- 12/17: results into the paper; trim to 10 pages; README and environment; B4 if GPUs are free.
- 12/18: final read, release the code, submit.
