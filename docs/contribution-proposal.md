# 提案：把論文收斂到一個 contribution

狀態：**討論用提案（2026-11-27）**，尚未成為研究共識。若採用，再由維護者更新 [研究共識](research-scope.md) 與 `paper.tex`。
數據來源：本機 sslab-rtx4090 的 Set A 主實驗 `benchmarks/echols/results/setA_main`（commit `f064f75`，700 trials，
五方法在同一個 job 內逐 (case, seed) 交錯執行，635 clean／65 unknown／0 interference；unknown 全是 1 秒內解出、
監測來不及取樣的 trial）。細節見 [LOG2.md](LOG2.md) 11-27 條目。

## 問題：方法太多，主張不清楚

目前文件同時列出 GPU tabu、tabu+D-core、PT、PT+D-core、LNS、Echols、CPU PT+D-core、portfolio 與兩個 ablation。
若每個都當成「方法」，論文會變成一張大排行榜，而 Set A 的數據也已經顯示「PT+D-core 最好」這個說法站不住
（等時間 portfolio 更好，見下）。

## 提案：一個方法、兩個問題

**Contribution：跨 walk 共識補完（D-core）是一個可以接在 GPU 平行 local search 後面的步驟。**
tabu 與 PT 只是產生 walks 的搜尋引擎（可替換），Echols 是外部參照，其他都是補充。

> 一句話版本：D-core 接在 PT 上，28 題沒有一題變差，成功次數 70 → 96（p ≈ 0.001）；接在 tabu 上效果不一定。
> 兩種引擎擅長的題目不同，因此把時間平分給 PT 和 tabu+D-core 的 portfolio 最好（110/140；Echols 44/140）。

### Q1：D-core 有沒有用？（引擎 × D-core 的 2×2 設計）

| | 沒有 D-core | 有 D-core | 題目層級：好／差／平 | exact Wilcoxon p |
|---|---:|---:|---|---:|
| tabu | `gpu_tabu` 81/140 | `dcore` 89/140 | 10 / 7 / 11 | 0.46 |
| PT | `pt` 70/140 | `pt_dcore` 96/140 | 11 / 0 / 17 | 0.001 |

這四個 CLI 方法不是四個獨立方法，而是兩個因子（引擎、有無 D-core）的四個組合。

### Q2：PT 與 D-core 合作，比等時間分開跑更好嗎？

| 比較 | 成功次數 | 題目層級：好／差／平 | exact Wilcoxon p |
|---|---:|---|---:|
| `portfolio_pt_dcore` 對 `pt_dcore` | 110 對 96 | 10 / 1 / 17（portfolio 較好） | 0.010 |
| `portfolio_pt_dcore` 對 `dcore` | 110 對 89 | 8 / 0 / 20（portfolio 較好） | 0.008 |

- portfolio = 前 150 秒跑 PT；沒解出就從同一份舊 code 重新開始跑 tabu+D-core 150 秒。兩段不交換資訊。
  它是 virtual：由同 (case, seed) 的 `pt`、`dcore` 紀錄推算（`benchmarks/echols/benchmark.py` 的 `virtual_portfolios`），
  未計第二段啟動開銷（約 1 秒內），略偏樂觀。兩種順序的成功次數必然相同，只報 PT 在前的版本。
- portfolio 是原 proposal 事先指定的對照組（不是看過結果才挑的），而且是固定規則、不偷看答案的普通演算法；
  同資源下它的對照意義是「不合作、只分時間」。事後挑每題最好方法的 oracle 為 119/140，不能當方法比較。
- 結論：**沒有證據顯示 PT 和 D-core 有協同效果**；portfolio 贏是因為引擎互補，例如：

  | 題目 | PT | tabu+D-core | portfolio | PT+D-core |
  |---|---:|---:|---:|---:|
  | (30,8,7) | 5/5 | 0/5 | 5/5 | 5/5 |
  | (35,14,14) | 0/5 | 5/5 | 5/5 | 0/5 |
  | (49,8,6) | 0/5 | 5/5 | 5/5 | 3/5 |

- 注意 portfolio 本身也含 D-core（接在 tabu 上），所以它推翻的是「PT+D-core 協同」，不是 D-core 本身；
  D-core 的價值看 Q1。

Holm 校正（上面四個檢定）後，PT→PT+D-core、portfolio 對 PT+D-core、portfolio 對 tabu+D-core 仍低於 0.05。

## 其他方法的位置

| 角色 | 方法 | 論文中的位置 |
|---|---|---|
| 主表 | tabu、tabu+D-core、PT、PT+D-core、portfolio | Q1、Q2 |
| 外部參照 | Echols（44/140） | 主表最後一列；系統比較，不是同硬體加速比 |
| 補充：硬體 | CPU PT+D-core | 一小節：GPU 吞吐量約為 CPU 的 70–140 倍（隊友報告） |
| 補充：D-core 內部 | `pt_dcore_noreseed`、`pt_dcore_nopool` | 有時間再跑；放討論或附錄 |
| 延後 | LNS | 相關方法／未來工作，用文字說明；Set A 沒有對應成績 |

## 對應的論文結構

1. 方法：只詳細寫 D-core（elite → backbone → 相容 pool → GPU heuristic + MCQ 補完 → reseed）；tabu、PT 各一段，
   說明是可替換的引擎。
2. 主表：tabu、tabu+D-core、PT、PT+D-core、portfolio、Echols。
3. 結果：Q1、Q2 各一段，各一個題目層級檢定。
4. 機制分析：為什麼 D-core 接在 PT 上有效、接在 tabu 上不一定。從現有 stdout 統計每輪 D-core 的 backbone 大小、
   need、pool 大小、完成與 backbone dead 的比例，不需要重跑。
5. 補充：CPU port 與吞吐量。
6. 限制：見下。

## 限制與下一步

- Set A 選自我們先前成功改進的題目，是回溯、有選題偏差的探索性結果；檢定是看過資料後才做的，不能稱為預先註冊。
- 每題只有 5 seeds；Set A 只有 28 題。
- 隊友在 Murphy 的 Set A（[報告](benchmark-report-2026-11-26.md)）總成功數與本份接近（tabu 73、tabu+D-core 85、PT 69、
  PT+D-core 98、Echols 42），但方法分開 run、GPU trial 多數標 interference，也沒有 portfolio；tabu+D-core 在
  (29,8,8)、(58,8,6)、(63,8,6) 兩邊差很多，原因待查。
- **建議**：在新 benchmark（117 → 97 題候選）開跑前，把下面兩個假設和檢定方式寫定，再用新資料確認：
  - H1：PT+D-core 的每題成功率高於 PT（題目層級 paired Wilcoxon）。
  - H2：PT+D-core 與等時間 portfolio（PT 150 s → tabu+D-core 150 s）比較（同上）。
  - 若 portfolio 要放進主結果，新 benchmark 上應實際執行一次（harness 需加 wrapper），對照 virtual 推算。
