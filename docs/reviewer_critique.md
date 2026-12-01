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

---

## Sources

- [Rosin, Automated Discovery of Improved Constant Weight Binary Codes (arXiv:2603.00174)](https://arxiv.org/abs/2603.00174)
- [Echols, New lower bounds for constant-weight codes via seeded bit-swap tabu search (arXiv:2608.13906)](https://arxiv.org/pdf/2608.13906)
- [Dzoba, prescribed-automorphism search (arXiv:2610.24025)](https://arxiv.org/pdf/2610.24025)
- [Thirteen Improved Binary Constant-Weight Codes with Explicit Cyclic Orbit Certificates (arXiv:2611.24958)](https://arxiv.org/pdf/2611.24958)
- [Lysenstøen, A(23,6,10) and A(24,6,10) (arXiv:2607.19550)](https://arxiv.org/pdf/2607.19550)
- [CHILS, SEA 2025 (LIPIcs)](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.SEA.2025.22)
- [CHILS preprint (arXiv:2412.14198)](https://arxiv.org/abs/2412.14198v2)
