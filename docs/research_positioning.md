# Binary Constant-Weight Code Search 的論文定位與貢獻

## 論文定位

我們想在固定時間內，從含 $L$ 個 codewords 的合法 **binary constant-weight code** 出發，找到至少含 $L+1$ 個 codewords 的新 code。每個 codeword 長度都是 $n$、Hamming weight 都是 $w$，任兩個 codewords 的 Hamming distance 至少為 $d$。

單次搜尋會產生許多接近目標的結果。我們利用其中反覆出現的 codewords，選出一個可以先保留的集合，稱為 **backbone**，再集中算力找還缺的 codewords。系統也會保留不同批次找到的好解，讓後續嘗試可以接著利用。**我們的假設是，PT、LNS 和 tabu 各自擅長某些題型或搜尋階段。若它們留下的 codes 能幫後續方法找到原本找不到的延伸，solution pools 就有價值。** 我們分別量測單次延伸、跨方法重用，以及根據成敗切換方法的效果。 [論文草稿中的單次延伸方法](paper.tex)

## 主要貢獻

1. **新增 consensus completion，並提供多種延伸方法。** 從多條 tabu search 或 parallel tempering（PT）路徑的最佳結果，挑出反覆出現且彼此相容的 codewords 作為 backbone。GPU 列舉能與它共存的 codewords，形成 **candidate pool**，再由 GPU heuristic 或有預算限制的 CPU clique search 補到目標。這個做法承接 CHILS 從多條搜尋路徑找結構的想法，把子問題改成從相容候選補齊定重碼。系統也實作 large neighborhood search（LNS），可從單一合法 code 選一小部分重新組合。 [CHILS 原論文](https://doi.org/10.4230/LIPIcs.SEA.2025.22) · [CUDA 實作](../src/cwsa.cu)
2. **實作跨批次的 solution pools 和 completion。** 各搜尋批次（lineages）分開保留完整的 codes。嘗試延伸同一組 $(n,d,w)$ 時，從各 pool 取出大小相近的最佳 codes，將不同 codes 共同支持的 codewords 組成 backbone，再執行 completion。這些 **solution pools** 以搜尋批次分開保存完整解。同一批次可以使用多種方法，因此量測時要記錄每份 code 的來源方法。第一項的 **candidate pool** 則保存當前 backbone 可補入的個別 codewords。 [獨立批次的輸出](../results/lineages/) · [Completion 實作](../src/cwsa.cu)
3. **實作用搜尋成敗切換方法的 adaptive scheduler。** 成功後，scheduler 優先沿用原先排定的方法，挑戰下一個大小。失敗後，它用該題與同一 $(d,w)$ 類別的歷史成敗做 Thompson sampling，選擇下一次用 PT+D-core、tabu+D-core、LNS，或可用時的跨批次 completion。DABS 也用結果回饋調整方法選擇，決策對象是 QUBO 的 local search algorithms 和 genetic operations。我們的 scheduler 每次為一整次 code extension attempt 選方法。Scheduler 與跨批次選解流程在 `algo-opt-bounds-1128` 的 `scripts/auto_push.py`，目前 `main` 的核心 solver 已有 completion。 [DABS 原論文](https://arxiv.org/html/2207.03069#S1.SS2)

## 第一輪 Benchmark

正式量測前固定 instance manifest、prior exposure、參數及排除規則。先用小規模 pilot 確認 certificate verification、D-core trigger 和 GPU memory capacity。每個 trial 記錄 instance、seed、方法、時間預算、實際 elapsed time、硬體、commit 及 outcome。Timeout 保留在成功率的分母，execution error 和 invalid certificate 另外列出。 [Benchmark harness](../benchmarks/echols/README.md)

### Datasets 與起始 code

| Dataset | 題目與起始 code | 用在哪裡 |
| --- | --- | --- |
| **Known-feasible extension** | 從封存的較小合法 code 開始，目標是 $L+1$。每題都有更大的 verified certificate 證明目標可達。[Phase 1 候選 manifest](../data/datasets/old_codes/phase1_candidates.json) 已收錄 **125 題**（$d=8$ 有 74 題，$d=10$ 有 51 題），包含原有 117 題及 `16e6d26` 證明可解的 8 題。 | Phase 1 的方法比較，以及 Phase 2 比較 multi-method 和 single-method pools 的 paired replay。 |
| **Frontier search** | 以 Brouwer 表格固定快照中有 code 連結的 **233 組 $(n,d,w)$** 為候選範圍（$d=8$ 有 123 組，$d=10$ 有 110 組）。每題從封存快照與指定 repo 證書版本中較大的已驗證 code 開始，第一個目標是 $L+1$。這個目標可能尚無已知解。 | Phase 2 的 solution pools 整體效果，以及 Phase 3 的 adaptive switching。看各版本在相同 GPU 時間內能改善多少組、把下界推高多少。 |

先跑 **known-feasible**，比較方法在確知有解的題目上表現如何。需要評估實際推高 lower bound 的能力時，再跑 **frontier**。兩組各自報告結果。Known-feasible 的較大 certificate 只用來確認可解性。Frontier 的各比較組從相同的 frozen seed codes 和相同內容的初始 pools 開始，之後各自累積新解。

Frontier 以 233 組作為完整候選範圍。凍結清單前，列出已達可引用 upper bound 的題目，以及各比較共同支援的 code size。如果首輪 GPU 預算只允許跑子集，先按 $d$、$w$ 和起始 code size 分層抽樣，並公布各層題數、排除原因和完整候選清單。兩套 dataset 都標記先前是否已被本團隊搜尋。 [舊版 code 資料集](../data/datasets/old_codes/README.md) · [表格快照](../data/datasets/current_codes/README.md) · [本地證書](../results/found/)

### Phase 1  單次延伸與方法各自的強項

- **比較。** 用相同起始 code、$L+1$ target 和五個 seeds，比較 GPU tabu 與 tabu+D-core、PT 與 PT+D-core，另跑 LNS 和外部 baseline Echols。GPU 方法使用 deterministic 模式，直到找到解或達到 100,000 步和 300 秒兩個門檻才停止。分別計算兩個門檻的成功率，LNS 的步數以 repair 次數計。Echols 用 300 秒預算並記錄 CPU worker count。 [Phase 1 分工與參數](phase1_work_split.md)
- **量測。** 報每題 success rate、成對的 percentage-point difference，以及 cumulative success curve。曲線顯示所有有效 trials 中，在時間 $t$ 前得到 verified certificate 的比例。每個成功 trial 記錄 time to solution（TTS），未解的有效 trials 以兩倍時限計入 PAR-2。跨題區間估計以 instance 為單位。
- **方法強項。** 比較 PT+D-core、tabu+D-core 和 LNS。以至少一個 seed 成功作為該方法解出一題的門檻，列出各方法獨自解出幾題，以及多種方法解出的重疊程度。量測前先決定如何按 $d$、$w$ 和起始 code size 分組，每組一併報題數和成功率。另記 first success source，例如一般 local search、GPU pool heuristic 或 CPU clique search。 [DABS performance and attribution](https://arxiv.org/html/2207.03069#S6)

### Phase 2  Solution pools 能否讓方法接力

- **整體效果。** 固定 scheduler policy、起始 codes 和 GPU 時間，成對比較允許跨批次 completion 與停用它的版本。停用時的替代方法事先固定。兩組共用相同的起始資料和既有 seed hand-off 設定。報改善的題數、總 lower-bound gain 和每 GPU hour 的 gain。
- **跨方法對照。** 在同一題、同一 $L+1$ target 下，用相同產生預算建立來源，對照來自多種方法的 codes 與只來自同一種方法的 codes。配對時對齊 code size 和去重後的來源數量，沿用同一套 backbone selection、completion solver 和補全預算。這組比較檢查效益是否來自 **method diversity**。歷史 codes 如果拿來做 paired replay，兩組都須確認來源在該次目標搜尋前已存在，且尚未達到目標大小。
- **量測。** 記錄來源方法、來源 code size、產生來源所花的 GPU 時間、去重後的 code 數、backbone size、candidate pool size、completion success rate 和 completion time。把「哪個方法產生來源 code」和「哪個方法拿到新解」分開報。若某一方法可用來源太少，報出無法配對的數量與原因。 [DABS solution pools and Xrossover](https://arxiv.org/html/2207.03069#S4)

### Phase 3  Adaptive switching 是否提高整體成果

- **比較。** 在同一組題目、相同起始 codes、相同 solution pools、方法和 GPU 時間預算下，比較 Thompson sampling 與 fixed rotation。使用同一硬體型號並在重複執行時交換 GPU。
- **量測。** 主結果報改善的題數、總 lower-bound gain 和每 GPU hour 的 gain。另按方法記錄選擇次數、實際用掉的時間、verified wins 和 first success source。每題的 gain 以最後的 verified code size 減去事先固定的 starting lower bound，未改善記為零。整體 gain 是各題之和。若要主張改善公開下界，另附 reference date、來源和 certificate。 [DABS Tables V and VI](https://arxiv.org/html/2207.03069#S6.SS4) · [Certificate archive](../results/found/)

### 解釋主結果時再補的量測

- 若要把 D-core 的效益歸到 **cross-trajectory consensus**，補做 single-trajectory vs. multi-trajectory backbone replay，共用 completion solver 和 budget。記錄 target deficit、completion outcome，分開報 proven infeasible、budget exhausted 與 pool limit。有需要再拆 reseeding 和 GPU heuristic 的效果。
- 若論文要主張 **GPU scalability**，再做 walk-count sweep，量同一引擎的 throughput、success rate 和 peak GPU memory。若要解釋效能瓶頸，再加 stage timing、CPU/GPU overlap 和 profiler metrics。 [Throughput harness](../benchmarks/throughput/README.md)
- DABS 用 objective gap 表示解距參考值有多遠。我們用 **lower-bound gain** 表示相對固定起點改善了多少。若某題有可引用的 upper bound，可以另報上下界差距。LABS 的研究也示範如何把可核對的 best-known results 獨立列出。 [相關論文的量測對照](related_measurements.md)
