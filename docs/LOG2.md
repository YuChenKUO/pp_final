# 實驗紀錄 2

> 歷史實驗日誌：以下保留當時的名稱、進度、環境與計畫，不作為現行執行指示。現在的研究範圍見 [研究共識](research-scope.md)，完整 Set A 成績見 [報告](benchmark-report-2026-11-26.md)。舊稱 D-core 對應目前的 tabu+D-core；CPU port 使用 std::thread，原先 SIGTERM 問題已修正，140 次 Set A 結果已完成。


這份是我（不是 `LOG.md` 的作者）的實驗紀錄；`LOG.md` 是隊友的，兩份分開寫以免衝突。
每次修改記下：改了什麼、為什麼、測出來的結果。

**測試環境**：sslab-rtx4090（共用工作站），RTX 4090 一張（GPU 0），24 個 CPU 執行緒。
機器是共用的，計時數據要註明當時是否有其他使用者的負載；只有沒有干擾的數據可以拿來比速度。

## 11-21：benchmark 監測功能第一次在 GPU 上實測（bench/monitoring，sslab-rtx4090）

`benchmarks/echols/monitor.py` 的 GPU 取樣先前只有單元測試，這次第一次在 4090 上實際跑。
`make` 重編 `bin/cwsa`，`prepare.py` 下載並編譯 Echols 原版（固定在 4f0bf18）；manifest 和 data 都沒有變動。
所有輸出都在 `benchmarks/echols/results/*_20261121/`（gitignored）。

- 單元測試 26/26 通過。prepare 之前 `test_real_upstream` 會失敗，因為它需要作者的 binary。
- smoke（`smoke_6_4_3`，2 seeds，5 s，32 walks）：4/4 SUCCESS。pt_dcore 0.2 s 內就解完，samples=1，
  沒有看到任何 compute PID，所以判成 unknown，這是預期的結果。
- known_29_8_7_351，30 s，機器空閒：兩個方法都 TIMEOUT，兩個 trial 都判成 clean。pt_dcore 的
  `compute_pids_seen` 是 [solver PID]，和 `attempts[0].pid` 相同，**這台機器沒有 PID namespace 的問題**。
  samples 30/30，GPU util 平均 97%，SM clock 中位數 2775 MHz，REPORT 沒有 INCOMPLETE。
- 同樣設定，pt_dcore 開始 3 s 後在同一張卡上另跑 `bin/cwsa`（綁 core 12）20 s：pt_dcore 判成 interference，
  原因 `foreign GPU process(es) [外來 PID]`，PID 正確；echols 的 trial 沒和干擾重疊，判成 clean。
- `--monitor-interval 0`：pt_dcore 判成 unknown，原因「GPU sampling disabled (--monitor-interval 0)」，
  而且沒有產生 `gpu_*.csv`。
- 注意：`--cpu-workers 2` 預設用 CPU 0,1，它們是同一顆實體核心的 SMT siblings，harness 有發出警告。
  正式跑的時候要用 `--cpus` 指定不同的實體核心。

## 11-21：測 60b98da（預設 CPU 避開 SMT siblings）

- `docs/LOG2.md` 加進 `.gitignore`，只當本地紀錄。
- 單元測試 27/27 通過（多了 spread_cpus 的測試）。
- 本機拓撲：i7-13700，CPU 0–15 是 8 顆 P-core（每顆 2 threads，最高 5.1 GHz），16–23 是 8 顆 E-core
  （沒有 HT，最高 4.1 GHz）。`spread_cpus` 的選法：N≤8 → 0,2,…,14，全是不同的 P-core；N=9–16 → 8 顆 P-core
  加上 E-core 16…；N>16 才會用到 SMT siblings。
- known_29_8_7_351，30 s，`--cpu-workers 2`，不給 `--cpus`（`30s_spread_20261121`）：assigned_cpus=[0,2]，
  沒有 SMT 警告；harness 和 sampler 在 4–23。echols 和 pt_dcore 都 TIMEOUT，都判成 clean；pt_dcore 的 GPU PID
  和 solver 相同，samples 31，5.48e8 moves/s（和 [0,1] 那次一樣）。echols 不輸出 moves/s，沒辦法比較 SMT 的影響。
