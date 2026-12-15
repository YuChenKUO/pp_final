# Proposed paper text for the camera-ready

Written 2026-12-15 while Codex restyles `docs/paper.tex`. Merge after the restyle. Anchors name a section and
a sentence, not line numbers. The main text is full: the Conclusion ends exactly on page 10, so section 3
lists cuts that pay for the additions (about 25 lines of a column are added in total).

## 1. Writing items (no new runs)

### A2. Analytic CPU bound next to 67× / 31× (AC request)

> **Warning (12-15, after C1 was implemented).** The estimate below assumes the CPU gains 1.5–2.3× from bit
> slicing, as the GPU did. The implemented `-slice` CPU scan is 4.5–8.6× faster than the loop on four
> throughput targets (M = 62, 1,202, 4,233, 7,753; deterministic tabu, 16 walks, 8 threads on Murphy's Xeon
> Silver 4514Y, single runs on a shared host, setup included). With that gain and perfect scaling, the tabu
> ratio would be about 67 / (4.5–8.6 × 1.95) ≈ 4–8×, not 15–23×. Do not publish 15–23× as a bound. Either
> run B3 (needs the 8352V on ws3/ws6, user's OK) or measure the slice gain on one host and state the
> ratio with that caveat.

**Abstract**: after "relative to a CPU port of the same algorithms running on 72 cores", insert:

```latex
, which an equally optimized CPU port could narrow to an estimated 15--23\(\times\) and 11\(\times\)
```

**Contributions, GPU bullet**: after "relative to the corresponding CPU implementations on 72 cores", insert:

```latex
(an estimated 15--23\(\times\) and 11\(\times\) against an equally optimized CPU port)
```

**Sec. 5.2, "Same search on CPU and GPU"**: replace "Bit slicing gave the GPU kernel 1.5--2.3\(\times\); a CPU
port with it might gain a similar factor, which would narrow the throughput ratio below but not close it." with:

```latex
Our port is less optimized than the GPU kernel. If it gained the same 1.5--2.3\(\times\) from bit slicing and scaled perfectly to 72 cores, which also bounds what NUMA placement could add, the tabu ratio below would fall to 15--23\(\times\) and the PT ratio, whose kernel has no bit-sliced scan, to about 11\(\times\). This estimate assumes that the CPU gains as much from bit slicing as the GPU, which we have not measured.
```

(If B3 runs, replace the estimate with the measured ratios; see section 2.)

### A3. D-core's scope

Done in the Conclusion on 12-15. Also add to the **contributions, D-core bullet**, after "Its effect on tabu
remains uncertain.":

```latex
PT+D-core solves about as many trials as plain tabu (255 against 254).
```

### A4. Why D-core rarely helps tabu (8Pak asked for this)

**Sec. 5.3, end of the "D-core on tabu." paragraph**, insert:

```latex
Most tabu successes come too early for D-core to act. Of the 216 trials that the walks of tabu+D-core solve, 193 (89\%) are solved within 10 seconds, before the first D-core round, and D-core rounds complete only 49 of its 265 successes, against 82 of 255 for PT+D-core. Reseeding may also cost tabu: tabu+D-core reseeds after 61\% of its rounds on \((10,7)\), where it trails tabu, but after 13\% on \((10,8)\), where it leads. The two groups differ in other ways as well, so this is a hypothesis rather than a measured cause.
```

(If B4 runs, replace the last sentence with the B4 result; see section 2.)

### A5. D-core example (rDgz, AC "dense")

**Sec. 4.2, after "This produces a legal backbone even when the input snapshots have conflicts."**, insert:

```latex
For example, when PT+D-core extends \(A(29,8,7)\) from 351 to 352 words, the first round keeps 338 words and leaves \(k=14\). The exact search proves this backbone dead, since the largest clique in its pool has 13 vertices. The next four backbones are also proved dead one word short, and each proof raises \(\theta\). At \(\theta\approx0.997\) the backbone shrinks to 284 words, its pool holds 331 candidates, and the GPU pool heuristic finds the 68 missing words.
```

### A6. Scope (8Pak W1)

**Sec. 7, replace "The implementation supports \(n\le64\). The benchmark covers \(d\in\{8,10\}\)."** with:

```latex
The implementation supports \(n\le64\), because a word is one 64-bit mask; the public table lists codes with \(d\le12\) only up to \(n=64\). The benchmark covers \(d\in\{8,10\}\), where enough older codes exist to start from. Odd \(d\) reduces to even \(d\), and Appendix~\ref{app:bounds} includes improvements at \(d=6\), 12, and 14.
```

### Table 4: RTX 4090 reruns (TQNf W5/Q5)

Replace the four single-walk and reseed-only rows of Table 4 with the dedicated RTX 4090 reruns (computed from
`cw-results/ablation-ded` on 12-15):

```latex
PT   & Single walk, size-matched & 67 & 46 & 0 & 9 & 0.004 \\
Tabu & Single walk, size-matched & 64 & 55 & 1 & 5 & 0.22 \\
PT   & Reseed only               & 65 & 47 & 1 & 8 & 0.020 \\
Tabu & Reseed only               & 64 & 52 & 0 & 4 & 0.13 \\
```

Caption, append: `The single-walk and reseed-only rows were rerun on one dedicated RTX 4090.`

**Sec. 5.4, first paragraph**: replace the sentence that begins "The pairs were spread over the RTX 2080 Ti..."
with:

```latex
The original pairs were spread over six GPU models, some shared with other jobs; we reran the single-walk and reseed-only comparisons on one dedicated RTX 4090 and report those runs. The earlier runs point the same way (PT 64 against 46 and 65 against 47; tabu 66 against 54 and 64 against 53).
```

**Sec. 5.4, "Consensus." and "Completion." paragraphs**: change the numbers to the rerun (PT 67 vs. 46, 0
targets favor the single walk; tabu 64 vs. 55; reseed-only PT 65 vs. 47, tabu 64 vs. 52). "No target
favors the reseed-only variant" becomes "one target favors the reseed-only variant for PT and none for tabu".
For tabu, neither rerun comparison is significant (p = 0.22 and 0.13).

## 2. Results that depend on runs that have not finished

Fill these in when the runs finish. Until then, leave the paper as it is.

### B1 (pre-registered, `benchmarks/echols/camera_ready/B1_PLAN.md`)

**Sec. 5.6, after the sentence on the one-process portfolio on seeds 6--10**:

```latex
On the same seeds, plain tabu solves \pending{X} of 535 trials, so the portfolio solves \pending{302 - X} more (\pending{a} targets better, \pending{b} worse, Holm-adjusted \(p=\pending{}\)). This comparison was fixed in a plan committed before these runs.
```

**Sec. 5.3, "Choosing an engine."**: after the RTX 3090 reversal sentence, add:

```latex
A rerun on new seeds 6--10, planned before it started, gives \pending{...} on \((10,8)\) and \pending{...} on \((10,7)\) (reversal \(p=\pending{}\), Holm-adjusted). PT+D-core is therefore the engine to choose on \((10,8)\) and similar dense, high-weight groups, and tabu on \((10,7)\); without knowledge of the group, the portfolio is the safer choice.
```

Change the last sentence to fit the result. If the reversal does not replicate, say so and recommend the
portfolio only.

### B2 (node budget on one RTX 4090)

Replace the four node-budget rows of Table 4 and the numbers in the "Node budget." paragraph. Delete
"The two tabu comparisons also ran on different hardware: ..." and add `(rerun on one dedicated RTX 4090)`.

### B3 (bit-sliced, NUMA-placed CPU port)

**Sec. 5.2**: replace the A2 estimate with:

```latex
A CPU port with the same bit-sliced scan and NUMA placement (each thread pinned, with its walks first-touched on its own socket) reaches \pending{x}\(\times\) (tabu) and \pending{y}\(\times\) (PT) on all 72 cores, so one RTX 4090 runs \pending{}\(\times\) and \pending{}\(\times\) the steps per second of the optimized port.
```

Also update the Abstract and contributions.

### B4 (reseeding test)

**Sec. 5.3, the A4 paragraph**: replace its last sentence with:

```latex
Disabling reseeding in tabu+D-core on the 17 \((10,7)\) targets gives \pending{} against \pending{} solved trials (\pending{} targets better, \pending{} worse, \(p=\pending{}\), exploratory), \pending{so reseeding does / does not explain the loss}.
```

## 3. Cuts that pay for the additions (pick about 25 lines)

1. Sec. 5.2, "Walk count": delete the sentence on the earlier-configuration sweep ("In a sweep with an
   earlier configuration ... PT solved 7, 10, and 14.") and the following "On this sample ..." clause. Keep
   "we fixed it because it leaves memory for two paired runs". About 6 lines.
2. Sec. 5.6: delete "It also leads tabu at shorter budgets ... (60 plus 60)." and "Against tabu+D-core it is
   ahead at 60 seconds ... behind at 120 seconds." About 5 lines.
3. Sec. 5.6: shorten the held-out selection sentence to "Held-out selection over five folds picks tabu+D-core
   then PT+D-core every time (293 against 265; \(p=3\times10^{-4}\))." About 2 lines.
4. Sec. 5.2, Nsight paragraph: delete "The selected PT kernel reaches a median of 68\% SM throughput and 77\%
   achieved occupancy. The warp-per-walk kernel used below \(M=1{,}024\) reaches about 30\%, limited by 61
   registers per thread." About 3 lines.
5. Sec. 5.4, "Repair without walks": delete "On the 12 throughput targets, random repair solves 6 of 60 and LNS
   16, against 22 and 20 for the two D-core configurations." About 2 lines.
6. Sec. 4.4: delete "After a settled quick check this repeats the same search, a small redundant cost." About 1 line.
7. Sec. 2.2: merge the TurboSAT and GPU maximal-clique sentences into one ("TurboSAT [..] and GPU maximal-clique
   work [..] also split GPU exploration from CPU refinement and profile stages to locate overhead."). About 2 lines.
8. Sec. 5.3, "Time to solution": delete "Plain PT rises from 154 to 193 ... separate after that." About 3 lines.

After merging, compile and check in `paper.aux` that the Conclusion is on page 10 (add a temporary `\label`
before `\section*{Workload Distribution}` and check its page).
