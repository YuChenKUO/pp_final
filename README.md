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

The [old-code dataset](data/datasets/old_codes/README.md) contains the same 233 parameter groups as the [current-code dataset](data/datasets/current_codes/README.md), choosing the smallest validated code among collected sources. There are 117 strictly smaller versions and 116 groups with no smaller version found. All 117 are retained in the main known-feasible L+1 candidate pool, including the four historical pilot groups. The former 3750 target-size cutoff is obsolete: GPU tabu supports global-memory overflow for near lists. Actual capacity depends on the method, settings and GPU memory. Final benchmark eligibility and prior-exposure rules are not yet frozen, and no new formal run is implied by this count.

The original [147-file archive](data/datasets/old_codes_archive/README.md) remains available for provenance. These archives are mixed-source collections, not independent held-out tests or a complete reconstruction of one historical table date.

The retrospective Set A results summarized in the [benchmark guide](benchmarks/echols/README.md) cover 28 previously improved targets with five seeds and a 300-second budget: GPU tabu 73/140, tabu+D-core 85/140, PT 69/140, PT+D-core 98/140, Echols 42/140 and CPU PT+D-core 51/140. All six runs are complete. Matched LNS results are not available in those runs. Selected targets, cross-run timing and interference prevent a general-superiority or synergy claim.

Historical logs document 41 improved parameter entries obtained with several methods. The archived certificates establish legal code sizes, not a live claim about acceptance or current world records. Formal claims about consensus will use the fixed benchmark and analysis specified before new measurements.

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
├── docs/           Current scope, proposal, draft, results, historical logs and cleanup candidates
├── benchmarks/     Reproducible comparison with Echols' seeded tabu search (echols/)
├── third_party/    Pinned upstream code used by the benchmarks
├── bin/            Build output (not in git)
└── logs/           Run logs written by scripts/ (not in git)
```

## Getting started

Everything runs from the repository root; scripts `cd` there themselves, so paths given to them are
relative to the root.

```bash
make                                         # build bin/cwsa (needs nvcc, sm_86 / sm_89)
scripts/fetch_seeds.sh 8                     # download d=8 record codes into data/seeds/d8/
make bin/cwsa_cpu                           # CPU port (g++ only): same options, -threads T (default min(cores,4))
```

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
| Pushing further | `scripts/push.sh`, `push_rounds.sh`, `push_more.sh` | Keep trying M+1, M+2, … from our own records |
| | `scripts/lns_rounds.sh`, `alternate.sh` | Repeated LNS; alternate PT + D-core with LNS |
| Experiments | `scripts/compare.sh`, `combo.sh`, `scaling.sh`, `temp_cmp.sh` | Method comparison, walk-count scaling, temperature comparison |
| Scheduling (original environment only) | `scripts/after.sh`, `after_reset.sh`, `at_midnight.sh`, `night_hi.sh`, `quota_guard.sh` | Run after a process exits / after the quota resets, keep a GPU quota reserve; depend on `ws-status` and UTC+8 time |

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
