# Future Direction: Painless-Style Sharing

> Deferred research branch. The current [scope](research-scope.md) evaluates consensus completion with tabu/PT and the LNS comparator. The ideas below are not requirements for this paper, are not implemented by this documentation update, and should be versioned and evaluated separately.


Do this only after the formal evaluation in [the proposal](proposal.md) has run on the current method. Add it as a new version with its own ablations, so the existing results stay valid.

## Idea

PaInleSS [1] splits a parallel SAT solver into three parts: sequential engines, a parallel strategy (portfolio or divide-and-conquer) and a sharing strategy, in which solvers export learned clauses and import those of others during search. Later work on its sharing policy [2] found that *what* is shared and *with whom* matters: clauses are filtered by quality (LBD) and shared within groups.

Our search already has the first two parts:

| PaInleSS | cwsa |
|---|---|
| Sequential engines | GPU walks (tabu / PT), plus MCQ on the host |
| Portfolio | Many walks with different temperatures and seeds |
| Information exchange | D-core consensus every 10 s and PT temperature-label exchanges; neither is learned-clause sharing |

A future extension could add an explicit sharing layer. It would be a separate study; the current paper remains about cross-walk consensus and local completion on an implicit compatibility graph.

## Steps, most valuable first

1. **Nogoods from the exact solver back to the walks.** When MCQ proves that backbone $B$ cannot be completed, that is a learned fact, but today we only raise $\theta$ and drop the proof. Store it instead: when reseeding, do not fix all of $B$, and penalise walks that keep the core of a failed $B$. This is the closest match to clause sharing, small to build, and testable with one ablation.
2. **Share partial structure, not whole states.** The unit is like a short clause: a small set of mutually compatible words found in low-cost elite states. Score it as PaInleSS scores clauses by LBD, for example by the cost it removes and how often it appears in the elite. Walks import the best sets by swapping them in.
3. **Share within groups.** The 32-walk PT ladders are natural groups: share often inside a ladder and rarely between ladders. Sharing everything with everyone kills the diversity that consensus depends on.
4. **Cap the flow.** Keep imports per walk per round near a target and tighten the filter when the flow is too high, so the elite cannot collapse onto one code.
5. **Take sharing off the critical path.** MCQ already runs under `std::async`; run the D-core round the same way, so sharing is continuous rather than a fixed 10-second batch.

## Evaluation

Each ablation turns off one piece (no nogoods, no groups, no flow cap) and runs on the same targets, seeds and GPU as the main comparison.

## Exact subproblems

An explicit full SAT encoding is impractically large for the problem sizes considered here ($\binom{n}{w}$ variables, $10^8$ to $4 \times 10^9$), but it can encode the D-core completion and the LNS repair (`src/sat_repair.py`, `src/pool_sat.py`; results not yet logged). Before changing solvers, count from the logs how often MCQ hits its budget versus proving infeasibility: budget-hit cases are the first candidates for evaluating a stronger solver. If it does, try in order: a newer exact clique solver (MCS, dOmega, LMC), CP-SAT (OR-Tools, a multi-threaded portfolio with sharing built in), and building on PaInleSS itself last.

## References

[1] L. Le Frioux, S. Baarir, J. Sopena, and F. Kordon, "PaInleSS: a Framework for Parallel SAT Solving," in *Proc. SAT*, 2017.

[2] V. Vallade et al., community- and LBD-based clause sharing policies for PaInleSS; see https://lre.epita.fr/authors/ludovic-le-frioux

[3] E. Großmann, K. Langedal, and C. Schulz, "Concurrent Iterated Local Search for the Maximum Weight Independent Set Problem," in *Proc. SEA 2025*, LIPIcs, vol. 338, pp. 22:1–22:18. doi:10.4230/LIPIcs.SEA.2025.22
