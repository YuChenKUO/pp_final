# GPU performance measurements

Measurements for §5.2 (GPU system) and §3 (asynchronous rounds) of the paper, and items C5 (throughput part), C7
and C8 of [pending experiments](../../pending_experiments.md). Measured 2026-12-01 to 12-02 on `sslab-rtx4090`: one
RTX 4090 (128 SMs, 24 GB, 72 MB L2, driver 595.99.02, SM clock about 2.77 GHz), Intel host with 8 P-cores (16
threads) and 8 E-cores. Every GPU row comes from one job on an otherwise idle GPU. Before and during each run the
scripts checked for other users' compute processes, and no retained row recorded one. Host work is pinned to
physical P-cores. These are system measurements on this GPU model only.

## Code versions and instances

- **Round 4** (2026-12-02, the main results): `bin/cwsa` and `bin/cwsa_cpu` built from `origin/main` `5d525ec`
  (sources byte-identical), and the tabu kernel before the optimisations, built from `f838dab^`. Commit `5d525ec`
  differs from `0d550aa` only by ablation flags that are off by default.
- **Rounds 1–2** (2026-12-01): binary `392ddad`, whose kernels equal those of `5d525ec`. Only kernel-level results
  from these rounds are kept here (walk sweep, memory, enumeration balance, success versus walks). Their D-core
  timing used the synchronous Phase 1 mode and has been removed.
- **Instances.** The Phase 1 candidates are split into strata by d (8, 10) × w (≤6, 7–8, ≥9) × target size
  (<1000, 1000–3999, ≥4000). One instance is drawn from each of the 12 non-empty strata
  ([selection](strat/selection.json)), and a second from each stratum that has one, giving 23
  ([selection23](strat/selection23.json)). Draws use a fixed seed and ignore outcomes. Throughput runs use a target
  one word beyond the best known code, so fixed work is not cut short. D-core runs use the Phase 1 target.

## 1. Kernel throughput and the tabu optimisation path (C7)

Steady-state rate = walks·(I₂−I₁)/(t₂−t₁) from two `-iters` runs with the same seed, so start-up cancels. 2,048
walks, 12 instances, three repeats. The coefficient of variation is at most 0.74% for every configuration.
[Data](gpu-kernel-breakdown.csv)

Tabu, million steps/s. Columns add one change at a time: the pre-optimisation kernel (128 threads, near lists
reserved at full size in shared memory), a 512-entry shared-memory cap (`-tb 128 -noslice`), the bit-sliced scan
(`-tb 128`), and 256 threads (the default).

| instance | M | pre-`f838dab` | + list cap | + bit slice | + 256 threads |
|---|---:|---:|---:|---:|---:|
| 46_10_6 | 62 | 47.6 | 46.8 | **99.0** | 66.7 |
| 26_10_12 | 215 | 48.2 | 47.0 | **106.3** | 74.6 |
| 31_8_7 | 481 | 28.3 | 27.3 | 45.6 | **51.2** |
| 44_8_6 | 578 | 18.1 | 17.6 | 34.7 | **38.6** |
| 47_10_8 | 798 | 15.9 | 16.2 | 32.7 | **36.8** |
| 56_8_6 | 1168 | 10.0 | 11.0 | 22.5 | **27.8** |
| 50_10_8 | 1202 | 12.2 | 13.8 | 27.5 | **32.3** |
| 33_8_8 | 1853 | 8.7 | 13.7 | 23.1 | **29.6** |
| 26_8_12 | 3075 | 4.7 | 14.0 | 21.0 | **28.5** |
| 63_10_8 | 4233 | 2.6 | 6.2 | 13.0 | **17.6** |
| 28_8_14 | 6393 | — | 7.8 | 11.6 | **17.0** |
| 44_8_8 | 7753 | — | 6.2 | 9.7 | **14.0** |

— : the pre-optimisation kernel needs more shared memory than a block can have (140,646 and 170,566 of 101,376
bytes).

- The cap matters most once the full-size lists limit occupancy: 1.6–3.0× from M = 1853 up, at most 13% below.
  The bit-sliced scan then adds 1.5–2.3× at every size, and 256 threads add 11–47% from M = 481 up.
- Over the whole path the default is 6.8× faster at M = 4233, in line with the 2.7 → 18.1 of the
  [throughput README](../../../benchmarks/throughput/README.md) at M = 3731.
