# 相近論文的量測項目整理

整理日期：2026-11-27。這份筆記不納入 git，已加到 `.git/info/exclude`。
「可信度」欄說明細節的出處：**全文**表示讀過評估章節；**摘要**表示只看過摘要或搜尋結果，細節需要再核對原文。

## 總表

| 論文 | 會議 | 問題類型 | 量了什麼 | Baseline | 實驗規模 | 可信度 |
|---|---|---|---|---|---|---|
| Nakano et al., *Diverse Adaptive Bulk Search (DABS)* | IPDPSW 2023 | QUBO（MaxCut、QAP、QASP），多 GPU、GA 加上多個 solution pool | TTS（只對成功的 trial 平均）、成功率（ABS 在時限內的成功比例）、和 potentially optimal 的 gap、TTS 直方圖（Fig. 5、7）、**各搜尋演算法和遺傳操作被選用的比例**（Table V）、**第一個找到最佳解的是哪個方法**（Table VI） | ABS、Gurobi 9.5.1（3600 s，256 threads）、D-Wave Advantage／Hybrid、CIM、dSB FPGA | 每個 instance 跑 1000 次；8×A100；K2000、G22、G39、tai20a、tho30、nug30、QASP r=1/16/256 | 全文 |
| Yasudo, Nakano et al., *Adaptive Bulk Search (ABS)* | ICPP 2020 | QUBO，CPU 跑 GA，GPU 非同步跑 local search | 搜尋速率（4×RTX 2080 Ti 上最高 1.24×10¹² solutions/s）、可處理的問題大小（32768 bits） | 未讀到 | 未讀到 | 摘要（PDF 連結 404） |
| Almasri et al., *Parallelizing Maximal Clique Enumeration on GPUs* | PACT 2023 | 精確 clique 列舉（Bron–Kerbosch） | Runtime 和 speedup（vs. 平行 CPU：geomean 4.9×，最高 16.7×）、vs. 先前 GPU 工作（35.65×）、**load balance**（block 間 max/avg 走訪節點數，Fig. 3）、worker-list donation 次數、多 GPU strong scaling（Fig. 4）、各階段時間拆解（Fig. 5）、最佳化選擇的 heuristic（Table IV）、profiler 指標（SM、bandwidth、SIMD utilization） | Blanuša et al.（CPU，96／80 threads）、Wei et al.（GPU，Titan X，非同硬體） | 12 張 SNAP／Network Repository 圖；4×V100、1×A100；**沒有報重複次數或變異** | 全文（部分數值來自 HTML 版摘要） |
| Alabandi, Powers, Burtscher, *Increasing the Parallelism of Graph Coloring via Shortcutting* | PPoPP 2020 | GPU graph coloring | 可平行度（平均多 3.4×）、runtime（快 2.9×）、顏色數（解的品質） | 文獻中最好的 GPU coloring 程式 | 18 張圖；Titan V | 摘要 |
| Helbecque et al., *A Chapel-Based Multi-GPU Branch-and-Bound* | Euro-Par 2024 Workshops | Permutation flowshop B&B | Strong scaling efficiency（8×A100 上 63%，AMD MI50 平均 75%） | 未讀到 | 多 GPU 節點 | 摘要 |
| *Parallel Self-Avoiding Walks for LABS*（sokolskew） | J. Comput. Sci. 2024（不在目標會議，但問題最像） | LABS（二元序列）的 GPU 平行 walks | **新的 best-known 結果**（17 個，Table 1）、評估速率（solution evaluations/s）和 speedup（vs. lssOrel，Fig. 5）、速率對 block 數的曲線（Fig. 2）、**用指數分布模型估計 P(找到最優)**（Fig. 3） | lssOrel（單執行緒和 6 執行緒） | 每個長度跑 100 次，每次上限 4 天；A100 | 全文（部分來自 HTML 版摘要） |

## 共通點

1. **搜尋類的論文都量 TTS 和成功率。** DABS 每個 instance 跑 1000 次，LABS 跑 100 次。我們目前每個 target 只跑 5 個 seeds，相比之下偏少。
2. **系統類的論文（PACT、PPoPP）量的是吞吐量、speedup、load balance 和 profiler 指標**，不太在意解的品質分布。
3. **跟 exact solver 或商用 solver 比**：DABS 把 Gurobi 加進比較，報告的是 gap。
4. **機制分析**：DABS 的 Table V、VI 統計「哪個元件被用最多」和「哪個元件第一個找到解」。這跟我們想做的 D-core 機制分析很像，例如 backbone 大小、pool 大小、補完成功是在哪個階段發生。
5. **多 GPU 或資源 scaling**：Almasri 做多 GPU，LABS 做 block 數 sweep。對應到我們這邊就是 walks 數量的 sweep。

## 對我們的建議（對照論文第 4 節）

| 我們已有的 | 建議補上 | 參考 |
|---|---|---|
| 每個 target 的成功率、TTS、PAR-2 | TTS 或成功時間的分布圖，加上 ECDF | DABS Fig. 5、7 |
| 5 個 seeds | 規模小的 target 增加重複次數；或改報 success probability 的信賴區間 | DABS（1000 次）、LABS（100 次） |
| 記錄 backbone 和 pool 大小 | 「成功的補完來自哪個來源」的比例表（GPU heuristic、host clique、一般搜尋） | DABS Table VI |
| `walks_sweep.sh` | 吞吐量對 walks 數量的曲線，以及成功率對 walks 數量的曲線 | LABS Fig. 2、Almasri Fig. 4 |
| warp 和 block kernel 兩種版本 | 各階段時間拆解，加上 SM 和 bandwidth 使用率 | Almasri Fig. 5 與 profiling |
| Echols、CPU port | 可以考慮加一個 exact 或 SAT／ILP solver 當參考上界 | DABS（Gurobi） |

## 來源

- DABS：<https://arxiv.org/abs/2207.03069>（ar5iv HTML 版：<https://ar5iv.labs.arxiv.org/html/2207.03069>），DOI 10.1109/IPDPSW59300.2023.00060
- ABS：DOI 10.1145/3404397.3404423；<https://www.hiroshima-u.ac.jp/system/files/147995/20200817_pr01.pdf>
- Almasri et al.：<https://arxiv.org/abs/2212.01473>、<https://ieeexplore.ieee.org/document/10364576>
- Alabandi et al.：<https://userweb.cs.txstate.edu/~mb92/papers/ppopp20.pdf>，DOI 10.1145/3332466.3374519
- Helbecque et al.：<https://link.springer.com/chapter/10.1007/978-3-031-90200-0_37>
- LABS：<https://arxiv.org/abs/2210.15962>，DOI 10.1016/j.jocs.2024.102260
