# Simulated Review: *Hybrid GPU–CPU Search for Extending Binary Constant-Weight Codes*

以 PPoPP reviewer 角度撰寫。審閱範圍：僅 `docs/paper.tex`（未讀程式碼），並參考網路上的近期相關文獻。撰寫日期：2026-12-01。

**Overall: Weak Reject（2/5）**
**Reviewer confidence: 中高**

> Weak Reject：傾向拒絕，但不是很堅決。目前不夠好，但有可取之處；若問題修好、rebuttal 說得通，可能改變看法。

## Summary

本文在 GPU 上同時跑 2,048 條 tabu 或 PT walk，從各 walk 最好的解抽出一個相容的 backbone，再用 GPU 列舉可以加進 backbone 的字，最後交給 CPU 做 clique completion。實驗用了 125 個已知可行的 target，每個跑 5 個 seed：PT 加上 D-core 後有幫助，tabu 加上 D-core 在 300 秒內反而變差。論文另外列出 56 個 lower bound 的改進。

## Strengths

- 問題定義清楚。zero-cost certificate 加上獨立 verifier，正確性很好檢查。
- 統計設計認真：paired bootstrap 以 target 為單位重抽，也誠實報告了負面結果。
- PT 在固定 work 下的提升（+6.9 pp，CI [3.8, 10.4]）是可信的。

---

## Major Concerns

### M1. 核心的系統貢獻（overlap）沒有被評估

Contribution 第 3 點、Algorithm 1、§4.3 和 Conclusion 都在講 overlapped pipeline，但 §5.6 自己寫「The controlled evaluation of overlap is pending」。也就是說，文中唯一屬於 PPoPP 範疇的 parallel design，目前只有動機（Table 2 的 diagnosis），沒有結果。

- 對 PPoPP 來說這幾乎是 desk-level 的問題。審稿人只能評估一個「不太有效的同步版本」加上一個「還沒做的計畫」。
- **作者需回應：** overlap 和 reduced-budget 的實驗結果。至少要有 sync/overlap × full/reduced budget 的 2×2 配對比較。

### M2. 提出的方法打不過自己的 baseline

Table 1 中最強的是**沒有加 D-core 的 plain GPU tabu**：300 秒 354/625，PAR-2 為 273.9。

- tabu+D-core 在 300 秒的成功數從 354 降到 321（−5.3 pp，CI 不含 0），代表顯著變差。
- PT+D-core 雖然進步，294 仍然低於 plain tabu 的 354。D-core 只對最弱的 engine 有效。
- 論文的 headline 其實是「hybrid 不如單純的 GPU tabu」。如果這篇的貢獻是 hybrid，就需要一個 hybrid 優於最佳 baseline 的 setting。
- **作者需回應：** 為什麼讀者應該採用 D-core？有沒有某類 target（例如很大的 M，或 d=10）是 tabu+D-core 明顯勝出的？

### M3. Diagnosis 已經指出明顯的修法，卻沒有去做

§5.3 的觀察非常強：

- 7,003 個 budget-exhausted 的 host round，**完成數是 0**。
- 37 次 host-completion 成功，round span 全部 ≤ 2.1 秒。
- PT 在失敗 trial 上，中位數有 91% 的時間卡在 D-core 裡。

由此看來，把 node budget 從 10⁷ 降到大約 10⁵–10⁶ 很可能就能拿回大部分損失，而且這只是改一個參數，不需要 overlap。審稿人會問兩件事：

1. 為什麼連這個最便宜的實驗都沒做？
2. 如果降低 budget 就足夠，overlap pipeline 還有沒有存在的必要？作者應該先證明「reduced budget + sync」仍然不夠，overlap 的動機才成立。

### M4. 實驗環境受干擾，計時結果的可信度不足

「The monitor flags interference in 2,210 of 3,125 GPU trials and classifies 545 as unknown.」也就是約 71% 的 trial 有干擾，另有 17% 狀態不明，真正乾淨的不到 12%。

- 300 秒 checkpoint、TTS 和 PAR-2 全都是 wall-clock 指標，而 tabu 變差（M2）的主要證據正是 timed 結果。
- 有 41 個 run 換到另一張卡重跑。雖然排除後的分析（−4.5 pp）方向一致，干擾本身仍無法排除。
- **作者需回應：** 在獨占 GPU 上重跑，或至少報告只用乾淨 trial 的子集分析，並說明 interference 在各 method 之間分布是否均衡。

### M5. 56 個 lower bound 無法歸功於本文方法，「比誰更好」也不清楚

