# Research Positioning: Hybrid GPU–CPU Search for Binary Constant-Weight Codes

This outline follows the structure of TurboSAT, a hybrid solver in which GPUs explore and CPUs refine: introduction with labeled contributions, related work in two groups, problem formulation, hybrid solving split into its GPU and CPU parts, and experiments with a per-instance GPU/CPU time split. [TurboSAT (arXiv 2511.07737, CC BY 4.0)](related/turbosat-2511.07737.pdf) · [Paper draft](paper.tex)

## I. Introduction

The maximum size $A(n,d,w)$ of a binary constant-weight code is unknown for many triples. A legal code is a constructive lower bound that anyone can verify. Given a legal code of $L$ words, we seek a legal code of $L+1$ words within a fixed budget, and repeated extensions push the bound further. Strong recent results come from seeded tabu search on CPUs. [Echols baseline](../benchmarks/echols/README.md)

A GPU can run thousands of local-search walks from the same start. The walks rarely reach a legal code, but their near-solutions share many words. Completing the remaining words is a clique problem over the words compatible with that shared backbone, and exact clique search suits the CPU. The GPU explores and the CPU completes, which is the same division of labor as TurboSAT's GPU gradient search with CPU CDCL refinement. The design question is how to keep the two sides from waiting on each other.

**Contributions.**

