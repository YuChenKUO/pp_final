# LOG

12-02 以前的紀錄（含 Phase 1、Set A 的數字）已封存到 `~/cw-archive/docs-2026-12-02/LOG.md`，不要再引用。

## 12-02：封存 Phase 1 與 Set A，論文改為待補

- 使用者判定 Phase 1（同步 D-core、10^7 節點預算）與 Set A 的結果會誤導，原始資料封存到 `~/cw-archive/phase1-old/`，過時文件與清理前的 `paper.tex` 封存到 `~/cw-archive/docs-2026-12-02/`。`paper.tex` 中相關數字、表格與圖改為 `\pending{}`。
- 保留：`phase1_candidates.json`（125 題清單）、`phase1-cpu8*`（CPU port）、`phase1-echols-rerun-*`。
- 進行中的新實驗（非同步 D-core，`-dcore 10 -clique-budget 1000000`，binary `cwsa-6794cb6`）：
  - `pairs6`：125 題，`gpu_tabu:dcore_b1m` 與 `pt:pt_dcore_b1m`，Leibniz L1/L2/L5、Turing T1/T2/T5（`~/cw-pairs-leibniz`）。
  - `pairs7-m1`：`gpu_tabu:pt_dcore_b1m` 同時配對，(10,7) 18 題與 (10,8) 19 題交錯，meow1 GPU 2（獨占 4090，`~/cw-pairs` on meow1），約 15 小時。
  - Ablation（`~/cw-ablation`，binary `cwsa-718589f`）：slot D、L3、Lb 進行中；slot J 因 Joule 12-01 約 22:15 重開機中斷，m6tabu_ro 的 `old233_62_10_8` 及 m6tabu_si、m3pt_e5、m3pt_e7 尚未跑。

## 12-02：B2 consensus ablation 與 slot J 補跑

- 新增 `-dcore-single-matched`（commit 33cb59b）：從最好那條 walk 取 backbone，再隨機刪字到不超過同一回合 consensus backbone 的大小，兩者依同一個 θ 排程縮小，只差在固定哪些字（回應 critique M7）。Murphy GPU 2 冒煙測試正常（backbone 901 → 896 → 890 隨 θ 縮小）。
- B2 實驗：`~/cw-b2/run_b2.sh`，(10,8) 19 題分兩半 × PT/tabu，與完整 D-core 同卡配對，5 seeds、300 秒。
- Slot J 補跑：`~/cw-ablation/run_abl_J2.sh` 在 Joule，原 binary `cwsa-718589f`。
- 需要乾淨獨占機器的量測（kernel 重複量測、roofline、CPU/GPU throughput）先不做。
- 02:05 B2 開跑：PT a 在 Leibniz GPU3、PT b 在 Espresso、tabu a 在 Dijkstra（共用）、tabu b 在 Turing GPU0（共用）。Murphy GPU 2 已被別人占用。
- 約 02:00 Lebron 連不上（No route to host），slot Lb 的 m3pt_e5 中斷、m3pt_e7 未跑（`old233_50_10_8`、`old233_58_10_8`），待補跑。
- Phase 1 原始資料（約 253 MB、15,273 檔）已封存到 `~/cw-archive/phase1-old/` 並逐檔 md5 驗證；`docs/` 的封存副本與 commit 06be282 一致。

## 12-02 08:50：Murphy 補跑 slot J、Lb 與 tabu 預算掃描

