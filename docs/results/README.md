# Results used in the paper

The [paper](../paper.tex) uses the following frozen inputs.

- [Phase 1 trials](phase1-trials.csv) contains the five GPU methods on 125 targets with five seeds each, plus 510 Echols trials on the fully matched 102-target subset. Pair on case, seed, target, and input SHA-256. The `allocation_rerun` batch identifies the 41 matched replacements for allocation errors. For the CPU comparison, select rows with `in_echols_comparison=1`. The work and completion columns apply to GPU runs. Success times are in seconds at the 300-second checkpoint. A miss incurs a 600-second PAR-2 penalty.
- [Lower bounds](lower-bounds.csv) lists one cumulative improvement per triple, with the archived public reference bound and the largest verified construction retained for that triple. The paper's appendix gives the certificate naming convention.
- [Phase 2 and 3 snapshot](phase2-phase3-summary.json) records the completed frontier comparison and the interim coverage of the known-feasible experiments reported in the paper.