- **The default block size is not best at small M.** At M = 62 and 215, `-tb 128` is 1.4–1.5× faster than the
  default 256 threads.

PT, million proposals/s (default marked \*):

| M | `-ptk 0` | `-ptk 1` | `-ptk 2 -ptb 64` | `-ptb 128` | `-ptb 256` | `-ptk 3 -ptb 256` |
|---:|---:|---:|---:|---:|---:|---:|
| 62 | **1153\*** | 1136 | 671 | 663 | 441 | 286 |
| 481 | **476\*** | 462 | 376 | 383 | 309 | 249 |
| 798 | 265\* | 281 | 276 | **285** | 250 | 221 |
| 1202 | 171 | 191 | 207 | **208\*** | 200 | 181 |
| 3075 | 69 | 66 | 84 | 97 | 100\* | **102** |
| 7753 | 9.2 | — | — | 10.9 | **42.5\*** | 30.5 |

Six of the twelve instances shown; all twelve are in the data. The default choice is best or within 8% on all
twelve. At M ≥ 6393, block-per-walk with 256 threads is about 4× faster than with 128.

Correctness: PT variants give identical `-check` hashes; tabu `-check` reports no `BUG`.

## 2. Nsight Compute (C8)

`ncu` with `--clock-control none` on one launch per kernel, 12 instances
([data](gpu-ncu.csv), [script](ncu_round4.sh)). Medians and ranges over the instances:

| kernel | SM throughput | L2 hit | DRAM throughput | achieved / theoretical occupancy | warp cycles per issued instruction | no eligible warp |
|---|---:|---:|---:|---:|---:|---:|
| `tabuKernel`, default | 40% (39–43) | 99.9% | 0.2% (≤0.5) | 74% / 83% (64–75 / 67–83) | 20.6 (17.7–21.4) | 58% |
| `tabuKernel`, pre-`f838dab` | 81% (25–88) | 99.8% | 0.1% | 27% / 29% (8.3–71 / 8.3–100) | 6.5 | 49% |
| PT walk kernel, default | 68% (43–76) | 99.8% | 0.2% (≤6.0) | 77% / 100% (29–90) | 16.3 | 44% |
| `scanKernel` (enumeration) | 68% (28–87) | 98% | 0.0% | 79% / 100% (14–86) | 13.4 | 30% |
| `poolStep` (one instance) | 9% | 100% | 0.0% | 32% / 100% | 40.5 | 91% |

- **The working set lives in L2.** L2 hit rates are about 99.9% and DRAM throughput is below 1% except PT at
  M = 7753 (6%). A DRAM roofline is therefore not the relevant bound. The kernels are integer and popcount code, so
  the FP roofline chart has no meaningful points either. The fitting picture is latency: more than half of the
  scheduler cycles have no eligible warp, and a tabu warp waits about 20 cycles per instruction.
- **Where the latency goes** ([stall data](gpu-ncu-stalls.csv), from the raw stall sampling of the same reports;
  median cycles per issued instruction, and share):

  | kernel | cycles | largest stall reasons |
  |---|---:|---|
  | `tabuKernel`, default | 20.6 | barrier 9.9 (50%), wait 3.0 (15%), long scoreboard 1.7 (9%) |
  | PT block kernel (M ≥ 1024) | 18.8 | long scoreboard 6.3 (37%), barrier 3.2 (16%), wait 2.3 (12%) |
  | PT warp kernel (M < 1024) | 6.8 | wait 2.1 (33%), selected 1.0 (15%) |
  | `scanKernel` | 13.4 | wait 3.3 (25%), short scoreboard 3.1 (25%) |
  | `poolStep` | 40.4 | long scoreboard 29.0 (72%) |

  For tabu the barrier share falls with M, from 66% at M = 62 to 32% at M = 7753: a step does little work between
  the barriers that separate its phases, which also explains why 128 threads beat 256 at the smallest M. PT's block
  kernel and the pool heuristic wait on global loads that hit in L2 (long scoreboard). The warp kernel stalls
  little but is limited by occupancy.
- **Occupancy explains the old tabu kernel.** Its full-size lists cut theoretical occupancy to 8.3% at M = 3075
  and 4233 (one block per SM), confirming the 8.3% quoted for M = 3731.
- **⚠ SM throughput is not an efficiency measure here.** The tuned tabu kernel runs at 39–43% SM throughput, lower
  than the slower variants (`-noslice` 76–89%, `-nearcap 1` 71–85%, the old kernel up to 88%). The bit-sliced scan
  removes most instructions, so the SMs are busy for less of the time while throughput doubles. The paper's
  sentence "Nsight Compute then reports 82–87% SM throughput for the tuned tabu kernel" does not match these
  measurements of the current default and should be revised.
