# Blind review of docs/paper.tex (2026-12-02)

Reviewer: fresh subagent that read only paper.tex (+ references.bib) and the MiniConf rubric; \pending{}/\todo{} ignored. It may have read the version before ac06d47.

**Score 4/6 (weak accept), confidence 4/5.**

## Strengths
- Concrete GPU design (C1–C3); bit-sliced cost formula checked correct.
- Step-wise kernel ablation (Table 1) with CV; text factors match table.
- Profiling explains (barrier stalls → 128 threads win at small M).
- Careful statistics: rule-selected targets, independent-evidence split, pairing, target-level tests, pre-specified Holm family, exploratory labels.
- Honest negatives; numbers recomputed and internally consistent.

## Major weaknesses
- **M1** Throughput ratio (186×/84×) reads like speedup; CPU model unnamed; unclear whether CPU port shares bounded near lists / bit slicing / SIMD; -march=native no-op suggests no vectorization.
- **M2** 6.8× is vs own first kernel at the best size (1.4× / 2.6× / 6.8× across sizes); no absolute efficiency anchor; selected kernel 1.5× slower than +slice at M≤215 — why not per-M thread count?
- **M3** Scaling thin for rubric: no figures, no throughput-vs-walks curve, success-vs-walks under a different (1e7) budget, no multi-GPU, no GPU-generation scaling, no enumeration throughput.
- **M4** "Hybrid CPU" overstated: host search single-threaded, budget barely matters, completions come from the GPU heuristic. Completion ablation removes enumeration + heuristic + host search, so "removing exact completion" is misattributed. Async vs sync never compared.
- **M5** Pause: median 0.2/0.4% hides 11–48% in unsolved runs (3 s heuristic cap). Duplicate exact search, no early stop at k. "23 stratified targets" (§4.5) vs 12 in §5.2.
- **M6** Cross-pair comparisons (engine comparison, reversal, portfolio) have different co-runners; ablations spread over six GPU models.
- **M7** Confirmatory portfolio test ≈ D-core-on-PT test again; vs best single config it fails (p=0.06), at 120 s behind tabu+D-core; intro bullet lacks "exploratory"; best even split is tabu+D-core→PT+D-core.
- **M8** Abstract/intro ablation claims read confirmatory but none survive Holm; engine reversal groups possibly chosen post hoc.
- **M9** L2 inference arithmetically inconsistent (512×152 KB ≈ 78 MB > 72 MB already; 186 MB working set at M=7,753 with 99.9% L2 hit). M=12,649 is not among the 12 targets.
- **M10** Reproducibility: PT details (proposal, temperatures, exchange frequency, ladders), tabu key layout/tenure/cap choice, main-run host CPU.

## Minor
m1 no figures · m2 Table 1 targets by M only, need (n,d,w) + appendix · m3 "48 against 33" lacks denominator · m4 "Time to solution" is counts at deadlines · m5 single-walk tabu "64 vs 53" equals reseed-only row — copy error? · m6 section ref should be §5.1 · m7 bootstrap CIs flagged too narrow yet reported · m8 "83 of 117" should be on 107 · m9 abstract overloaded · m10 "every second walk" ambiguous · m11 Alg.1 line 17 vague · m12 n≤64 state in §3.1 · m13 4.4e9 sentence misplaced in Related Work · m14 16,384-walk range truncated for tabu · m15 changed tabu attribute vs "no optimization changes the search" · m16 marosi2026 URL / is it GPU? · m17 same 4090 machine? · m18 pre-registration unverifiable — anonymous link.

## Questions
Q1 CPU model; does the CPU port use near lists / bit slicing / SIMD? · Q2 completions by source (quick check / GPU heuristic / host / |B|≥M) · Q3 effect of removing or shortening the 3 s heuristic · Q4 were (10,7)/(10,8) chosen before seeing the reversal? · Q5 ablation pairs per GPU model; node-budget effect fast vs slow GPU · Q6 L2 contradiction; source of M=12,649 · Q7 how the 23 nsys targets were stratified · Q8 multi-GPU scaling · Q9 why single-threaded clique search with no stop at k · Q10 near lists / slicing for PT? · Q11 does a 150 s prefix of a 300 s trial behave like a 150 s trial? · Q12 confirm the 64 vs 53 numbers.
