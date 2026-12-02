# Pending experiments

Derived from the `\pending{}` and `\todo{}` markers in `docs/paper.tex` (2026-12-02). Line numbers refer to
that version. 🔄 = already running (status as of 2026-12-02 ~02:00); still unchecked until results are in. ⏸ = deferred: needs a clean, dedicated machine; not run for now. Benchmark: 117 targets (107 primary, 10 own-evidence), 300-second trials.

## Before any run

- [ ] Add logging for |B|, k per round and walk pause time per trial (needed by A1; otherwise rerun).
  Not needed for |B|, k and pause time: the existing logs print backbone size, need (k) and per-stage times each round. Only the fraction of unreplaced seed words is missing.
- [x] Implement the single-walk consensus variant with an equivalent shrinking rule (B2). See Updates.
- [ ] Decide whether the host clique search stops at size k (L93); if adopted, A1 must use it.
  Proposed: keep the current solver for this version (most rounds use tens of nodes) and list early stopping as future work.
- [x] Fix the abstract (L22): it still says "125-target benchmark".

## A. Main runs (all 117 targets)

- [ ] **A1. Four configurations**: tabu, tabu+D-core, PT, PT+D-core, multiple seeds, paired.
  **Runs done (2026-12-02 10:50).** `pairs6`: 125 targets × 5 seeds, `gpu_tabu:dcore_b1m` and `pt:pt_dcore_b1m`, shared 3090s; 20 trials lost to CUDA OOM were rerun as whole pairs on idle Leibniz 3090s, so 0 invalid. `pairs7-m1`: `gpu_tabu:pt_dcore_b1m` on 37 (10,7)+(10,8) targets, meow1 4090. Trials in `docs/results/pairs-trials.csv`, tables in `docs/results/pairs-summary.md`, script `docs/results/pairs_analysis.py`. See Updates for the headline numbers.
  Written into `paper.tex` on 2026-12-02 (✅); the rest is analysis and writing only, no new runs, except where noted:
  - ✅ Abstract and intro main result, findings by (d,w), new Portfolio contribution bullet
  - ✅ §5.3 Table `tab:regime` and paired intervals; ✅ success versus time budget (§5.2, from `success_seconds`)
  - ✅ §5.6 targets solved per configuration and union; fixed tabu→PT+D-core portfolio with two controls
    (replaces held-out engine selection, since the portfolio is not tuned per group)
  - ✅ Pairing, hardware (shared 3090s, dedicated 4090 for direct pairs), seeds and statistics (§5.1); limitations
  - 🔄 (8,7) direct dedicated-GPU pairs: `pairs8-m1` running, `\pending` in §5.3
  - Portfolio run as a single process (currently simulated from trial records), `\pending` in §5.6; needs a wrapper and a run
  - §5.5 D-core round outcomes by (d,w) (L202), needs a new analysis script (the Phase 1 `dcore_mechanism.py` was archived to `~/cw-archive/phase1-old/`)
  - M2: mean |B| and k at first trigger and across rounds, fraction of unreplaced seed words (L83)
  - M6: fraction of the budget with walks paused by D-core, by engine and group (L99)
  - Separate group for the 21 near-subset start codes (L145), analysis only

## B. Ablations (subset of groups, L188)

- [ ] 🔄 **B2. Consensus**: single-walk variant with equivalent shrinking (L191). See Updates.
- [ ] 🔄 **B3. Completion**: reseed-only variant (L194).
  Running/partly done: `~/cw-ablation`, (10,8) only, PT and tabu, concurrent with full D-core on the same GPU. Slots D, L3 done; Lb finishing; slot J lost to a Joule reboot and must be rerun. Consensus single-walk runs (old variant, without shrinking) are in the same batch.
- [ ] 🔄 **B4. Node budget**: 10^5, 10^6, 10^7 host nodes (L197); 10^6 reuses A1.
  Running/partly done: PT only, (10,8) only, in the same `~/cw-ablation` batch (`m3pt_e5`, `m3pt_e7`). Tabu not started.

## C. System and baselines

- [ ] 🔄 **C5. Same algorithm on CPU vs GPU**: CPU port throughput and benchmark success (L34, L175).
  Throughput part ⏸. Running (success only): `phase1-cpu8b1m-S0/S1`, CPU PT+D-core with 8 threads and 10^6 budget on all 125 targets, Murphy CPUs 4–11 and 20–27; about 11 of 63 targets per shard. Throughput measurement not started.
- [ ] **C6. Echols baseline** on the benchmark, worker count and hardware stated; CPU tabu port vs Echols
  on equal cores (L178).
- [ ] ⏸ **C7. Kernel throughput repeats**: repeated runs with variance for Table 1 (L154).
- [ ] ⏸ **C8. Roofline and mapping**: Nsight roofline, walk-to-block mapping, per-walk memory (L156).

## D. Optional / offline