- 待決定：N=9–16 時 P-core 和 E-core 混用，echols 的各個 worker 速度不同（時脈差約 20%），論文要說明，
  或者正式跑的時候固定用 `--cpu-workers 8`（剛好 8 顆 P-core）。

## 11-21：監測 SMT sibling 上的外來負載，cpu_* 方法的 OpenMP 綁核（未 commit）

- 起因：monitor 只量分配給 solver 的 CPU。solver 用 CPU 0 時，如果別人的程式跑在同一顆實體核心的 CPU 1 上，
  solver 的算力會被分走，但 trial 仍然判成 clean。
- `monitor.py`：`TrialMonitor` 多量「solver 核心的 SMT sibling 中沒被分配給 solver 的那些 CPU」，記錄
  `sibling_cpus`、`foreign_sibling_cpu_fraction`、`harness_on_sibling_cpus`。harness 或 sampler 不得不跑在
  sibling 上時，扣掉它們自己的 CPU 時間。`assess()` 中 sibling 負載超過 `--max-foreign-cpu` 就判成 interference。
- `benchmark.py`：`cpu_*` 方法（隊友的 OpenMP baseline，還沒有執行檔）設 `OMP_PROC_BIND=close`、
  `OMP_PLACES=threads`，讓每個執行緒固定在一顆分配到的 CPU 上。用 threads 而不是 cores：分配到的 CPU
  若有兩個是 sibling，cores 會把它們併成一個 place。只用假 solver 測過，**要和隊友確認**。
- 更正：echols 的每個 worker 本來就各自綁一顆 CPU（`affinity=[cpus[worker]]`），不會在 CPU 間搬動；
  會在一組 CPU 裡浮動的是 GPU 方法的 host 執行緒（cwsa 的 host 是單執行緒）。
- 測試 29/29 通過（新增 sibling 判定和 sibling 量測兩個測試；cpu 方法的測試多檢查 OMP 變數）。從這次起用
  `TMPDIR=scratch/tmp`；之前跑的測試把暫存目錄建在 /tmp，結束時已經自動刪掉。
- GPU 實測，known_29_8_7_351，30 s，`--cpu-workers 2` → cpus [0,2]，siblings [1,3]：
  - 空閒（`30s_sibling_idle_20261121`）：sibling 負載 0%，echols 和 pt_dcore 都判成 clean。
  - 在 CPU 1 跑 busy loop（`30s_sibling_load_20261121`）：兩個 trial 的 sibling 負載都是 50%（CPU 1 滿、
    CPU 3 空），都判成 interference，原因是「foreign CPU load 50% on SMT siblings [1, 3]」；分配到的核心上
    foreign 是 0%，也就是說舊的監測會判成 clean。

## 11-21 晚：cwsa -noreseed、PT bestEver、中位數 TTS、merge.py、cwsa 提早停（未 commit）

起因：和隊友討論後，比較改用「固定時限內的成功率與中位數 time-to-solution」，不比 moves/s。GPU 和 CPU 分成
不同 job（4090、ws），需要合併不同 run 的工具；消融實驗需要 `-noreseed`。

- `src/cwsa.cu`：
  - 新增 `-noreseed`：D-core 不從骨幹重啟 walk。兩個 `reseed()` 呼叫點都有判斷，pool 太大時的訊息會改成「no reseed」。
  - PT 的 bestEver：PT kernel 本來就在 `st.best` 記錄每條 walk 的歷史最佳，reseed 前的值也存進 `hostBestEver`，
    只是最後輸出時只有 `if (tabu)` 會讀。改成 `tabu || pt`。
  - reseed 時印出「dcore Xs: reseed walks from backbone K」，消融實驗才能從 log 驗證。
  - 檔案開頭的 Usage 補齊所有 flag 和 RESULT 格式（給隊友的 OpenMP 版照著實作）。
  - GPU pool heuristic 的消融用現有的 `-dgpu 0`，不需要新 flag。
