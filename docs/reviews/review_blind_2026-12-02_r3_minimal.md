# Minimal-prompt blind review (2026-12-02, after ae4bc10)

Prompt: "Read paper.tex ... review this paper and give it a score from 1 to 6." No rubric, no instructions about placeholders.

**Score 3/6 (weak reject).** "Would be 4 if the external baseline and same-algorithm CPU-vs-GPU success are filled in."

Main reason: ~15 \pending/\todo, including the Echols baseline, CPU-vs-GPU success, the unexplained name "D-core", the 2,000-word threshold, the near-subset group.
Other majors: 186×/84× is throughput against an unoptimized CPU port; confirmed gains narrow (D-core helps PT only; portfolio vs tabu+D-core p=0.06; 1e7 better for tabu suggests reseeding hurts tabu); many easy targets (208/254 within 30 s); no multi-GPU or time-to-solution scaling; mixed hardware.
New minors: abstract too long and hedged (and contains a \pending); lower-bounds section mixes d=6/12/14 while the benchmark is d=8/10; state the prior bound source for A(46,8,8) 9,875→10,002; check no repo link (anonymity); move Nsight numbers to a table; host clique search does not stop at k and is single-threaded.
