# Echols 與我們的 CW 搜尋比較

目前研究主題與方法定位見 [專案說明](../../README.md)。本工具負責固定輸入、計時與驗證；不會因為存在某個 suite 就把它自動視為正式或未見測試集。`dcore` 在本文統一稱 **GPU tabu+D-core**，LNS 是主比較方法之一，CPU port 則屬硬體補充。

這套腳本比較 [Echols 的論文程式](https://github.com/williamechols/cwc-seeded-tabu-search)
與 `src/cwsa.cu`。雙方使用相同 seed code、相同目標 M+1、相同每次 wall-clock 上限。
作者的搜尋函式保持原樣，輸入介面由 `seed_driver.c` 明確設定題目 d；上游固定在 commit `4f0bf18b094fb15c3634001ea8aed847e8353d1c`。

## 檔案在哪裡

| 檔案 | 用途 |
|---|---|
| `benchmarks/echols/run.sh` | 一次準備、編譯並執行比較 |
| `benchmarks/echols/benchmark.py` | 統一計時、執行、驗證與產生報表 |
| `benchmarks/echols/prepare.py` | 下載固定版本作者程式、編譯、產生固定輸入 |
| `benchmarks/echols/manifest.json` | 55 個既有 suite 項目的參數、目標、來源及 SHA-256 |
| `benchmarks/echols/data/` | 雙方共用的 0/1 格式輸入，已保存於 repo |
| `third_party/cwc-seeded-tabu-search/src/` | 作者原始 C 程式；setup 下載，未修改 |
| `benchmarks/echols/seed_driver.c` / `bin/echols_seed` | 明確傳入 d，呼叫作者原版 direct-seed 搜尋函式 |
| `src/cwsa.cu` / `bin/cwsa` | 我們的 CUDA 原始碼 / 執行檔 |
| `bin/cwsa_cpu` | 我們的方法的 CPU 版（`src/cwsa_cpu.cpp`；`make bin/cwsa_cpu`；`cpu_*` 方法使用） |
| `benchmarks/echols/monitor.py` | 每次 trial 的干擾監測（CPU 時間、外來負載、GPU 取樣） |
| `benchmarks/echols/merge.py` | 合併不同 job／機器的結果成一張 time-to-solution 比較表 |

以下指令都從 repository 根目錄執行。

未指定 `--manifest` 或 `--suite` 時，預設使用 `data/datasets/old_codes/smaller_codes.json` 的完整 117 組（包含歷史 pilot）。只指定 `--suite smoke`、`--suite known` 等舊 suite 時會使用舊的 `manifest.json`；自訂 manifest 未指定 suite 時則選全部非 smoke 題目。

125 題的 Phase 1 候選清單可用 `--manifest data/datasets/old_codes/phase1_candidates.json` 載入。新增 8 題沿用封存的起始 code，較大的本地證書只供驗證可解性。正式題單仍待完成容量檢查與資格審查後凍結。

Phase 1 用 `bash benchmarks/echols/run_phase1.sh local` 或 `bash benchmarks/echols/run_phase1.sh teammate` 啟動。GPU 方法保持 `-deterministic`，找到解或同時達到 100,000 步和 300 秒才停止。在 `results.jsonl` 分別記下兩個門檻的結果和外層量到的 `wall_seconds`。直接用 `benchmark.py --checkpoint-iters N --seconds S` 可測其他門檻。`--iters N` 仍提供單純固定工作量模式，Echols 則單獨用 `--seconds`。 [分工與指令](../../docs/phase1_work_split.md)

harness 啟動前會對所選的預設執行檔執行 `make`，包含共用 seed parser 的相依檢查；編譯不計入搜尋預算。自訂執行檔不會被重編。Echols 執行檔必須以 `--capabilities` 回傳 `echols-seed explicit-distance-v1`，不支援時在建立輸出目錄前拒絕執行。

需求為 Linux、Python 3.10+、git、gcc/make；跑我們的 GPU 方法還需要 nvcc、可用的 NVIDIA driver、
以及相符架構的 GPU。目前 Makefile 編譯 sm_86 / sm_89（3090 / 4090）。Python 不需要額外套件。

## 最快開始

先在有 GPU 的機器跑小型正例，確認兩套程式都能找到並驗證答案：

```bash
bash benchmarks/echols/run.sh --suite smoke --seeds 1,2 --seconds 2 --cpu-workers 1 --walks 32 --gpu 0
```

`run.sh` 會自動準備並編譯。如果只需要編譯而先不跑：

```bash
python3 benchmarks/echols/prepare.py
```

作者程式會下載到 `third_party/`，而 `data/` 與 manifest 會按固定規則重新產生。若作者 checkout
已有修改或不是指定 commit，setup 會停止，保留那些檔案，不會強制覆寫。

## 正式比較

預設比較 `echols` 和 `pt_dcore`。建議先跑兩題、兩個 seeds、每次 30 秒的短測，
搜尋預算上限約 4 分鐘；每次只會執行一個方法：

```bash
python3 benchmarks/echols/benchmark.py \
  --cases known_29_8_7_351,known_30_8_7_404 \
  --seeds 1,2 --seconds 30 --cpu-workers 4 --walks 2048 --gpu 0
```

完整已知可解組有 8 題。下列是 8 題 × 5 seeds × 2 方法 × 300 秒，
搜尋預算上限約 **6 小時 40 分鐘**，成功提早結束會縮短時間：

```bash
python3 benchmarks/echols/benchmark.py \
  --suite known --methods echols,pt_dcore \
  --seeds 1,2,3,4,5 --seconds 300 --cpu-workers 8 --walks 2048 --gpu 0
```

測試是否能繼續突破本地最佳值，把 `--suite known` 改成 `--suite frontier`。
只排定計畫、不執行 solver，可加 `--dry-run`。GPU 指定的是傳給 `CUDA_VISIBLE_DEVICES` 的實體 index 或 UUID。

可選的方法：

| `--methods` 名稱 | 程式 / 設定 |
|---|---|
| `echols` | 作者原版 seeded bit-swap tabu；使用 N 個獨立 CPU worker |
| `gpu_tabu` | 我們的 `-tabu` |
| `pt` | 我們的 `-pt 0.3 3.0` |
| `dcore` | 我們的 GPU tabu+D-core，`-dcore 10` 會啟用 tabu |
| `pt_dcore` | 我們的 `-pt 0.3 3.0 -dcore 10` |
| `lns` | 單一 code 的衝突引導 LNS，`-lns 6`；clique 修復有節點預算 |
| `pt_dcore_noreseed` | 消融：`pt_dcore` 加 `-noreseed`（D-core 不從骨幹重啟 walk） |
| `pt_dcore_nopool` | 消融：`pt_dcore` 加 `-dgpu 0`（不用 GPU pool heuristic，只靠精確 clique 補完） |
| `portfolio_pt_dcore`、`portfolio_dcore_pt` | **推算、不實際執行**：同一 seed 的 `pt` 與 `dcore` 各取前一半時限（先 PT 後 D-core，或相反；第二個從 seed code 重新開始），由 `REPORT.md` 與 `merge.py` 自動算出；不含第二次啟動的開銷 |
| `cpu_pt_dcore` | CPU 版（`--ours-cpu-bin`，預設 `bin/cwsa_cpu`）的 `-pt 0.3 3.0 -dcore 10` |
| `cpu_pt_dcore_b1m` | CPU 版的 `pt_dcore_b1m`（加 `-clique-budget 1000000`），用來和 Echols 在相同硬體上比較 |
| `pt_dcore_adaptive`、`cpu_pt_dcore_adaptive` | 各自的 PT+D-core 方法加 `-dcore-adaptive`，遇到已證明無法補完的骨幹時嘗試移除阻礙補完的碼字 |

`cpu_*` 方法跑在 `--cpu-workers` 個核心上：命令列加上 `-threads N`（CPU 版用 `std::thread`，不是 OpenMP；
執行緒在分配到的 N 顆 CPU 內由排程器安排，沒有逐一綁核）、`CUDA_VISIBLE_DEVICES`
設為空字串（看不到任何 GPU），walk 數用 `--cpu-walks`（預設同 `--walks`）。harness 假設 CPU 版的
命令列參數、輸出檔格式與 `RESULT found=…` 那一行都和 `cwsa` 相同。要加其他 CPU 方法，在
`benchmark.py` 的 `METHODS` 加一筆 `device="cpu"`、參數與對應 GPU 方法相同的項目即可。

例如消融比較：

```bash
python3 benchmarks/echols/benchmark.py \
  --suite known --methods echols,gpu_tabu,pt,dcore,pt_dcore,pt_dcore_noreseed,pt_dcore_nopool,lns \
  --seeds 1,2,3,4,5 --seconds 300 --cpu-workers 8 --walks 2048 --gpu 0
```

D-core 每 10 秒觸發，2 秒 smoke 僅驗證啟動、搜尋與輸出流程，不能用來評估 D-core 效果。

## Benchmark 題目怎麼選

| suite | 題數 | 定義 | 用途 |
|---|---:|---|---|
| `smoke` | 1 | A(6,4,3)：3 → 4，答案已知 | 介面與驗證正例 |
| `known` | 8 | 作者 repo 的**完整**證書，目標多一字；本地有合法證書證明可解 | 主要成功率比較 |
| `frontier` | 8 | 本地最佳證書，目標再多一字 | 繼續找解；不保證存在 |
| `recovery` | 6 | 作者證書固定刪掉一字，要求補回 | 校準，可能只要直接補回，不能當主要優勢證據 |
| `setA` | 28 | 歷史 proposal 的 Set A：我們改進過的 41 格，排除 pilot 4 格、表上 code 非 maximal 的 5 格、當時依 M > 3750 門檻排除的 4 格；從**改進前**的表上紀錄 code 出發，目標 L+1 | 已完成的回溯比較（已知可解、選題偏差） |
| `pilot` | 4 | proposal pilot 的 4 個目標，同樣從改進前的紀錄 code 出發 | 調 `-walks` 用，不與 setA 重疊 |

`known` 的目標為 A(27,8,8)≥776、A(29,8,7)≥352、A(30,8,7)≥405、A(31,8,7)≥476、
A(33,8,7)≥558、A(31,8,8)≥1353、A(38,8,6)≥304、A(40,8,7)≥1231。
來源 certificate、已知解 witness、移除索引（recovery）與所有 hash 都在 manifest 中。

這些 known 題目已被我們的方法解過，因此選題偏向我們；frontier 也是先前測試過的本地難題。
這套資料不是全新、獨立的 held-out test，不能直接推出對所有 CW 問題的優越性。
`frontier` 的「最佳」指本地準備時的值，不代表已核對最新全球紀錄。
`--suite all` 會選 smoke 以外的所有組；主比較建議各組分開跑。

`setA` 與 `pilot` 的來源在 `old_records.json`：每格改進前的紀錄值、Brouwer 表上的下載網址
（取自快照 `data/table/andw.html`）、原始檔 SHA-256，以及排除原因。`prepare.py` 會把缺少的原始檔下載到
`data/seeds/brouwer_old/`（不進 git），SHA-256 不符就停止；每格的 L+1 可解性以 `results/found/` 的證書佐證。
這兩組都是我們先前成功過的格子，選題偏向我們的方法。

## 公平性與計時

* 每個 `(target, seed)` 內的方法順序固定隨機打散；雙方讀取同一份輸入副本。
  同樣的 seed 編號是配對重複實驗，不代表不同程式產生相同隨機軌跡。
* 計時包含程式啟動、初始化、作者的最小 deficit 全列舉、搜尋，以及 CPU worker 重試。
  編譯、準備資料與獨立驗證不計入搜尋預算。
* 作者程式沒有 timeout 參數，由 Python 在期限結束時停止整個 process group。
  我們的程式另有相同的內部 `-time`，只是保險。deadline 到時 harness 送 SIGTERM：作者程式 0.2 秒後
  SIGKILL；cwsa 收到後停止搜尋、印出最後的 `RESULT`（`best`、`bestEver`）再結束，最多給 3 秒，之後 SIGKILL。
  這段時間只用來輸出，deadline 之後才找到的解不算成功。停止、回收程序會有少量額外時間（`cleanup_seconds`）。
* `--cpu-workers N` 啟動 N 個作者原版獨立程序，各綁定一個允許的 CPU 核心；任何一個成功就停止其他 worker。
  原版若提早結束且未找到解，會在剩餘時間內用新 RNG seed 重新啟動；所有 attempt 與 RNG seed 都會記錄。
  worker 0 第一個 seed 就是 CLI seed，其餘按固定公式衍生。
* 我們的方法一次使用一張 GPU，host threads 的 affinity 也限制在相同 N 個 CPU 核心。
  因此是 **N CPU cores 與 1 GPU + N host CPU cores 的系統比較**，不能把時間比直接稱為同硬體的演算法加速比。
* 雙方保留各自的初始化演算法：作者完整找 minimal-deficit library，我們使用 GPU minimal-deficit sampling。
  這是在比較完整方法，不是只比較相同初始狀態下的 bit-swap kernel。
* seed 的實際最小距離只需大於等於題目 d。harness 透過 `--distance d` 傳入門檻，由 `seed_driver.c` 設定後呼叫上游原版 `direct_seed_improve`，避免從 seed 推算出更大的 d。自訂 `--echols-bin` 也須支援 `--capabilities`、`--seed`、`--distance`、`--rng-seed`；舊版 `sbst` 不支援此介面。
* 每個成功結果都檢查大小、長度、重量、互異與所有成對距離，並另外呼叫 `src/verify.py`。
  找到比 target 更多字也算成功。原始結果、統一格式結果與驗證 log 都會保留。
* 證書驗證在**停止所有 solver、結束監測之後**才做，不會讓其他 worker 多跑或拉長監測時間窗。
  `result.json` 分別記錄 `search_seconds`、`cleanup_seconds`、`validation_seconds`。
* 父程序約每 20 ms 觀測一次完成情形，因此成功時間有觀測誤差；deadline 邊界的合法輸出會另外標記。

**開跑前檢查**：任何指定方法的 binary 或 GPU 不可用時，harness 直接拒絕開始，也不建立輸出目錄。
刻意要缺測時才加 `--allow-unavailable`，此時缺的方法記為 `UNAVAILABLE`（不算演算法失敗），
`REPORT.md` 開頭會標示 **INCOMPLETE COMPARISON**，不能拿來排名。
報表會依 `provenance.json` 的 plan 逐一核對每個 (題目, seed, 方法)：只要有 trial 尚未完成，或某題上
各方法「有效結果的 seed 集合」不同（例如 PT 只在 seed 1 有效、Echols 只在 seed 2 有效，次數相同但不是
配對比較），或有規劃的 seed 不是每個方法都有效，也會標示 INCOMPLETE 並列出各方法有效的 seeds。
`nvidia-smi` 能看到 GPU 但 CUDA 執行出錯時，會是 `ERROR`，並保留原始 log。

**卡死的程序**：所有 `nvidia-smi` 呼叫都有逾時且不會等待卡死的程序。solver 被 SIGKILL 後超過
`--reap-seconds`（預設 10 秒）仍未結束（例如卡在 GPU driver），該 trial 記為基礎設施錯誤
（`stuck_pids`、`infrastructure_error`；沒找到解時狀態為 `ERROR`），harness **停止後續所有 trial**
並以 exit code 3 結束，剩下的 trial 列為 pending。先檢查 GPU／driver，再重跑到新的 `--out`。

## 新資料集與現有成績

新的 [old_codes](../../data/datasets/old_codes/README.md) 有 233 組 d=8、10 參數，`dataset.json` 為完整來源清單，`smaller_codes.json` 有 117 組嚴格較小、已知 L+1 可解的起始 code，`same_size_codes.json` 有 116 組未找到較小版的 code。117 組候選全數保留，包含 4 組歷史 pilot，不再套用舊有的 3750 目標大小門檻。資料庫不等於正式 benchmark；實際容量與先前探索狀態仍需記錄，最終 benchmark 尚未凍結。

本輪預計比較 `gpu_tabu,dcore,pt,pt_dcore,lns`，以 `echols` 作外部參照；CPU port 為補充。LNS 與 D-core 的 profile／enumeration 均計入時限，不能只計 pool 搜尋。LNS 若因資料或容量無法執行，依共同資格規則處理，不把 ERROR 當成方法失敗。

舊的 Set A 與 Phase 1 成績已於 2026-12-02 封存到 `~/cw-archive/`，不再引用。

保留的舊 suite、raw run 與自動產生的 REPORT.md 是歷史實驗證據，不回寫成新題組；論文中的方法名稱使用上面的映射，CLI 和 trial ID 保持相容。

## 共用機器上的干擾監測

機器不是獨佔時，每次 trial 都會記錄干擾程度（`result.json` 的 `monitor`、`interference_status`、
`interference`、`monitor_unknown` 欄位）。每個 trial 判定為三種之一：

* **clean**：有足夠證據顯示沒有外來負載。
* **interference**：量到外來 CPU 負載或外來 GPU process。
* **unknown**：證據不足或無法判讀，**不會當成 clean**。例如時間窗短於 1 秒（`/proc/stat` 以 10 ms 計）、
  sampler 提早結束或沒有輸出、GPU 取樣涵蓋率低於一半、compute PID 對不上 solver（PID namespace）。
  GPU 方法要判為 clean，必須**有 GPU 取樣、而且看到 solver 自己的 compute process**；不論 trial 多短，
  缺任何一項都是 unknown。`--monitor-interval 0`（關閉 GPU 取樣）時，GPU 方法一律為 unknown。
  取樣間隔最小 0.1 秒（`nvidia-smi` 的下限）；涵蓋率以實際取樣間隔計算。

| 項目 | 怎麼量 | 判定 |
|---|---|---|
| 外來 CPU 負載 | 指派核心在 `/proc/stat` 的忙碌時間，扣掉 solver 自己的 CPU 時間 | 超過 `--max-foreign-cpu`（預設 10%）為 interference |
| SMT sibling 上的外來負載 | 指派核心的同實體核心超執行緒（未分配給 solver 者）的忙碌時間；harness／sampler 被迫落在上面時扣掉它們自己的 CPU 時間 | 超過 `--max-foreign-cpu` 為 interference（會分走 solver 的執行單元） |
| solver 有效 CPU 使用率 | solver 的 CPU 時間 ÷（核心數 × wall-clock） | 只記錄；程式本身的序列階段也會讓它低於 100% |
| 外來 GPU process | `nvidia-smi -lms` 取樣到不屬於本次 trial 的 compute process；solver 只有一個 CUDA process，看到兩個以上不同 PID 一定有外人 | interference；只看到一個對不上的 PID 為 unknown |
| GPU 狀態 | 使用率、記憶體、功耗、SM clock、溫度（每 `--monitor-interval` 秒）；sampler 的退出狀態與 stderr 也會保存 | 只記錄；資料不足時為 unknown |
| 吞吐量 | 從 `cwsa` 輸出解析 moves/s | 低於同組中位數的 `--slow-fraction`（預設 0.9）倍列為 throughput outlier，**僅供參考** |

* 吞吐量 outlier 不代表有干擾：提早成功（啟動時間占比高）、D-core 暫停與 pool search 都會降低整段
  平均 moves/s。不要用它決定刪除哪些 trial；要比較硬體吞吐量請用固定時間窗另外量。
* `--cpus 0-7` 可指定 solver 用哪些核心（不可重複）；共用機器上請挑空閒的**實體**核心
  （`lscpu -e` 的 CORE 欄）。沒指定時，預設每顆實體核心只取一個 CPU，實體核心不夠才用到 SMT sibling。
  指派到同一實體核心的超執行緒時會印出警告，並記錄在 `provenance.json`。
* 有空餘核心時，harness 本身與 `nvidia-smi` 取樣程序會被綁到 solver 核心**及其 SMT sibling** 以外的核心。
* interference 與 unknown 的 trial 仍計入成績，`REPORT.md` 另列「Trials to review」與原因。
  請把它們重跑到新的 `--out`，比較後再決定是否採用，並在論文中說明處理方式。
* `best_ever` 是否有值依該次方法與版本的輸出及 provenance 而定；目前 GPU 方法會保留跨 reseed 的歷史最佳，CPU／LNS 不保證提供同義欄位。
  `final_best_cost` 是結束時解析出的 cost，不應混當所有方法都同義的歷史最佳。
* 方法順序在每個 (題目, seed) 內隨機打散，所有要互相比較的方法應放在**同一次**執行裡交錯跑，
  讓背景負載的起伏平均分攤；不要把同一個比較拆到不同機器或不同時段。
* `provenance.json` 也記錄 CPU 型號、核心數、GPU 功耗上限與 clock、本 repo 的 commit 與未提交變更。

## 輸出與判讀

預設結果保存在 `benchmarks/echols/results/<時間_PID>/`，也可指定新的 `--out` 路徑。
若路徑已存在會停止，避免覆蓋舊實驗；沒有自動 resume。
中斷後可以用 `--report` 整理已完成的部分，尚未執行的 trial 會列為 pending。

| 輸出 | 內容 |
|---|---|
| `REPORT.md` | 每題、每方法成功數／規劃次數、中位數 time-to-solution、interference／unknown 數、缺測、錯誤、PAR-2，需複查 trial 的原因，以及比較是否完整 |
| `summary.csv` | 相同彙總，可匯入試算表 |
| `results.jsonl` | 每次實驗與 CPU attempts 的完整資料 |
| `provenance.json` | 方法執行順序、參數、CPU affinity、GPU、程式 hash、上游 commit |
| `inputs/`、`manifest.json` | 該次實驗選中的固定輸入副本與可重跑 manifest |
| `trials/<case>/seed<S>/<method>/` | 每次執行的 `result.json`、stdout 與成功證書；GPU 方法另有 `gpu_samples.csv`、`gpu_apps.csv` 與 sampler 的 `.err` |
| `certificate.positions`、`verification.log` | 成功結果與獨立驗證紀錄 |

主要指標是固定時限內的成功率與**中位數 time-to-solution**（TTS；沒解出的 trial 視為無限大，
解出的不超過一半時顯示為「> 時限」），不比 moves/s。
PAR-2 使用成功時間；`TIMEOUT` 或 `NOT_FOUND` 計為兩倍時限。
成功率以全部規劃 trial 為分母，包含 pending、`ERROR`、`INVALID`、`UNAVAILABLE`；這些狀態分開列出且不視為演算法超時。不完整組別不提供 TTS／PAR-2，也不能據此排名。`valid_success_rate` 僅作診斷；合併報表採相同規則。
統計推論應以 target 為單位處理多個 seeds；這套報表不自動宣稱顯著勝出。

重新產生報表：

```bash
python3 benchmarks/echols/benchmark.py --report benchmarks/echols/results/<時間_PID>
```

用已保存的輸入重跑（另選新的輸出目錄）：

```bash
python3 benchmarks/echols/benchmark.py \
  --manifest benchmarks/echols/results/<時間_PID>/manifest.json \
  --suite known --methods echols,pt_dcore --seeds 1,2 --seconds 30
```

重跑時，原實驗的完整參數以 `provenance.json` 為準；上例只示範如何使用凍結輸入。

## 合併不同 job／機器的結果

一次 `benchmark.py` 是一台機器上的一個 job，裡面的方法交錯執行，是乾淨的 A/B 比較。
GPU 方法與 CPU 方法（作者程式、我們的 CPU 版）在不同機器跑、或 CPU 版要掃描不同核心數 N 時，
會是好幾個 `--out`。用 `merge.py` 合成一張表：

```bash
python3 benchmarks/echols/merge.py --out benchmarks/echols/results/merged_<日期> \
  benchmarks/echols/results/<GPU job> benchmarks/echols/results/<CPU job N=1> ...
```

* 設定（configuration）由方法、N（`--cpu-workers`）、walk 數和主機名稱決定。同一設定可分到多個 job，
  每個（設定、題目、seed）只能出現一次。跨 job 合併同一設定的結果時，會比對執行檔 SHA-256、
  CPU 型號及 GPU 方法的 GPU 型號和 driver 版本。可以使用同型號的不同 GPU 或不同 CPU 核心。
* 各 run 的時限必須相同；同一題的輸入 hash 與目標必須相同，否則拒絕合併。
* 任一設定缺少其他設定有的 (題目, seed) 有效結果，或來源 run 本身不完整，`MERGED.md` 會標示 **INCOMPLETE**。
* 輸出 `trials.csv`（每個 trial 一列，`tts_seconds` 未解出為 `inf`，可直接畫成功率對時間的曲線）、
  `summary.csv`、`MERGED.md`（來源機器與 commit、每題成功數與中位數 TTS、各時間點的累積成功比例）。
* 不同 run 之間不是交錯執行，機器或時段不同，跨 run 的比較是**系統層級**比較，論文中要如此說明。

按題目分批執行時，先用完整的凍結版 manifest、方法、seeds 和參數跑一次 `benchmark.py --dry-run`。
合併時將該次產生的 `provenance.json` 傳給 `--plan`：

```bash
python3 benchmarks/echols/merge.py \
  --plan benchmarks/echols/results/<全域 dry-run>/provenance.json \
  --out benchmarks/echols/results/<合併輸出> \
  benchmarks/echols/results/<第一批> benchmarks/echols/results/<第二批>
```

合併會核對輸入、時限、workers、walks 及各（題目、seed、方法）。整批漏交時，缺少的 trial 以
`PENDING` 列入分母，報表標示 **INCOMPLETE**。

## 沒有 GPU 的機器

仍可編譯並執行作者 baseline：

```bash
python3 benchmarks/echols/prepare.py --skip-gpu-build
python3 benchmarks/echols/benchmark.py --suite smoke --methods echols --seeds 1,2 --seconds 2
```

2026-11-19 的本機驗證：兩套程式編譯成功；作者 smoke 2/2 成功並通過獨立驗證；
三題 known、每題 5 秒、兩個 CPU workers 的測試皆正常到時停止。
本機 NVIDIA driver 無法使用，所以尚無這套 harness 的真實 GPU 比較結果。
這些短測只證明腳本可用，不是兩種方法的效能結論。

回歸測試（含真實作者正例；模擬 solver 只用來檢查 harness，不會寫入實驗成績）：

```bash
python3 benchmarks/echols/test_benchmark.py -v
```

上游程式使用 MIT，證書使用 CC0；原始授權保留於 `third_party/` 下載目錄。