- `benchmark.py`：
  - METHODS 新增 `pt_dcore_noreseed`、`pt_dcore_nopool`（`-dgpu 0`）；pt、dcore、pt_dcore 也保留 best_ever。
  - REPORT 和 summary.csv 加上中位數 TTS（未解出視為無限大，解出不超過一半時顯示「> 時限」）。
  - **cwsa 的 `-time` 改成時限減 1 s（短時限時減 5%）**。原本 `-time` 等於時限，而 cwsa 的計時從程式啟動才開始，
    所以總是在印出 RESULT 前就被 harness 殺掉，TIMEOUT 時 best_ever 和 final_best_cost 一定是空的。
    改了之後會自己結束，記為 NOT_FOUND（一樣算有效、未解出）。這只會減少我們的搜尋時間，deadline 不變。
- 新增 `merge.py`：合併多個 `--out`。設定 = 方法、N、walks、主機。時限不同、同一題輸入不同、或設定重複時拒絕合併；
  沒有配對時標示 INCOMPLETE。輸出 trials.csv（可畫成功率對時間的曲線）、summary.csv、MERGED.md。
- 測試 33/33 通過（新增中位數 TTS 1 個、merge 3 個，best_ever 測試改寫，-time 檢查）。pre-commit 通過。

GPU 實測（4090，GPU 空閒，所有 trial 都 clean；**每組只有 1 個 seed，只用來確認功能正常，不能拿來比較方法**）：
- `30s_ablation_20261121`（known_29_8_7_351，`--cpu-workers 8`）：pt 和 pt_dcore_nopool 都在 27.16 s 解出，
  moves 數相同（同一個 seed，PT 軌跡相同）；pt_dcore 和 pt_dcore_noreseed 都 TIMEOUT，echols 也 TIMEOUT。
  兩輪 D-core 都是「backbone dead」，不會 reseed，所以這題測不出 -noreseed 的效果。這次還沒有改 -time，
  所以兩個 TIMEOUT 的 trial 都沒有 RESULT，這就是發現上面那個問題的經過。
- 直接跑 `bin/cwsa`（`scratch/noreseed_test/`，`-dcore 5`，25 s）：
  - frontier_34_8_7_604：`best=6 bestEver=1`，確認 PT 的 bestEver 修好了。
  - frontier_27_8_8_776：第 3 輪 D-core 的 clique 用完預算。預設版本印出「reseed walks from backbone 743」，
    `-noreseed` 沒有。
- `30s_final_20261121`（known_29，echols、pt_dcore、pt_dcore_noreseed，N=8）：cwsa 在 29 s 自己結束，
  `RESULT found=0 best=1 bestEver=1`，記為 NOT_FOUND，best_ever 和 final_best_cost 都有值。
- `merge.py` 合併 `30s_sibling_idle_20261121`（N=2）和 `30s_final_20261121`（N=8）：5 個設定，沒有 INCOMPLETE。
  合併兩個都有 `echols N=2` 的 run 時會拒絕（設定重複）。

## 11-21 晚（續）：「提早 1 秒停」改成 SIGTERM 後印出 RESULT（未 commit）

- 撤掉「cwsa `-time` 比時限少 1 秒」：使用者覺得太吃虧。`-time` 恢復成等於時限，只當保險。
- `cwsa.cu`：收到 SIGTERM 時設定 `gStop`。walk 搜尋迴圈、LNS 迴圈、GPU pool search 迴圈、MCQ（`maxClique`、`ColorClique`
  檢查預算的地方）都會檢查它，也不會再開始新一輪 D-core。跳出後照常印出 RESULT，以 exit 1 結束。
- `benchmark.py`：deadline 時 `terminate()` 先送 SIGTERM，作者程式等 0.2 s，cwsa 等最多 `RESULT_GRACE` = 3 s，
  之後送 SIGKILL。搜尋時間是完整的時限，多出來的時間只用來輸出。