- **Consensus formulation.** Words that recur across elite walks form a compatible backbone $B$. Extension reduces to finding $M-|B|$ mutually compatible words among the GPU-enumerated pool, that is, a clique of fixed size. This adapts the CHILS difference core to code extension. [CHILS](https://doi.org/10.4230/LIPIcs.SEA.2025.22)
- **Massively parallel exploration.** GPU tabu and parallel tempering (PT) run 2,048 walks with incremental conflict costs. Kernel work raises tabu throughput from 2.7 to 18.1 million steps/s at $M=3731$ on an RTX 4090. [CUDA implementation](../src/cwsa.cu)
- **Non-blocking completion.** The CPU clique search has a node budget sized to the completions it actually produces, runs beside the walks, and applies its result at a fixed later step, so runs remain reproducible. The Phase 1 logs motivate both choices (Section V).
- **Implementation and results.** Verified constructions improve historical lower bounds for **56 distinct triples**, for example $A(46,8,8) \ge 10{,}002$ against an archived 9,875. On 125 known-feasible targets with five seeds, the synchronous version of the pipeline raises PT success at a fixed walk budget from 159 to 202 of 625 trials. [Bounds](results/lower-bounds.csv) · [Phase 1 trials](results/phase1-trials.csv)

## II. Related Work

### A. Search for constant-weight codes

Bounds tables collect constructions and upper bounds for $A(n,d,w)$. Seeded tabu search has improved many entries, and Echols is our external CPU baseline. Upper bounds come from Johnson, linear programming, and semidefinite programming bounds; this project addresses constructions only.

### B. Hybrid and GPU combinatorial search

CHILS finds structure shared by concurrent local-search trajectories for maximum-weight independent set. Large neighborhood search repairs one complete solution. DABS runs diverse GPU search with solution pools. TurboSAT hands GPU-found partial assignments to CPU CDCL solvers. GPU clique work breaks runtime down by kernel stage. Our completion differs by enumerating weight-$w$ words on the GPU and deciding a clique of a prescribed size on the CPU. [DABS](https://arxiv.org/html/2207.03069) · [GPU maximal clique enumeration](https://arxiv.org/html/2212.01473) · [Related measurements](related_measurements.md)

## III. Problem Formulation

### A. Codes and extension

A word is a length-$n$ binary string of weight $w$. A code of $M$ words is legal when every pair is at Hamming distance at least $d$. The walks keep $M$ words and minimize the number of conflicting pairs; cost 0 is a legal code.

### B. Completion as a fixed-size clique

Given a backbone $B$ of pairwise compatible words, the pool is every weight-$w$ word compatible with all of $B$. Two pool words are adjacent when they are compatible. A legal code of $M$ words exists that contains $B$ if and only if the pool has a clique of $M-|B|$ vertices. The certificate is the union and is verified independently.

## IV. Hybrid GPU–CPU Search

### A. Exploration on the GPU

Tabu and PT walks run as CUDA kernels with incremental conflict counts. Every 20,000 steps the host copies each walk's best snapshot, selects the elite walks, and keeps words present in at least a fraction $\theta$ of them as the backbone.

### B. Candidate enumeration on the GPU

The GPU scans all weight-$w$ words and keeps those compatible with the backbone. A short exact check and a GPU pool heuristic handle small pools before the CPU step.

### C. Completion on the CPU

The CPU runs a bitset maximum-clique search with greedy-coloring bounds (Tomita–Seki MCQ) under a node budget. A clique of $M-|B|$ vertices completes the code. A search that finishes within budget without one proves the backbone dead, and the backbone threshold rises. Otherwise the walks restart from the backbone.

The search runs on a host thread while the walks continue. Its result is applied at the next trigger, waiting only if it is not ready, so a seed always yields the same run. Flags: `-clique-budget N` and `-dcore-overlap`.

A target-size variant that prunes branches unable to reach $M-|B|$ was tested and dropped. It agreed with the maximum-clique search on 15,000 random decisions, but the hard rounds still exhausted the budget and ran 10–12% slower.

## V. Experiments

### Setup

RTX 4090 GPUs, 2,048 walks, and five seeds per target. Each GPU trial stops at a verified code or after both 100,000 steps and 300 seconds, giving a fixed-work and a fixed-time result. The overlapped version needs a second host core per trial for the clique thread. Echols receives 300 seconds and eight CPU workers. [Phase 1 assignments](phase1_work_split.md)

### Datasets

The **125 known-feasible targets** (74 with $d=8$, 51 with $d=10$) start from archived codes of size $L$ and target $L+1$. A larger verified certificate establishes feasibility and is never a search input. [Candidate manifest](../data/datasets/old_codes/phase1_candidates.json)

### Metrics

Paired success at each checkpoint with 95% intervals over instances, PAR-2, time to solution, and cumulative success curves. Following TurboSAT's Table I, report for each instance the time split between GPU walks and CPU completion, alongside the end-to-end time.

### Diagnosis that motivates the design

Phase 1 ran the synchronous, maximum-clique version. Its 3,084 local and teammate logs show:

| | Tabu+D-core | PT+D-core |
| --- | ---: | ---: |
| Steps in 300 s relative to the same engine without D-core (median, both unsolved) | 0.65 | 0.14 |
| Share of the first 300 s spent in D-core (median, unsolved) | 44% | 91% |
| Share of D-core time in rounds over 5 s | 87% | 86% |

Across both engines, 97% of the time in long rounds is CPU clique search. All 37 rounds that completed a code through the CPU took at most 2.1 seconds, and none of the 7,003 budget-exhausted rounds completed one. [Overhead analysis](results/dcore_overhead.py) · [Per-trial data](results/phase1-dcore-overhead.csv)

### Main comparison (to run)

Rerun tabu+D-core and PT+D-core with `-clique-budget N -dcore-overlap` on the 125 targets and five seeds, with $N$ fixed from the node counts of the Phase 1 completions before the rerun. The engines without D-core keep their Phase 1 results, since their code path is unchanged; reruns on a sample confirm identical output. Report the same checkpoints and metrics as Phase 1.

### Ablations

- Synchronous search with the Phase 1 budget against the reduced budget, against overlap, and against both, on the same seeds. Report success, steps completed in 300 s, and the share of time waiting for the CPU.
- GPU throughput: repeated fixed-work runs per kernel variant, reporting mean and spread. [Throughput harness](../benchmarks/throughput/README.md)

### External comparison

GPU methods against eight-worker Echols on the 102 matched instances, already complete in Phase 1.

## VI. Scope and Limitations

- **Deferred to future work.** Cross-batch completion and adaptive scheduling remain implemented, but their comparisons are incomplete, so the paper reports them as system features with the $A(55,8,7)$ cross-batch example only. [Phase 2](../benchmarks/phase2/README.md) · [Phase 3](../benchmarks/phase3/README.md)
- **Consensus attribution.** Without a single-trajectory versus multi-trajectory replay, gains are attributed to the whole pipeline, not to consensus specifically.
- **Instance exposure.** Some known-feasible starts were searched by the project before Phase 1.
- **Certificates.** The 56 bounds come from a cumulative campaign with several methods and revisions; each stands on its own verified certificate.
