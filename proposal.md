# GPU-Parallel Consensus Search for Binary Constant-Weight Codes

## Abstract

Binary constant-weight code 的最大 size $A(n,d,w)$ 是 coding theory 的經典組合問題，其 lower bound 多半依賴 heuristic search 改進。本文提出一個 GPU-parallel 的搜尋方法：以 parallel tempering（PT）同時執行數千條 walk，再從其中的 elite solution 萃取 consensus，固定為 backbone，最後對剩餘子問題做 exact completion（difference core，D-core）。目前我們已改進 Brouwer's table 上 41 格的 lower bound，其中 32 格已被收錄。在 pilot experiment 中，PT + D-core 達到 16/16 的 success rate，PT 與 D-core 單獨執行則為 5/16 與 10/16；但這項差距尚不足以證明兩者有 synergy。本計畫將以預先固定的 target set、原作者程式與 portfolio baseline 進行正式評估。

## 1. Introduction

一個 binary constant-weight code 是一組長度為 $n$、Hamming weight 皆為 $w$ 的 binary word，且任兩個 word 的 Hamming distance 至少為 $d$。$A(n,d,w)$ 表示此類 code 的最大 size。大多數參數下的精確值仍未知，最佳已知上下界由 Brouwer's table [1] 維護。構造出一個 size 為 $L+1$ 的合法 code，即可證明 $A(n,d,w) \ge L+1$，而且任何人都能獨立驗證。

此問題等價於 compatibility graph 上的 maximum clique：vertex 為所有 weight-$w$ word，distance 至少為 $d$ 的 word 之間連邊。Vertex 數為 $\binom{n}{w}$，例如 $\binom{60}{8} \approx 2.6 \times 10^9$，無法明確建圖。近期的 seeded tabu search [2, 3] 證明從 record code 出發很有效，但搜尋常停在 cost 1：我們的實作在 24 個此類 target 上每格執行 15 分鐘，只成功 1 格。

此問題適合平行化，原因不只是 throughput。Move evaluation 是大量規則的 XOR 與 popcount，而 walk 之間彼此獨立；更重要的是，consensus 與 temperature ladder 都需要許多 walk 同時存在，平行度因此直接決定演算法能取得的資訊。

本文的預期貢獻為：

1. 一個結合 tabu、PT、D-core 與 LNS 的 GPU-based constant-weight code search。
2. 一個不需明確建圖的 cross-walk D-core，以 GPU enumeration 動態產生子問題。
3. 一項預先固定 target 的實驗，檢驗 PT + D-core 是否優於互不合作的 portfolio。
4. 新的 lower bound，並公開所有 code 與驗證程式。

## 2. Related Work

Rosin [2] 以 bit-swap tabu search 與 randomized greedy 改進 24 格 bound，使用 16-core CPU，每個 instance 執行約 2 到 48 小時。Echols [3] 改從 record code 與 neighboring code 做 seeding，再改進 124 格，但未比較不同方法的 success rate。

另一類工作利用結構縮小問題。Lysenstøen [4] 固定一半座標上的 code，再以 CHILS [6] 在 compatible pool 上求解 maximum weight independent set；Dzoba [5] 則在 prescribed automorphism group 的 orbit graph 上求解。

本文的 consensus 概念來自 CHILS [6] 的 D-core，也就是只在多個 solution 意見不一致的區域搜尋。差別在於 CHILS 在明確的 graph 上運作，而本問題的 graph 大到無法建立。就我們目前的文獻搜尋，尚未發現將 GPU PT 與 cross-walk consensus 用於此問題的公開工作。

## 3. Method

### 3.1 Search Formulation

固定 target size $M = L+1$，令候選 code $C$ 含 $M$ 個 word，並允許暫時違反 distance constraint：

$$
\mathrm{cost}(C) = \sum_{\{x,y\} \subseteq C} \frac{\max\bigl(0,\ d - d_H(x,y)\bigr)}{2}
$$

當 $\mathrm{cost}(C) = 0$ 時，$C$ 即為合法 code。一次 move 從有 conflict 的 word 中選一個，交換其一個 1-bit 與一個 0-bit，因此 weight 不變。每條 walk 從 record code 出發，再補上 minimal-deficit word 直到 size 為 $M$ [3]。

### 3.2 Parallel Tempering