- **順便修掉一個漏洞**：harness 原本只用 mtime 判斷「deadline 前存好的證書」，但 mtime 用的是較粗的時鐘，
  deadline 後幾毫秒寫出的檔案可能看起來像 deadline 前寫的。cwsa 收到 SIGTERM 後不再立刻死掉，這個漏洞就變得可能觸發
  （新測試用假 solver 重現時被判成 SUCCESS）。現在送出 SIGTERM 前先記錄輸出檔是否存在，之後才出現的一律不算。
- 測試 35/35 通過（新增：SIGTERM 後的 RESULT 要讀到、但那時寫出的證書不能算；deadline 前存好證書、程式還沒結束時算成功）。
- GPU 實測：
  - `30s_sigterm_20261121`：pt_dcore 正常，cleanup 0.11 s，有 RESULT。pt_dcore_noreseed 被 SIGKILL：第 30 s 剛好開始
    新一輪 D-core，主執行緒在跑 3 s 的 GPU pool search，沒有檢查停止旗標。這時還沒有上面那些 gStop 檢查。
  - 加上檢查後直接跑 cwsa（`scratch/sigterm_test/`）：在 pool search 進行中（10.5 s）送 SIGTERM，0.05 s 就結束並印出 RESULT。
  - `30s_sigterm2_20261121`（known_29，echols、pt、pt_dcore、noreseed、nopool，N=8，全部 clean）：TIMEOUT 的 trial
    都搜尋完整 30.0 s，cleanup 0.06 s，best_ever 和 final_best_cost 都有值；pt 27.17 s、nopool 27.14 s 解出（1 個 seed，僅確認功能）。

## 11-21 晚：看隊友的 cpu-port branch，harness 接上 CPU 版（未 commit）

- `origin/cpu-port`（2 個 commit，隊友寫的）：新增 `src/cwsa_cpu.cpp`（約 1100 行）和 `make bin/cwsa_cpu`（g++ -pthread）。
  **不是 OpenMP**，用 `std::thread`（`parFor` 每個 chunk 開新執行緒再 join），執行緒數由 `-threads T` 控制，
  預設 min(核心數, 4)。命令列、進度行、RESULT 格式和 cwsa 相同，最後一行是 `cpu:` 不是 `gpu:`。bestEver 已經用
  `tabu || pt`。MCQ 預算相同（1e7）。第二個 commit：MCQ 改成 detach 的執行緒（結束時不必等它）；backbone 已經有 M 個字時
  直接算完成（**GPU 版沒有這個處理，會改成 reseed**）；移除只對 GPU 有意義的 M 上限。
- harness 調整：`cpu_*` 方法加上 `-threads N`（沒加的話永遠只用 4 個執行緒，和 N 無關）；拿掉 OMP_PROC_BIND/OMP_PLACES
  （對 std::thread 沒有作用），OMP_NUM_THREADS 一律設 1；`parse_cwsa_log` 也認得 `cpu:` 行；README 和註解跟著改。測試 35/35 通過。
- 實測（CPU 版從 cpu-port 編譯到 `scratch/bin/cwsa_cpu`，不放 bin/；`20s_cpuport_20261121`，known_29，N=2，cpu-walks 64，20 s）：
  命令列有 `-threads 2`，effective_cpu_utilization 1.0，進度行有 1.8e6 moves/s，clean。TIMEOUT 時沒有 RESULT（rc -15），
  因為 CPU 版還沒處理 SIGTERM。這個吞吐量沒調參數，不能拿來比較。
- 要跟隊友說的：CPU 版缺 SIGTERM 處理、`-noreseed`、reseed 的 log；執行緒沒有綁核；pool heuristic 的 walk 數和 GPU 不同
  （max(walks, 2·threads) 對 GPU 的 512）；N=32 時每個 chunk 重開執行緒的開銷和 walks=64 的負載不均要留意。

