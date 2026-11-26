# GPU-Parallel Consensus Search for Binary Constant-Weight Codes

Current scope, updated 2026-11-26. The governing project decisions are in [research-scope.md](research-scope.md); the [original proposal](archive/proposal-original.md) is retained as a historical plan.

## Abstract

This project studies the improvement of an existing binary constant-weight code from L to L+1 codewords under a fixed wall-clock budget. We investigate whether consensus among parallel GPU search trajectories can identify useful backbones for local completion. GPU seeded tabu provides the search baseline; adding a difference-core step allows trajectories to contribute common structure. Parallel tempering provides an alternative search engine whose interaction with consensus is evaluated rather than assumed. Large neighborhood search supplies a single-code repair comparator. The evaluation separates retrospective results on previously solved targets from a newly curated archive of smaller code inputs. Hardware throughput and new lower-bound certificates are supporting results, not substitutes for evidence about consensus.

## 1. Research question and scope

The central question is whether cross-walk consensus improves fixed-budget code extension. The design narrative is GPU seeded tabu, then tabu+D-core, then evaluation of PT+D-core. This organizes the method comparisons; it is not a claim that every modification improves every target or that this was the exact chronological development order.

The primary task starts with the same legal input code of size L and seeks a legal code of size at least L+1 with the same (n,d,w). Tabu and PT allow conflicts during search, whereas LNS starts its repair from the legal code. Their different initialization and profiling work are included in the full-method timing.

The new candidate archive covers d=8 and d=10. Repeated record pushing, a PT+D-core+LNS hybrid, new SAT/CP-SAT backends, and PaInleSS-style sharing are outside this evaluation. Historical d=14 improvements may be reported separately. CPU portability and hardware scaling remain supporting analyses.

## 2. Method definitions

| Paper name | Harness method | Role |
| --- | --- | --- |
| GPU tabu | gpu_tabu | Parallel seeded search baseline |
| GPU tabu+D-core | dcore | Consensus completion on tabu trajectories |
| GPU PT | pt | Multi-temperature Metropolis search |
| GPU PT+D-core | pt_dcore | Main consensus-assisted search system |
| LNS | lns | Single-code, conflict-guided region selection and repair |
| Echols seeded tabu | echols | Pinned, unchanged external CPU baseline |
| CPU PT+D-core | cpu_pt_dcore | Our std::thread CPU port for supporting analysis |

The CLI name dcore is retained for compatibility, but the method contains tabu. Our GPU tabu is our implementation, not an unchanged GPU translation of the Echols program. All three engines, tabu, PT, and LNS, can leave local optima.

### Search objective

For an indexed candidate C=(c_1,...,c_M) with M=L+1 words, use

$$
\operatorname{cost}(C)=\sum_{1\le i<j\le M}\frac{\max(0,d-d_H(c_i,c_j))}{2}.
$$

For the even distances considered here, cost zero identifies a legal code. A bit-swap exchanges one 1 and one 0 within a codeword, preserving weight. Our tabu implementation evaluates multiple swaps around selected conflicting words and uses short-term prohibitions with aspiration. PT proposes random swaps and uses Metropolis acceptance at different temperatures; adjacent temperature labels are exchanged periodically.

### Cross-walk difference core

At each D-core round, select elite historical snapshots from the walks. Construct a pairwise-compatible backbone B from frequently occurring codewords, enumerate a pool compatible with B, and seek M minus the size of B mutually compatible additions. This adapts the D-core idea to an implicit global compatibility graph [6].

The current implementation first uses a GPU pool heuristic, then uses a budgeted clique search on the host when the pool is small enough. The host search runs asynchronously with the main GPU search. A completed exact search can prove that a particular backbone cannot reach the target; a search that hits its node budget cannot. The backbone is fixed for that completion subproblem, but reseeded walks can subsequently modify its words.

Current settings inherited from the pilot are 2048 walks, 32-walk PT ladders, temperatures 0.3 to 3.0, exchange attempts every 2000 steps, and a 10-second D-core period. These are fixed settings to evaluate, not evidence that they are optimal on every device.

### LNS repair comparator

LNS profiles candidate words having between 1 and K conflicts with a legal input code. It samples and combines their conflict sets into a removal set R of at most K old words. Its pool contains R and profiled words whose conflicts are entirely inside R. A budgeted clique search seeks more than the size of R compatible words. Removed words may be selected again; unsuccessful repairs leave the input code unchanged.

D-core selects a retained structure from multiple walks; LNS selects a repair region from the conflict relationships around a single code. Both use candidate pools and local completion. Their current implementations also differ in candidate generation, size limits, and repair budgets, so comparing them is a full-method comparison rather than a clean isolation of consensus alone.

## 3. Hypotheses and comparisons

1. Compare GPU tabu with tabu+D-core to assess the benefit of adding consensus-assisted completion to the tabu system.
2. Compare PT with PT+D-core, and PT+D-core with tabu+D-core, to assess the interaction between the search engine and completion. Better PT+D-core performance does not by itself prove better backbone quality: step throughput and restart policies also differ.
3. Include LNS to compare a single-code repair strategy with the cross-walk approach. Do not treat the existence of a pool or escape from local optima as unique to PT+D-core.
4. Compare PT+D-core with an equal-total-time PT/tabu+D-core portfolio to assess cooperation against independent time allocation. Log-derived portfolios are virtual and omit a second startup; label them accordingly.
5. Use the unchanged Echols program [3] as an external system baseline. CPU port and moves/s comparisons are separate from the principal algorithm comparisons.

