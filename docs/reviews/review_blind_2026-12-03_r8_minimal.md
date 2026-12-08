# Round-8 minimal-prompt blind review (2026-12-03, 964b818)

**3/6 (weak reject, borderline)**, down from 4/6 (r6). Same prompt as r5/r6.
Strengths: real verified bounds; careful evaluation (spot-checked sums, Holm, 0.0625, Table 1 ratios, mechanism counts all consistent); good ablations incl. repair without walks; profiling-grounded kernel analysis.
Majors:
1. 56 bounds not tied to the evaluated system (several versions, no compute/GPU-hours); asks the final config to reproduce some of them (e.g. A(46,8,8) from 9,875) under a stated budget.
2. Proxy task: only known-feasible targets (median gap 1.1%), 12 near-subset; nothing on open targets.
3. Weak CPU baseline (no slicing, 51%/36% efficiency, no NUMA); TTS only vs 8 cores (201 vs 255); no success rate vs 72-core port; Echols uneven.
4. D-core modest: rescues PT (193→255) ≈ plain tabu 254; tabu+D-core n.s.; portfolio vs tabu+D-core p=0.06; seed-word membership unknown (|B| 97% L).
5. CPU-GPU co-design underdeveloped: pauses 11–30% (up to 48%), enumeration up to 22%, single-threaded host; overlap left to future work.
6. Noise/confounds: shared-GPU pairs ((10,7) 33 vs 25), six GPU models, ablation spread 60–66, non-monotone tabu budget on different hardware, non-concurrent repair/portfolio.
7. Standard GPU techniques; D-core close to backbone-guided LS / CMSA.
8. Dense presentation; only one figure (wants TTS CDF, stage breakdown bars, pipeline diagram); confusing sentences: "half of the stall cycles … from 66% to 32%", "Every target has M=L+1" in consensus subsection, "tabu counts equal those of the reseed-only pairs by coincidence".
Smaller: tabu attribute vs Echols rule tested?; PT ladder/swap sensitivity; 2,000 threshold; n≤64, d∈{8,10}; anonymized plan link; Echols rerun asymmetry should be in Table 2 caption.
Questions: final config reproduce some bounds + GPU time; 72-core port success on 107 targets; seed-word fraction / perturbed seeds; overlap pool heuristic / parallel host searches.
To 4–5: stronger parallel CPU baseline + TTS at full cores; final system reproduces some bounds; tighter presentation.