## 11-21 晚：cwsa.cu 移植「backbone 已經是完整的解」（未 commit）

- 隊友的 CPU 版（cpu-port b06bd79）會處理 backbone 已經有 M 個字的情況（needN <= 0），GPU 版原本會掉進最後的 else，
  印出錯誤的「pool too large」訊息後 reseed，等於把現成的解丟掉。照 CPU 版的寫法移植：needN <= 0 時取 backbone 的前 M 個字
  當成完成（backbone 的字重量都是 w、兩兩距離 >= d、不會重複，結束時還會跑 verify()），印出「backbone of K words is already a code」。
  後面兩個分支拿掉多餘的 `needN > 0`。CPU 版的其他問題留給隊友處理。
- 編譯和 clang-format 都通過。frontier_27_8_8_776 重跑（`scratch/noreseed_test/v3_frontier_27.log`，`-dcore 5`，25 s）：
  pool search、MCQ、budget hit 後 reseed 都和改動前一樣，`best=19 bestEver=1`。
- **新的分支沒有實際觸發過**：elite walk 的共識字要湊滿 M 個非常少見，沒辦法在不加測試用掛鉤的情況下製造出來，
  只有檢查過程式碼。

## 11-21 晚：Set A／pilot 題目、推算的 portfolio、racecheck 修正（未 commit）

使用者的決定：Echols 在 4090 上跑（選項 A，和 proposal 一致）；portfolio 用推算的；不找 Rosin
（論文寫成「Echols = Rosin 的 bit-swap tabu 加上 seeding」，proposal 的 baseline 段落之後再改）；可以上網下載舊紀錄 code。

- **Set A／pilot**：從改進前的表格快照 `data/table/andw.html` 取出 41 格的舊紀錄值和連結。前 32 格和 LOG.md 的
  「表上紀錄」欄位一致。從 Brouwer 網站下載 41 個舊紀錄 code（`$BASE=16` 十六進位格式），全部驗證通過
  （字數、重量 w、沒有重複、最小距離剛好是 d）。依 proposal 排除 pilot 4 格、※ 非 maximal 5 格
  （41,8,7、46,8,6、51,8,6、52,10,8、55,10,8）、M > 3750 的 4 格（52～55,8,7），剩下 **28 格**，和 proposal 一致。
  - `benchmarks/echols/old_records.json`：每格的舊紀錄值、網址、原始檔 sha256、所屬集合和排除原因。
  - 原始檔放在 `data/seeds/brouwer_old/`（gitignored）。`prepare.py` 缺檔時會下載，sha256 不符就停止
    （有測試：移走一個檔案後重跑，重新下載的檔案和 manifest 都完全相同）。
  - manifest 從 23 題變成 55 題（多了 setA 28、pilot 4），原本的 23 題完全沒變。每題 L+1 的可解性以 `results/found/` 的證書佐證。
  - 10 s 實測（`10s_setA_inputs_20261121`，A(35,14,14)、A(62,10,8) M=3730、pilot A(57,10,8)）：echols 和 pt_dcore 都能讀取並正常執行。
- **推算的 portfolio**（`virtual_portfolios`）：同一 seed 的 pt、dcore 各取前一半時限。portfolio_pt_dcore：PT 在 T/2 內解出
  就用 PT 的時間，否則 T/2 + D-core 的時間（D-core 也要在 T/2 內解出）；portfolio_dcore_pt 順序相反。干擾狀態取實際用到的
  trial 中最差的；標示 virtual、記錄來源 trial；REPORT 和 merge 都會算。smoke 實測（`smoke_portfolio_20261121`）正常。