- **Balance across SMs.** SM active cycles are 90–100% of elapsed cycles for tabu and 80–100% for PT. Enumeration is
  balanced across SMs too, although work per block varies (Section 6).
- **Annealing kernel.** At M < 1024 PT maps a warp to a walk (8 walks per 256-thread block) and reaches about 30%
  achieved occupancy (61 registers per thread), as noted in the throughput README.

## 3. Walk-to-block mapping and per-walk memory

| engine | mapping (default) | per-walk device memory, M = 62 → 7753 |
|---|---|---:|
| tabu | one 256-thread block per walk (grid = walks), near lists in shared memory up to 512 entries per list, spill to global | 12 KiB → 1.6 MiB |
| PT, M < 1024 | one warp per walk, 8 walks per 256-thread block | 1 KiB → 9 KiB |
| PT, M ≥ 1024 | one block per walk, 128 threads (M < 2048) or 256 threads | 14 KiB → 91 KiB |

Per-walk memory is the slope of peak GPU memory against walk count (256–16,384 walks,
[data](gpu-strat-throughput.csv)). PT holds about 12 bytes per word (the word and its conflict count). Tabu also
keeps per-walk near lists, which bounds the walk count: at M ≥ 7753, 16,384 tabu walks exceed 24 GB.

## 4. Walk count and success

- **Throughput.** On the twelve instances ([data](gpu-strat-throughput.csv)), 2,048 walks reach 78–98% of the best
  total throughput measured for 256–16,384 walks (65% for PT at M = 798, where the warp kernel is slower at 2,048
  walks than at 1,024). Tabu reaches 90% of its best at 1,024–4,096 walks. PT gains up to 16,384 walks at small M.
- **L2 capacity.** At M = 12649, PT falls from 18.6 to 7.0 million proposals/s between 512 and 1,024 walks.
  512 walks × ≈152 KB already exceed the 72 MB L2 ([data](gpu-throughput.csv)). This is consistent with the L2
  residency seen by ncu, but it is an inference.
- **Success versus walks** ([data](gpu-strat-walks-success.csv)): PT and PT+D-core in time mode (`-dcore 10`, the
  default 10⁷-node budget of that binary), twelve instances, three seeds, 120 s, one job:

  | walks | PT | PT+D-core | instances where PT+D-core solves more / fewer |
  |---:|---:|---:|---:|
  | 512 | 7/36 | 8/36 | 1 / 0 |
  | 2,048 | 10/36 | 11/36 | 1 / 0 |
  | 8,192 | 14/36 | 18/36 | 4 / 0 |

  Both engines solve more with more walks. With 36 trials per cell the D-core margin is a trend only.

## 5. Asynchronous D-core: time the walks are paused (§3)

The paper's setting (`-dcore 10 -clique-budget 1000000`, 300 s, as `dcore_b1m` and `pt_dcore_b1m`), 23 instances ×
seeds 1, 2 × {tabu, PT}, each under nsys ([data](gpu-dcore-pause.csv)). The pause is the time the walks stop for a
round: snapshot copy, elite and backbone, GPU enumeration, the quick exact check and the GPU pool heuristic. The CPU
clique search runs beside the walks and is not counted.

- **Median pause is small:** 0.2% of the run for tabu and 0.4% for PT. 42 of the 92 runs solve the target, most
  within seconds.
- **Unsolved runs can pause much longer:** 11–29% (median per group) in every d = 8 group and 25–30% in (10,13),
  and up to 43–48% in single runs on 64_10_8 and 63_10_8. (10,6) and (10,12) stay near 0%. By group, median pause
  of unsolved runs:

  | (d, w) | tabu | PT | (d, w) | tabu | PT |
  |---|---:|---:|---|---:|---:|
  | (8,6) | 26% | 27% | (10,6) | 0% | 0% |
  | (8,7) | 11% | solved | (10,8) | 0.3% | 26% |
  | (8,8) | 12% | 0.2% | (10,12) | solved | 0% |
  | (8,12) | 26% | 15% | (10,13) | 25% | 30% |
  | (8,14) | solved | 29% | | | |

  Each group has 1–6 of the 23 instances (6 for (10,8), 4 for (8,6) and (8,8), 1 for (8,12), (8,14), (10,12) and
  (10,13)) and two seeds; "solved" means every run of that group solved the target. (8,10) is not shown: all its
  runs solved.
