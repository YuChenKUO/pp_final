# Round-4 blind reviews (2026-12-02, ca090af)

## Structured: 4/6, conf 4
Numbers recomputed OK (Table 1, Holm, bounds 36/17/1/1/1).
Text fixes:
- m3: "PT full arm 63–66": Table 3 full arms span 63–65; 66 is the non-size-matched single-walk run. Say so.
- M1/Q1: name the desktop CPU and its walk count; say whether 67×/33× is over 7 or 12 targets; give reference-kernel vs CPU ratio.
- m4: drop the all-runs median pause, keep unsolved runs.
- m5: "latency-bound with an L2-resident working set".
- m6: pool-heuristic ablation says groups "where tabu+D-core trails or ties", but on (8,6) it leads 47 vs 46.
- m7: call Fig 1b weak scaling; label the axes.
- m11: bib: brouwer_table has no year; almasri2023/nakano2023 lack pages; ACM CCS concepts/keywords missing (acmart warnings).
- m13: SMT numbers into Fig 1a. m14: "not to add one word" repeated.
- M2: alternative reading of tabu 120 s vs 300 s (tabu +20 after 120 s, tabu+D-core +5) → reseeding may hurt tabu late. Present both readings.
- M3: confirmatory portfolio ≈ test 1 again; pre-specified portfolio not the best (293).
- Q6: PT+D-core on (10,7) is 33/85 dedicated vs 25/85 shared while tabu is unchanged (48) → shared-GPU pairing may handicap D-core. Discuss.
- M8: θ escalation saturates toward 1 after many dead proofs; describe.
Run/analysis candidates: sign-flip test at 120 s (log-only); per-arm steps/s paired vs solo from nsys traces (log-only); 21 near-subset group excluded (analysis); D-core parameter sweep; dedicated-GPU 8,192 walks; bit-sliced CPU port.

## Minimal: 2/6 (3/6 once placeholders are filled)
Same reasons as round 3: ~10 placeholders (Echols, CPU-vs-GPU success, near-subset, D-core name, 2,000 threshold, backbone stats); D-core only helps the weaker engine; speedups vs own baselines; confounds.