- **正確性檢查（proposal 的 Correctness 一節）**，用最終的 binary：
  - Steiner 7 題（A(8,4,4)=14 … A(21,8,5)=21）：tabu、pt、pt+dcore 全部在 0.3 s 內找到，verify.py 通過。annealing 要用預設的
    iters（-iters 1e12 時溫度幾乎不會降，找不到），改回預設後 7 題全部在 5 s 內找到。修完 poolStep 後再跑一次 pt+dcore，7 題全部通過。
  - `compute-sanitizer --tool racecheck`：
    - `-dcore 1`（tabu kernel）0 hazard。
    - `-pt -dcore 1` 找到 **poolStep 的資料競爭**：走 `if (key == ~0ull) continue;` 時，thread 0 可能已經在下一步開頭重設 shared 的 key，
      其他執行緒卻還在讀。寫入的是同一個值，實際上無害，但仍是資料競爭。修法：先讀進區域變數，加一個 __syncthreads 再判斷。
      修正後 racecheck 0 hazard（pool search 有執行到，pool 10）；frontier_27 的 D-core 行為和修正前相同。
    - reseedKernel 這次沒有執行到，但它和 tabuInit 共用 blockRestart（tabuInit 有通過 racecheck），檢查程式碼後沒有問題。LNS 的 kernel 沒有跑 racecheck。
- 測試 36/36 通過（新增 portfolio 的測試；manifest 測試改成檢查各組題數和證書）。

## 11-21 21:05：開始跑實驗 #1（調 walks），背景執行

- commit 271665d（工作目錄乾淨），GPU 空閒。開始前 15 分鐘的平均負載是 7.3（其他人剛跑完），開始時是 1.5。
- `scratch/run_tune_walks.sh` 用 `setsid nohup` 跑（PID 4140347，獨立的 session，session 斷掉也不受影響）：
  pilot 4 格 × pt_dcore × seed 1–5 × 300 s，`--cpu-workers 8`，walks 依序 512 → 1024 → 2048 → 4096，最後跑 merge.py。
  log 在 `benchmarks/echols/results/tune_walks.log`，結果在 `tune_walks_{512,1024,2048,4096}` 和 `tune_walks_merged`。
- 最壞 6.7 h（每個 walks 值 1.67 h）。注意：4 個 walks 值是在不同時段依序跑的，沒有交錯執行，要看 REPORT 的干擾標記。

## 11-21 21:10：LOG2.md 改成進 git

- 讓隊友知道我們在做什麼，從 `.gitignore` 拿掉 `docs/LOG2.md`（`AGENTS.md` 仍然 ignore）。提到隊友的地方不寫名字。
- 這時實驗 #1 還在跑。之後的 walks 值的 `provenance.json` 會記錄新的 commit（只有 `.gitignore` 和這份 log 不同，
  程式和 binary 的 hash 相同），commit 之前開始的則會記成 dirty（`.gitignore`）。

## 11-21 22:50：實驗 #1（-walks 調參）結果

- 設定：pilot 4 題，`pt_dcore`，seeds 1–5，300 s，`--cpu-workers 8`，GPU 0，walks ∈ {512, 1024, 2048, 4096}，
  四個 walks 依序跑（不是交錯），21:04–22:50。80 個 trial 全部 clean，沒有 interference。
  結果在 `benchmarks/echols/results/tune_walks_*`，合併表在 `tune_walks_merged/MERGED.md`。
- 每個 walks 20 個 trial 合計：

  | walks | 解出 | 合併 median TTS | PAR-2 (s) |
  |---:|---:|---:|---:|
  | 512 | 13/20 | ≈ 68 s | 239 |
  | 1024 | 18/20 | ≈ 49 s | 105 |
  | 2048 | 20/20 | ≈ 49 s | 51 |
  | 4096 | 19/20 | ≈ 40 s | 71 |

- 512 明顯最差（(57,10,8) 只解 2/5）。2048 是唯一全部解出、PAR-2 最低的；4096 的 median 較低，
  但 (33,8,7) seed 4 沒解出。每題只有 5 seeds，2048 和 4096 的差距不顯著。
- TTS 多半落在 30/40/50 s 附近，表示成功大多發生在 D-core 輪次（約每 10 s 一次），所以 median 的差距有 10 s 的量化。
- 決定：主實驗沿用預設 walks = 2048（全解出、PAR-2 最低，也和之前的設定一致）。