- Slot J2（Joule）的 log 約 02:12 起停止，Joule ssh host key 驗證失敗，視為中斷；Lebron 仍 No route to host。
- `~/cw-ablation/run_catchup.sh`（binary `cwsa-718589f`，設定同 `run_abl.sh`），Murphy 4090：
  - GPU 0（CPU 0-3）`catchup`：`abl-m3pt_e5-Lb2`（`old233_58_10_8` seed 3-5）、`abl-m3pt_e7-Lb`、`abl-m6tabu_ro-J3`（`old233_62_10_8` seed 5）、`abl-m3pt_e5-J`、`abl-m3pt_e7-J`、`abl-m6tabu_si-J`。
  - GPU 2（CPU 12-15）`abl-m3tabu_e5-M`：`dcore_b1m:dcore_b1e5`，(10,8) 19 題。
  - GPU 3（CPU 28-31）`abl-m3tabu_e7-M`：`dcore_b1m:dcore`（預設 10^7），(10,8) 19 題。
- CPU 避開 `phase1-cpu8b1m` 使用的 4-11、20-27 及其 SMT sibling。GPU 1 為他人占用。

## 12-02 10:50：A1 配對實驗（pairs6、pairs7）完成

- `pairs6` 6 個 slot 與 `pairs7-m1` 跑完。pairs6 有 20 個 trial 開跑時因共用 GPU 的 CUDA OOM 失敗（51_8_6、64_8_7、29_8_7、42_8_8、43_8_8、64_10_8），以 `~/cw-pairs-leibniz/run_pairs6_fix.sh` 在 Leibniz GPU 4、5（閒置 3090）整對重跑 15 對，輸出 `pairs6-L{A,B}fix-*`；分析時以重跑取代原 pair，最後 0 個無效 trial。
- pairs7 原始結果從 meow1 複製到 `~/cw-pairs-meow1/pairs7-m1`。
- 新增 `docs/results/pairs_analysis.py`、`pairs-trials.csv`、`pairs-summary.md`。主要結果（107 題 primary，每組 535 對）：PT+D-core 對 PT +11.6 pp（p = 6e-15）；tabu+D-core 對 tabu 整體 +2.1 pp（不顯著），(10,8) +17 pp（13:0，p = 2.4e-4）；pairs7 中 PT+D-core 在 (10,8) 勝 tabu、在 (10,7) 輸 tabu。細節見 `pending_experiments.md` Updates。
- interference flag 會把同卡配對的另一側算成 foreign GPU process，不能單獨當外部負載指標。
- 排除配對另一側後的外部干擾：Turing slot 100% 的 trial 有別人的 GPU process，Leibniz 39–82%，且 Leibniz 分配核心或 SMT sibling 上別人的 CPU 負載中位數約 78%；pairs7 沒有外部 GPU process。
- 約 11:30 開 `pairs8-m1`（`~/cw-pairs/run_pairs8.sh`，meow1 GPU 2，CPU 24–27，binary `cwsa-6794cb6`）：`gpu_tabu:pt_dcore_b1m` 直接配對，(8,7) 26 題 × 5 seeds，用來確認 pairs6 中 PT+D-core 在 (8,7) 勝過 tabu 的結果，約 6–10 小時。

## 12-02：論文補上 A1 主結果與 portfolio

- `paper.tex` 填入：摘要與 intro 主結果（新增 Portfolio 貢獻）、§5.1 配對與統計（硬體寫為共用 cluster 的 3090，直接配對為獨占 4090）、§5.2 成功數隨時間、§5.3 Table `tab:regime` 與配對區間、§5.6 portfolio、限制、結論。
- Portfolio 固定為 tabu 150 s → PT+D-core 150 s，由 trial 紀錄模擬：285 vs tabu 254（36:5，p = 8e-7）；對照 tabu→tabu（換 seed）256、tabu→PT 258，因此增益來自 D-core。(10,13) 少 1 次，五個大組都沒有變差。
- 仍為 `\pending`：(8,7) 獨占 GPU 直接配對（pairs8 跑中）、portfolio 實跑、Echols、ablation、D-core 回合機制、M2/M6、near-subset 組。
- 模擬審稿（另一個 session）後修正論文：p 值改為 target 層級的 Wilcoxon signed-rank（五個 seed 算一個觀察值）。PT+D-core 對 PT 仍顯著（28:2 個 target，p = 2.6e-7），portfolio 對 tabu 仍顯著（20:4，p = 3e-4）；tabu+D-core 在 (10,8) 變為 p = 0.06（5:0 個 target），從摘要移除。Portfolio 對 tabu+D-core（265）不顯著（p = 0.06），把「勝過最強單一 engine」改為「勝過 plain tabu」。Engine 依 (d,w) 反轉以 Mann-Whitney 交互作用檢定：pairs7 p = 0.04、pairs6 p = 0.008。Portfolio 沒有開跑前的 commit 紀錄，改寫為事後選擇並列出全部六個 50/50 組合（Holm 校正後僅 tabu+D-core|PT+D-core 對 tabu+D-core 顯著）；(10,8) 假設可引 commit 718589f（12-01 21:10，早於 pairs6 開跑）。