每 32 條 walk 組成一條 ladder，temperature 從 $T_{\min}=0.3$ 到 $T_{\max}=3.0$ 呈等比排列，每條 walk 以 Metropolis rule 接受 move。每 2000 步，相鄰 temperature 以下列機率交換：

$$
P_{\mathrm{swap}} = \min\left(1,\ \exp\left[\left(\frac{1}{T_k} - \frac{1}{T_{k+1}}\right)\left(E_k - E_{k+1}\right)\right]\right)
$$

實作上只交換 temperature label，不複製 code，因此每次交換的成本為 $O(1)$。

### 3.3 Difference Core

每隔固定時間（預設 10 秒），host 對所有 walk 的歷史最佳 code 執行下列步驟：

1. **Elite selection**：選出 cost 不超過 $c_{\min}+1$ 的 walk，數量至少 8 條、至多為全部的一半。
2. **Backbone**：將出現在至少 $\theta$（預設 0.9）比例 elite 中的 word，依頻率 greedy 加入 $B$，並略過彼此衝突者。
3. **Candidate pool**：以 GPU enumerate 全部 $\binom{n}{w}$ 個 word，得到與 $B$ 全部相容的集合 $P$。
4. **Completion**：在 $P$ 中尋找 $M - \lvert B \rvert$ 個 pairwise compatible word。先以 GPU heuristic 搜尋 3 秒；失敗且 $\lvert P \rvert \le 2000$ 時，再於 host thread 上執行 exact clique solver MCQ [7]。
5. **Feedback**：若 MCQ 證明無解，令 $\theta \leftarrow 1 - (1-\theta)/2$；其他未完成的情況下，每條 ladder 中較熱的一半從 $B$ 重新開始。

PT 提供 diversity，D-core 負責將 consensus 外的小區域解到底。Clique solver 以非同步方式執行，GPU 不必等待。

### 3.4 Large Neighborhood Search

當 $d$ 較大時，任何單字 move 都可能使 cost 上升，PT 與 D-core 因而難以前進。此時改用 LNS：先以 GPU 列出 conflict 數不超過 $K$ 的 word（$K=6$，記憶體不足時為 $K=4$），再選出一組 code word $R$，並對 $R$ 與所有 conflict set 包含於 $R$ 的 word 求 maximum clique。若 clique size 至少為 $\lvert R \rvert + 1$，就完成一次 $k$-for-$(k+1)$ exchange，使 code 增加一個 word。

### 3.5 GPU Parallelization

| 工作 | 平行方式 |
|---|---|
| PT move | 一個 warp 一條 walk，32 個 lane 分攤 $O(M)$ 的 delta，並以 `__shfl_xor_sync` 加總 |
| Tabu move | 一個 block 一條 walk，thread 分攤 $2w(n-w)$ 個 swap，以 64-bit `atomicMin` 完成 argmin 與 tie-break |
| Word enumeration | 每個 thread 以 combinatorial number system 定位區段，再以 Gosper's hack 依序列舉 |
| Pool heuristic | 512 條 walk，以 bitset conflict matrix 增量更新 conflict count |
| Exact clique | 以 `std::async` 在 host thread 上執行，與 GPU 非同步 |

## 4. Preliminary Results

**New bounds。** 我們目前共改進 41 格：$d=8$ 有 25 格，$d=10$ 有 14 格，$d=14$ 有 2 格。截至 2026-11-01，所有 code 皆通過獨立驗證，其中 28 格比 table 上的值更大，最大差距為 $A(59,10,8) \ge 3011$（table 為 3000）。有 5 格在 1 秒內找到，推測 table 上的 code 並非 maximal，將另行確認並分開計算。$d=6$ 則尚無任何改進。

**Pilot experiment。** 每種方法執行 4 個 seed，每次 300 秒，使用 2048 條 walk。Portfolio 為 PT 與 D-core 各執行 150 秒，由同組 log 推算。

| Target | PT | D-core | Portfolio | PT + D-core |
|---|---|---|---|---|
| $A(29,8,7) \ge 352$ | 4/4 | 1/4 | 4/4 | 4/4 |
| $A(33,8,7) \ge 558$ | 1/4 | 3/4 | 3/4 | 4/4 |
| $A(48,8,6) \ge 672$ | 0/4 | 3/4 | 3/4 | 4/4 |
| $A(57,10,8) \ge 2859$ | 0/4 | 3/4 | 3/4 | 4/4 |
| **Total** | **5/16** | **10/16** | **13/16** | **16/16** |

