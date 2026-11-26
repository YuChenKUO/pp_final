# GPU-Parallel Consensus Search for Binary Constant-Weight Codes

Historical snapshot. Current scope: [研究共識](../research-scope.md). Current results: [Set A report](../benchmark-report-2026-11-26.md).

## Abstract

The maximum size $A(n,d,w)$ of a binary constant-weight code is a classic combinatorial problem in coding theory, and improvements to its lower bounds often rely on heuristic search. This paper proposes a GPU-parallel search method: parallel tempering (PT) runs thousands of walks simultaneously, consensus is extracted from the elite solutions and fixed as a backbone, and the remaining subproblem is solved by exact completion (the difference core, or D-core). We have so far improved the lower bound for 41 entries in Brouwer's table, 32 of which have been accepted. In a pilot experiment, PT + D-core achieved a success rate of 16/16, while PT and D-core alone achieved 5/16 and 10/16, respectively; however, this gap is not yet sufficient to demonstrate synergy between the two methods. This project will conduct a formal evaluation using pre-registered target sets, the original authors' programs, and a portfolio baseline.

## 1. Introduction

A binary constant-weight code is a set of binary words of length $n$, all with Hamming weight $w$, such that the Hamming distance between every pair of words is at least $d$. $A(n,d,w)$ denotes the maximum size of such a code. The exact value remains unknown for most parameter settings, and the best known bounds are maintained in Brouwer's table [1]. Constructing a valid code of size $L+1$ proves that $A(n,d,w) \ge L+1$, and anyone can verify it independently.

This problem is equivalent to finding a maximum clique in a compatibility graph: the vertices are all weight-$w$ words, and two words are connected when their distance is at least $d$. The number of vertices is $\binom{n}{w}$; for example, $\binom{60}{8} \approx 2.6 \times 10^9$, making explicit graph construction impossible. Recent seeded tabu search methods [2, 3] have shown that starting from a record code is highly effective, but the search often stalls at cost 1: in our implementation, running for 15 minutes on each of 24 such targets succeeded on only one.

This problem is well suited to parallelization for reasons beyond throughput. Move evaluation consists largely of regular XOR and popcount operations, and the walks are independent; more importantly, both consensus and the temperature ladder require many walks to coexist, so the degree of parallelism directly determines how much information the algorithm can obtain.

The expected contributions of this paper are:

1. A GPU-based constant-weight code search combining tabu search, PT, D-core, and LNS.
2. A cross-walk D-core that requires no explicit graph construction and dynamically generates subproblems through GPU enumeration.
3. An experiment with pre-registered targets to test whether PT + D-core outperforms a non-cooperative portfolio.
4. New lower bounds, with all codes and verification programs made public.

## 2. Related Work

Rosin [2] improved the bounds for 24 entries using bit-swap tabu search and randomized greedy search, with a 16-core CPU and approximately 2 to 48 hours per instance. Echols [3] used record codes and neighboring codes for seeding and improved 124 entries, but did not compare the success rates of different methods.

Another line of work reduces the problem using structural information. Lysenstøen [4] fixes the code on half of the coordinates and then solves a maximum-weight independent set problem on the compatible pool using CHILS [6]; Dzoba [5] instead solves the problem on the orbit graph of a prescribed automorphism group.

The consensus concept in this paper comes from the D-core in CHILS [6], which searches only in regions where multiple solutions disagree. The difference is that CHILS operates on an explicit graph, whereas the graph for this problem is too large to construct. To the best of our knowledge, our literature search has found no published work applying GPU PT and cross-walk consensus to this problem.

## 3. Method

### 3.1 Search Formulation

Fix the target size at $M = L+1$, let the candidate code $C$ contain $M$ words, and temporarily allow violations of the distance constraint:

$$
\mathrm{cost}(C) = \sum_{\{x,y\} \subseteq C} \frac{\max\bigl(0,\ d - d_H(x,y)\bigr)}{2}
$$

When $\mathrm{cost}(C) = 0$, $C$ is a valid code. A move selects a word involved in a conflict and swaps one of its 1-bits with one of its 0-bits, so its weight remains unchanged. Each walk starts from a record code and then adds minimal-deficit words until its size is $M$ [3].

### 3.2 Parallel Tempering

