# Round-3 blind reviews (2026-12-02, d642ddb / 75f10d8)

## Structured (rubric, ignore placeholders): 4/6, conf 4
Verified: all of Tables 1–2, Holm, sign-flip minima, mechanism counts, Fig. 1a medians match the text.
CHECK/ERRORS:
- M2: "throughput saturates … at 2,048 within 22% of best" contradicts Fig 1b (decoded medians 0.87/0.85 at 2K, 0.96/0.95 at 4K, 1.00 at 16K → still rising). Caption says "between 256 and 16,384" but only 256/1K/2K/4K/16K are plotted; the 16K median drops targets that don't fit.
- M6: node budget: "host hits budget in almost every round" vs "1e6 arm reseeds after only 23% of rounds" vs §5.5 "budget exhausted in 32% of tabu rounds" — conflicting.
- m3: PT full arm range is 63–66 (the single-walk comparison has 66), not 63–65.
- m12: "construct greedy binary codes and covering codes, and covering designs" is ungrammatical.
Majors: M1 weak baselines (own kernel; unnamed desktop CPU; abstract leads with 186× not the 72-core 67×/33×; 128 vs 256 threads as a per-size launch heuristic). M3 strong scaling 54%/37% efficiency, tabu plateau 16→24 cores unexplained, no weak scaling / multi-GPU. M4 hybrid framing (overlap 1.06×, CPU 15/255; GPU pool heuristic is the real driver but is not a listed contribution). M5 no TTS speedup. M6 D-core only fixes a weak engine (PT+D-core 255 ≈ tabu 254); ablations only on (10,8). M7 readability/hedging.
Positive idea m11: tabu+D-core leads tabu by 26 at 120 s (260 vs 234), by 11 at 300 s → D-core speeds tabu up.
Cuttable (~1–1.3 columns): abstract to ~150 words (~10 lines); contribution bullets 2–4 (~10); CMSA paragraph (~6–8); other related work (~3); §4.5 A(55,8,7) example (~6); §4.4 duplicated host search sentences (~3); duplicated Nsight details (~4); §5.2 duplicates: 128 vs 256, PT layout 8%, 1.6 MiB (~6); -march/LTO + repeated disclaimer (~3); duplicate (8,7) in Choosing an engine (~5); node-budget speculation (~8); portfolio enumeration to a table (~12); contributor shares (~3); Limitations repeats (~3); conclusion (~4); compress Alg. 1 (~1/3 column).

## Minimal prompt: 2/6
Main reason: 10 visible placeholders + no Echols baseline. Also: abstract hedging; tabu "no effect" possibly confounded by 1e6 budget; GPU techniques standard (multi-spin coding, atomicMin) — novelty is the application.