- [ ] 2,000-word pool threshold sensitivity (L87), offline from A1 logs.
- [ ] Bounds vs concurrent work (rosin2026, echols2026, dzoba2026, lysenstoen2026), prior-bound sources
  for large gains, total GPU-hours, certificate availability (L212). Literature check, no runs.

## Suggested order

1. Pre-run items above.
2. C7 (fast).
3. A1 on GPU, C6 Echols on CPU in parallel.
4. B2–B4 ablations, C5.
5. C8 profiling.

## Updates

- **2026-12-02, B2 (critique M7).** New flag `-dcore-single-matched` (commit 33cb59b): the backbone comes from the
  best walk as in `-dcore-single`, then random words are dropped until it is no larger than the consensus backbone
  of the same round. Both variants therefore shrink on the same theta schedule and differ only in which words are
  fixed. Benchmark methods `dcore_b1m_single_matched` and `pt_dcore_b1m_single_matched`. Runs: `~/cw-b2/run_b2.sh`,
  paired with full D-core on the same GPU, 19 (10,8) targets split in two halves per engine, 5 seeds, 300 s, binary
  `bin/cwsa-33cb59b`. Outputs `~/cw-b2/benchmarks/echols/results/b2-<engine>-<half>-<slot>`.
  Started 02:05: PT half a on Leibniz GPU3 (3080), PT half b on Espresso (4060 Ti), tabu half a on Dijkstra
  (5090, shared), tabu half b on Turing GPU0 (3090, shared). About 4 h each.
- **2026-12-02, slot J catch-up.** Joule reboot lost part of the (10,8) ablation. `~/cw-ablation/run_abl_J2.sh`
  reruns `old233_62_10_8` for m6tabu_ro (into `abl-m6tabu_ro-J2`) and the full m6tabu_si, m3pt_e5 and m3pt_e7
  groups for slot J, with the original binary `cwsa-718589f`. Started on Joule.
- **2026-12-02 ~02:00, Lebron unreachable** (no route to host). Slot Lb's m3pt_e5 group was cut short and
  m3pt_e7 never started (cases `old233_50_10_8`, `old233_58_10_8`); rerun them once a GPU is free.
- **Deferred (⏸).** Measurements that need a clean, dedicated machine (kernel repeats C7, roofline C8, CPU/GPU
  throughput in C5) are not run for now.
- **2026-12-02 10:50, A1 runs complete** (`docs/results/pairs-summary.md`). Primary 107 targets, 535 pairs per
  comparison, exact sign test on discordant pairs, 95% CI = bootstrap over targets:
  - PT+D-core vs PT: 255 vs 193 solved, discordant 67:5, +11.6 pp [+7.1, +16.6], p = 6e-15. Gains in (8,6) +27 pp,
    (8,7) +9 pp, (10,7) +9 pp, (10,8) +20 pp; no (d,w) group where D-core loses significantly.
  - tabu+D-core vs tabu: 265 vs 254, discordant 38:27, +2.1 pp [-2.4, +6.5], p = 0.22 overall. In (10,8)
    discordant 13:0, +17 pp [+5.3, +33.3], p = 2.4e-4 (survives Bonferroni over the 17 (d,w) groups). (10,8) was the regime named before
    these runs (critique M2), so this is the confirmatory test.
  - pairs7, tabu vs PT+D-core (dedicated 4090): (10,8) 41 vs 51, discordant 0:10, p = 0.002; (10,7) 48 vs 33,
    discordant 21:6, p = 0.006. The better engine depends on (d,w); supports engine selection by (d,w) (L207).
  - Caveats: pairs6 ran on GPUs shared with other users' jobs; load hits both arms of a pair equally but slows
    absolute times. The monitor's interference flag (pairs6 98%, pairs7 72% of trials) also counts the concurrent
    partner arm as a foreign GPU process, so it does not measure outside load by itself. hu10 and local8 groups are in the summary, not pooled.
- **2026-12-02 ~11:30, interference in pairs6 and the (8,7) check.** Excluding the partner arm, outside GPU
  processes were present in 100% of Turing trials and 39–82% of Leibniz trials; Leibniz trials also had heavy
  foreign CPU load on their cores or SMT siblings (median ~78%), which can slow the D-core clique search more than
  the plain arm. pairs7 (meow1 4090) had none. pairs6 tabu vs PT+D-core are in different pairs, so their
  comparison is not interference-matched: (8,7) favors PT+D-core there (discordant 3:16), but only (10,7)/(10,8)
  have a direct dedicated-GPU test. 🔄 `pairs8-m1`: `gpu_tabu:pt_dcore_b1m` on the 26 (8,7) targets, 5 seeds,
  meow1 GPU 2 (same GPU, CPUs 24–27 and binary as pairs7), `~/cw-pairs/run_pairs8.sh`, started ~11:30, about 6–10 h.