Every 32 walks form a ladder, with temperatures in a geometric progression from $T_{\min}=0.3$ to $T_{\max}=3.0$; each walk accepts moves according to the Metropolis rule. Every 2000 steps, adjacent temperatures are exchanged with the following probability:

$$
P_{\mathrm{swap}} = \min\left(1,\ \exp\left[\left(\frac{1}{T_k} - \frac{1}{T_{k+1}}\right)\left(E_k - E_{k+1}\right)\right]\right)
$$

In the implementation, only the temperature labels are exchanged, rather than copying the codes, so each exchange costs $O(1)$.

### 3.3 Difference Core

This step adapts the D-core of CHILS [6], which runs local search on the subgraph where several concurrent solutions disagree, to an implicit graph. At fixed intervals (10 seconds by default), the host performs the following steps on the historical best code from every walk:

1. **Elite selection**: Select walks whose cost is no more than $c_{\min}+1$, with at least 8 walks and at most half of all walks.
2. **Backbone**: Greedily add to $B$ the words appearing in at least a fraction $\theta$ (0.9 by default) of the elite set, ordered by frequency, while skipping mutually conflicting words.
3. **Candidate pool**: Enumerate all $\binom{n}{w}$ words on the GPU and obtain the set $P$ compatible with every word in $B$.
4. **Completion**: Find $M - \lvert B \rvert$ pairwise compatible words in $P$. First search heuristically on the GPU for 3 seconds; if this fails and $\lvert P \rvert \le 2000$, run the exact clique solver MCQ [7] on a host thread.
5. **Feedback**: If MCQ proves that no solution exists, set $\theta \leftarrow 1 - (1-\theta)/2$; in other incomplete cases, restart the hotter half of each ladder from $B$.

PT provides diversity, while D-core fully solves the small region outside the consensus. The clique solver runs asynchronously, so the GPU does not need to wait.

### 3.4 Large Neighborhood Search

When $d$ is larger, any single-word move may increase the cost, making it difficult for PT and D-core to progress. In this case, LNS is used: first, the GPU lists words with at most $K$ conflicts ($K=6$, or $K=4$ when memory is insufficient); then a set of code words $R$ is selected, and a maximum clique is found among $R$ and all words whose conflict sets are contained in $R$. If the clique has size at least $\lvert R \rvert + 1$, a $k$-for-$(k+1)$ exchange is completed, increasing the code size by one word.

### 3.5 GPU Parallelization

| Task | Parallelization |
|---|---|
| PT move | One warp per walk; 32 lanes share the $O(M)$ delta computation and reduce it using `__shfl_xor_sync` |
| Tabu move | One block per walk; threads share the $2w(n-w)$ swaps, with 64-bit `atomicMin` implementing argmin and tie-breaking |
| Word enumeration | Each thread locates a segment using the combinatorial number system and then enumerates it sequentially using Gosper's hack |
| Pool heuristic | 512 walks, with the conflict count incrementally updated using a bitset conflict matrix |
| Exact clique | Run on a host thread using `std::async`, asynchronously with respect to the GPU |

## 4. Preliminary Results

**New bounds.** We have so far improved 41 entries: 25 for $d=8$, 14 for $d=10$, and 2 for $d=14$. As of 2026-11-01, all codes have passed independent verification; 28 entries exceed the values in the table, with the largest gap being $A(59,10,8) \ge 3011$ (the table value is 3000). Five entries were found within one second, suggesting that the codes in the table may not be maximal; these cases will be confirmed separately and counted separately. There have been no improvements for $d=6$.

**Pilot experiment.** Each method was run with 4 seeds for 300 seconds per run, using 2048 walks. The portfolio ran PT and D-core for 150 seconds each, with its results inferred from logs from the same runs.

| Target | PT | D-core | Portfolio | PT + D-core |
|---|---|---|---|---|
| $A(29,8,7) \ge 352$ | 4/4 | 1/4 | 4/4 | 4/4 |
| $A(33,8,7) \ge 558$ | 1/4 | 3/4 | 3/4 | 4/4 |
| $A(48,8,6) \ge 672$ | 0/4 | 3/4 | 3/4 | 4/4 |
| $A(57,10,8) \ge 2859$ | 0/4 | 3/4 | 3/4 | 4/4 |
| **Total** | **5/16** | **10/16** | **13/16** | **16/16** |

