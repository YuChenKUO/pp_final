# Results used in the paper

The [paper](../paper.tex) uses the following frozen inputs.

- [Phase 1 trials](phase1-trials.csv) contains the five GPU methods and the eight-worker CPU Echols baseline on 125 targets with five seeds each. Pair on case, seed, target, and input SHA-256. The `allocation_rerun` batch identifies the 41 matched replacements for GPU allocation errors. The work and completion columns apply to GPU runs. Success times are in seconds at the 300-second checkpoint. A miss incurs a 600-second PAR-2 penalty.
- [Synchronous D-core timing](phase1-dcore-overhead.csv) covers the 3,084 retained original GPU trials. The [log analysis](dcore_overhead.py) estimates progress and reported D-core spans before 300 seconds. [CPU clique timings](phase1-host-clique-times.csv) give per-trial handoff intervals for the 1,230 D-core trials in that set.
- [Lower bounds](lower-bounds.csv) lists one cumulative improvement per triple, with the archived public reference bound and the largest verified construction retained for that triple. The paper's appendix gives the certificate naming convention.
- [Phase 2 and 3 snapshot](phase2-phase3-summary.json) preserves the pool and scheduling data from an earlier draft.
- [GPU performance](gpu-performance/README.md) gives repeated fixed-work throughput per kernel variant, walk-count scaling and memory, synchronous versus asynchronous D-core GPU use with nsys stage times, and per-block load balance of candidate enumeration, on four sizes and twelve stratified Phase 1 instances of one RTX 4090.

## Reproduce the Phase 1 overhead figure

Run the [plot script](plot_phase1_overhead.py) with Python and Matplotlib. It uses the frozen CSVs above to write [phase1-overhead.pdf](../figures/phase1-overhead.pdf) and accepts an optional `--output` path.

```bash
python3 docs/results/plot_phase1_overhead.py
```

For each target and method, circles show the median D-core share of the first 300 seconds over unsuccessful trials. Crosses use the median share from explicitly logged `MCQ on host` handoffs to their matching same-round results. The script clips each measured interval at 300 seconds. Handoffs without a corresponding result are omitted. A zero means no complete handoff interval contributed to the measurement. The analysis uses the retained original trials and excludes the 41 allocation reruns.

To audit the frozen CPU timings, replay the raw local and teammate logs. The original local logs are stored separately from Git under the path below. Substitute the appropriate path if they are stored elsewhere. The teammate logs can be recovered from commit `392ddad`.

```bash
teammate_logs=$(mktemp -d)
git archive 392ddad benchmarks/echols/results/phase1-checkpoints-teammate.jvlETd |
  tar -x -C "$teammate_logs"
python3 docs/results/plot_phase1_overhead.py \
  --log-root benchmarks/echols/results/phase1-checkpoints-local.0ko63g \
  --log-root "$teammate_logs/benchmarks/echols/results/phase1-checkpoints-teammate.jvlETd" \
  --write-host-csv "$teammate_logs/phase1-host-clique-times.csv" \
  --output "$teammate_logs/phase1-overhead.pdf"
cmp docs/results/phase1-host-clique-times.csv "$teammate_logs/phase1-host-clique-times.csv"
```
