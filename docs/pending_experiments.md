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

- [ ] 🔄 **A1. Four configurations**: tabu, tabu+D-core, PT, PT+D-core, multiple seeds, paired.
  Running: `pairs6` (all 125 targets, so it covers the 117; 5 seeds; `gpu_tabu:dcore_b1m`, `pt:pt_dcore_b1m`; shared 3090s on Leibniz L1/L2/L5 and Turing T1/T2/T5; about half done) and `pairs7-m1` (`gpu_tabu:pt_dcore_b1m` direct pairs on the 37 (10,7)+(10,8) targets, dedicated 4090 on meow1 GPU 2; just started). Logs record backbone size per round and D-core stage times, but not the fraction of unreplaced seed words.
  Fills:
  - Abstract and intro main result, findings by (d,w) (L22, L36)
  - §5.3 success at 300 s, overall and by (d,w), paired intervals (L183)
  - Success versus time budget (L156), from log timestamps
  - §5.5 D-core round outcomes by (d,w) (L202), needs a new analysis script (the Phase 1 `dcore_mechanism.py` was archived to `~/cw-archive/phase1-old/`)
  - M2: mean |B| and k at first trigger and across rounds, fraction of unreplaced seed words (L83)
  - M6: fraction of the budget with walks paused by D-core, by engine and group (L99)
  - §5.6 targets solved per configuration, union, held-out (d,w) engine selection (L207)
  - Separate group for the 21 near-subset start codes (L145), analysis only
  - Record hardware, load control, seeds, pairing and statistics (L147)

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
