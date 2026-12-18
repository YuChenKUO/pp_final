# cw-bounds

Parallel Programming final project: a GPU-parallel search for lower bounds on binary constant-weight codes $A(n,d,w)$. The research question is whether consensus across GPU search trajectories can select useful local completion problems and improve fixed-budget code extension.

This README describes the current research scope. See the [paper draft](docs/paper.tex), [dataset index](data/datasets/README.md) and [benchmark guide](benchmarks/echols/README.md) for evaluation details, data provenance and reproducible commands.

$A(n,d,w)$ is the maximum number of codewords of length $n$, each with exactly $w$ ones, such that any two codewords are at Hamming distance at least $d$. Finding a valid code of size $M$ proves $A(n,d,w) \ge M$.

## Method overview

Start from a fixed legal code of size L and seek a legal code of size at least L+1 with the same parameters. GPU seeded tabu supplies the baseline. Adding cross-walk difference-core completion allows search paths to contribute common structure. PT is an alternative search engine whose interaction with D-core is evaluated rather than assumed to be better.

- **GPU tabu** evaluates bit-swaps around selected conflicting words and uses short-term tabu memory with aspiration. It can accept worsening moves. It is our implementation, distinct from the external Echols CPU search functions, which remain unchanged behind an explicit-distance input driver.
- **GPU PT** runs Metropolis walks at different temperatures and exchanges temperature labels. Multiple temperatures may help exploration, but do not guarantee better consensus backbones.
- **D-core** extracts a compatible backbone from elite historical snapshots, enumerates compatible candidate words and attempts completion using a GPU heuristic and a budgeted host clique solver. The host search is asynchronous. Budget exhaustion is not a proof of infeasibility. The backbone is fixed in the completion problem; reseeded walks may modify it.
- **LNS** chooses a removal region from candidate-word conflict sets around a single legal code, then searches a pool for a larger compatible replacement. Removed words may be selected again. It is an important comparator for repair-region selection, not a component already integrated into PT+D-core.

The CLI method `dcore` means **tabu+D-core**, not a standalone or pure D-core solver. The main comparisons are GPU tabu, tabu+D-core, PT, PT+D-core and LNS, plus an equal-time PT/tabu+D-core portfolio. Echols is the external baseline; the std::thread CPU port is supporting hardware analysis. New sharing mechanisms and multi-round hybrids are future work.

## Data and evidence

The [old-code dataset](data/datasets/old_codes/README.md) contains the same 233 parameter groups as the [current-code dataset](data/datasets/current_codes/README.md), choosing the smallest validated code among collected sources. There are 117 strictly smaller versions and 116 groups with no smaller version found. All 117 are retained in the main known-feasible L+1 candidate pool, including the four historical pilot groups. The former 3750 target-size cutoff is obsolete: GPU tabu supports global-memory overflow for near lists. Actual capacity depends on the method, settings and GPU memory. The paper's benchmark uses these 117 targets: 107 primary targets whose feasibility evidence was found outside this project, and 10 whose evidence came from our group (reported separately).

The original [147-file archive](data/datasets/old_codes_archive/README.md) remains available for provenance. These archives are mixed-source collections, not independent held-out tests or a complete reconstruction of one historical table date.

During development the solver improved the public table for 56 triples (`docs/results/lower-bounds.csv`, Appendix A of the paper); 55 of them were added to the table as new records. The final configuration also produced 9 codes that exceed the table as of 2026-12-15 (`docs/results/new-records.csv`). All certificates are in `results/found/aN.D.W.M`; `scripts/verify_paper_bounds.sh` checks them all with the independent verifier.

## Repository layout

```
cw-bounds/
├── src/            Programs: GPU search cwsa.cu, Python verifiers and tools
├── scripts/        Shell drivers that run src/ programs over many targets
├── data/
│   ├── datasets/   Frozen old/current codes, selection indexes and offline verification
│   ├── lists/      Target lists for each search batch (LIST= for hunt.sh / lns_all.sh)
│   ├── table/      HTML snapshots of Brouwer's table (input to status.py)
│   ├── seeds/      Record codes from Brouwer's table (scripts/fetch_seeds.sh; not in git)
│   └── neighbour_seeds/   Lengthened / shortened seeds from transform.py (regenerable; not in git)
├── results/
│   ├── found/      Every code found (cwsa format: each line lists the positions of the 1s)
│   └── submit/     Submission files in 0/1 format (best version of each entry)
├── docs/           Paper (paper.tex/.pdf, references.bib, fig_scaling.pdf), rebuttal, poster/
│   └── results/    Analysis scripts, trial CSVs and summaries behind every table and figure
├── benchmarks/     Trial harness and Echols comparison (echols/), bound reproduction (bounds/), kernel checks (throughput/)
├── third_party/    Pinned upstream Echols code, downloaded by benchmarks/echols/prepare.py (not in git)
├── bin/            Build output (not in git)
└── logs/           Run logs written by scripts/ (not in git)
```

## Getting started

Everything runs from the repository root; scripts `cd` there themselves, so paths given to them are
relative to the root.

