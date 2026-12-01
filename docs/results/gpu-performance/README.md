# GPU performance measurements

Measured 2026-12-01 on `sslab-rtx4090` (one RTX 4090, 24 GB, 72 MB L2, driver 595.99.02). Every row comes
from a single job on an otherwise idle GPU: before and during each run the scripts checked for other users'
compute processes, and no row recorded one (`foreign=0` throughout). Host work is pinned to one physical
P-core per job. Speeds are system measurements on this GPU model only.

The binary is `bin/cwsa` built at `392ddad`, whose `src/cwsa.cu` equals `f4db43a`, the Phase 1 code. Commit
`6794cb6` changes D-core only behind the new `-clique-budget` and `-dcore-overlap` flags, so the kernels and
the default paths measured here are unchanged. Those two flags are **not** measured here.

This note supports two items of the [research positioning](../../research_positioning.md#v-experiments):
the GPU throughput ablation (repeated fixed-work runs per kernel variant, item 5 of
[missing experiments](../../missing_experiments.md)) and the GPU/CPU time split behind the diagnosis.

## Instances

- **Four sizes** (`m*` runs): $M$ = 353, 1354, 3732 and 12649 or 12663, from the benchmark seeds and
  `old233_48_8_8`. Targets lie beyond known codes where possible so fixed work is not cut short.
- **Twelve stratified instances** (`s*` runs): one Phase 1 candidate per non-empty stratum of
  $d \in \{8,10\}$ × $w$ (≤6, 7–8, ≥9) × target size (<1000, 1000–3999, ≥4000), drawn with a fixed seed
  without looking at outcomes ([selection](strat/selection.json)). Throughput runs use one word beyond the
  best known code; the success sweep uses the Phase 1 target. Tabu work per step, $2w(n-w)$ swaps, ranges
  from 336 to 880.

## 1. Fixed-work throughput of kernel variants

Steady-state rate = walks·(I₂−I₁)/(t₂−t₁) from two `-deterministic -iters` runs with the same seed, so
start-up cancels. 2,048 walks. PT counts proposals, tabu counts steps (each scans $2w(n-w)$ swaps); the two
are not comparable. Mean of three runs (two at the largest size); the coefficient of variation is at most
0.6% for every configuration. [Data](gpu-kernel-variants.csv)

PT, million proposals/s:

| $M$ | `-ptk 0` | `-ptk 1` | `-ptk 2 -ptb 64` | `-ptb 128` | `-ptb 256` | `-ptk 3 -ptb 256` |
|---:|---:|---:|---:|---:|---:|---:|
| 353 | **592.2** | 560.6 | 438.2 | 453.3 | 336.7 | 260.5 |
| 1354 | 154.7 | 171.1 | 189.8 | **195.7** | 187.2 | 182.9 |
| 3732 | 46.0 | 45.2 | 54.3 | 80.8 | 83.2 | **84.7** |
| 12649 | 5.6 | — | — | — | **7.3** | — |

Tabu, million steps/s (default: `-tb 256 -nearcap 512`):

| $M$ | default | `-tb 128` | `-tb 512` | `-nearcap 1` | `-nearcap 128` | `-nearcap 1024` | `-noslice` |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 353 | 59.9 | **67.4** | 35.9 | 30.2 | 61.6 | 59.8 | 32.7 |
| 1354 | **34.9** | 28.1 | 23.3 | 15.2 | 19.7 | 24.1 | 16.6 |
| 3732 | **19.2** | 14.2 | 13.6 | 6.5 | 6.9 | 10.6 | 7.0 |
| 12663 | **7.9** | 5.2 | 7.3 | 4.0 | 4.2 | 5.0 | 4.5 |

— : rejected by the program (`-ptk 1` needs $M \le 4096$, `-ptk 2/3` need $M \le 64\cdot$ptb) or, for
`-ptk 3`, failed for lack of shared memory.

- The bit-sliced move scan matters most for tabu: `-noslice` keeps 0.36–0.66 of the default speed on all 16
  instances. Moving the near lists to global memory (`-nearcap 1`) keeps 0.33–0.62.
- PT switches from warp-per-walk to block-per-walk between $M$ = 353 and 1354, as the default rule does.
- On the twelve stratified instances (one run each, [data](gpu-strat-kernel-variants.csv)) the defaults are
  best or within 8%, with one exception: for $M$ = 62 and 215, `-tb 128` is 1.43–1.47× faster than the
  default `-tb 256`.
- Tabu at $M$=3732 (19.2) agrees with the [throughput README](../../../benchmarks/throughput/README.md)
  (18.1 at $M$=3731, single run).
- Correctness: all PT variants give the same `-check` hash; tabu `-check` found no `BUG` (tabu cannot be
  hash-checked because its near lists are built with atomics).

## 2. Walk count, memory and success

Same method, walks 128–16,384 on the four sizes (two or three runs, [data](gpu-throughput.csv)) and walks
256–16,384 on the twelve instances (two runs, [data](gpu-strat-throughput.csv)).

- **Saturation.** On the twelve instances, 2,048 walks reach 78–98% of the best total throughput measured,
  except PT on 47_10_8 ($M$=798, 65%), where the default warp-per-walk kernel is slower at 2,048 walks than
  at 1,024. Tabu reaches 90% of its best at 1,024–4,096 walks. PT keeps gaining at small $M$: at $M$=62 and
  215, 16,384 walks give 1.3× the rate of 2,048.
- **L2 capacity.** At $M$=12649, PT falls from 18.6 to 7.0 million proposals/s between 512 and 1,024 walks.
  A walk's words and conflict counts take about 12 bytes per word (≈152 KB), so 512 walks already fill
  about 78 MB against the 72 MB L2. This is consistent with the PT kernels being cache-bound. It is an
  inference, not a counter measurement.
- **Memory capacity.** Tabu at 16,384 walks runs out of GPU memory at $M$=7753 and 12663; 8,192 walks at
  $M$=12663 use 22,760 MiB. At 2,048 walks on the twelve instances, peak use is at most 3,716 MiB for tabu
  and tabu+D-core, 712 MiB for PT and PT+D-core, and 622 MiB for LNS. [Per-method data](gpu-strat-method-cost.csv)
- **Success versus walks.** PT and PT+D-core on the twelve instances, Phase 1 target, three seeds, 120 s
  time budget, one job ([per-instance data](gpu-strat-walks-success.csv)):

  | walks | PT | PT+D-core | instances where PT+D-core solves more / fewer |
  |---:|---:|---:|---:|
  | 512 | 7/36 | 8/36 | 1 / 0 |
  | 2,048 | 10/36 | 11/36 | 1 / 0 |
  | 8,192 | 14/36 | 18/36 | 4 / 0 |

  Both engines solve more with more walks. The D-core margin grows with walks, but with 36 trials per cell
  this is a trend, not a significance claim. The four-instance pilot suite
  ([data](gpu-walks-success.csv), 60 s) showed a much larger margin (12/12 vs 7/12 at 4,096 walks) and
  overstates it. Note that this D-core runs in time mode (asynchronous, every 10 s), not the Phase 1
  deterministic mode.

## 3. GPU walks versus CPU completion

**Synchronous versus asynchronous D-core** (60 s, one job, [data](gpu-strat-dcore-overlap.csv)). Synchronous
is the Phase 1 setting (deterministic, a round every 20,000 steps, the walks wait for the CPU). Asynchronous
is time mode (`-dcore 10`, the CPU clique search runs beside the walks). This is not the new
`-dcore-overlap` mode, which keeps the 20,000-step trigger.

| instance | $M$ | PT+D-core GPU use, sync → async | PT+D-core steps/s gain | tabu+D-core GPU use, sync → async |
|---|---:|---|---:|---|
| 50_10_8 | 1202 | 2% → 99% | 90× | 99% → 100% |
| 56_8_6 | 1168 | 5% → 99% | 67× | 99% → 100% |
| 33_8_8 | 1853 | 5% → 100% | 39× | 99% → 100% |
| 47_10_8 | 798 | 5% → 100% | 25× | 9% → 99% |
| 31_8_7 | 481 | 8% → 95% | 15× | 6% → 97% |
| 28_8_14 | 6393 | 12% → 98% | 8× | 62% → 99% |
| 63_10_8 | 4233 | 99% → 99% | 3.6× | 78% → 98% |
| 26_10_12 | 215 | 98% → 98% | 1.0× | 5% → 98% |
| other four | 62–7753 | 95–99% → 98–100% | 1.0–1.6× | 98–99% → 98–100% |

GPU use is `nvidia-smi` utilisation sampled every 200 ms (the share of time a kernel is running, not SM
occupancy). On half of the instances the synchronous PT+D-core leaves the GPU idle most of the time, while
on the others the CPU step is short and nothing is lost. The asynchronous mode also runs far fewer rounds
(5 against up to 1,672 in 60 s), so the comparison mixes overlap with trigger frequency.

**nsys timelines** (Phase 1 protocol, 100,000 steps and 120 s checkpoints, one job,
[data](gpu-strat-nsys-stages.csv)):

- Initialisation before the first walk kernel takes 0.07–0.20 s; host–device copies total at most 0.9 s per
  run. Neither is a bottleneck.
- In synchronous PT+D-core, walk kernels run for under 2% of the wall time on 31_8_7, 56_8_6 and 44_8_6.
  The rest is mostly the CPU clique search.
- Candidate enumeration (`scanKernel`) can dominate the GPU: on 63_10_8 ($\binom{63}{8} \approx 3.9\cdot
  10^9$ words) it takes 81 s of a 123 s synchronous PT+D-core run, leaving walks 21%.

**Phase 1 logs** (the 50 targets run on this machine, two jobs per GPU, so seconds are descriptive):
32,856 of 116,849 D-core rounds (28%) could not enumerate the pool because it exceeded $2^{20}$ words, all
on targets with $M$ < 1000. GPU enumeration took 5% (tabu+D-core) and 10% (PT+D-core) of solver time.

## 4. Load balance of candidate enumeration

A measurement-only build ([patch](scanwork.patch)) counts the Hamming-distance tests each of the 4,096
blocks performs in `scanKernel`. Max/mean per enumeration, median over five rounds
([twelve instances](gpu-strat-pool-scan-balance.csv), [four sizes](gpu-pool-scan-balance.csv)):

- 2.6–4.6 on most instances, 8.7 and 9.8 on 44_8_6 and 26_8_12, and 1.1 at $M$=12649.
- Part of this is partitioning: with fewer candidate words than 4,096 × 256 threads × chunk, trailing blocks
  get no work. But 62_10_8 and 63_10_8, where every block has work, still reach 4.2–4.6, so most of the
  imbalance comes from early rejection: a word fails at its first conflicting backbone word, and that point
  varies across regions of the colex order.

## 5. Jobs per GPU

[Data](gpu-jobs-per-gpu.csv) (two instances, 60 s, two runs):

- Two or four concurrent jobs lower aggregate throughput by 5–13% for tabu, PT and asynchronous PT+D-core.
- Synchronous PT+D-core at $M$=406 is the exception: 1 → 4 jobs raises aggregate steps/s from 38 to 116
  million, because other jobs fill the time the GPU waits for the CPU.
- Phase 1 on this machine completed 1,250 trials in 30.3 h with two jobs on one GPU (41 trials/h).

## Not measured

- **SM throughput, achieved bandwidth and occupancy.** GPU counters need administrator rights here
  (`RmProfilingAdminOnly=1`; `ncu` and `nsys --gpu-metrics-devices` both fail with `ERR_NVGPUCTRPERM`). The
  ncu figures in the [throughput README](../../../benchmarks/throughput/README.md) come from another machine.
- **`-clique-budget` and `-dcore-overlap`** (added after these runs).
- **Multi-GPU scaling** (one GPU here) and **RTX 3090 (sm_86)**.
- Per-trial peak GPU memory in Phase 1: the two-jobs-per-GPU logs do not identify the solver process
  reliably, so memory is taken from the single-job runs above.

## Files and reproduction

| File | Content |
|---|---|
| `gpu-kernel-variants.csv`, `gpu-strat-kernel-variants.csv` | Section 1, per configuration: median, spread, peak memory |
| `gpu-throughput.csv`, `gpu-strat-throughput.csv` | Section 2, walk sweep |
| `gpu-method-cost.csv`, `gpu-strat-method-cost.csv` | 100,000 steps per method: wall time, peak memory, GPU use |
| `gpu-walks-success.csv`, `gpu-strat-walks-success.csv` | Success versus walks (pilot suite, twelve instances) |
| `gpu-strat-dcore-overlap.csv`, `gpu-nsys-stages.csv`, `gpu-strat-nsys-stages.csv` | Section 3 |
| `gpu-pool-scan-balance.csv`, `gpu-strat-pool-scan-balance.csv` | Section 4 |
| `gpu-jobs-per-gpu.csv` | Section 5 |
| `gpu-strat-selection.csv`, `strat/selection.json` | The twelve instances and their targets |
| `run_all.py`, `run_strat.py` | The measurement drivers (usage at the top of each) |
| `make_report.py` | Builds the CSV files from the drivers' output directories |
| `scanwork.patch` | Per-block counters for Section 4, applied to a copy of `src/cwsa.cu` |

Each driver records the commit, binary hash and GPU; raw logs, nsys traces and certificates stay in the
output directory and are not in git.

```bash
make bin/cwsa
# Section 4 only: build the instrumented copy
mkdir -p scratch/gpu_perf/bin && git show 392ddad:src/cwsa.cu > scratch/gpu_perf/cwsa.cu
patch scratch/gpu_perf/cwsa.cu docs/results/gpu-performance/scanwork.patch
cp src/code_io.h src/dcore.h src/work_budget.h scratch/gpu_perf/
nvcc -O3 -std=c++17 -gencode arch=compute_89,code=sm_89 -o scratch/gpu_perf/bin/cwsa_scanwork scratch/gpu_perf/cwsa.cu
python3 -I docs/results/gpu-performance/run_all.py OUT1      # about 6 h, m0–m6 and the pilot sweep
python3 -I docs/results/gpu-performance/run_all.py OUT1 --only m1t
python3 -I docs/results/gpu-performance/run_strat.py OUT2    # about 10.5 h
python3 -I docs/results/gpu-performance/make_report.py OUT1 docs/results/gpu-performance OUT2
```
