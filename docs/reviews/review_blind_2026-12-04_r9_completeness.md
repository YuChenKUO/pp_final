# Round-9 completeness reviews (2026-12-04, 7a3bf58)

Two reviewers, paper.tex only. Claude subagent: 4/6. Codex (codex-cli 0.172.0, read-only): 4/6.

Checked against data: single-walk 66/46, 64/53 correct (ablation-summary.md); Table 2 +cap 6.2 at both M correct (gpu-performance/README.md); float.sty is loaded.

## Codex review (verbatim)

**Completeness score: 4/6**, where 6 means submission-ready. The main PT result is reported with an effect size, confidence interval, and corrected \(p\)-value. The biggest gaps are access to the 56 construction certificates, the data needed to reproduce the paired comparisons, and evidence for claims about which parts of D-core drive the gain. I reviewed only `paper.tex`. Items below are ranked by importance.

1. **The 56 lower bounds lack accessible construction certificates.** The appendix gives each triple, prior bound, new size, and filename convention. It gives no location for the word lists, verifier, or archived table snapshot. Those artifacts are needed to check both the constructions and the claimed improvements over the November 26 snapshot. Include a review-accessible manifest with the certificate files, verifier command, and snapshot. The appendix itself checks out arithmetically: 56 distinct triples, the stated distance counts, and a maximum gain of 127. [Bounds and certificate list](docs/paper.tex:349)

2. **The headline experiments lack the records needed for reproduction.** The selection rule is detailed, but readers cannot identify the 117 targets, their start and evidence codes, which 107 count as independent, or which of their five seeds each arm solved. The aggregate tables cannot reproduce the target-level sign-flip tests, bootstrap intervals, or portfolio results. Add a target manifest and per-trial outcomes and times, with hardware, pairing, exclusions, and rerun flags. Make the dated analysis plan available during review. [Experimental protocol](docs/paper.tex:171)

3. **The evidence for consensus and exact search is weaker than the evidence for the full D-core pipeline.** The size-matched single-walk ablation is said to differ *only* in the words fixed, but the paper does not explain how the two arms keep the same threshold schedule after receiving different dead-backbone results. Reseed-only also removes the proofs that trigger threshold updates, so that comparison changes both completion and adaptation. The mechanism counts combine the quick exact check and the background search, leaving the conclusion that the host “mainly certifies” underspecified. Split their outcomes and timings, report seed-word retention by round, and use a fixed-threshold or matched-update control to isolate adaptation. [Ablations](docs/paper.tex:293), [Mechanism analysis](docs/paper.tex:335)

4. **Several algorithm details affect correctness or reproducibility.** PT accepts moves using the number of conflicting pairs, while the formulation defines a weighted deficit and D-core ranks snapshots by an unspecified “cost.” State which objective drives PT exchanges, snapshots, and elite selection. The clique pipeline should say what happens when the pool has fewer than \(k\) words, or when a node-limited search finds a clique of at least \(k\) before proving optimality. The pseudocode makes reseeding optional for ineligible pools, while the prose says those rounds reseed. The GPU enumeration description also omits how the word space is partitioned and how the implementation establishes that an uncapped pool is complete. [Cost definition](docs/paper.tex:72), [PT and completion algorithm](docs/paper.tex:113)

5. **A dedicated-GPU comparison is missing for the headline PT effect and the strongest portfolio claim.** The main PT comparison runs both arms concurrently on one RTX 3090. D-core pauses can change the GPU time available to the other arm, and the comparison with the RTX 4090 changes hardware as well as pairing. The new-seed, one-process portfolio rerun supports using D-core in stage two, but the claimed gains over single engines and the 293-win portfolio still come from recombined trial records. Run each PT arm alone under matched conditions and compare the strongest portfolio directly with the strongest single engine. [Portfolio evaluation](docs/paper.tex:340), [Scope and limitations](docs/paper.tex:354)

6. **The headline throughput ratios need a complete comparison table.** The paper reports the \(67\times\) and \(31\times\) medians and ranges, but shows only four targets’ absolute GPU rates and gives no per-target CPU rates. List all 12 triples with CPU and GPU rates, walk counts, and timed work. Keep the inference specific to the tested CPU port, which omits bit slicing. The suggestion that an optimized CPU path would narrow the gap without closing it is unmeasured. Likewise, one significant baseline comparison and one nonsignificant comparison do not establish the paper’s attribution of the solve-rate gap. [GPU throughput and CPU baselines](docs/paper.tex:185)

7. **The search results need two figures.** A cumulative solve-by-time plot for all four configurations would let readers inspect the early tabu lead and later PT separation. The prose leaves out the intermediate plain-PT counts and gives the 60-second tabu+D-core count only in the portfolio section. A second figure showing backbone size, candidate-pool size, and round outcome by engine would put the medians, pool cutoff, and completion counts in context. The only figure referenced in the source is the scaling figure. [Scaling figure](docs/paper.tex:225), [Time to solution](docs/paper.tex:290)

8. **Correct smaller inconsistencies and leftover template material.** The mechanism section says each dead-backbone proof changes later backbones, but the method explains that threshold increases have no effect once only unanimous words qualify. The move-selection section claims uniform tie-breaking, although collisions in the 16-bit random field are resolved by move index. Clarify whether the near list excludes the word being moved, since including it would give it a spurious cost contribution in the printed formula. The source defines unused `\todo` and `\pending` macros and leaves DOI and ISBN empty. I found no active TODO in the body. The scaling PDF and bibliography are external references, so their contents were outside this review. [Template](docs/paper.tex:5), [Move evaluation](docs/paper.tex:101), [Threshold update](docs/paper.tex:127)

## Claude subagent review (summary)

1. [6] No artifact/availability statement; verifier undescribed; verification time never reported; no comparison with concurrent 2026 improvements.
2. [5] Prose-only results: TTS (no CDF; plain PT at 60/120 s missing), round-level mechanism, pause breakdown; walk-count sweep uses an earlier config.
3. [5] Seed-word share of backbones never measured on the 107 targets.
4. [4] Suspected copy errors: single-walk vs reseed-only tabu 64/53; Table 2 +cap 6.2 at both M. (Both verified correct.)
5. [4] Ablation Full arm (60–66) vs main runs (68/66) on the same targets; cross-hardware/pairing effect not discussed; 1e5 vs 1e7 on different GPUs.
6. [4] Throughput on dedicated 4090, success on shared 3090s; no 3090 throughput; CPU baselines on two different Xeons.
7. [3] CPU port not like-for-like (no slicing, 144 vs 2,048 walks, 8 cores vs half a 3090).
8. [3] "456 trials without interference": same pairs for all arms?
9. [3] M=12,663 appears without context.
10. [3] "Eight further triples ... excluded" confusing (they were never in the 117).
11. [3] Which cost ranks PT elites (weighted F vs conflicting pairs)?
12. [2] Notation: (10,13) etc. before group notation; "stratum"; "offset cost change"; occupancy limit M=3,075 vs cap from 1,853; "three runs" vs "two fixed-work runs".
13. [2] Algorithm 1 omits quick check/async; |B|≥M branch; vague reseeding line.
14. [2] [H] without float (not an issue: float.sty loaded).
15. [2] Thin scope: no open-target experiment; d=6,12,14 only in bounds; single-threaded host.
16. [1] "The reference is the public table as accessed on 2026-11-26" twice; "up to 6.8×"; intro bullet throughput ≠ success.
