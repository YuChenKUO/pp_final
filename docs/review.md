Reviewer y25N
Strengths:

Improved lower bounds. 56 public lower bounds are raised by up to 127 words.
new algorithm (D-core), not only parallelization
Weaknesses:

The authors are not specific about the versions of the solver that lead to improved lower bounds. They do not show that the final method can do so.

D-core+tabu is not confirmed to outperform tabu, which seems to be the strongest baseline. The paper concludes, "Neither confirmatory test for tabu succeeds, so D-core has no confirmed effect on tabu".

Rating: 7: Good paper, accept
Confidence: 3: The reviewer is fairly confident that the evaluation is correct

-----
Reviewer 8Pak
Useful new records and big speedups, but narrow in scope
Summary: This paper uses a GPU to search for bigger binary constant-weight codes by running 2048 searches in parallel. It also adds a D-core step that keeps the words most good searches agree on and fills in the rest. The paper reports new records for 56 entries in a public table and large speedups over a CPU.

Strengths:

Clear real-world result: 56 new verified records
Large GPU speedups compared to CPU
Clearly explains the three GPU challenges and how each one is solved
Weaknesses:

Limited scope: only
 and
 are tested
D-core helps parallel tempering, but its effect on tabu search is not confirmed
Experiments use many different GPUs, so the numbers are hard to compare
Questions for the authors:

Do you have evidence for why D-core does not clearly help tabu search, for example whether frequent reseeding is the cause?
Can the final configuration evaluated in Section 5 reproduce the 56 improved bounds?
Rating: 6: Marginally above acceptance threshold
Confidence: 3: The reviewer is fairly confident that the evaluation is correct
----
Reviewer rDgz
Well-written paper with no major concerns.
Summary: This paper studies how to find larger binary constant-weight codes by starting from known codes. The authors run 2,048 search trajectories on a GPU and use a method called D-core to find codewords that many of the best trajectories agree on. They then use the GPU to generate compatible candidates and try to complete the code.

Strengths: 1.The paper is well written and organized. It explains the GPU implementation and the D-core method clearly and discusses the limitations of the experiments. 2.The GPU implementation combines parallel local search with suitable method. 3.The claims are supported by sufficient data.

Weaknesses: Some technical details are a little difficult to follow.

Questions for the authors: Could you provide a small example of how D-core selects the words to keep and finds the remaining words?

Rating: 9: Top 15% of accepted papers, strong accept
Confidence: 3: The reviewer is fairly confident that the evaluation is correct
----
Reviewer D5Ez
With great novelty and solid results
Summary: To the authors’ knowledge, this is the first GPU-Parallel local search for binary constant-weight codes. They implemented both tabu search and parallel tempering. The D-core fixes a mutually compatible subset of words shared by the best walks and enumerates candidate words compatible with that backbone on the GPU. This paper improved lower bounds that raises 56 public lower bounds by up to 127 words.

Strengths: This paper provides novelty since they claimed it is the first GPU-parallel local search for binary constant-weight codes. The results look pretty good. The experiments are quite thorough and they conducted ablation studies.

Weaknesses: As mentioned in chapter 7, open targets may behave differently.

Questions for the authors: None.

Rating: 7: Good paper, accept
Confidence: 2: The reviewer is willing to defend the evaluation, but it is quite likely that the reviewer did not understand central parts of the paper
----
Reviewer TQNf
The paper is carefully executed with verified improvements to 56 public bounds. However, the controlled evaluation does not cover the headline bounds and D-core only helps the weaker engine. Clarifying how the bounds were obtained and providing an equally optimized CPU baseline may change my assessment.
Summary:
The paper deals with lower bounds on A(n,d,w), the maximum size of a binary constant-weight code. Given a legal code of size L, it searches for a code of size M = L+1 within a fixed time budget, allowing the original words to be replaced. The problem formulation is equivalent to finding an M-clique in an implicit compatibility graph. The parallelization approach involves (1) small and sequentially dependent steps, (2) shared-memory capacity, (3) one move per block per step, and (4) the proposed D-core method. The main result contains 1. the improvement of the public lower bounds for 56 parameter triples, 2. on 12 targets, an RTX 4090 achieves median throughputs of 67× (tabu) and 31× (PT) relative to a 72-core CPU port, and 3. D-core raises PT success from 36% to 48% in paired 300-second trials on 107 targets with independent feasibility evidence.

Strengths:

56 improved lower bounds, each checked by an independent verifier for word count, uniqueness, length, weight and all pairwise distances
Methods of C1 to C3 have matching design choices. The bit-sliced Δcost formula is correct under the condition that d is even and near lists is restricted to distance <= d
Packing cost, random tie-break and move index into one 64-bit key and replacing a reduction tree with a single atomicMin is a neat design.
Each optimization result is traceable, and the correctness of the output is checked. The tables are clearly presented and easy to check the results against the text.
The author reports honestly the negative results and limitations: the effect on tabu remains uncertain and neither confirmatory test for tabu succeeds.
Weaknesses:

The result (56 new bounds) is outside the controlled evaluation. The result comes from several versions and settings, and the author does not attribute it to any engine or D-core. The paper also does not explain how one-word extensions produced gains such as +127 words for A(46, 8, 8). The author should describe how these results were obtained and the compute used, and evaluate the final system on open targets under a fixed budget.
D-core mainly helps the weaker engine. PT + D-core (255) only matches plain tabu (254), and D-core's overall effect on tabu is not significant. The author should state this clearly and analyze why tabu benefits less. The author could test whether a larger node budget helps tabu + D-core.
The CPU version of baseline is not optimized as much as GPU version. It does not use bit-slicing, and its parallel efficiency at 72 cores is only 51%/36%, with no NUMA pinning. This may overstate the GPU's advantage. The authors should compare against an equally optimized CPU implementation with bit-slicing and NUMA pinning.
The measured bottlenecks are unaddressed. More than half of scheduler cycles have no eligible warp, and barriers cause 66% of stalls at M = 62. At small M, 128 threads are 1.4–1.5× faster than the selected setting, but the authors keep a single block size. Running several walks per block at small M, or using a persistent kernel, could reduce this overhead.
The ablations ran on six GPU models, some shared with other jobs, and the full configuration alone varies as much as most effects. The results also differ between setups: PT+D-core solves 33/85 on (10,7) on a dedicated RTX 4090 but 25/85 in the main RTX 3090 runs. The authors should rerun the ablations on a single dedicated GPU model.
Questions for the authors:

How did you get the 56 improved bounds in practice, for example, how many extension runs and how much GPU time needed for A(46,8,8)?
Since PT+D-core solves almost the same number of trials as plain tabu does. In what situation would you recommend PT+D-core over plain tabu?
How would the 67×/31× speedups change against a CPU port with bit-slicing and NUMA pinning?
Given that barriers cause 66% of stalls at M = 62, did you try running several walks per block at small M?
Are the ablation results stable when rerun on a single dedicated GPU model?
Rating: 4: Ok but not good enough - rejection
Confidence: 3: The reviewer is fairly confident that the evaluation is correct
