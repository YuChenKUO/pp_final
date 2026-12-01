# Evaluation Metrics in Related Work

This survey was first compiled on 2026-11-27 and revised on 2026-12-01. The [experiments section of the research positioning](research_positioning.md#v-experiments) gives the current evaluation plan.

The **Source coverage** column indicates how each entry was checked. **Full text** means the evaluation section was reviewed. **Abstract** means the entry draws only on the abstract or search results, and the details need to be checked against the paper.

## Summary

| Paper | Venue | Problem | Reported metrics | Baselines | Experimental scale | Source coverage |
|---|---|---|---|---|---|---|
| Nakano et al., *Diverse Adaptive Bulk Search (DABS)* | IPDPSW 2023 | QUBO (MaxCut, QAP, QASP) on multiple GPUs, with a genetic algorithm and multiple solution pools | Time to solution (TTS, averaged over successful trials only), success rate (the fraction of ABS trials that succeed within the time limit), gap to the potentially optimal solution, TTS histograms (Figs. 5 and 7), **selection frequencies of search algorithms and genetic operations** (Table V), and **which method first found the best solution** (Table VI) | ABS, Gurobi 9.5.1 (3600 s, 256 threads), D-Wave Advantage and Hybrid, CIM, and dSB FPGA | 1,000 runs per instance on 8 A100 GPUs. Instances include K2000, G22, G39, tai20a, tho30, nug30, and QASP with r = 1, 16, and 256. | Full text |
| Yasudo, Nakano et al., *Adaptive Bulk Search (ABS)* | ICPP 2020 | QUBO with a genetic algorithm on the CPU and asynchronous local search on the GPUs | Search throughput (up to 1.24 × 10¹² solutions/s on 4 RTX 2080 Ti GPUs) and supported problem size (32,768 bits) | Details unavailable | Details unavailable | Abstract (the PDF link returned 404) |
| Almasri et al., *Parallelizing Maximal Clique Enumeration on GPUs* | PACT 2023 | Exact clique enumeration (Bron–Kerbosch) | Runtime and speedup over parallel CPU implementations (4.9× geometric mean, up to 16.7×) and prior GPU work (35.65×). Also reports **load balance** (maximum-to-average visited nodes across blocks, Fig. 3), worker-list donation counts, multi-GPU strong scaling (Fig. 4), per-stage timings (Fig. 5), heuristics for selecting optimizations (Table IV), and profiler metrics (SM, bandwidth, and SIMD utilization). | Blanuša et al. (CPU, 96 or 80 threads) and Wei et al. (GPU, Titan X, different hardware) | 12 graphs from SNAP and Network Repository. Hardware includes 4 V100 GPUs and 1 A100. **Run counts and variability are unreported.** | Full text (some figures are from the HTML abstract) |
| Alabandi, Powers, and Burtscher, *Increasing the Parallelism of Graph Coloring via Shortcutting* | PPoPP 2020 | GPU graph coloring | Available parallelism (3.4× higher on average), runtime (2.9× speedup), and number of colors (solution quality) | Best GPU coloring implementations reported in the literature | 18 graphs on a Titan V | Abstract |
| Helbecque et al., *A Chapel-Based Multi-GPU Branch-and-Bound* | Euro-Par 2024 Workshops | Branch-and-bound for permutation flowshop scheduling | Strong-scaling efficiency (63% on 8 A100 GPUs and 75% on average on AMD MI50 GPUs) | Details unavailable | Multi-GPU node | Abstract |
| Dai, Yu, Krishnamani, and Khailany, *TurboSAT* | arXiv 2511.07737, 2025 (no venue listed) | Satisfiable SAT; GPU gradient search hands partial assignments to CPU CDCL threads | Per-instance runtime split into GPU gradient time and CPU CDCL time (Table I), total and CDCL-only speedups (up to over 200×), and cumulative runtime across the benchmark set | CaDiCaL from scratch on the same node | Satisfiable 2024 SAT Competition instances, 7,200 s timeout, up to two B200 GPUs and 141 CPU threads. **No ablation of the GPU phase or overlap analysis.** | Full text (HTML; the PDF is kept in [related/](related/turbosat-2511.07737.pdf)) |
| *Parallel Self-Avoiding Walks for LABS* (sokolskew) | J. Comput. Sci. 2024 (outside the target venues and closest in problem type) | GPU-parallel walks for low-autocorrelation binary sequences (LABS) | **New best-known results** (17, Table 1), evaluation throughput (solution evaluations/s) and speedup over lssOrel (Fig. 5), throughput versus block count (Fig. 2), and **the probability of finding an optimum estimated with an exponential model** (Fig. 3) | lssOrel with one and six threads | 100 runs per sequence length with a four-day limit per run on an A100 | Full text (some details are from the HTML abstract) |

## How the Literature Informs Our Measurements

| Measurement in prior work | Corresponding measurement in this study | When to measure |
| --- | --- | --- |
| DABS target success probability, TTS, and TTS histograms | Success rate under a fixed time limit, TTS, and cumulative success curves. Keep timeouts in the denominator and report PAR-2 to capture the cost of timeouts. | Phase 1 |
| DABS first-best attribution in Table VI | For each verified extension, record its first success source: a walk, the GPU pool heuristic, or CPU clique search. | Phase 1 and the rerun |
| DABS search algorithms | Count instances solved exclusively by each method and instances solved by multiple methods. Report success rates by instance group. | Phase 1 |
| LABS best-known results | Report verified code sizes against dated historical references for the 56 improved triples. Computing a formal lower-to-upper-bound gap requires a citable upper bound. | Certificate appendix |
| ABS and LABS search throughput, and LABS sensitivity to parallelism | Measure how throughput varies with walk count within each search engine. Report PT proposals/s and tabu steps/s separately. | When making GPU scalability claims |
| TurboSAT per-instance GPU and CPU time split | For each instance, split wall time into GPU walks, D-core stages on the GPU, and time the walks wait for CPU clique search. Compare the synchronous Phase 1 pipeline with the overlapped, reduced-budget rerun. | Phase 1 logs and the rerun |
| Almasri et al. per-stage timings, load balance, and profiler metrics | Measure per-stage timings, CPU/GPU overlap, and peak GPU memory. Use per-block work imbalance or profiler metrics to investigate bottlenecks as needed. | As needed for GPU performance analysis |
| Almasri et al. and Alabandi et al. runtime and speedup, and Helbecque et al. strong-scaling efficiency | Report fixed-budget search outcomes in the first round. Use a dedicated fixed-work experiment for claims about speedup or multi-GPU strong scaling. | As needed for GPU performance analysis |

DABS runs each instance 1,000 times and uses TTS and method selection frequencies to characterize search behavior. The LABS study uses repeated runs and the number of sequence evaluations needed to hit the target to build a probability model. It also reports search throughput and best-known results. The repetition counts in both papers provide a reference. Our initial benchmark starts with five seeds per instance and method, and treats the instance as the unit of analysis for estimates across instances. [DABS experimental results](https://arxiv.org/html/2207.03069#S6) · [LABS experimental results](https://arxiv.org/html/2210.15962)

## Sources

- DABS (DOI 10.1109/IPDPSW59300.2023.00060). [arXiv](https://arxiv.org/abs/2207.03069) · [ar5iv HTML version](https://ar5iv.labs.arxiv.org/html/2207.03069)
- ABS. [Original paper, DOI 10.1145/3404397.3404423](https://doi.org/10.1145/3404397.3404423) · [DABS paper PDF](https://arxiv.org/pdf/2207.03069)
- Almasri et al. [arXiv](https://arxiv.org/abs/2212.01473) · [IEEE Xplore](https://ieeexplore.ieee.org/document/10364576)
- Alabandi et al. (DOI 10.1145/3332466.3374519). [Paper PDF](https://userweb.cs.txstate.edu/~mb92/papers/ppopp20.pdf)
- Helbecque et al. [Springer chapter](https://link.springer.com/chapter/10.1007/978-3-031-90200-0_37)
- LABS (DOI 10.1016/j.jocs.2024.102260). [arXiv](https://arxiv.org/abs/2210.15962)
