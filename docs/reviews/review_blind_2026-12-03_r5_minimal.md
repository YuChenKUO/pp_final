# Round-5 minimal-prompt blind review (2026-12-03, 50464e8)

**3/6 (weak reject, borderline)**, up from 2/6. One \pending left (bounds).
Text errors: Limitations still says the portfolio is "evaluated from trial records rather than run as one process", which contradicts the one-process replication on seeds 6–10. "Time to solution" typo ("…at 300 seconds, At 120 seconds"). "(13 against 12)" in the near-subset paragraph is unclear. The desktop CPU model is unnamed.
Majors: D-core mostly lifts the weak engine (PT+D-core 255 ≈ tabu 254; on tabu p=0.42). Parallel novelty modest (standard techniques; 6.8× vs own kernel; CPU port without slicing; no multi-GPU). Echols comparison confounded by hardware (CPU port vs Echols p=0.12). Backbones: median first-round k=1–2, |B|/L=0.97 → asks for a seed-removal + exact-repair baseline. Ablations only on (10,8). Shared-GPU confound. Abstract and contributions heavy with hedging.
To raise: resolve the bounds \pending; seed-repair baseline; reframe around the portfolio and GPU enumeration, or confirm D-core on tabu; multi-threaded host / multi-GPU / bit-sliced CPU port.