## 11-21 23:17：合併 main（CPU 版）、CPU 版 smoke test、開跑實驗 #2

- 把 `origin/main` 合進 `bench/monitoring`（`f064f75`），多了隊友的 `src/cwsa_cpu.cpp`、Makefile 的 `bin/cwsa_cpu`。
  沒有衝突，`cwsa.cu` 沒變，`bin/cwsa` 不用重 build。
- CPU 版 smoke test（`results/cpuport_smoke_20261121_2316`）：pilot (29,8,7)，`cpu_pt_dcore`，seeds 1–2，30 s，8 threads。
  harness 接得起來（約 7e6 moves/s，D-core 正常），30 s 內兩個都 TIMEOUT。
  **問題**：CPU 版沒有處理 SIGTERM，兩個 trial 都是 returncode -15、log 沒有 `RESULT` 行，best/bestEver 沒記到。
  它大約每 2 s 才檢查一次時間，所以幾乎每次都會在印 `RESULT` 前被 harness 的 SIGTERM 殺掉。
  要請隊友照 `cwsa.cu` 的 `gStop` 做法修（主迴圈、pool、MCQ 檢查旗標，收到就停並印 `RESULT`）。
- 實驗 #2（Set A 主實驗）背景開跑：`scratch/run_setA.sh`，28 題 × echols,gpu_tabu,pt,dcore,pt_dcore × seeds 1–5，
  300 s，`--cpu-workers 8`，walks 2048，GPU 0，commit `f064f75`。700 trials，上限 58.3 小時。
  輸出 `results/setA_main`，log `results/setA_main.log`。跑完之前不要在 `~/pp_final` 合併、切 branch 或重 build。

## 11-27 15:30：實驗 #2（Set A 主實驗）結果

- 11-23 06:17 跑完，700/700 trials（加上 virtual portfolio 共 980 列），commit `f064f75`，輸出 `results/setA_main`。
  635 clean、65 unknown、0 interference。unknown 全部是 1 s 內就解出的 trial（nvidia-smi 每秒取樣，
  來不及看到 process），不是干擾；這些秒解的 trial 不適合拿來比速度。
- 每個方法 28 題 × 5 seeds = 140 trials 的成功數：

  | 方法 | 成功 trials | 至少解出 1 次的題數 | 5/5 的題數 |
  |---|---:|---:|---:|
  | portfolio_pt_dcore（virtual） | 110 | 26 | 19 |
  | portfolio_dcore_pt（virtual） | 110 | 26 | 19 |
  | pt_dcore | 96 | 24 | 15 |
  | dcore | 89 | 22 | 13 |
  | gpu_tabu | 81 | 20 | 12 |
  | pt | 70 | 18 | 12 |
  | echols | 44 | 12 | 5 |

- 題目層級 paired Wilcoxon（每題成功次數，exact，zero-difference 丟掉；自己寫的，機器上沒有 scipy）：
  pt_dcore vs portfolio：好 1／差 10／平 17，p ≈ 0.0098（兩種順序一樣）；vs pt：11/0/17，p ≈ 0.001；
  vs echols：18/4/6，p ≈ 0.0009；vs dcore：8/10/10，p ≈ 0.74；vs gpu_tabu：12/6/10，p ≈ 0.18。沒有做多重比較校正。
- **主假設不成立**：proposal 的主檢定是 PT + D-core 對 portfolio，結果是 portfolio 顯著比較好。
  原因看起來是 pt 和 dcore 互補（例如 (35,14,14)、(45,8,6)、(49,8,6)：pt 0/5、dcore 5/5；(30,8,7)、(31,8,7)：pt 5/5、dcore 0/5），
  而 pt_dcore 在 dcore 擅長的題目上常常輸給單獨的 dcore（(35,14,14) 0/5 vs 5/5）。
  注意 portfolio 是 virtual（沒算重啟成本，約 1 s 以內），結果偏樂觀，要寫進論文。