- 文中自己承認：「The certificates came from a cumulative search campaign with several methods and implementation revisions.」所以這 56 個結果不能當成本方法的 evidence，卻同時出現在 abstract 和 contribution 裡。
- 比較基準是「historical / archived」table，不是投稿當下的 Brouwer table。2026 年有好幾篇工作在改進同一張表：Rosin（24 個 triple）、Echols（124 個 new constructions）、Dzoba 的 prescribed-automorphism search，以及 arXiv:2611.24958 的 cyclic orbit certificates。這 56 個裡有多少仍是**目前**的 best known？
- 很多項只有 +1。改進的大小和 triple 的難度應分開討論。
- **作者需回應：** (a) 拿最新的 table 重新比對；(b) 標出哪些 certificate 確實由本文最終版本的 pipeline 產生；(c) 提供匿名的 certificate artifact。

### M6. Baseline 和公平性

- **Echols：** 8 個 CPU worker 對上一張 RTX 4090，硬體、功耗和成本都不對等，文中也只寫了「measures the configurations under their respective hardware」。這樣無法區分提升來自 GPU 還是演算法本身。
  - 建議補上：同一份 tabu 的 multi-core CPU 版（用滿所有核心），以及 cost-normalized 或 energy-normalized 的比較。
- **缺少 consensus 的 ablation：** §5.6 自己提到「a per-snapshot comparison with a backbone from one walk would isolate the effect of consensus」，但沒有做。所以讀者無法判斷 multi-walk consensus 到底有沒有用。
- **Reseeding 和 completion 混在一起：** PT+D-core 的 294 次成功中，只有 101 次直接來自 completion，剩下的可能來自 reseeding。需要一組「只 reseed、不做 completion」的 ablation。

### M7. Kernel 評估太薄，不夠 PPoPP 的標準

- Table 3 是 **single-run**，只有兩個 M，baseline 欄位寫的是「Earlier or alternate」，定義模糊。
- 2.7 → 18.1（6.7×）沒有拆開各項 optimization 的貢獻（shared-memory near list、bit-sliced scan、block size）。
- 缺少 occupancy、memory throughput、roofline 或 Nsight 分析，也沒有隨 n、w、M 變化的 scaling。
- 沒有說明 throughput 的提升是否轉化成 success rate 的提升，這是讀者最關心的連結。

### M8. Novelty 定位與相關工作

- CHILS 的 D-Core 是解之間**有差異**的部分（排除所有解都含或都不含的頂點），本文則是取高 support 的 **intersection 當 backbone**，概念上更接近以下幾條路線，應該討論：
  - backbone-guided local search（SAT/MAX-SAT 領域）；
  - Construct, Merge, Solve & Adapt（CMSA，Blum et al.）；
  - solution merging 和 path relinking。
- 「adapt the difference-core idea」這個說法因此有誤導之嫌。
- 缺少 GPU clique 或 independent-set solver，以及 Östergård 一系列以 clique search 構造 code 的經典方法的比較或討論。

---

## Minor Concerns

1. **TTS 有 survivorship bias。** TTS 只對成功的 run 平均，所以 tabu+D-core 的 9.51 秒和 tabu 的 24.22 秒不能直接比，因為解出的是不同子集。建議改報 median，或在共同成功的子集上比較；PAR-2 比較合適。
2. **Dataset 的選擇偏差。** 125 個 target 怎麼選的？都是「已知 L+1 可行」，而且有些起始 code 已經被搜尋過（§7）。結論無法推廣到 open target，而 open target 才是實際用途。
3. **列舉的規模。** |U_w| = C(n,w)，例如 C(64,8) ≈ 4.4×10⁹。enumeration 的成本、「implementation limits」的具體數值，以及 pool 超過上限而 unresolved 的比例，都沒有報告。
4. **範圍受限。** 只能處理 n ≤ 64（64-bit mask），實驗也只有 d=8 和 d=10。
5. **超參數沒有敏感度分析。** θ=0.9、trigger 間隔 20,000、PT 溫度 0.3–3.0、restart 門檻 20,000 是怎麼選的？
6. **硬體資訊不完整。** CPU 型號、核心數、host solver 用幾個 thread，以及 Echols 跑在哪一台機器，都沒有寫。
7. **LNS baseline 描述太少。** 只有一句「removes at most six codewords」。
8. **Algorithm 1 描述的是沒有評估的版本。** 應改成描述實際評估過的 synchronous 版本，或兩者都畫出來。
9. **Venue 資訊過時。** Template 寫的是 PPoPP '26（2026 年 1 月，Sydney），但文中引用了 2026 年下半年的論文，應該改成 PPoPP '27。
10. **§7 的 A(28,10,7) 案例** 很有意思，但和主線無關，而且其實在說「backbone 本身會把搜尋困住」，削弱了方法的前提。建議要嘛發展成正式的分析，要嘛移除。

---

## Questions for Authors（rebuttal 時必須回答）

