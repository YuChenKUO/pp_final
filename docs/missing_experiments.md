# 論文還缺的實驗

2026-12-01 對照 [paper.tex](paper.tex) 整理。Phase 1 的數字已全部從 [phase1-trials.csv](results/phase1-trials.csv) 與 log 重算，和論文一致；下面列的是論文承諾了但還沒做、或在 repo 裡找不到可重現來源的部分。背景見 [研究定位](research_positioning.md) 與 [實驗紀錄](LOG.md)。

## 0. 先決定 D-core 的執行設定

**Set A 和 Phase 1 用了不同的 D-core 設定，結果相反。** 兩批共同的 18 題（起點與目標相同，每種方法 90 次，300 秒成功數）：

| 方法 | Set A（11 月中，按秒觸發 `-dcore 10`，CPU clique 非同步） | Phase 1（deterministic，每 20,000 步，同步） |
| --- | ---: | ---: |
| Tabu | 46 | 57 |
| Tabu+D-core | 44 | 43 |
| PT | 53 | 54 |
| PT+D-core | 65 | 47 |

- 原版 PT 幾乎不變，PT+D-core 從 65 掉到 47：差別幾乎只在 D-core 的執行方式。
- Tabu 從 46 升到 57：兩批之間做了 tabu kernel 優化，基準變強。
- 兩批設定還有一個大差別：Set A 每 10 秒觸發一次；Phase 1 每 20,000 步一次，小題不到 1 秒就走完，D-core 次數多 10–30 倍。
- 限制：binary 版本、機器負載都不同；Set A 只有 18 題共同題，且來自我們改進過的格子。

**要決定的事：** 主要比較用哪個設定。

| 選項 | 內容 | 優點 | 缺點 |
| --- | --- | --- | --- |
| A. 改回按秒觸發 | `-dcore 10 -time 300`，和 Set A 相同 | 已有證據 PT+D-core 贏 Tabu；不用改程式 | 不可重現，沒有固定步數的結果；主要證據變成 300 秒，受干擾影響（critique M4） |
| B. deterministic + 降預算 + overlap | 目前計畫（第 1 項） | 可重現，保留固定步數 | 還沒有證據能贏 Tabu；觸發頻率仍和 Phase 1 一樣高 |

**建議先跑小規模 pilot 再決定：** 18 個共同題 × 5 seeds，目前的 binary，在同型號 GPU 上同時跑 Tabu、PT+D-core（A）、PT+D-core（B）。若 A 明顯贏 Tabu、B 沒有，主要比較改用 A，並把 Phase 1 降為「deterministic 同步模式」的 ablation。meow1 的兩張 3090 同型號，可以拿來跑這個 pilot（結果只在 pilot 內部比較）。

## 總表

| # | 項目 | 狀態 | 需要 GPU | 估計成本 |
|---|---|---|---|---|
| 1 | 新設定主要比較 | 進行中（見下方說明） | 是，4090 | 最壞約 56 GPU 小時 |
| 2 | 同時期的原版對照組 | 進行中（和第 1 項一起跑） | 是，4090 | 最壞約 57 GPU 小時 |
| 3 | 同步／overlap × 預算 ablation | 未開始 | 是 | 子集約 10–20 GPU 小時 |
| 4 | 校準與評估分開 | 未處理 | 否 | 改文字或分析 |
| 5 | GPU 吞吐量重複量測 | 未開始 | 是 | 約 1 小時 |
| 6 | 大 M 題目的新設定測試 | 完成 | — | — |
| 7 | 補可重現來源 | 未處理 | 否 | 少量 |
| 8 | 單軌跡 vs 多軌跡 backbone 回放（可選） | 未開始 | 是 | 要寫程式 |

最低要求是 1 和 2。

## 1. 新設定主要比較