## 12-02 13:00：Murphy 狀態與 B4 tabu 10^7 重跑

- Murphy 的 GPU 實驗都已結束：catchup（slot J、Lb 補跑）、`abl-m3tabu_e5-M` 正常完成。`abl-m3tabu_e7-M` 有 162/190 個 trial 因 Murphy GPU 3 被他人占滿記憶體而 CUDA OOM，作廢。
- 以 `~/cw-ablation/run_e7_rerun.sh` 整組重跑 `dcore_b1m:dcore`（(10,8) 19 題 × 5 seeds）：前半在 Leibniz GPU 3（3080，CPU 4–7，`abl-m3tabu_e7-L3`），後半在 Leibniz GPU 2（3090，CPU 60–63，`abl-m3tabu_e7-L2`），binary `cwsa-718589f`。
- Murphy 上只剩 CPU 實驗 `phase1-cpu8b1m-S0/S1`（13:00 時 251/315、234/310）。
- 第二輪模擬審稿後修正論文（只改文字）：
  - 統計方法統一改為 target 層級的 sign-flip permutation test。原本的 Wilcoxon 在 ties 很多時，exact 版和常態近似差很多：(10,8) tabu 分別是 0.062 和 0.034。
  - 重算後：PT+D-core 對 PT 為 p = 2e-6；各組方向一致，但 Holm 校正後沒有一組單獨顯著。tabu 整體 p = 0.42。(10,7)/(10,8) 反轉的交互作用：pairs7 p = 0.02、pairs6 p = 0.004。shared GPU 上 (8,7) tabu 對 PT+D-core 是 7:2 個 target，p = 0.15。
  - §5.1 寫明哪些是 confirmatory（各 engine 有無 D-core 的整體比較、(10,8) tabu 假設），其餘都是 exploratory。
  - hu10 改為只寫 D-core 對兩個 engine 都有幫助，不再說「順序相同」。
  - 時間預算段落移到 §5.3，加上四種設定的累積數字，不再寫因果。
  - Portfolio：寫明 60/120 秒是 30+30、60+60；對 plain tabu 經六組 Holm 校正後 p = 0.002；「需要 D-core 在第二階段」改為「至少一個階段要有 D-core」。摘要和 intro 標明 exploratory，並寫出對 tabu+D-core 不顯著。
  - (10,8) 假設寫明來自同一批題目的早期開發 run，所以不算獨立確認。
- 第三輪模擬審稿後修正：
  - 開跑前的 commit 718589f（12-01 21:10）的 `missing_experiments.md` 已寫明配對設計，以及「虛擬組合（Tabu → PT+D-core 對 Tabu → PT）」；同一個 commit 的 `benchmark.py` 也已把虛擬 portfolio 定義為各半預算。所以 portfolio 和它對 tabu→PT 的比較屬於事前規劃，上一輪寫成「事後選擇」是錯的，已改回。
  - Confirmatory 定為四項並做 Holm 校正：PT 整體 exact p = 2.1e-7（DP 完整枚舉，校正後 8e-7）、tabu 整體 0.42、tabu (10,8) 0.0625（5 個 target 時可達的最小值，校正後 0.125）、portfolio 對 tabu→PT 7e-4（校正後 0.002）。
  - 正文直說 D-core 對 tabu 沒有得到確認的效果。補上 portfolio 在 60/120 秒對 tabu+D-core 的比較（224 對 220、246 對 260）。Holm 的數字都標明是 adjusted p。「至少一個階段」改為只是點估計上的觀察。