Of the 16 successes by PT + D-core, 11 were completed by the core; the other 5 had exactly the same number of moves as PT alone, indicating that D-core had no effect. Moreover, the difference between 16/16 and 13/16 is not significant (Fisher $p \approx 0.23$), and all 4 targets were entries on which these methods had previously succeeded. Therefore, this result can only be treated as a hypothesis.

## 5. Evaluation Plan

**Target sets.** The targets and analysis methods will be fixed before the experiment.

- **Set A (28 entries, known-feasible)**: From the 41 improved entries, exclude the 4 pilot targets, 5 suspected non-maximal entries, and 4 entries with $M > 3750$ that cannot be handled by tabu search, then search for $L+1$ starting from the old record code. These targets are guaranteed to be solvable, but are still biased toward entries on which this method has previously succeeded.
- **Set B (20 entries, open)**: $d=8$ and $d=10$ near-misses that we have not yet improved. A success would be a new record and can be used to test external validity.

**Baselines.** The comparison methods include the original programs by Rosin [2] and Echols [3] (using all host CPU cores and the same wall-clock time), GPU seeded tabu, PT, D-core, and a portfolio allocating half the time to PT and half to D-core.

**Metrics.** The primary metric is the success rate within 300 seconds. The primary test compares PT + D-core with the portfolio using a paired Wilcoxon signed-rank test at the target level, avoiding treating multiple runs on the same target as independent samples. The secondary metric is time-to-target, with failed runs treated as censored.

**Scalability.** The current GPU is approximately 400 to 570 times faster than a single CPU core, but this is not a fair comparison. We will implement an OpenMP baseline, compare moves per second, and test the effect of 512 to 4096 walks on the success rate. The previous observations of 1/4 to 3/4 were based on only 4 runs per group and are insufficient for a conclusion. We will also conduct ablation experiments that separately remove reseeding and the GPU pool heuristic to assess each component's contribution.

**Correctness.** Every code must pass the built-in checks and an independent Python verifier. Kernels will be checked for data races using `compute-sanitizer --tool racecheck`, and Steiner systems with known optimal values (such as $A(12,4,6)=132$) will be used as sanity checks.

**Resources.** The experiments will run exclusively on an RTX 4090. The GPU experiment budget is approximately 93 GPU-hours; within a quota of 24 GPU-hours per day, one card will require approximately 4 days.

## 6. Schedule and Risks

| Week | Work |
|---|---|
| 1 | Submit the second batch of bounds; confirm non-maximal entries; fix the targets; get the baseline programs running |
| 2 | Run Set A and Set B; implement the OpenMP baseline |
| 3 | Run the scalability and ablation experiments; conduct statistical analysis |
| 4 | Complete the paper; release the programs and codes |

The main risk is that PT + D-core will not significantly outperform the portfolio. If this happens, the paper will instead argue for complementarity among the methods and analyze the target characteristics for which PT, D-core, and LNS are each suitable. Another risk is that the table may be updated rapidly, so the existing results will be submitted in the first week.

## References

[1] A. E. Brouwer, *Bounds for binary constant weight codes*. https://aeb.win.tue.nl/codes/Andw.html

[2] C. D. Rosin, "Automated Discovery of Improved Constant Weight Binary Codes," arXiv:2603.00174, 2026.

[3] W. Echols, "New lower bounds for constant-weight codes via seeded bit-swap tabu search," arXiv:2608.13906, 2026.

[4] C. Lysenstøen, "New lower bounds for binary constant-weight codes: $A(23,6,10) \ge 2979$ and $A(24,6,10) \ge 4214$," arXiv:2607.19550, 2026.

[5] C. Dzoba, "New lower bounds for binary constant-weight codes from prescribed-automorphism search, and two quantum codes meeting their upper bounds," arXiv:2610.24025, 2026.

[6] E. Großmann, K. Langedal, and C. Schulz, "Concurrent Iterated Local Search for the Maximum Weight Independent Set Problem," in *Proc. 23rd International Symposium on Experimental Algorithms (SEA 2025)*, LIPIcs, vol. 338, pp. 22:1–22:18, 2025. doi:10.4230/LIPIcs.SEA.2025.22

[7] E. Tomita and T. Seki, "An Efficient Branch-and-Bound Algorithm for Finding a Maximum Clique," in *Proc. DMTCS*, 2003.
