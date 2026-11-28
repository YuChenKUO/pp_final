# 相近論文的量測項目整理

初版整理日期為 2026-11-27。目前的量測順序見 [第一輪 Benchmark](research_positioning.md#第一輪-benchmark)。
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

## 文獻指標與本研究量測的對照

| 文獻量測 | 本研究對應指標 | 量測順序 |
| --- | --- | --- |
| DABS 的 target success probability、TTS 和 TTS histogram | 固定時限的 success rate、TTS 和 cumulative success curve。Timeout 保留在分母，PAR-2 則補充呈現超時的成本 | Phase 1 |
| DABS Table V 的使用頻率和 Table VI 的 first-best attribution | 分開記方法被選中的次數、分到的時間和 verified wins。單次延伸另記 first success source，跨批次 completion 另記來源方法和最後找到新解的方法 | Phases 1–3 |
| DABS 的多種 search algorithms 和跨 pool 的 Xrossover | 各方法獨自解出與重疊解出的題數、按題型的 success rate，以及同樣預算下 multi-method vs. single-method pools 的 completion success rate 和 completion time | Phases 1–2 的研究對照 |
| DABS 的 objective quality 與 gap，以及 LABS 的 best-known results | 改善題數、總 lower-bound gain、每 GPU hour 的 gain、verified code size 與 dated reference。正式的上下界差距需要另有可引用的 upper bound | Phases 2–3 |
| ABS 和 LABS 的 search throughput，LABS 的 parallelism sensitivity | 在同一 search engine 內量 throughput 和 walk count 的關係。PT proposals/s 和 tabu steps/s 分別報告 | GPU scalability 有主張時補量 |
| Almasri et al. 的 stage timing、load balance 和 profiler metrics | 量 stage timing、CPU/GPU overlap、peak GPU memory，視瓶頸再看 per-block work imbalance 或 profiler metrics | GPU 效能分析有需要時補量 |
| Almasri et al.、Alabandi et al. 的 runtime 和 speedup，以及 Helbecque et al. 的 strong-scaling efficiency | 首輪報固定預算下的搜尋結果。若要主張 speedup 或 multi-GPU strong scaling，另設對應的 fixed-work experiment | GPU 效能分析有需要時補量 |

DABS 對每個 instance 執行 1,000 次，透過 TTS 和各方法的使用頻率描述 search behavior。LABS 用重複執行和達標所需的 sequence evaluations 建立 probability model，並報 search throughput 和 best-known results。兩篇的重複次數提供參考。本研究首輪以每題每方法 5 seeds 起步，跨題估計以 instance 為單位。 [DABS Experimental Results](https://arxiv.org/html/2207.03069#S6) · [LABS Experimental Results](https://arxiv.org/html/2210.15962)

## 來源

- DABS：<https://arxiv.org/abs/2207.03069>（ar5iv HTML 版：<https://ar5iv.labs.arxiv.org/html/2207.03069>），DOI 10.1109/IPDPSW59300.2023.00060
- ABS：[原論文 DOI 10.1145/3404397.3404423](https://doi.org/10.1145/3404397.3404423)；[DABS 論文 PDF](https://arxiv.org/pdf/2207.03069)
- Almasri et al.：<https://arxiv.org/abs/2212.01473>、<https://ieeexplore.ieee.org/document/10364576>
- Alabandi et al.：<https://userweb.cs.txstate.edu/~mb92/papers/ppopp20.pdf>，DOI 10.1145/3332466.3374519
- Helbecque et al.：<https://link.springer.com/chapter/10.1007/978-3-031-90200-0_37>
- LABS：<https://arxiv.org/abs/2210.15962>，DOI 10.1016/j.jocs.2024.102260