```bash
make                                         # build bin/cwsa (needs nvcc; default sm_86 / sm_89)
make GENCODE="-gencode arch=compute_75,code=sm_75 -gencode arch=compute_120,code=sm_120"  # other GPUs
scripts/fetch_seeds.sh 8                     # download d=8 record codes into data/seeds/d8/
make bin/cwsa_cpu                           # CPU port (g++ only): same options, -threads T (default min(cores,4))
python3 benchmarks/echols/prepare.py         # Echols baseline: fetch pinned upstream into third_party/, build bin/echols_seed
```

## Reproduce the paper

All runs use the binary of the main paired runs, `cwsa` built from commit `6794cb6`
(`git worktree add /tmp/b 6794cb6 && make -C /tmp/b bin/cwsa && cp /tmp/b/bin/cwsa bin/cwsa-6794cb6`).
Trials are driven by `benchmarks/echols/benchmark.py` (see [its guide](benchmarks/echols/README.md));
`--pairs A:B` runs the two methods concurrently on one GPU with the same target and seed. Write results
to a local disk. Each analysis script prints the table it produces; its docstring gives the exact inputs.

| Paper item | Run | Analysis |
|---|---|---|
| Table 1, Fig. 1b (kernel throughput, walk scaling) | `docs/results/gpu-performance/run_round4.py OUT`, `run_strat.py` | `make_report_round4.py`, `ncu_stalls.py`, `docs/results/scaling_figure.py` |
| Fig. 1a (CPU strong scaling) | `docs/results/cpu-scaling/scaling.py` on a 2×36-core node | `docs/results/cpu-scaling/gpu_ratio.py`, `docs/results/scaling_figure.py` |
| Sec. 5.2 optimized CPU port (bit slicing, NUMA) | `docs/results/cpu-scaling/optimized.py BIN data/datasets/old_codes/codes OUT_CSV` on the same node | raw rates in `docs/results/cpu-scaling/b3.csv` |
| Table 2 (Echols baseline) | `benchmark.py --methods echols,cpu_pt_dcore_b1m`, 8 cores | `docs/results/echols_analysis.py` |
| Table 3, Sec. 5.3 (four configurations) | `benchmark.py --pairs gpu_tabu:dcore_b1m` and `--pairs pt:pt_dcore_b1m`, seeds 1–5, 300 s; direct pairs `gpu_tabu:pt_dcore_b1m` | `docs/results/pairs_analysis.py` |
| Table 4 (ablations) | pairs of `dcore_b1m` / `pt_dcore_b1m` with `_single_matched`, `_reseed_only`, `_b1e5`, and `dcore` / `pt_dcore` (10^7 nodes) on the 19 (10,8) targets | `docs/results/ablation_analysis.py`, `ablation_ded_analysis.py` |
| Sec. 5.4 no-walk baselines | `rand_repair_b1m`, `lns` | `docs/results/rr_analysis.py` |
| Sec. 5.5 mechanism, reseed counts | (logs of the Table 3 runs) | `docs/results/dcore_rounds.py`, `reseed_counts.py`, `start_overlap.py` |
| Sec. 5.6 portfolio | trial records; one-process rerun `--pairs portfolio_tabu_pt:portfolio_tabu_pt_dcore_b1m --seeds 6,7,8,9,10` | `docs/results/portfolio_cv.py`, `port2_analysis.py` |
| Sec. 6 bounds | `benchmarks/bounds/e1_reproduce.py`, `e1b_open_targets.py` (set `BOUNDS_ROOT`, `CWSA_BIN`, `CUDA_VISIBLE_DEVICES`) | `scripts/verify_paper_bounds.sh` |
| Planned follow-up runs (B1, B2, B4), not run and not in the paper | `benchmarks/echols/camera_ready/run.sh`; plan for B1 in `B1_PLAN.md` | as Table 3 / Table 4 |

## Hardware and environment

| Use in the paper | Hardware |
|---|---|
| Kernel throughput, profiling, walk scaling, dedicated pairs, reruns, bound runs | NVIDIA RTX 4090 (24 GB) |
| Main paired runs (Table 3) | NVIDIA RTX 3090 (24 GB), hosts with Intel Xeon Silver 4316 / Gold 6230, 2 cores per trial |
| Original ablations | RTX 2080 Ti, 3080, 3090, 4060 Ti, 4090, 5090 |
| CPU port scaling (Fig. 1a) | 2× Intel Xeon Platinum 8352V (72 cores, 144 threads) |
| Echols baseline and CPU port on 8 cores (Table 2) | Intel Xeon Silver 4514Y |

Software: Ubuntu 24.04, NVIDIA driver 610.43.02, CUDA 13.1 (nvcc 13.1.115), g++ 13.3 (`-O3 -mpopcnt`),
Python 3.12 (standard library only for the harness and analysis scripts; matplotlib for `scaling_figure.py`, numpy for `src/verify_submit.py`), Nsight Compute 2025.4.1, Nsight Systems
2025.5.2, TeX Live 2026 for the paper.