- **為什麼：** 論文第 3 個貢獻是 overlapped completion，但正文寫 "The controlled evaluation of overlap is pending"，主要貢獻目前沒有結果。
- **做法：** Tabu+D-core 與 PT+D-core 加上 `-clique-budget 1000000 -dcore-overlap`，跑 125 題 × 5 seeds，其他參數和 Phase 1 相同（`-deterministic -checkpoint-iters 100000 -checkpoint-seconds 300 -walks 2048 -restart 20000 -dcore-iters 20000 -pool-iters 5000`）。
- **條件：** 300 秒結果要和 Phase 1 比，必須用 RTX 4090。每個 trial 給 2 顆 CPU 核心（`--cores 2`），CPU clique 搜尋才有自己的核心。
- **還要做：** 在 `benchmarks/echols/benchmark.py` 加入兩個新方法；先跑幾題確認流程。
- **報告：** 和 Phase 1 相同的兩個檢查點、配對差異與 bootstrap 區間、PAR-2、TTS，以及 walks 等 CPU 的時間。

## 2. 同時期的原版對照組

- **比較對象：** 不含 D-core 的原版 Tabu 與 PT（Phase 1 的 354 與 258）。論文核心問題是「加上新版 D-core 後，300 秒內解出的比只用 Tabu（或 PT）多嗎」。
- **為什麼：** 論文寫 "Timed comparisons to plain engines use contemporaneous controls"。Phase 1 有 2,210/3,125 個 GPU trial 被標為受干擾，新舊時段的 300 秒結果不能直接比。
- **做法：** 原版 Tabu、PT 在同一台機器、同一時段，和第 1 項交錯執行。
- **可省的部分：** 固定步數結果是 deterministic 的，可直接沿用 Phase 1。抽幾題用新 binary 重跑，確認輸出相同即可。
- **如果不做：** 主要結果只能報固定步數，300 秒只能在新設定內部比較，就不能說「新版在 300 秒內比原版 Tabu 好」。

## 3. 同步／overlap × 預算 ablation

- **為什麼：** 論文寫 "each with the original budget and a reduced budget"，要拆開兩個改動各自的效果。
- **做法：** 四種組合（同步 10^7、同步 10^6、overlap 10^7、overlap 10^6）× 兩個引擎。全部 125 題太貴，建議依 \(d\)、\(w\)、起始碼大小分層抽 20–25 題，並包含 Phase 1 等待比例高的題目。
- **報告：** 成功率、300 秒內走的步數、walks 等 CPU 的時間比例。

## 4. 校準與評估分開

- **問題：** 論文寫 "Calibration replays instrumented host completions to select a node cap before the comparison, with the calibration split identified separately"。實際上 10^6 是用全部 37 次 CPU 補完定的，這 37 次來自同一批 125 題。
- **選項 A：** 改論文用語，直接寫明預算是依 Phase 1 全部 37 次補完（最多 385,058 個節點）定的，評估用同一批題目。
- **選項 B：** 把那 37 次補完所屬的題目標為校準題，主要比較時另外報告「排除校準題」的結果。
- 不需要 GPU。

## 5. GPU 吞吐量重複量測

- **問題：** 論文 Table 4 寫 "single-run"。[throughput README](../benchmarks/throughput/README.md) 記錄每格量一次，誤差約 ±5%。
- **做法：** 每個設定跑 5–10 次，報告平均和變異。用 [throughput harness](../benchmarks/throughput/README.md)，固定 GPU 型號。

## 6. 大 M 題目的新設定測試

- **已完成：** 在 meow1 GPU 3（4090）測 4 個大題（M 為 3,731–7,392），都是 Phase 1 裡 CPU 補出碼的試驗。
  - 只降預算：結果和原設定完全相同。
  - overlap：兩次執行完全相同；但 walks 從沒等過 CPU，補完結果晚 20,000 步才套用，每題慢 1–2.5 秒（3–9%）。這是 overlap 的代價，論文要寫進去。
- **長回合多的大題：** 3 個 300 秒內未解出、長時間卡在 D-core 的大題，各跑 200,000 步（長回合在 100,000 步之後才出現，每輪最長約 70 秒）。另 1 題（56_8_7 s4，PT，M=4,686）在 100,000 步內就有長回合。

| 題目 | 方法 | M | 步數 | 原設定 | 只降預算 | 降預算加 overlap |
|---|---|---:|---:|---:|---:|---:|
| 50_8_7 s3 | PT+D-core | 3,446 | 200k | 365.4 s | 49.5 s | 34.3 s |
| 56_8_7 s4 | PT+D-core | 4,686 | 100k | 22.7 s | 6.9 s | 5.2 s |
| 28_8_11 s4 | Tabu+D-core | 3,786 | 200k | 129.6 s | 31.4 s | 23.4 s |
| 64_10_8 s3 | Tabu+D-core | 4,780 | 200k | 123.4 s | 59.3 s | 52.3 s |