- 隊友在 GitHub 上也跑了 Set A（因為前幾天這台連不到），之後可以和這份互相對照。
- 和隊友 Set A（`docs/benchmark-report-2026-11-26.md`，在 Murphy 跑，方法分開 run、GPU 方法大多標 interference）對照，
  總成功數很接近：echols 44 vs 42、gpu_tabu 81 vs 73、pt 70 vs 69、dcore 89 vs 85、pt_dcore 96 vs 98；
  逐題完全相同的題數 26、21、27、16、26 / 28。dcore 差最多：(29,8,8) 我們 0/5、他 5/5；(63,8,6) 我們 5/5、他 0/5；
  (58,8,6) 我們 0/5、他 3/5。兩邊 `cwsa.cu` 的 hash 相同，原因未知（GPU 非決定性或題目對應），要跟隊友確認。
  我們這份是同機交錯、幾乎全 clean；他的報告還沒有 virtual portfolio，我們有，而且 portfolio 贏 pt_dcore。

## 11-27：contribution 收斂提案

- 新增 `docs/contribution-proposal.md`（討論用，尚未成為研究共識）：把論文收斂成「D-core 是接在 GPU 平行 local search
  後面的一步」，主表用引擎（tabu／PT）× 有無 D-core 的 2×2 加上 virtual portfolio，Echols 當外部參照，
  CPU port、ablation 當補充，LNS 延後。數據來自本機 `setA_main`。
- 額外算的檢定（題目層級 exact Wilcoxon）：tabu → tabu+D-core 10/7/11，p ≈ 0.46；portfolio 對 tabu+D-core 8/0/20，
  p ≈ 0.008；每題挑最好單一 GPU 方法的 oracle 為 119/140。

## 11-27 晚：main 新的兩個 commit（`f838dab`、`f2f734e`）對我們的影響

- 隊友把四個 GPU 方法的實作「對齊」：tabu 用固定大小 near list + bit-sliced scan + 256 threads（M=3731 時快約 6.7×，
  原本 shared memory 讓 occupancy 只有 8.3 %）；PT 大 M 改 block-per-walk（check.sh 驗證軌跡相同）；
  D-core 在 GPU pool heuristic 前先做 1e5 節點的精確檢查（`-noquick` 還原）、枚舉變快、pool 排序；
  LNS 改用 ColorClique；`-time` 到時也設 `gStop`。量測在 `benchmarks/throughput/README.md`。
- 我們先前的修改（gStop、poolStep race、complete backbone、`-noreseed`）都還在。harness 沒改，合併不衝突。
- **影響**：`setA_main` 和隊友的 Set A 都是舊版實作，tabu 在大 M 被實作效率拖累，所以 Q1（tabu 加 D-core 不顯著）
  和 portfolio 的結論都可能改變，要用新版重跑 Set A 才能下結論。`pt_dcore_nopool`（`-dgpu 0`）的意義也變了：
  quick check 已經讓多數輪次跳過 GPU heuristic。CPU port 沒跟上，`cpu_pt_dcore` 不能和新 GPU 結果當同等實作比較。
- L+1 ≤ 3750 的限制在新版已經不存在：tabu near list 改成固定容量（`-nearcap 512`，超過的部分放 global memory），
  上限變成 M ≤ 65535 加上 shared memory 是否夠用。實測：用 main 的 `cwsa.cu` 編到 `scratch/newmain/`（不動 `bin/`），
  A(64,8,7) 10508 → 10509（117 題裡最大），25 s，2048 walks，seed 1：tabu+D-core 和 PT+D-core 都正常結束並印出 `RESULT`
  （bestEver 1，沒解出），D-core 枚舉約 1.6 s，GPU 記憶體約 6.5 GB。所以 117 題只排除 pilot，剩 113 題
  （34 題看過：Set A 25、疑似非 maximal 5、原本因大尺寸排除的 (52..55,8,7) 4；79 題沒看過）。
  `gpu_tabu` 和 Echols 在大 M 時還沒測。
