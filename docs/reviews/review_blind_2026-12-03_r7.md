# Blind review r7 (2026-12-03) — rebuttal-style reviewer, paper.tex only

Recommendation: **Weak reject** (confidence 4/5)

## Major weaknesses
- **W1** The 56 bounds cannot be attributed to the evaluated system (§6 says they came from development versions). Missing: compute per bound, verifier description, check against concurrent works (rosin/echols/dzoba/lysenstoen) after 2026-11-26, certificates not attached.
- **W2** The 67×/31× is a step-throughput ratio against a weak CPU port (no AVX-512 bit slicing, no numactl, 51%/36% parallel efficiency, 144 walks). The outcome gap is much smaller (255 vs 201 even vs 8 cores). No time-to-solution comparison of 1 GPU vs 72 cores. The abstract overstates.
- **W3** D-core is confirmed only for PT. Tabu: 265 vs 254 p=0.42, (10,8) p=0.125; late-run gains of tabu+D-core are only 5 vs 20; worse on (10,7) and Other; the pre-specified tabu node budget is worse than both alternatives. Suggests framing "D-core closes PT's gap to tabu".
- **W4** Paired arms share a GPU; D-core pauses (11–48%) hand time to the other arm. (10,7) PT+D-core 33/85 dedicated vs 25 paired = 32% swing. Cross-pair, portfolio, and repair baselines are not concurrent; mixed GPUs with other jobs.
- **W5** Development triples overlap the test set; (10,8) hypothesis and portfolio chosen on the same targets; pre-registration "available on request" cannot be checked.
- **W6** D-core may be mostly "repair the seed code" (k=1–2, |B|≈97% L, seed membership not logged). No-walk baselines only on (10,8) and stratified, not concurrent; on stratified LNS 16 vs PT+D-core 20 with no test. Mechanism not causal.
- **W7** Conclusion: "the GPU heuristic usually completes" is false — only 103 of 16,460 rounds completed by the GPU heuristic; most were proved dead or hit the budget.
- **W8** Shallow PPoPP performance analysis: speedups vs own 8.3%-occupancy kernel; standard idioms; Table 1 shows 4/12 targets; selected kernel 33% slower than +slice at M=62; no multi-GPU, walk-count scaling (8,192 walks ~doubles PT+D-core 18 vs 11/36 but 2,048 kept for paired memory), roofline, power. D-core overheads not overlapped; async rounds gain nothing.
- **W9** Echols comparison unfair: 8 Xeon Silver cores vs half a 3090; CPU trials rerun under load but GPU not; 456-trial subset undefined for GPU; GPU tabu attribute stricter; odd p-values (37/11 → 9e-5 vs 41/14 → 3e-4).
- **W10** Only known-feasible targets evaluated; no controlled experiment on open triples.

## Minor
- Notation clashes: E (energies vs elite set), k (ladder index vs M−|B|).
- PT accepts on conflict count but F weights by (d−d_H)/2 — which ranks elites?
- "Every target has M=L+1" misplaced in the §4.2 consensus paragraph.
- §5.4 says full PT arm varies 63–65, but single-walk comparison has PT 66; repair-without-walks has tabu+D-core 68 above the stated 60–66 range.
- Algorithm 1 "Handle unresolved B, including optional reseeding" vague; θ-increase branch reseed unclear.
- No sensitivity for pool threshold 2,000 / 2^20 cap; "over half of scheduler cycles no eligible warp" needs per-kernel numbers.
- Only one figure; §5.3 time-to-solution should be a CDF figure; Table 1 should list all 12 targets.
- Abstract/intro mix dedicated 4090 (throughput) with 3090 pairs (success) without saying so.
- Check no \todo / \pending remain; Table A uses [H] — float package loaded?
- "Independent verifier" never described.
- Elite set "within one cost unit" — state the scale.
- "Two host cores per trial" though host clique search is single-threaded.
- Intro bullet "up to 6.8× faster than our initial GPU kernel" overstates novelty.

## Questions
1. GPU-hours/hardware/version per bound; can the final config reproduce any?
2. Any of the 56 matched/exceeded by concurrent works or later table updates?
3. Success/TTS of dedicated 4090 vs full 72-core and vs an AVX-512 bit-sliced CPU port?
4. Do confirmatory results change with dedicated single-arm runs?
5. Why tabu+D-core gains only 5 after 120 s vs 20; tested disabling reseeding?
6. Fraction of first-round backbone words that are seed words?
7. Pre-registration via anonymized link?
8. Why 2,048 walks when 8,192 nearly doubles PT+D-core?
9. Why not overlap pool heuristic/enumeration on separate streams?
10. D-core on open targets under a controlled protocol?

## Top 3 changes
1. Fair speedup: optimized CPU baseline, TTS/success 1 GPU vs 72 cores; put outcome ratio in abstract.
2. Tie bounds to the system (fixed open/held-out set, budget, release certificates + verifier) or demote them.
3. Dedicated single-arm reruns on held-out targets; frame D-core as PT-specific; fix "usually completes".