The CPU port accepts two options that are not used for the paper's numbers: `-slice` evaluates tabu moves
with 64-entry bit slices (the CPU form of the GPU's bit-sliced scan, same moves), and `-numa` pins worker
`t` to the `t`-th allowed CPU with a fixed block of walks, so that each walk's memory stays on one socket.

## Common commands

Replace `GPU`, `SECONDS` and `xxx.txt` with the device index, run time in seconds and target list.

```bash
# Search: from each record code in the list, look for M+1 (results/found/, logs/hunt_gpu<GPU>.log)
WALKS=2048 MODE="-pt 0.3 3.0 -dcore 10" LIST=data/lists/xxx.txt scripts/hunt.sh GPU SECONDS

# Check: verify results/found/ and compare with the latest table
curl -s https://aeb.win.tue.nl/codes/Andw.html -o data/table/andw_now.html
python3 -I src/status.py data/table/andw_now.html

# Submit: convert the best code per entry to 0/1 format, then verify those files independently
scripts/export_submit.sh
python3 -I src/verify_submit.py results/submit/*
```

`scripts/export_submit.sh` validates each best code in `results/found/` before atomically replacing
its submission in `results/submit/`. Older versions for those parameters are removed only after
the replacement succeeds; a validation failure preserves existing submissions.

## Programs and scripts

The comment at the top of each file gives its full usage.

| Category | Files | Purpose |
|---|---|---|
| Core | `src/cwsa.cu`, `Makefile` | The GPU search program |
| Search | `scripts/hunt.sh` | From a record code, look for M+1 (PT / D-core) |
| | `scripts/lns_all.sh` | Conflict-guided LNS with budgeted clique repair (`-lns K`) |
| | `scripts/exchange_all.sh` | Exact 1-for-2 / 2-for-3 exchange search |
| Data and verification | `scripts/fetch_seeds.sh` | Download record codes from Brouwer's table into `data/seeds/` |
| | `src/transform.py` | Make neighbouring seeds by lengthening / shortening |
| | `src/verify.py`, `src/verify_submit.py` | Independently verify cwsa output / submission files |
| | `src/status.py` | Verify `results/found/` and compare with Brouwer's table |
| | `scripts/export_submit.sh` | Write the best code of each entry to `results/submit/` in 0/1 format |
| | `scripts/verify_paper_bounds.sh` | Verify every certificate behind the paper's bound claims |
| | `scripts/build_old_codes.py`, `archive_current_codes.py`, `archive_historical_codes.py` | Build and verify the frozen datasets in `data/datasets/` |
| Pushing further | `scripts/push.sh`, `push_rounds.sh`, `push_more.sh` | Keep trying M+1, M+2, … from our own records |
| | `scripts/lns_rounds.sh`, `alternate.sh` | Repeated LNS; alternate PT + D-core with LNS |

For a reproducible comparison with Echols' original seeded tabu program, see
[the shared benchmark](benchmarks/echols/README.md). It includes pinned upstream setup, identical input
certificates, CPU portfolios, GPU ablations, external deadlines and independent verification.

## Fixed-work searches

With a fixed seed, input and build, use `-deterministic` to replay search decisions on the same
backend and device configuration. Timing and throughput can still vary.

| Mode | Work budget |
|---|---|
| Annealing, PT, tabu | `-iters N` moves per walk. The lowest-index successful walk wins within a batch. |
| PT or tabu with D-core | `-dcore-iters N` triggers a synchronous completion round every N moves per walk. `-pool-iters N` sets the heuristic moves per pool walk (default 5000). `-dgpu 0` disables the pool heuristic. |
| LNS | `-iters N` repair attempts after profiling. Exact repair uses its node budget. |
| CUDA `-complete` | `-iters N` release attempts after the initial completion attempt. `-pool-iters N` sets the GPU pool budget and `-mis-iters N` sets the MIS perturbation budget per call (default 100). |

```bash
bin/cwsa_cpu 7 4 3 6 -pt 0.3 3.0 -deterministic -iters 4000 -dcore-iters 1000 -walks 8 -seed 42 -o /tmp/cw-code.txt
python3 -I src/verify.py /tmp/cw-code.txt
```

Use `-complete -init BACKBONE` to extend a legal backbone directly. The CPU version uses exact
clique search for pools of up to 2,000 words. The CUDA version also offers GPU pool search and
MIS fallback. In time-budget walk searches, use `-time` and `-dcore`.

`-dcore-adaptive` remembers backbones proved infeasible. When a backbone recurs, it tries
releasing a small group of words that block compatible candidates from the elite walks. The
Echols benchmark exposes this mode as `pt_dcore_adaptive` and `cpu_pt_dcore_adaptive`.

## Code style

Style is enforced by [pre-commit](https://pre-commit.com) on every commit: ruff (Python lint and format,
`pyproject.toml`), shellcheck (`.shellcheckrc`), clang-format (`.clang-format`) and whitespace checks.

```bash
uv tool install pre-commit && pre-commit install        # once per clone
pre-commit run --all-files                              # check the whole repo
```