- 只降預算：搜尋結果和原設定完全相同，快 2–7 倍。
- overlap 再多省 2–15 秒；50_8_7 的 CPU 搜尋仍比走 20,000 步久，共等了 24.6 秒。
- 結論：大部分改善來自降預算（回應 critique M3）。若觸發間隔拉長到約 10 秒（第 0 項），overlap 會讓補完結果晚 10 秒套用，可能不值得保留。

## 7. 補可重現來源

- **overhead 圖：** [figures/phase1-overhead.pdf](figures/phase1-overhead.pdf) 在 repo 裡沒有產生它的腳本，尤其是圖中「從 CPU clique 交接到結果」那組資料。要把腳本放進 `docs/results/`。
- **\(A(28,10,7)\)：** Scope 段寫「移除最多 4 個原字都補不出來」，repo 裡沒有程式或 log。建議刪掉這段；要保留就要補上程式與輸出。

## 8. 單軌跡 vs 多軌跡 backbone 回放（可選）

- **為什麼：** 論文第 1 個貢獻是 "Consensus formulation"，但沒有證據顯示共識本身有用。
- **做法：** 在相同搜尋快照上，分別用單一最佳 walk 和多條精英 walks 建 backbone，用相同補完器和預算比較補完結果。
- **如果不做：** 在 limitations 寫明效果歸因於整套流程，而不是共識本身。

## 對照 [reviewer_critique.md](reviewer_critique.md)

| Critique | 內容 | 目前涵蓋 | 還缺什麼 |
| --- | --- | --- | --- |
| M1 | overlap 沒有評估 | 第 1、3 項 | — |
| M2 | 方法打不過 plain tabu | **未涵蓋** | 第 0 項的 pilot；找出 D-core 勝過 Tabu 的設定或題型（例如依 M、d 分組） |
| M3 | 只降預算是否就夠 | 第 3 項的「同步 10^6」 | 第 6 項的大題測試顯示降預算拿回大部分時間，overlap 只多一點，還會延後一個間隔套用成功。需在第 3 項明確回答 overlap 是否必要；若不必要，論文改成只講降預算 |
| M4 | 干擾 | 第 2 項（同時期對照） | 新實驗用獨占 GPU。Phase 1 干擾在各方法間大致平均（乾淨試驗每方法 65–78 筆），可在論文報告這個分布；乾淨子集太小且不成對，不適合當主要分析 |
| M5 | 56 個下界的歸屬與時效 | 部分 | 下界由同一套方法長時間反覆延伸產生（`scripts/auto_push.py`，PT/Tabu+D-core 用按秒觸發 `-dcore 10`）。`logs/attempts.tsv` 記錄了 33/56 個最終那一步：PT+D-core 22、Tabu+D-core 8、跨批次補完 3，binary 為 `cwsa_v6`/`cwsa_v7`，每步中位 47 秒。其餘 23 個早於這份紀錄，要從 `hunt.sh` 等舊 log 補。還缺：和最新 Brouwer 表比對、匿名 certificate artifact |
| M6 | Echols 公平性 | **未涵蓋** | 用 `src/cwsa_cpu.cpp`（同一演算法的多核 CPU 版）比較；Set A 有一輪 CPU PT+D-core（51/140）可參考 |
| M6 | consensus ablation | 第 8 項 | — |
| M6 | reseed-only ablation | **未涵蓋** | 需要一個「只 reseed、不做 completion」的旗標（目前只有 `-noreseed` 和 `-dgpu 0`），再跑一組 |
| M7 | kernel 評估太薄 | 第 5 項（重複量測） | 逐項優化的拆解（2.7 → 6.4 → 13.6 → 18.1）、ncu 的 SM throughput 與 occupancy、各 M 的數據都已在 [throughput README](../benchmarks/throughput/README.md)，主要是寫進論文；吞吐量和成功率的關聯還沒分析 |
| M8 | novelty 定位 | 寫作 | 補 backbone-guided search、CMSA、solution merging、Östergård 的討論 |
| Minor 1 | TTS survivorship | 未涵蓋 | 改報 median 或共同成功子集，不需要 GPU |
| Minor 3 | 列舉成本與 unresolved 比例 | 未涵蓋 | 從 log 的 `pool enum` 時間與 `pool enumeration unavailable` 行統計，不需要 GPU |
| Minor 5 | 超參數敏感度 | 未涵蓋 | 第 0 項的觸發頻率差異就是一例；至少報告觸發方式的影響 |
| Minor 2、4、6–10 | 選題、範圍、硬體、LNS、Algorithm 1、venue、A(28,10,7) | 寫作；A(28,10,7) 見第 7 項 | — |

