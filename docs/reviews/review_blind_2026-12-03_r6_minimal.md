# Round-6 minimal-prompt blind review (2026-12-03, 6f9bbcf)

**4/6 (weak accept)**, up from 3/6 (r5) and 2/6 (r3, r4).
Main remaining item: the bounds \pending (it also asks whether any of the 56 bounds were surpassed by concurrent work; they were — see docs/results/bounds_check_2026-12-03.md).
Text items:
- Fig 1(b) labelled "weak scaling" but read as walk-count saturation.
- §4.2 "Each setting ... follows from these measurements" vs walk count chosen for memory/pairing.
- Table 1: footnote for Selected (66.7) < +slice (99.0) at M=62.
- Hedging is still heavy; contribution bullets carry qualifiers.
Majors: modest parallel novelty; weak speedup baselines (own kernel, CPU port without slicing, 51%/36% efficiency); throughput on an idle 4090 vs success on paired 3090s; pairing confound ((10,7) 33 vs 25); tabu result negative; noisy ablations; exploratory headline numbers (Echols 47% vs 30%).
To raise: resolve \pending; bit-sliced CPU port; one arm per GPU or measure pause sharing; less hedging; a success-over-time figure.