- 第四輪模擬審稿後修正：
  - 更正上一筆：718589f 的 `benchmark.py` 只定義了 `portfolio_pt_dcore`、`portfolio_dcore_pt`，只能證明「各半預算、第二個方法從 seed code 重跑」這條規則是事先寫好的，證明不了成員。成員 tabu→PT+D-core 的唯一證據是 `missing_experiments.md` 第 131 行。
  - 已查證論文資料只來自 pairs6（12-01 約 21:30 開跑，最早的 trial 檔案 21:32）、OOM 補跑（12-02 09:14 起）、pairs7-m1（12-02 01:22 開跑），全都晚於 718589f（21:10）；meow1 20:35 開跑的 pilot（`pairs-gpu*`）沒有使用。
  - 論文中的「planned before the runs」改為「pre-specified before the runs reported here」，並寫明 (10,8) 假設和 portfolio 都是在同一批題目的早期開發 run 之後才選的，所以不獨立。
  - §5.6 改為先陳述計畫中的 portfolio，互補性的數字改成事後描述。
  - §5.1 加上「計畫原文可在審稿後向作者索取」。

## 12-02 14:00：ablation 分析、portfolio held-out 檢查，並開跑實際 portfolio 與 Echols 重跑

- `docs/results/ablation_analysis.py` → `ablation-trials.csv`、`ablation-summary.md`。19 題 (10,8)，每組 95 對，exact sign-flip test：
  - B2 consensus 對 size-matched single walk：PT 64 對 46（0:8 個 target，p = 0.008），tabu 66 對 54（1:5，p = 0.16）。
  - B3 completion 對 reseed-only：PT 65 對 47（0:7，p = 0.016），tabu 64 對 53（0:6，p = 0.031）。
  - B4 預算：PT 的 1e5/1e7 與 1e6 幾乎相同（p ≥ 0.5）；tabu 1e5 為 65 對 60（4:0 偏向 1e5，p = 0.125）。tabu 1e7 正在 Leibniz 重跑。
- `docs/results/portfolio_cv.py` → `portfolio-cv.md`：在訓練資料上從 4 個單一設定和 6 個 portfolio 選最好的，拿 held-out 資料評估。
  - Leave one seed out：293 對只選單一設定的 265（18:1 個 target，p = 3e-4）。
  - 200 次隨機 5-fold target 切分：平均 291.6 對 254.0，p 中位數 9e-5，最大 0.046。
- `benchmark.py` 新增實際的兩階段 method `portfolio_tabu_pt`、`portfolio_tabu_pt_dcore_b1m`（先跑 tabu 一半預算，若沒解出，在同一個 trial 內從 seed code 以剩餘時間跑第二個 engine），並加上測試（commit 5ae4ad7）。
- 實際 portfolio：`~/cw-port/run_port.sh`，配對 `portfolio_tabu_pt:portfolio_tabu_pt_dcore_b1m`，107 題 primary，新的 seed 6–10，binary `cwsa-6794cb6`（與 pairs6 相同）。分在 Leibniz GPU 4、5（CPU 44–47、52–55）和 Turing GPU 0、2（CPU 40–43、48–51），輸出 `port-{LG4,LG5,TG0,TG2}`，約 14:00 開跑。
- C6 Echols：已有 11/29 的 `phase1-echols-rerun`（core 4–11，125 題 × 5 seeds）。為了和 C5 同條件，`scratch/run_echols_after_c5.sh` 會在 C5 結束後自動以相同的兩個 socket（4–11、20–27）、相同題目分配重跑，輸出 `phase1-echols8-S{0,1}`，約一天。
- Ablation 寫入論文 §5.4（Table `tab:ablation`）、摘要和 intro。寫明 19 題 (10,8)、95 對、GPU 混用但只做 pair 內比較；ablation 屬 exploratory，7 個比較經 Holm 校正後沒有一個 < 0.05，因此以方向和 per-target 的一致性來解讀。tabu 1e7 仍標 `\pending`。
- Reviewer 要求列出所有剩餘實驗（清單已傳給 reviewer session）。順手修正：sign-flip 檢定全部改為 DP 精確計算（只有一個 Holm 值 0.052 → 0.051）；交互作用檢定註明 2×10^5 次 permutation；quick check 固定 10^5 nodes，所以 10^5 節點的 ablation 實際上等於拿掉非同步 host search，§5.4 已寫明。tabu 的 single walk 與 reseed-only 都是 64 對 53，是兩組不同配對的巧合，不是複製錯誤。