## 12-01 20:35 起的執行狀態

- 主要比較改用按秒觸發 `-dcore 10 -clique-budget 1000000`（見第 0 項），第 1、2 項合併成成對同時執行：`benchmark.py --pairs gpu_tabu:dcore_b1m,pt:pt_dcore_b1m --seconds 300 --cpu-workers 4`。
- 在 meow1 GPU 0、4、5 上跑，輸出在 `~/cw-pairs/benchmarks/echols/results/pairs-gpu{0,4,5}-{a,b}`；`-a` 是和 Set A 共同的 18 題（pilot），`-b` 是其餘題目。細節見 [LOG.md](LOG.md)。
- 下一步：pilot 跑完後算配對差異，以及虛擬組合（Tabu → PT+D-core 對 Tabu → PT）。

## 論文方法章節要寫明的細節

- 每個 job 給 2 顆 CPU 核心（主控執行緒和背景 clique 搜尋各一顆），不含 D-core 的那組也給 2 顆。
- CPU 結果在算完時套用，reseed 用的是該輪開始時的 backbone；同一次觸發可能先套用上一輪結果並 reseed，接著新的一輪因候選池太大又 reseed 一次。
- 按秒觸發模式下，GPU pool heuristic 仍會讓 walks 停下最多 `-dgpu 3` 秒。

## Rebuttal 處理狀態（12-01 晚）

分析腳本：[rebuttal_analysis.py](results/rebuttal_analysis.py)（只用凍結的 Phase 1 資料，不跑新實驗）。

### 已處理（改程式或改文字）

| Critique | 處理方式 |
|---|---|
| M2 打不過 plain tabu | 依 (d,w) 分組：d=10、w=8 的 19 題中，Tabu+D-core 68、PT+D-core 69，plain tabu 54（各 95 次）。配對增益 +14.7 pp [4.2, 28.4] 與 +15.8 pp [5.3, 28.4]；Bonferroni 校正後 99.8% 區間仍不含 0，而且沒有任何一題輸。論文新增 §5.3 和 Table 3，並標明這是事後分組。 |
| R2 minor 4 各自獨占的 12 題 | PT+D-core 獨占的題目有 6 題是 d=10、w=8；tabu 獨占的有 9 題是 w≥10 或 d=10、w=7。已寫進論文。 |
| R2-4 補完的歸因 | 101 次補完成功中，35 次 plain PT 也成功；淨增益 +36 = 74 次增益（其中 66 次來自補完）− 38 次損失。Tabu：56 次中 32 次 plain 也成功，增益 24 次全部來自補完，損失 57 次。已寫進論文。 |
| R2-2 fixed-work 偏向 D-core | 論文改以 300 秒為主要指標，abstract 也先報 300 秒的數字。 |
| R2-3 k-clique decision | 不做實驗。舊的 decision 版測試沒有留下程式或 log，已從論文刪除；改寫成「clique solver 是可替換的元件」，並在 Limitations 列出「未評估其他 clique solver」。 |
| M4 干擾 | 報告各方法的分布：clean 65–78、interference 388–517、unknown 34–159；並寫明計時結果仍含這個雜訊。 |
| Minor 1 TTS | 改成「未解出算無限大」的中位數（tabu 75.7 秒、tabu+D-core 76.3 秒、其餘 > 300 秒）。 |
| Minor 2 allocation failure | 41 次全部是 tabu（21）和 tabu+D-core（20），分布在 7 題。已寫進論文。 |
| Minor 3 列舉成本 | 列舉中位數 2–4 ms，最慢 4.9 秒；超過 2^20 上限的回合 tabu 7%、PT 16%；候選池超過 2,000 字、只 reseed 的回合 21–22%。字空間從 4.8e5 到 4.4e9。 |
| Minor 6 硬體 | 補上 local batch 的 CPU（2× Xeon Silver 4514Y），以及每個 trial 釘在 1 顆核心。teammate 機器的型號還缺。 |
| Minor 7 LNS | 補上演算法描述。 |
| Minor 9 venue | 改成 PPoPP '27（2027 年 3 月 20–24 日，Salt Lake City）。 |
| M5 下界 | 寫明參考表的存取日期（2026-11-26）、可能已被同期工作超過，以及 33 個最終步的來源（PT+D-core 22、Tabu+D-core 8、跨批次 3）。 |
| M7 kernel | 補上逐項優化的拆解（2.7 → 6.4 → 13.6 → 18.1）和 ncu 數據（佔用率 8.3%、SM throughput 82–87%；PT 74%、佔用率 90%）。 |
| M8 novelty | 補上 backbone-guided local search、CMSA、path relinking、Cliquer 的引用與定位。 |
| M6 ablation 的程式 | `src/cwsa.cu` 新增 `-dcore-reseed-only`（只建 backbone 並 reseed，不列舉、不補完）和 `-dcore-single`（backbone 取自成本最低的單一 walk 的 legal subcode）。benchmark 方法：`{,pt_}dcore_b1m_reseed_only`、`{,pt_}dcore_b1m_single`、`{,pt_}dcore_b1e5`。 |