Mechanism analysis should measure backbone and pool sizes, completion outcomes, proven-dead backbones, and time spent in each stage. Reseed and pool-heuristic ablations may separate component effects. A proposed explanation is not an established cause.

## 4. Data and benchmark selection

| Source | Current status |
| --- | --- |
| [old_codes](../data/datasets/old_codes/README.md) | 233 parameter groups, each with the smallest validated authentic code among collected sources |
| old_codes/smaller_codes.json | 117 groups strictly smaller than their current counterparts; L+1 feasibility is supported by larger certificates |
| old_codes/same_size_codes.json | 116 groups with no smaller code found; L+1 feasibility is not assumed |
| [current_codes](../data/datasets/current_codes/README.md) | 233 parameter groups, 238 valid source versions, largest linked code selected per group |
| [old_codes_archive](../data/datasets/old_codes_archive/README.md) | Original 147-file historical archive, retained for provenance and rebuilding |
| Set A | 28 previously improved targets, used for retrospective evaluation |
| Pilot | Four previously used tuning targets, excluded from new unseen-test claims |

The smaller-code archive mixes historical sources and is not a reconstruction of the entire record table on one past date. It does not fabricate smaller inputs by deleting words. Selecting strictly smaller available versions is a historical-availability filter, not random sampling or an independent held-out dataset.

The formal benchmark is not yet frozen. Start from the 117 known-feasible extension candidates and document shared implementation capacity, prior tuning/exploration, and all exclusions. Applying the existing GPU tabu target capacity of 3750 and removing the four pilot parameters leaves 97 provisional candidates; this is a count for planning, not a finalized test set or an instruction to launch it. The 233-group archive has n=16 to 64 and w=5 to 16; earlier suggestions of a 24-target sample or w=6 to 8 are not adopted rules.

Known-optimal targets, prior exposure, maximality, and profile/enumeration feasibility require explicit handling before the new run. A quick success alone does not prove non-maximality. Do not remove targets based on new solver outcomes. Keep all versions of one parameter group on the same side of any tuning/test split. Freeze inputs, hashes, exclusions, settings and analysis rules before new measurements; do not retrospectively call Set A pre-registered.

## 5. Evaluation protocol

Use the same input certificate and target for all methods on each eligible case. The existing reference budget is 300 seconds with five seed repetitions. Charge startup, initialization, enumeration/profile construction and search to the budget; verify successful certificates independently outside it. Interleave compared methods within a run where practical and retain interference/unknown classifications.

The primary outcome is fixed-budget success rate per target. Report per-target outcomes and differences, TTS with unsolved runs censored or infinite as defined by the reporting tool, and PAR-2. Seeds are repeated observations within a target, not independent benchmark problems. Specify a target-level uncertainty or hypothesis-testing procedure before the new comparison, rather than inheriting an unexamined test from the original plan.

GPU versus Echols is a system comparison, not an equal-hardware acceleration claim. The CPU port uses std::thread, already exists, and has not been separately tuned for walk count. No new OpenMP implementation is required for this scope.

## 6. Existing evidence

Set A has 140 recorded valid trials for each method:

| Method | Successful trials |
| --- | ---: |
| GPU tabu | 73/140 |
| GPU tabu+D-core | 85/140 |
| GPU PT | 69/140 |
| GPU PT+D-core | 98/140 |
| Echols seeded tabu | 42/140 |
| CPU PT+D-core | 51/140 |

These are retrospective, selected-target, cross-run observations containing interference flags. They support further evaluation, not general superiority, synergy or statistical significance. LNS has no matched result in these six Set A runs; it is pending, not a failure. See the [full report](benchmark-report-2026-11-26.md).

The historical 41 improved entries were obtained with several methods. Code certificates support specific lower bounds, but do not automatically establish current world-record status or attribute every improvement to PT+D-core. Current acceptance status is not inferred from the old count of listed entries.

## 7. Deliverables and order of work

First freeze the benchmark and analysis rules; then run the principal methods and portfolio comparison; then analyze component behavior and write the conclusions supported by the evidence. Retain raw trials, code certificates, source versions and hashes. Hardware measurements and new-record certificates may be added as supporting sections.

No fixed four-week schedule, Set B quota, OpenMP task or total GPU-hour commitment is carried over from the original proposal. Additional sharing frameworks, SAT/CP-SAT backends and multi-round hybrids remain future work and should not delay answering the main question.

## References


[1] A. E. Brouwer, *Bounds for binary constant weight codes*. https://aeb.win.tue.nl/codes/Andw.html

[2] C. D. Rosin, "Automated Discovery of Improved Constant Weight Binary Codes," arXiv:2603.00174, 2026.

[3] W. Echols, "New lower bounds for constant-weight codes via seeded bit-swap tabu search," arXiv:2608.13906, 2026.

[4] C. Lysenstøen, "New lower bounds for binary constant-weight codes: $A(23,6,10) \ge 2979$ and $A(24,6,10) \ge 4214$," arXiv:2607.19550, 2026.

[5] C. Dzoba, "New lower bounds for binary constant-weight codes from prescribed-automorphism search, and two quantum codes meeting their upper bounds," arXiv:2610.24025, 2026.

[6] E. Großmann, K. Langedal, and C. Schulz, "Concurrent Iterated Local Search for the Maximum Weight Independent Set Problem," in *Proc. 23rd International Symposium on Experimental Algorithms (SEA 2025)*, LIPIcs, vol. 338, pp. 22:1–22:18, 2025. doi:10.4230/LIPIcs.SEA.2025.22

[7] E. Tomita and T. Seki, "An Efficient Branch-and-Bound Algorithm for Finding a Maximum Clique," in *Proc. DMTCS*, 2003.