1. Overlap 和 reduced budget 的結果是什麼？僅降低 budget 能拿回多少？
2. 在什麼 setting 下，D-core 會優於 plain GPU tabu？
3. 只用無干擾的 trial，Table 1 的結論是否依然成立？
4. 56 個 bound 中，有多少在目前最新的 table 上仍然成立？有多少是由本文最終版本的 pipeline 產生的？
5. 用同一個 tabu 演算法的 multi-core CPU 版本，對比 GPU 版本的結果如何？
6. Single-walk backbone 與 reseed-only 兩組 ablation 的結果如何？

## What would change my score

如果補上 **M1（overlap 結果）**、**M3（budget sweep）**、**M4（乾淨的計時）**，並且呈現 **hybrid 在某個合理的 regime 下優於 plain tabu**，我會調到 weak accept。若做不到，我建議改投 workshop，或改成以 code construction 為主、偏 IEEE Trans. Inf. Theory 或組合數學的期刊。

## Round 2（針對目前 `paper.tex` 版本，2026-12-01）

再讀一次修訂後的 `paper.tex`（同樣未讀程式碼）。**Overall 維持 Weak Reject（2/5）。**

### 與 Round 1 對照

| Round 1 項目 | 目前狀態 |
|---|---|
| M1 overlap 未評估 | **部分處理**：已把 overlap 從 contribution、Algorithm 1、Conclusion 移除，Algorithm 1 改成描述實際評估的 synchronous 版本。代價是 PPoPP 層面的 parallel 貢獻更薄（見 R2-1）。 |
| M2 打不過 plain tabu | **未解決**：Conclusion 直接寫「plain GPU tabu solves the most trials」。 |
| M3 budget sweep | **未解決**：Limitations 只寫「motivates evaluating a reduced host budget」。 |
| M4 interference | **措辭已移除**：正文不再提 interference，改為說明 41 個 allocation failure 的替換。若干擾仍然存在，只是沒寫出來，審稿人一旦發現會更不利，應明確交代。 |
| M5 56 個 bound 的歸因與時效 | **未解決**：仍是「historical public lower bounds」，也仍是 cumulative campaign。 |
| M6 baseline、ablation | **未解決**：沒有 single-walk backbone 和 reseed-only 的 ablation。 |
| M7 kernel | **小幅改善**：Table 3 的 reference 有了定義，但仍是 single-run，也沒有 profiling。 |
| M8 novelty | **部分處理**：「adapt the difference-core idea」的說法已改為「motivates」，但仍未引用 CMSA 或 backbone-guided search。 |
| Minor 8 Algorithm 1 | **已解決**。 |
| Minor 9 venue | **未解決**：仍寫 PPoPP '26。 |
| Minor 10 §7 A(28,10,7) | **已更換**：改為 A(55,8,7) 的 cross-batch 正面案例，但仍屬 anecdotal。 |

### New Major Concerns

**R2-1. 平行系統的貢獻不足以支撐 PPoPP。**
移除 overlap 之後，剩下的 parallel 部分只有「GPU walks、GPU enumeration、同步呼叫 CPU」，加上 Table 3。Table 3 每個設定只有一次執行，沒有 Nsight 或 roofline 分析，也沒說明 walk 如何對應到 thread、warp 或 block，更沒有隨 walk 數量的 scaling。step ratio 0.14 代表 PT+D-core 只用了 plain PT 約 14% 的 step 數，在 300 秒下仍然多了 5.8 pts。這是目前最有說服力的訊號，但論文沒有接著做出 overlap 版本。

**R2-2. 「fixed work」checkpoint 偏向 D-core。**
§5.1 自己寫「Completion may add work between walk batches」。PT 最主要的正面結果（+6.9 pp）是在不計 completion 成本的 checkpoint 上量到的；換成 wall-clock 後只剩 +5.8 pp，CI 下界 0.5。建議以 wall-clock 為 primary metric，或在 fixed-work 下把 host node 數換算成等價的 walk work。

**R2-3. Clique solver 的選擇與問題型態不符。**
- 這裡要解的是 k-clique 的 **decision problem**，論文卻用 maximum-clique B&B（Tomita 2003, MCQ），等於多做了不必要的 optimization。應改用以 k 為 target 剪枝、找到就停的版本。
- 也應與現代 solver（BBMC/bitset、MCS、MoMC、LMC）比較，或改用 SAT/CP。
- 既然 §5.3 已診斷出 host clique 是瓶頸，這是成本最低、效益最高的修正。

**R2-4. Completion 的歸因與淨效果之間有落差。**
PT+D-core 有 101 次成功記為 completion 產生，但配對的淨增益只有 +36 trials（258→294）；tabu+D-core 有 56 次成功記為 completion 產生，淨效果卻是 −33。這表示 completion 主要是在替代原本也解得出來的 trial。正文應明確解釋，否則讀者會誤以為 completion 貢獻了 101 次成功。

