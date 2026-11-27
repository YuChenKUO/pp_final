# PP 角度的實驗清單

狀態：**討論用清單（2026-11-27）**，尚未開跑，也尚未成為研究共識。搭配 [contribution 提案](contribution-proposal.md)。
實驗規則以 [Benchmark 說明](../benchmarks/echols/README.md) 為準；本清單與它衝突時，以它為準。

論文的 PP 部分要回答三件事：

1. 問題怎麼對應到 GPU 上（kernel 設計）。
2. 每個設計選擇快了多少（ablation 與 scalability）。
3. 快了之後有沒有真的多解出題目（吞吐量和解題能力的連結）。

## 共通規則

- 計時一律在 GPU 沒有其他使用者時跑：開跑前後各看一次 `nvidia-smi`，有別人的 process 就重跑。只有 clean 的數字能寫進論文。
- 吞吐量用 `benchmarks/throughput/bench.sh` 的穩態量法 `walks·(I2−I1)/(t2−t1)`，啟動與初始化的時間會互相抵消。
  每格重複 3 到 5 次，報 median 與範圍；[throughput README](../benchmarks/throughput/README.md) 現有的表每格只跑 1 次（約 ±5%）。
- `bench.sh` 用 `mktemp -d`，跑的時候要設 `TMPDIR=$PWD/scratch/tmp`，否則會寫到 `/tmp`。
- 成功率實驗用 `benchmarks/echols/benchmark.py`，每次換新的 `--out`，同一個 job 內逐 (case, seed) 交錯執行。
- 每個實驗記下 commit、設定、clean 狀態和結果。
- `ncu` 無法使用（`RmProfilingAdminOnly: 1`，需要 admin，不能改系統設定）。occupancy 和 cache 的論點只能用
  `ptxas -v`、occupancy calculator，以及「改參數看速度怎麼變」間接證明。`nsys` 的 API 和 kernel 時間軸應該可以用，
  使用前先確認。

## 優先順序總覽

| # | 實驗 | 回答什麼 | 成本 | 優先 |
|---|---|---|---|---|
| S1 | 吞吐量隨 walks 的變化 | GPU 在哪裡飽和、為什麼選 2048 | 約 1 h | 必做 |
| S2 | 成功率隨 walks 的變化（pilot） | 平行度是否提升共識品質 | 與 walks sweep 共用 | 必做（亮點） |
| K1 | PT kernel 對應方式 × M | warp-per-walk 與 block-per-walk 的交叉點 | 約 1 h | 必做 |
| K2 | tabu 優化逐步 ablation | near list、bit-slice、`-tb` 各貢獻多少 | 約 1 h | 必做 |
| K3 | kernel 變體正確性 | 所有變體跑的是同一個搜尋 | 數分鐘 | 必做 |
| C1 | Set A 新版重跑，與 `setA_main` 比較 | 加速有沒有變成多解的題目 | 約 30 h | 必做（等程式凍結） |
| D1 | 非同步 MCQ 對同步 MCQ | GPU 和 CPU 重疊的效益 | 視作法而定 | 建議 |
| D2 | D-core 完成步驟的元件 | GPU heuristic、quick exact check、`-mwis` 各自的耗時與完成率 | 約 3–5 h | 有時間再做 |
| D3 | 候選池建構：GPU scanKernel 對 CPU | 列舉 C(n,w) 的加速 | 約 1 h | 有時間再做 |
| H1 | GPU 對 CPU（吞吐量 + Set A time-to-solution） | 系統層級比較 | 約 1 h + Set A 一次 | 等 CPU port 跟上 |
| H2 | CPU port 執行緒 strong scaling | 和 GPU 曲線放同一張圖 | 約 1 h | 等 CPU port 跟上 |

不做多 GPU scaling：這台只有一張 RTX 4090，而且 walks 彼此獨立，多 GPU 近似線性，沒有可以寫的東西。

## Scalability

### S1：吞吐量隨 walks 的變化（硬體 scalability）

- 變因：walks ∈ {128, 256, 512, 1024, 2048, 4096, 8192, 16384}。
- 固定：預設 kernel；PT 與 tabu 各一組；M 取 353、1353、3731，再加一個大題（例如 A(64,8,7) 的 10509）。
- 量測：總 moves/s，以及每條 walk 的 moves/s。
- 預期：總吞吐量先線性上升，SM 填滿後持平；M 越大，持平點越早（block-per-walk 能同時常駐的 walk 較少）。
- 用途：一張圖說明 GPU 的飽和點，並交代 walks 的選擇。
- 現況：沒有數據。這是純吞吐量量測，不是調參，不受「只用 pilot 調 `-walks`」的限制。

### S2：成功率隨 walks 的變化（演算法 scalability）

- 論點：D-core 的共識來自多條 walk。walks 越多，elite 越多，backbone 越可信；但總時間固定時，每條 walk 分到的 moves 越少。
  所以平行度不只帶來速度，也可能直接影響共識品質。
