# cw-bounds

Parallel Programming final project: a GPU-parallel search for lower bounds on binary constant-weight codes $A(n,d,w)$. This repo contains the search program, the codes found, the proposal and the experiment log.

$A(n,d,w)$ is the maximum number of codewords of length $n$, each with exactly $w$ ones, such that any two codewords are at Hamming distance at least $d$. Finding a valid code of size $M$ proves $A(n,d,w) \ge M$.

## Method overview

Start from an existing record code, add codewords, then repair the distance conflicts. The GPU runs many search paths (walks) at once and computes distances and candidate moves in parallel.

- **Tabu search**: swap a 1 and a 0 within a codeword, keeping the weight constant; a tabu memory of recent moves reduces cycling.
- **Parallel tempering (PT)**: walks at different temperatures explore simultaneously and periodically swap temperature labels, balancing convergence against escaping local optima.
- **Consensus backbone**: collect each walk's historical best; codewords that appear frequently in elite solutions and are mutually compatible are fixed as a consensus backbone.
- **Difference core (D-core)**: the GPU enumerates candidate codewords compatible with the backbone and first completes the code with a GPU heuristic; depending on the pool size, it then hands off to the CPU MCQ exact maximum-clique solver. CPU and GPU run asynchronously. The idea adapts the D-core of CHILS ([Großmann, Langedal and Schulz, SEA 2025](https://doi.org/10.4230/LIPIcs.SEA.2025.22)) to a graph too large to build.
- **Large Neighborhood Search (LNS)**: remove a set of codewords and search the candidate pool exactly for a larger replacement set, trading $k$ for $k+1$ to get past the limits of single-word moves.

## Results so far

As recorded in [the proposal](docs/proposal.md) and the [experiment log](docs/LOG.md):

- **41 entries** improved, of which **32 are already listed in Brouwer's table**; by distance: 25 with $d=8$, 14 with $d=10$ and 2 with $d=14$.
- Every code found passes the program's built-in check and an independent Python verifier.
- In a preliminary comparison (each method on 4 targets × 4 seeds, 300 s per run, 2048 walks): PT + D-core succeeded **16/16**, PT **5/16**, D-core **10/16**.

These success rates come from targets that had been solved before and the sample is small, so they do not yet prove a synergy between the methods; the formal evaluation plan is in the proposal. The improved and listed counts are as documented, not a live query of [Brouwer's table](https://aeb.win.tue.nl/codes/Andw.html).

## Repository layout

```
cw-bounds/
├── src/            Programs: GPU search cwsa.cu, Python verifiers and tools
├── scripts/        Shell drivers that run src/ programs over many targets
├── data/
│   ├── lists/      Target lists for each search batch (LIST= for hunt.sh / lns_all.sh)
│   ├── table/      HTML snapshots of Brouwer's table (input to status.py)
│   ├── seeds/      Record codes from Brouwer's table (scripts/fetch_seeds.sh; not in git)
│   └── neighbour_seeds/   Lengthened / shortened seeds from transform.py (regenerable; not in git)
├── results/
│   ├── found/      Every code found (cwsa format: each line lists the positions of the 1s)
│   └── submit/     Submission files in 0/1 format (best version of each entry)
├── docs/           Proposal, the full experiment log (LOG.md) and future directions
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

`scripts/export_submit.sh` rewrites `results/submit/` to the current best of every entry in
`results/found/`, so run it only when you mean to update the submission set.

## Programs and scripts

The comment at the top of each file gives its full usage.

| Category | Files | Purpose |
|---|---|---|
| Core | `src/cwsa.cu`, `Makefile` | The GPU search program |
| Search | `scripts/hunt.sh` | From a record code, look for M+1 (PT / D-core) |
| | `scripts/lns_all.sh` | LNS exact repair (`-lns K`) |
| | `scripts/exchange_all.sh` | Exact 1-for-2 / 2-for-3 exchange search |
| Data and verification | `scripts/fetch_seeds.sh` | Download record codes from Brouwer's table into `data/seeds/` |
| | `src/transform.py` | Make neighbouring seeds by lengthening / shortening |
| | `src/verify.py`, `src/verify_submit.py` | Independently verify cwsa output / submission files |
| | `src/status.py` | Verify `results/found/` and compare with Brouwer's table |
| | `scripts/export_submit.sh` | Write the best code of each entry to `results/submit/` in 0/1 format |
| Pushing further | `scripts/push.sh`, `push_rounds.sh`, `push_more.sh` | Keep trying M+1, M+2, … from our own records |
| | `scripts/lns_rounds.sh`, `alternate.sh` | Repeated LNS; alternate PT + D-core with LNS |
| Experiments | `scripts/compare.sh`, `combo.sh`, `scaling.sh`, `temp_cmp.sh` | Method comparison, walk-count scaling, temperature comparison (results in `docs/LOG.md`) |
| Scheduling (original environment only) | `scripts/after.sh`, `after_reset.sh`, `at_midnight.sh`, `night_hi.sh`, `quota_guard.sh` | Run after a process exits / after the quota resets, keep a GPU quota reserve; depend on `ws-status` and UTC+8 time |

For a reproducible comparison with Echols' original seeded tabu program, see
[the shared benchmark](benchmarks/echols/README.md). It includes pinned upstream setup, identical input
certificates, CPU portfolios, GPU ablations, external deadlines and independent verification.

## Code style

Style is enforced by [pre-commit](https://pre-commit.com) on every commit: ruff (Python lint and format,
`pyproject.toml`), shellcheck (`.shellcheckrc`), clang-format (`.clang-format`) and whitespace checks.

```bash
uv tool install pre-commit && pre-commit install        # once per clone
pre-commit run --all-files                              # check the whole repo
```