**R2-5. GPU enumeration 和 GPU clique heuristic 是黑盒。**
「short exact check」與「GPU clique heuristic」沒有任何演算法描述。掃描 2×10¹¹ 個字需要多少時間、pool 碰到 2²⁰ 上限的比例、GPU heuristic 的成功率，也都沒有報告。對 PPoPP 而言，這些正是應該描述的 GPU 部分。

### New Minor Concerns

1. **「D-core」這個名稱沒有解釋。** 原文只寫「(D-core in the implementation)」，容易和圖論的 k-core/D-core 混淆，建議改名為 backbone completion 並統一用語。
2. **Allocation failure。** 41 次 allocation failure 的原因是什麼？是否集中在某個 method（例如 D-core 佔用較多記憶體）？若有相關性，替換會造成 bias。
3. **硬體資訊仍不完整。** CPU 型號與核心數、host solver 的 thread 數、Echols 執行的機器規格都沒有寫。
4. **Target 層級的數據可以多用。** 「plain tabu 和 PT+D-core 各解 79 個 target，各自獨占 12 個」很有意思。若能找出各自擅長的 target 特徵，可以支撐 portfolio 的論點，也能回應 M2。
5. **TTS（Minor 1）仍未修正。** Table 1 的 caption 有加註，但正文和 abstract 的比較仍容易誤讀。

### Round 2 補充問題

1. 換成 k-clique decision 版本或現代 solver 後，host 時間能下降多少？
2. 在 fixed-work 下把 completion 的成本計入之後，PT 的提升還剩多少？
3. 被記為 completion 產生的 101 次成功中，有幾次在 plain PT 的配對 trial 也成功了？
4. Plain tabu 和 PT+D-core 各自獨占的 12 個 target 有什麼共同特徵（n、d、w、M、L 與上界的差距）？

### 預期 rebuttal 的強弱

| 質疑 | 可行回應 | 強度 |
|---|---|---|
| M2 不如 plain tabu | 主張 D-core 讓較弱的 PT 有顯著提升，並改用 portfolio 定位（兩者各自獨占 12 個 target） | 有 target 特徵分析時為**中**，否則**弱** |
| M1/R2-1 沒有 overlap | 只能補實驗 | 有數據就**強** |
| M3/R2-3 budget 與 solver | 補 budget sweep 與 k-clique decision 版本 | 實驗便宜，**強** |
| R2-2 fixed-work | 改以 wall-clock 為主，把 fixed-work 降為次要指標 | 中 |
| M5 bound 時效 | 對照最新的表格，並依方法拆分 56 個改進的來源 | 必須補 |
| M8 novelty | 引用 CMSA，並說明 GPU 規模的 backbone 抽取與列舉 | 中 |
| M6 Echols 硬體 | 補 multi-core CPU 版本或 cost-normalized 的比較 | 中 |

### 投稿建議

若要投 PPoPP '27 或後續的平行計算會議，最少要補三項：overlap 結果、budget/solver sweep，以及 kernel profiling 加上 scaling。補不了的話，建議改投 *Journal of Heuristics*、*Experimental Mathematics*，或 IPDPS/SC 的 workshop。

---

## Sources

- [Rosin, Automated Discovery of Improved Constant Weight Binary Codes (arXiv:2603.00174)](https://arxiv.org/abs/2603.00174)
- [Echols, New lower bounds for constant-weight codes via seeded bit-swap tabu search (arXiv:2608.13906)](https://arxiv.org/pdf/2608.13906)
- [Dzoba, prescribed-automorphism search (arXiv:2610.24025)](https://arxiv.org/pdf/2610.24025)
- [Thirteen Improved Binary Constant-Weight Codes with Explicit Cyclic Orbit Certificates (arXiv:2611.24958)](https://arxiv.org/pdf/2611.24958)
- [Lysenstøen, A(23,6,10) and A(24,6,10) (arXiv:2607.19550)](https://arxiv.org/pdf/2607.19550)
- [CHILS, SEA 2025 (LIPIcs)](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.SEA.2025.22)
- [CHILS preprint (arXiv:2412.14198)](https://arxiv.org/abs/2412.14198v2)
- [CMSA: Blum et al., Construct, Merge, Solve & Adapt, Computers & Operations Research 2016](https://doi.org/10.1016/j.cor.2015.10.014)
- [PPoPP 2026 CFP](https://www.sigplan.org/announce/2025-07-17-ppopp-2026/)
- [PPoPP 2027 papers track](https://ppopp27.sigplan.org/track/PPoPP-2027-papers)