- 判讀：有 D-core 的方法（`dcore`、`pt_dcore`）隨 walks 增加而變好的幅度，是否明顯大於沒有 D-core 的（`gpu_tabu`、`pt`）。
  看不到差別也照實報告。
- 規則：Benchmark 說明規定只能用 `pilot` 調 `-walks`。所以 S2 直接使用 `scripts/walks_sweep.sh` 的結果
  （pilot、`gpu_tabu,dcore,pt,pt_dcore` 交錯執行、每個 walks 值一個 run、最後用 `merge.py` 合併），不另外設計一套。
- 要補的：sweep 預設 walks 為 1024–8192；若要看低平行度那一端，再加跑 256 和 512。
- 限制：pilot 只有 4 題，每個 walks 值是依序跑的，要確認全部 clean。

## Kernel 設計

### K1：PT kernel 對應方式 × M

- 變因：`-ptk 0`、`-ptk 1`、`-ptk 2 -ptb {64,128,256}`；M ∈ {353, 777, 1353, 2517, 3731}，再加一個大題。
- 現況：throughput README 已有表，每格 1 次。需要重複 3–5 次，並補上大題（`-ptk 1` 只支援 M ≤ 4096）。

### K2：tabu 優化逐步 ablation

- 逐步累加的設定：
  1. 舊版：f838dab 之前的 `cwsa.cu`，從舊 commit 建到 `scratch/`，不動 `bin/`；
  2. 新版 + `-noslice`；
  3. 新版預設（bit-slice）；
  4. 再分別改 `-tb {128, 256}` 和 `-nearcap {0, 512, 很大}`。
- M：353、1353、3731，再加一個舊版跑不了的大題，說明 near list 溢出到 global memory 後大題也能跑。
- 現況：只有 `-tb` 的表；6.7× 和舊版 occupancy 8.3% 只寫在 commit 說明裡。

### K3：kernel 變體正確性

- PT：`benchmarks/throughput/check.sh`，比較各變體的 `-check` hash 是否相同。
- tabu：near list 用 atomics 建，同一個設定重跑結果也會不同，無法用 hash 驗證；在論文中寫明，並以 `-check` 的 `BUG` 檢查作為替代。

## 吞吐量和解題能力的連結

### C1：Set A 用新版重跑

- 設定與 `setA_main` 相同（`gpu_tabu,dcore,pt,pt_dcore` 加 Echols × 28 題 × 5 seeds × 300 s，walks 2048），只換成新版 `cwsa.cu`。
- 與 `setA_main`（舊版 `f064f75`）逐題比較：tabu 快了之後成功率變多少；Q1、Q2（見 contribution 提案）的結論是否改變。
- 前提：`cwsa.cu` 凍結。目前仍在變動（例如新增 `-mwis`），要先跟隊友確認。

## D-core pipeline

### D1：非同步 MCQ 對同步 MCQ

- 現況：只有隊友舊 log（8c→8d）的一次紀錄。同步時 GPU 等 CPU 跑 clique，walks 的 moves 從 440k 降到 80k。
- 作法二選一：
  - 加一個 `-syncmcq` flag（要改 `cwsa.cu`，先跟隊友確認）；
  - checkout 舊 commit 重現（說服力較弱，因為還有其他差異）。
- 量測：同一題、同 seed、同時間下的 moves 和 time-to-solution；另外用 `nsys` 畫一張 CPU clique 與 GPU kernel 重疊的時間軸。

### D2：D-core 完成步驟的元件

- 設定：預設、`-dgpu 0`（不用 GPU heuristic）、`-noquick`、`-mwis secs`（大 pool 交給 host 的 MIS local search）。題目約 4 題，各 5 seeds。
- 量測：從 stdout 統計每輪 D-core 的 backbone 大小、need、pool 大小、耗時、完成率與 backbone dead 的比例。
- 現況：隊友舊 log（8e）只有一題一次（34 s → 5.2 s）。

### D3：候選池建構

- 比較 GPU scanKernel（combinatorial unranking + Gosper's hack + atomicAdd 壓縮）與 CPU 列舉的耗時，C(n,w) 從小到大。
- 現況：沒有獨立量過。

## 硬體對照（等 CPU port 跟上新版）

### H1：GPU 對 CPU

- 同一版演算法的吞吐量；Set A 上 `cpu_pt_dcore` 的 time-to-solution（隊友已有一次 51/140）。
- 只能寫成系統層級比較（一張 GPU 對 N 個 CPU 核心），不是同硬體加速比。
- 現況：隊友量過約 70–140 倍，但 CPU port 還沒更新到新版 kernel。

### H2：CPU port 執行緒 strong scaling

- 執行緒 1、2、4、8、12，用 `--cpus` 固定在閒置的實體核心上，記錄 clean 狀態。

## 需要先跟隊友確認

1. `cwsa.cu` 什麼時候凍結（C1 的前提）。
2. walks sweep 由誰跑、要不要加 256 和 512（S2）。
3. 可不可以加 `-syncmcq` flag（D1）。
4. CPU port 什麼時候會跟上新版（H1、H2）。
