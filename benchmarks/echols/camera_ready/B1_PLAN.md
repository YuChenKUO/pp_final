# B1 analysis plan (committed before any B1 trial runs)

Purpose: answer the two points left open after the rebuttal.

- Reviewer y25N: the portfolio beats plain tabu only in an exploratory comparison.
- Reviewer TQNf Q2: when should PT+D-core be chosen over plain tabu?

## Runs

- Pairs `gpu_tabu:pt_dcore_b1m`, run concurrently on one dedicated RTX 4090 per pair (no other users'
  processes on the GPU), with the same settings as the main runs: 2,048 walks, 300 s wall clock,
  `--cpu-workers 4`, binary `cwsa-6794cb6`, manifest `phase1_candidates.json`.
- Targets: the 107 primary targets (`primary107.txt`). Seeds: 6, 7, 8, 9, 10. None of these seeds was
  used for `gpu_tabu` or `pt_dcore_b1m` before.
- The portfolio arm is the existing one-process run `port2` (`portfolio_tabu_pt_dcore_b1m`, seeds 6–10,
  RTX 4090s, 302 of 535 solved). B1 does not rerun it. It is matched to B1 by target and seed but was not
  run concurrently with it.

## Confirmatory hypotheses (Holm family of two, α = 0.05, two-sided)

- **H1 (portfolio vs. plain tabu).** Per target, take the solved seeds of the portfolio (port2) minus the
  solved seeds of plain tabu (B1). Use the exact sign-flip test over the 107 targets, the same test as
  in the paper.
- **H2 (engine reversal).** Per target, take the solved seeds of PT+D-core minus those of tabu (B1). The
  statistic is the mean difference on the 15 primary (10,8) targets minus the mean on the 17 primary
  (10,7) targets. Use a permutation test that exchanges per-target differences between the two groups
  (2 × 10^5 random permutations), the same test as in the paper.

## Exploratory (reported without correction)

- PT+D-core vs. plain tabu: over all 107 targets, and per (d,w) group.
- Portfolio vs. PT+D-core.

## Rules

- A trial that fails for a technical reason (OOM, crash) is rerun once as a whole pair. The rerun
  replaces the original whatever its outcome.
- Seeds 6–10 of all 107 targets are analyzed together. If the runs cannot finish before the
  camera-ready deadline, only complete targets (all five seeds of both arms) are analyzed. In that case
  the paper reports the number of targets and calls the result partial.