### 留給組員量測

需要 GPU，不能用既有資料回答。組員只有 1 張 4090，時間也不多，所以照優先順序排：1 不佔組員的 GPU（meow1 已在跑）；2 只跑 d=10、w=8 的 19 題，約 19 題 × 5 seeds × 4 方法 × 300 秒，最多約 32 GPU 小時，可以只跑 PT 版減半；6 約 1 小時。其餘項目若沒時間就不做，論文的 Limitations 已經列出。binary 要用含新旗標的版本（branch `dcore-clique-budget`，`make bin/cwsa`），在 meow1 上用 `--ours-bin` 指定。

1. **M2 的前瞻驗證**：d=10、w=8 的優勢要在新跑的資料上重現。meow1 正在跑的成對實驗（`pairs-gpu*-b`）已涵蓋這些題，跑完後用同一套分組重算即可，不必另外跑。
2. **M6 ablation**：`--pairs pt_dcore_b1m:pt_dcore_b1m_reseed_only,pt_dcore_b1m:pt_dcore_b1m_single`（tabu 版同理），`--seconds 300 --cpu-workers 4`。建議先跑 d=10、w=8 的 19 題，再按 (d,w) 分層抽 20 題。
   - 注意：`-dcore-single` 遇到死的 backbone 時沒有 θ 放寬機制（只有一條 walk，支持度永遠是 1），所以會一直重算同一個 backbone，直到最佳 walk 改變。這本身就是「consensus 提供放寬」的證據，寫結果時要說明。
3. **M3 預算 sweep**：`pt_dcore`（10^7）、`pt_dcore_b1m`（10^6）、`pt_dcore_b1e5`（10^5），分層抽 20–25 題。
4. **M1 overlap**：只有 deterministic 模式有 `-dcore-overlap`；第 6 項的結果顯示多數改善來自降預算。若不做，論文維持不談 overlap。
5. **M4 獨占 GPU 的計時**：從 Phase 1 抽一個子集，在沒有其他負載的卡上重跑 tabu、tabu+D-core、PT、PT+D-core，確認 Table 1 的方向。
6. **M7 吞吐量重複量測**：`benchmarks/throughput` 每個設定跑 5–10 次，報告平均和標準差；另外加 walk 數的 scaling（512–8192）。
7. **M6 CPU 公平性**：`bin/cwsa_cpu` 用滿一台機器的核心，在同一批題上跑 300 秒（benchmark 方法 `cpu_pt_dcore`），並記錄 CPU、GPU 的型號與功耗。
8. **M5 下界時效**：把 `docs/results/lower-bounds.csv` 對照最新的 Brouwer 表和 2026 年的論文（Rosin、Echols、Dzoba、arXiv:2611.24958），標出哪些仍是目前最佳。這不是量測，但需要人工逐筆核對。
9. **Minor 6**：teammate batch 的 CPU 型號和 Echols 執行機器的規格。