- **Cause: the GPU pool heuristic.** In those runs nearly all of the pause is `poolStep`. Each round with a small
  unsettled pool runs the heuristic for its full time cap (`-dgpu`, 3 s), and rounds start every 10 s, so the
  pause approaches 30%. Example: 56_8_6 tabu, 28 of 29 rounds ran the heuristic and it took 28% of the run. On
  63_10_8 and 64_10_8 enumeration adds 17–22% (C(63,8) and C(64,8) ≈ 4×10⁹ words per round).
- Initialisation before the first walk kernel takes at most 0.31 s and host–device copies at most 0.23 s per run.
- Removing the heuristic returns this time to the walks but lowers success (Section 9).

## 6. Load balance of candidate enumeration

A measurement-only build ([patch](scanwork.patch)) counts the Hamming-distance tests each of the 4,096 blocks of
`scanKernel` performs. Max/mean per enumeration is 2.6–4.6 on most instances, 8.7–9.8 on two, and 1.1 at
M = 12649 ([12 instances](gpu-strat-pool-scan-balance.csv), [4 sizes](gpu-pool-scan-balance.csv)). Instances where
every block has work still reach 4.2–4.6, so the imbalance comes from early rejection: a word stops at its first
conflicting backbone word, and that point varies across the colex order. ncu shows the SMs themselves busy for
90–100% of the kernel. These counts used backbones from the synchronous mode; the kernel is the same.

## 7. Same algorithm on CPU and GPU (C5, throughput)

The CPU port (`cwsa_cpu`, `std::thread`) on 1, 2, 4 and 8 P-core threads and 16 threads (8 P-cores + 8 E-cores,
no SMT siblings), 32 walks, two repeats, against the GPU default with 2,048 walks ([data](gpu-cpu-port.csv)).
GPU-to-CPU throughput ratio, median (range) over twelve instances:

| CPU threads | tabu | PT |
|---:|---:|---:|
| 1 | 1,618 (1,052–2,414) | 516 (264–684) |
| 4 | 418 (275–624) | 146 (130–178) |
| 8 | 251 (166–370) | 95 (85–111) |
| 16 | 186 (128–269) | 84 (77–111) |

From 1 to 16 threads the CPU port speeds up 8.7× (tabu) and 5.9× (PT); half of the 16 are E-cores. This compares
one GPU with this host's cores, not equal hardware. The host is shared: the one-minute load average before each
run was 2.6–14, recorded per row, and includes the decaying load of our own previous run, so other users' share
cannot be separated.

## 8. Jobs per GPU

Two or four concurrent tabu or PT jobs on one GPU lower aggregate throughput by 5–13% (two instances, 60 s,
[data](gpu-jobs-per-gpu.csv)). This bears on paired runs that share a GPU. The `pt_dcore_sync` rows of that file
use the old synchronous mode and are not current.

## 9. GPU pool heuristic ablation

Section 5 found the GPU pool heuristic behind most of the pause. This tests whether removing it helps
tabu+D-core: `benchmark.py --pairs dcore_b1m:dcore_b1m_dgpu0` (the new method adds `-dgpu 0`), the 17 (10,7) and
14 (8,6) primary targets, seeds 1–3, 300 s, both arms concurrently on the dedicated 4090, 93 pairs
([per-target data](gpu-dgpu-ablation.csv), [analysis](dgpu_ablation.py)). No pair saw a third GPU process.

| group | full D-core | without heuristic | targets better / worse without | exact sign-flip p |
|---|---:|---:|---:|---:|
| (10,7) | 30/51 | 24/51 | 0 / 6 | 0.031 |
| (8,6) | 27/42 | 27/42 | 1 / 1 | 1.0 |
| all | 57/93 | 51/93 | 1 / 7 | 0.070 |

- The pause is real: where neither arm solves, the walks make 1.36× as many moves without the heuristic (median,
  1.00–1.50).
- Success still falls. Six successes of full D-core come from the heuristic itself; without it the host clique
  search completes three. On these targets the heuristic pays for its pause, so the pause does not explain why
  D-core is not confirmed for tabu. Exploratory, like the other ablations.
- For reference, pairs6 with the same seeds solved 27 (tabu) and 28 (tabu+D-core) on (10,7), and 28 and 28 on
  (8,6), on shared RTX 3090s.