## 12-03 11:30：填入 D-core 回合統計、2,000 字門檻與 portfolio 實跑

- `docs/results/dcore_rounds.py` → `dcore-rounds.md`：pairs6 primary 107 題、兩個 D-core engine 各 535 個 trial 的 stdout log。每題都是 \(M=L+1\)；第一個 backbone 的 k 中位數 PT 2、tabu 1（44%／79% 的 trial 第一個 backbone 等於 L 個字）；所有回合 k 中位數 28／25，|B|/L 中位數 0.97。Log 沒有記錄 backbone 內容，所以無法得知其中有多少是未被替換的 seed 字，論文照實寫。
- 2,000 字門檻：1,001–2,000 字的 pool 共 1,516 個，host clique 只確定 32 個，其餘都撞到 10^6 預算；這區間貢獻 131 次 completion 中的 9 次，全由 GPU heuristic 完成。論文寫明門檻是開發時設定、未調。
- Portfolio 實跑 port2（meow1 4090 ×3 獨占、Murphy GPU 0 共用，seed 6–10，binary `cwsa-6794cb6`）：`old233_64_8_7` 的 5 對因 Murphy 上的 OOM 失敗，已在 meow1 GPU 2 整對重跑（`port2-fix`，兩側都 TIMEOUT）。複本在 Murphy `/data1/ernestii26/cw-results/port2/`。`docs/results/port2_analysis.py` → `port2-summary.md`：tabu→PT+D-core 302 對 tabu→PT 281（535 對，13:4 個 target，p = 0.017），與 confirmatory 比較的方向一致。
- 論文 §5.6 補上 held-out（leave-one-seed-out，`portfolio-cv.md`）與實跑結果；為維持正文 10 頁而精簡文字。只剩 56 個 bound 的 `\pending`，由 reviewer session 處理。

## 12-03 16:10：W4 不用 walk 的 baseline

- 新增 `-rand-repair r0`（commit 0b16a94，binary `cwsa-0b16a94`）：不跑 walk、不用 consensus。每回合從起始碼隨機移除 r 個字，用 D-core 的 completion（GPU pool 枚舉、GPU heuristic、10^6 節點 clique）。r 從 1 開始，backbone 被證明 dead 就乘 1.5，pool 超過 2,000 字就乘 0.8。另一個 baseline 是既有的 `lns`（`-lns 6`，依衝突選字、精確修補）。
- meow1 GPU 2（只用這一張），先 4 個 job，15:10 依使用者要求改成 16 個 slot（`run_rr2.py`），16:05 跑完。共 280 個 trial，沒有無效的。原始資料在 Murphy `/data1/ernestii26/cw-results/rr/`。
- `docs/results/rr_analysis.py` → `rr-summary.md`，依 target、seed 對照 pairs6：
  - (10,8) 19 題：rand repair 45/95、LNS 40/95、tabu 52、PT 46、tabu+D-core 68（對兩個 baseline 都是 8:0，p = 0.008）、PT+D-core 66（p ≤ 0.014）。
  - 12 題 throughput：rand repair 6/60、LNS 16、tabu+D-core 22、PT+D-core 20。
