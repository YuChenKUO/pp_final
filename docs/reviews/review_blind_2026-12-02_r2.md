# Blind review round 2 of docs/paper.tex (2026-12-02, after ed5226c/e3ae2bc)

Fresh subagent, paper.tex + references.bib only. **Score 4/6, confidence 4/5.**

Verified correct: Table 2 step ratios, Holm on confirmatory p-values, Table 3 sums, per-group deltas, §5.5 mechanism counts, appendix 56 = 36+17+3.

## Major
- **M1 CPU half of "hybrid" barely supported.** Only 15/255 (PT) and 13/265 (tabu) successes come from exact clique search (including the quick check). With a 1e5 budget the host search is effectively removed: PT −2 trials (p=0.50), and tabu *improves* (65 vs 60). The host search is single-threaded. Reframe as GPU consensus + enumeration + completion with an optional CPU certifier, or show CPU value (dead-backbone proofs → later successes; a variant with no host search at all).
- **M2 Scaling thin.** Walk scaling is one sentence; success vs walks used an old config (1e7, 120 s) and rose 11→18/36 at 8,192 walks, so is 2,048 suboptimal? CPU scaling is only two numbers on 8P+8E. No weak scaling, no multi-GPU, **no figures**.
- **M3 186×/84× baseline weak.** The CPU port has no bit slicing or bounded near lists; CPU model unnamed; ratio sits next to success numbers in the abstract and contribution 1. Say "steps per second, not time to solution" in the abstract; port slicing or argue why not.
- **M4 Confirmatory portfolio test ≈ re-test of PT±D-core.** Not better than tabu+D-core (285 vs 265, p=0.06), behind it at 120 s (246 vs 260); post-hoc tabu+D-core→PT+D-core = 293; worse than single engines in some groups.
- **M5 Ablation effects ≈ 2× noise** (Full arm varies 63–65 PT, 60–66 tabu across pairs); all on (10,8), the most favourable group; mixed GPUs. Abstract "lowers success" reads as a finding.
- **M6 Target difficulty uncharacterized.** Give the (table − L)/L gap distribution and success by gap; 82% of tabu successes come within 30 s.
- **M7 Pause median misleading** (driven by solved runs); lead with the unsolved figure (11–48%); try a 1 s cap or a heuristic on a separate stream.
- **M8 "None of the optimizations changes the search"** vs changed tabu attribute; does the CPU port give identical trajectories?

## Minor
m1 selected kernel 1.48× slower than +slice at M=62 (14/107 targets) · m2 "+cap" 6.2 at both M=4233 and 7753 — copy error? · m3 99.9% L2 hit vs 3.2 GB tabu state — explain · m4 per-walk memory breakdown · m5 key tie-break bias, 24-bit cost offset · m6 duplicate exact search after the quick check · m7 "first 512 entries" timing-dependent · m8 single hardware table · m9 cross-GPU 1e5/1e7 comparison weak · m10 82 direct completions ≠ attribution · m11 memory on 11 GB 2080 Ti · m12 bib: bukata2017 year 2015, weigel2012/luong2011 pages, block2010multispin issue/DOI · m13 per-group appendix for "Other" · m14 state the engine reversal concretely in the abstract · m15 justify PT ladder, report exchange acceptance.

## Questions
Q1 host search completions + dead-backbone proofs → later successes? · Q2 gap distribution · Q3 sliced CPU port; CPU model · Q4 success 2,048 vs 8,192 walks at the final config · Q5 heuristic on separate stream / shorter cap · Q6 multi-GPU design · Q7 per-arm step counts under pairing · Q8 PT near lists · Q9 provenance of the 56 bounds vs solver version.
