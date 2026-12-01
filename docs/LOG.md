
## 12-01：大題的降預算與 overlap 測試（meow1 GPU 3）

- Phase 1 裡 CPU 補出碼的 4 個大題（M 3,731–7,392）：只降預算到 10^6 結果和原設定相同；overlap 兩次結果相同，但補完晚一個間隔套用，每題慢 1–2.5 秒。
- 長時間卡在 D-core 的 4 個大題（見 [missing_experiments.md](missing_experiments.md) 第 6 項）：只降預算快 2–7 倍且結果相同；overlap 再多省 2–15 秒。

## 12-01：Set A 與 Phase 1 的設定差異

- 18 個共同題、每方法 90 次的 300 秒成功數：Set A（按秒觸發 `-dcore 10`）PT+D-core 65、Tabu 46；Phase 1（deterministic 每 20,000 步）PT+D-core 47、Tabu 57。原版 PT 53 對 54 幾乎不變。
- 原版引擎 10 秒走的步數：Tabu 中位 122k（24k–346k），PT 中位 696k（19k–5.1M）。Phase 1 的 20,000 步間隔對 PT 中位約 0.3 秒觸發一次。
- 56 個下界的產生方式：`scripts/auto_push.py` 用 `-dcore 10`；`logs/attempts.tsv` 有 33 個最終步的紀錄（PT+D-core 22、Tabu+D-core 8、跨批次 3）。

## 12-01 20:35：成對計時實驗開跑（meow1）

- 程式：branch `dcore-clique-budget` commit `6794cb6`，binary sha256 `1e42f660…`，放在 meow1 的 worktree `~/cw-pairs`（meow1 沒有 GitHub 權限，用 git bundle 複製）。
- 設定：`--pairs gpu_tabu:dcore_b1m,pt:pt_dcore_b1m --seconds 300 --cpu-workers 4`。D-core 用按秒觸發 `-dcore 10` 加 `-clique-budget 1000000`；每對在同一張 GPU、同一題、同一 seed 同時跑，各 2 顆核心。
- GPU：0（4090）、4、5（3090），以 UUID 指定。題目分配在 `~/cw-pairs/assign.json`：每張卡先跑與 Set A 共同的 18 題（5/6/7 題），再跑其餘 107 題，依 Phase 1 耗時平衡。
- 輸出：`~/cw-pairs/benchmarks/echols/results/pairs-gpu{0,4,5}-{a,b}`。共同題約 10–12 小時內跑完（上限），全部約 1–1.5 天。
- 同一時間 meow1 GPU 2 上有我們帳號的 Phase 2 `portfolio.py`，GPU 3 是其他使用者。

## 12-01 晚：處理 reviewer critique

- meow1 GPU 2 上的 Phase 2 `portfolio.py` 已停止（不在論文範圍內）。
- 新增 ablation 旗標 `-dcore-reseed-only`、`-dcore-single`（`src/cwsa.cu`），對應的 benchmark 方法已加入，54 個 benchmark 測試通過。
- 新增 [rebuttal_analysis.py](results/rebuttal_analysis.py)，從凍結的 Phase 1 資料重算。主要發現：d=10、w=8 的 19 題中，Tabu+D-core 68、PT+D-core 69，plain tabu 54（各 95 次），配對增益 +14.7、+15.8 pp，經 Bonferroni 校正後仍顯著。這是 hybrid 勝過 plain tabu 的 regime（critique M2）。
- 論文依 critique 修改，對照表和留給組員量測的項目見 [missing_experiments.md](missing_experiments.md) 的「Rebuttal 處理狀態」。