## Not measured

- The node budgets 10⁵ and 10⁷, single-walk consensus and reseed-only variants (running elsewhere).
- Multi-GPU scaling (one GPU here) and other GPU models (RTX 3090, sm_86).
- A shorter, nonzero time cap for the GPU pool heuristic (only 3 s and 0 were compared).

## Files and reproduction

| File | Content |
|---|---|
| `gpu-kernel-breakdown.csv` | Section 1: mean, sd and CV per instance and configuration (round 4) |
| `gpu-ncu.csv` | Section 2: one row per profiled kernel launch |
| `gpu-ncu-stalls.csv` | Section 2: warp stall cycles per issued instruction by reason, one row per launch |
| `gpu-strat-throughput.csv`, `gpu-throughput.csv` | Sections 3–4: walk sweep with peak memory (rounds 1–2) |
| `gpu-strat-walks-success.csv` | Section 4: success versus walks (round 2) |
| `gpu-dcore-pause.csv` | Section 5: one row per asynchronous D-core run (round 4) |
| `gpu-plain-rates.csv` | Steps/s of tabu and PT without D-core on the 23 instances (round 4) |
| `gpu-strat-pool-scan-balance.csv`, `gpu-pool-scan-balance.csv` | Section 6 |
| `gpu-cpu-port.csv` | Section 7 |
| `gpu-jobs-per-gpu.csv` | Section 8 |
| `gpu-dgpu-ablation.csv`, `dgpu_ablation.py` | Section 9: solved seeds per target and arm, and the analysis |
| `gpu-kernel-variants.csv`, `gpu-strat-kernel-variants.csv` | Kernel variants on four sizes and twelve instances (rounds 1–2) |
| `strat/selection.json`, `strat/selection23.json`, `gpu-strat-selection.csv` | Instances and targets |
| `run_round4.py` (+ `run_round3.py`, `run_all.py`) | Round 4 driver and the helpers it imports |
| `run_strat.py`, `make_report.py` | Rounds 1–2 driver and summaries |
| `make_report_round4.py` | Builds the round 4 and ncu CSV files |
| `ncu_round4.sh` | Nsight Compute run (needs sudo on this machine) |
| `ncu_stalls.py` | Extracts the stall breakdown from the reports (`ncu --page raw`) |
| `scanwork.patch` | Per-block counters for Section 6 |

Raw logs, nsys traces, ncu reports and certificates stay in the output directories and are not in git.

```bash
# binaries for round 4
mkdir -p scratch/gpu_perf/bin scratch/gpu_perf/src scratch/gpu_perf/old
for f in cwsa.cu cwsa_cpu.cpp code_io.h dcore.h work_budget.h; do git show 5d525ec:src/$f > scratch/gpu_perf/src/$f; done
nvcc -O3 -std=c++17 -gencode arch=compute_86,code=sm_86 -gencode arch=compute_89,code=sm_89 \
  -o scratch/gpu_perf/bin/cwsa_5d525ec scratch/gpu_perf/src/cwsa.cu
g++ -O3 -std=c++17 -mpopcnt -pthread -o scratch/gpu_perf/bin/cwsa_cpu_5d525ec scratch/gpu_perf/src/cwsa_cpu.cpp
git show f838dab^:src/cwsa.cu > scratch/gpu_perf/old/cwsa.cu
nvcc -O3 -std=c++17 -gencode arch=compute_89,code=sm_89 -o scratch/gpu_perf/bin/cwsa_pre_f838dab scratch/gpu_perf/old/cwsa.cu
# measurements (about 10.5 h), then ncu as root, then the tables
python3 -I docs/results/gpu-performance/run_round4.py scratch/gpu_perf/round4_20261202
sudo -v
sudo nohup bash docs/results/gpu-performance/ncu_round4.sh > scratch/gpu_perf/ncu_round4.out 2>&1 &
for f in scratch/gpu_perf/ncu_round4/*.ncu-repz; do ncu --import "$f" --csv --page details > "${f%.ncu-repz}.csv"; done
python3 -I docs/results/gpu-performance/make_report_round4.py scratch/gpu_perf/round4_20261202 \
  scratch/gpu_perf/ncu_round4 docs/results/gpu-performance
python3 -I docs/results/gpu-performance/ncu_stalls.py scratch/gpu_perf/ncu_round4 \
  docs/results/gpu-performance/gpu-ncu-stalls.csv
```