PT + D-core 的 16 次成功中，有 11 次由 core 補完；另外 5 次與 PT 單獨執行的 move 數完全相同，代表 D-core 沒有發揮作用。此外，16/16 與 13/16 的差異並不顯著（Fisher $p \approx 0.23$），且 4 個 target 都是這些方法先前成功過的格子。因此，這項結果只能作為 hypothesis。

## 5. Evaluation Plan

**Target sets。** Target 與分析方法在實驗前固定。

- **Set A（28 格，known-feasible）**：從已改進的 41 格中，排除 4 個 pilot target、5 個疑似 non-maximal 的格子，以及 4 個 tabu 無法執行的 $M > 3750$ 格子，再從舊 record code 搜尋 $L+1$。這些 target 保證有解，但仍偏向本方法曾成功的格子。
- **Set B（20 格，open）**：尚未被我們改進的 $d=8$ 與 $d=10$ near-miss。成功即為新紀錄，可用來檢驗 external validity。

**Baselines。** 比較對象包括 Rosin [2] 與 Echols [3] 的原始程式（使用 host 全部 CPU core，wall-clock 相同）、GPU seeded tabu、PT、D-core，以及 PT 與 D-core 各半的 portfolio。

**Metrics。** 主要指標是 300 秒內的 success rate。主要檢定為 PT + D-core 對 portfolio，以 target 為單位做 paired Wilcoxon signed-rank test，避免把同一 target 的多次 run 視為獨立樣本。次要指標為 time-to-target，失敗的 run 視為 censored。

**Scalability。** 目前 GPU 約為 CPU 單核的 400 到 570 倍，但這不是公平比較。我們將實作 OpenMP baseline，比較 moves/s，並測試 512 到 4096 條 walk 對 success rate 的影響。先前 1/4 到 3/4 的觀察每組只有 4 次 run，尚不足以下結論。另以 ablation 實驗分別移除 reseed 與 GPU pool heuristic，檢驗各元件的貢獻。

**Correctness。** 每份 code 都須通過程式內建檢查與獨立的 Python verifier。Kernel 以 `compute-sanitizer --tool racecheck` 檢查 data race，並以已知最佳值的 Steiner system（如 $A(12,4,6)=132$）作為 sanity check。

**Resources。** 實驗使用 RTX 4090 獨佔執行。GPU 實驗的預算上限約為 93 GPU-hours，在每日 24 GPU-hours 的額度內，單卡約需 4 天。

## 6. Schedule and Risks

| 週次 | 工作 |
|---|---|
| 1 | 投稿第二批 bound；確認 non-maximal 格子；固定 target；跑通 baseline 程式 |
| 2 | 執行 Set A 與 Set B；實作 OpenMP baseline |
| 3 | 執行 scalability 與 ablation 實驗；進行統計分析 |
| 4 | 完成論文，公開程式與 code |

主要風險是 PT + D-core 未明顯優於 portfolio。若發生這種情況，論文將改為主張方法之間的互補性，並分析 PT、D-core 與 LNS 各自適用的 target 特性。另一項風險是 table 更新快速，因此第一週會先投稿現有結果。

## References

[1] A. E. Brouwer, *Bounds for binary constant weight codes*. https://aeb.win.tue.nl/codes/Andw.html

[2] C. D. Rosin, "Automated Discovery of Improved Constant Weight Binary Codes," arXiv:2603.00174, 2026.

[3] W. Echols, "New lower bounds for constant-weight codes via seeded bit-swap tabu search," arXiv:2608.13906, 2026.

[4] C. Lysenstøen, "New lower bounds for binary constant-weight codes: $A(23,6,10) \ge 2979$ and $A(24,6,10) \ge 4214$," arXiv:2607.19550, 2026.

[5] C. Dzoba, "New lower bounds for binary constant-weight codes from prescribed-automorphism search, and two quantum codes meeting their upper bounds," arXiv:2610.24025, 2026.

[6] E. Großmann, K. Langedal, and C. Schulz, "Concurrent Iterated Local Search for the Maximum Weight Independent Set Problem," in *Proc. SEA*, 2025.

[7] E. Tomita and T. Seki, "An Efficient Branch-and-Bound Algorithm for Finding a Maximum Clique," in *Proc. DMTCS*, 2003.