- 論文 §5.4 新增段落「Repair without walks」，貢獻列表補一句。使用者表示不需說明同卡同時跑幾個 job。

## 12-08：rebuttal 實驗整理

- 寫了 `docs/rebuttal_experiments.md`，整理 E1、E1b（15m/1h/3h）、E2、reseed 統計、D-core 例子，給組員寫 rebuttal 用。
- E1b-3h 到第 15/17 格，新增超過現表：A(46,8,6) 605、A(58,8,6) 1238、A(49,10,8) 1048。
- reseed 統計（`docs/results/reseed_counts.py`）：tabu+D-core 的 216 個 walk 解出中，193 個在第一輪 D-core 之前，0 個在 reseed 之後。
- E2 原始檔：ws2、ws3 的 /tmp 只剩空目錄，ws5、ws6 已不存在；只有 ws4 完整，已備份到 Murphy `cw-results/e2/`。
- E1、E1b、E1b-1h 和 GPU 監控 log 備份到 Murphy `cw-results/bounds/`。
- 清理 workspace：論文用的 benchmark 結果（Echols baseline、CPU 8 核、port2-TG2、samehost）備份到 Murphy `cw-results/echols/`；
  47 個舊的 Phase 1／Set A／pilot 結果搬到 `cw-results/old-benchmarks/`（207 MB）；review 稿移到 `docs/reviews/`；
  刪除 `draft_gpu_tabu_ppopp.tex`、`rebuttal_draft.md`（被 `rebuttal_experiments.md` 取代）、scratch 舊腳本和快取。

## 12-09：E1b-3h 跑完

- 01:26 全部 17 格跑完（每格 10,800 秒求解時間，meow1 GPU 2，約 23% 的時間有其他使用者）。最後三格：A(30,8,8) 1179（PT+D-core，第 6,566 秒），A(31,8,8)、A(47,8,7) 沒有進展。
- 合計 5 格超過現表，共多 7 個字：A(45,8,6) 589、A(46,8,6) 605、A(58,8,6) 1238、A(49,10,8) 1048、A(30,8,8) 1179；其餘 12 格沒有進展。
- 結果備份到 Murphy `cw-results/bounds/e1b3h/`；`docs/rebuttal_experiments.md` 第 2 節已更新。

## 12-09–12-10 消融重跑（RTX 4090）

- 23:02 在 meow1 GPU 3（RTX 4090，UUID GPU-d8561bf9-...，當時完全閒置；GPU 2 被其他使用者占用）開始 `~/cw-rr/run_abl_ded.sh`，
  CPU 24-27。重跑 (10,8) 19 個 target × 5 seed、每對 300 秒，用原本的 binary（B2：cwsa-33cb59b；B3：cwsa-718589f）。
- 順序：B2 PT → B3 PT → B3 tabu → B2 tabu，輸出 `~/cw-rr/results/ded-*`；`ded_gpumon.log` 每分鐘記錄 GPU 3 上的所有 process，用來確認獨占。
- 12-10 13:21 B2 tabu 剩下的 case 63、64 移到 Murphy GPU 2、3（`/data1/ernestii26/abl-ded` worktree，同一個 binary），meow1 在 13:59 進入 case 63 時停止。
- 結果（`docs/results/ablation_ded_analysis.py`）：B2 PT 67 vs 46（p = 0.0039）、B3 PT 65 vs 47（p = 0.020），重現原始結果；
  B3 tabu 64 vs 52（p = 0.125，原始 p = 0.031）、B2 tabu 64 vs 55（p = 0.22），方向相同但不顯著。
- 結果備份到 Murphy `cw-results/ablation-ded/`。
