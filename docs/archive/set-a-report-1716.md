# 2026 年 11 月 26 日 Set A 實驗報告

Historical snapshot. Current scope: [研究共識](../research-scope.md). Current results: [Set A report](../benchmark-report-2026-11-26.md).

資料快照：2026-11-26 17:16:52 CST（Asia/Taipei）。本報告整理截至今日的結果；各 run 的實際起訖時間以原始紀錄為準，並非所有 trial 都在今天執行。

完整 GPU PT+D-core 成功 98/140，Echols 成功 42/140。CPU PT+D-core 仍在執行，目前完成 88/140，成功 35 次。CPU 暫時比較只使用已完成的相同題目與 seed，未執行項目不算失敗。

## 測試條件與指標

- Set A 共 28 題，每題 seeds 1–5，每次上限 300 秒，從相同舊紀錄 code 出發，要求增加一個碼字。已核對對應 trial 的輸入 hash、目標與時限一致。
- 主機 Murphy，Intel Xeon Silver 4514Y；GPU 方法使用單張 RTX 4090，host CPU affinity 分配 8 個核心。Echols 使用 8 個獨立 CPU worker；我們的 CPU 版使用 8 個執行緒。CPU 版與 Echols 均分配 CPU 24–31。GPU run 的 `cpu_workers` 結果欄位記為 0，表示沒有 CPU solver worker；host 核心配置以 provenance 為準。
- 我們的 CPU 與 GPU 方法均為 2048 walks；PT 溫度 0.3–3.0，D-core 週期 10 秒。2048 walks 沿用 GPU pilot 選定值，尚未對 CPU 重新調參。
- 計時包含啟動、初始化及搜尋，獨立驗證在搜尋預算之外。成功輸出由 harness 檢查碼字數、重量、互異及成對距離，另呼叫 verify.py。
- 成功率以 SUCCESS / 有效 trial 計算；TIMEOUT、NOT_FOUND 為有效未解出，ERROR、INVALID、UNAVAILABLE 另列。中位數 TTS 將未解出視為無限大。
- PAR-2 對成功使用實際耗時，逾時或未找到計 600 秒；表內為平均值，越低越好。
- 方法來自不同 run，跨 run 沒有交錯執行。GPU 對 CPU 屬系統比較，不能把耗時比稱為同硬體演算法加速比。

## 資料集來源與篩選流程

本次主實驗只涵蓋 Set A。它的母集合是我們先前搜尋曾成功改進的 41 個 Brouwer 表格項目，不是從整張表隨機抽取。題目名單與排除原因已列在 [old_records.json](../../benchmarks/echols/old_records.json)，prepare.py 依該檔案建立 manifest，並不根據這次 benchmark 成績重新選題。

篩選為 **41 − 4 − 5 − 4 = 28 題**，三個排除組互不重疊：

| 篩選項目 | 題數 | 題目 `(n,d,w)` | 理由 |
| --- | ---: | --- | --- |
| 原始母集合 | 41 | 我們先前改進過的項目 | 已有合法證書證明可改進，但選題偏向我們的方法 |
| 排除 pilot | 4 | (29,8,7)、(33,8,7)、(48,8,6)、(57,10,8) | 作為 pilot 與 walks 調參，不納入主測試 |
| 排除疑似非 maximal code | 5 | (41,8,7)、(46,8,6)、(51,8,6)、(52,10,8)、(55,10,8) | 先前在 1 秒內改進，被標記為可能過於容易；見下方資格說明 |
| 排除大尺寸 | 4 | (52,8,7)、(53,8,7)、(54,8,7)、(55,8,7) | 目標 M > 3750，超出本實作 GPU tabu near lists 的 shared memory 容量 |
| 最終 Set A | 28 | 完整名單見逐題表 | 每題 5 seeds，共 140 trials／方法 |

「1 秒內改進」本身不能證明舊 code 非 maximal。old_records.json 將這五題標成 not maximal，但 proposal 使用 suspected non-maximal；在沒有逐題完成「原 code 能否直接加入新字」的確認前，本報告保留「疑似」措辭。大尺寸排除是本實作 GPU tabu 的限制，不代表 Echols 或所有 tabu 方法都有相同限制。

Set A 包含 d=8 的 15 題、d=10 的 11 題、d=14 的 2 題；n 範圍 27–63，w 範圍 6–14，起始字數 L 範圍 163–3730，沒有 d=6 題目。`(35,14,14)` 與 `(40,14,14)` 也包含在內，因此整體平均反映這個特定題目組成。

每題從我們改進前的表上舊紀錄 code（L 個碼字）出發，目標是找到 L+1 個碼字；並非從我們最新最佳解出發。來源為本地 `data/table/andw.html` 快照所連結的 Brouwer 檔案，old_records.json 記錄下載日期為 2026-11-21。原檔網址與 SHA-256、正規化輸入 hash、已知可行 witness 路徑及 hash 均可在 old_records.json／manifest 追溯。prepare.py 驗證起始 code 的字數、重量及最小距離，並驗證 L+1 witness。witness 用於確認目標可解，solver 的輸入仍是舊紀錄 code。

Walks 調參使用獨立的 4 題 pilot，嘗試 512、1024、2048、4096 walks，各 5 seeds、每次 300 秒；GPU PT+D-core 的成功數依序為 13/20、18/20、20/20、19/20，因此主實驗沿用 2048。pilot 與 Set A 題目不重疊，但兩者都來自先前成功的母集合。CPU 版尚未另外調 walks。詳細調參紀錄見 [LOG2.md](../LOG2.md)。

因此 Set A 測量的是「在已知我們曾改善過的題目上，從舊紀錄出發重現 L+1 的能力」，不能當成未知題目或整張 Brouwer 表的泛化評估。Proposal 另規劃未改善過的 near-miss Set B，但本報告尚無 Set B 結果；應另外固定題目與規則並完整報告，包括失敗題。每題只有 5 seeds，推論需以題目為單位，不能把 140 次當成 140 道獨立題目。

## 已完成的五方法比較


| 方法 | 成功次數與成功率 | 至少解出一次的題數 | 合併中位數 TTS 秒 | 平均 PAR-2 秒 | clean / interference / unknown |
| --- | ---: | ---: | ---: | ---: | ---: |
| Echols CPU | 42/140（30.0%） | 12 | > 300 | 437.54 | 124 / 16 / 0 |
| GPU tabu | 73/140（52.1%） | 18 | 291.01 | 328.95 | 0 / 134 / 6 |
| GPU PT | 69/140（49.3%） | 18 | > 300 | 322.85 | 0 / 130 / 10 |
| GPU tabu+D-core | 85/140（60.7%） | 24 | 75.30 | 263.07 | 26 / 98 / 16 |
| GPU PT+D-core | 98/140（70.0%） | 24 | 50.40 | 210.46 | 25 / 107 / 8 |

GPU PT+D-core 的成功率比 Echols 高 40 個百分點，也高於 GPU PT 與 GPU tabu+D-core。這支持組合方法在本組資料的整體表現較好，但不直接分離各機制的因果貢獻，亦未宣稱統計顯著。

## CPU 進行中的配對比較

目前完成 88/140 次（62.9%），尚餘 52 次。以下三者均只取 CPU 已完成的 88 組 `(case, seed)`。這些題目是執行順序的前段，並非隨機抽樣。

| 方法 | 成功次數與成功率 | 至少解出一次的題數 | 合併中位數 TTS 秒 | 平均 PAR-2 秒 | clean / interference / unknown |
| --- | ---: | ---: | ---: | ---: | ---: |
| CPU PT+D-core | 35/88（39.8%） | 9 | > 300 | 402.96 | 84 / 2 / 2 |
| Echols CPU | 36/88（40.9%） | 10 | > 300 | 373.92 | 76 / 12 / 0 |
| GPU PT+D-core | 62/88（70.5%） | 15 | 50.17 | 208.57 | 25 / 55 / 8 |

目前 CPU PT+D-core 整體落後 Echols，但有個別題目領先，例如 `(29,8,8)` 我們 5/5、Echols 1/5，`(49,10,8)` 我們 5/5、Echols 0/5。相反地，`(30,8,7)` 我們 0/5、Echols 5/5。最終 CPU 結論待 140 次全部完成後更新。

## 逐題成功數

各格為成功數／已完成次數。「待跑」表示尚無已完成結果，CPU 少於 5 次的格子仍為部分結果。

| 題目 `(n,d,w)` | 起始 → 目標 | Echols | GPU tabu | GPU PT | GPU tabu+D-core | GPU PT+D-core | CPU PT+D-core |
|---|---:|---:|---:|---:|---:|---:|---:|
| (27,8,8) | 775 → 776 | 2/5 | 4/5 | 0/5 | 1/5 | 0/5 | 0/5 |
| (29,8,8) | 1062 → 1063 | 1/5 | 2/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| (30,8,7) | 404 → 405 | 5/5 | 0/5 | 5/5 | 0/5 | 5/5 | 0/5 |
| (31,8,7) | 475 → 476 | 3/5 | 0/5 | 5/5 | 0/5 | 5/5 | 0/5 |
| (31,8,8) | 1352 → 1353 | 1/5 | 5/5 | 4/5 | 2/5 | 5/5 | 0/5 |
| (34,8,7) | 603 → 604 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 |
| (35,14,14) | 163 → 164 | 0/5 | 5/5 | 0/5 | 5/5 | 0/5 | 0/5 |
| (38,8,6) | 303 → 304 | 0/5 | 3/5 | 5/5 | 3/5 | 5/5 | 0/5 |
| (40,8,6) | 337 → 338 | 5/5 | 5/5 | 5/5 | 5/5 | 5/5 | 1/5 |
| (40,8,7) | 1230 → 1231 | 4/5 | 5/5 | 5/5 | 3/5 | 5/5 | 4/5 |
| (40,14,14) | 492 → 493 | 0/5 | 0/5 | 0/5 | 1/5 | 2/5 | 0/5 |
| (45,8,6) | 492 → 493 | 5/5 | 5/5 | 0/5 | 5/5 | 4/5 | 5/5 |
| (47,8,7) | 2516 → 2517 | 0/5 | 0/5 | 0/5 | 0/5 | 0/5 | 0/5 |
| (48,8,7) | 2872 → 2873 | 0/5 | 0/5 | 0/5 | 1/5 | 1/5 | 0/5 |
| (49,8,6) | 686 → 687 | 5/5 | 3/5 | 0/5 | 3/5 | 3/5 | 2/5 |
| (49,10,8) | 1036 → 1037 | 0/5 | 2/5 | 2/5 | 5/5 | 4/5 | 5/5 |
| (50,10,8) | 1192 → 1193 | 0/5 | 0/5 | 2/5 | 5/5 | 5/5 | 5/5 |
| (51,10,8) | 1371 → 1372 | 0/5 | 0/5 | 2/5 | 5/5 | 5/5 | 3/3 |
| (54,10,8) | 2094 → 2095 | 0/5 | 2/5 | 1/5 | 3/5 | 5/5 | 待跑 |
| (56,10,8) | 2793 → 2794 | 0/5 | 5/5 | 2/5 | 5/5 | 5/5 | 待跑 |
| (58,8,6) | 1231 → 1232 | 3/5 | 5/5 | 1/5 | 3/5 | 1/5 | 待跑 |
| (58,10,8) | 2926 → 2927 | 0/5 | 5/5 | 5/5 | 5/5 | 5/5 | 待跑 |
| (59,10,8) | 2999 → 3000 | 0/5 | 5/5 | 5/5 | 5/5 | 5/5 | 待跑 |
| (60,10,8) | 3078 → 3079 | 0/5 | 5/5 | 5/5 | 5/5 | 5/5 | 待跑 |
| (61,10,8) | 3306 → 3307 | 0/5 | 0/5 | 0/5 | 1/5 | 2/5 | 待跑 |
| (62,10,8) | 3730 → 3731 | 0/5 | 0/5 | 0/5 | 2/5 | 1/5 | 待跑 |
| (63,8,6) | 1598 → 1599 | 3/5 | 0/5 | 5/5 | 0/5 | 5/5 | 待跑 |
| (63,10,7) | 836 → 837 | 0/5 | 2/5 | 0/5 | 2/5 | 0/5 | 待跑 |

## 為什麼 PT 加 D-core 有時不如 tabu 加 D-core

先前簡稱「純 D-core」的設定，實際是 **GPU tabu+D-core**。程式解析 `-dcore` 時會啟用 tabu；若再指定 `-pt`，則把 tabu 關掉，改走 PT 的 Metropolis 搜尋 kernel。因此這兩列不只是差一個 PT 開關：底層搜尋規則也不同。以下以明確名稱比較，CLI 方法名稱仍為 `dcore` 與 `pt_dcore`。

| CLI 方法 | 底層搜尋 | D-core | 骨幹重啟策略 |
| --- | --- | --- | --- |
| gpu_tabu | bit-swap tabu | 無 | tabu 原有重啟 |
| dcore | bit-swap tabu | 有 | 對偶數編號 walks 重設 best 與停滯標記，經 tabu 路徑重啟 |
| pt | 多溫度 Metropolis 搜尋與溫度交換 | 無 | PT 原有重啟 |
| pt_dcore | 多溫度 Metropolis 搜尋與溫度交換 | 有 | 從骨幹重啟各溫度梯隊中較熱的一半 walks |

按每題成功數比較，PT+D-core 較多的有 9 題、tabu+D-core 較多的有 7 題、相同的有 12 題；總成功數仍為 PT+D-core 98/140、tabu+D-core 85/140。下表列出全部 tabu+D-core 成功數較高的題目：

| 題目 | tabu+D-core | PT+D-core |
| --- | ---: | ---: |
| (27,8,8) | 1/5 | 0/5 |
| (35,14,14) | 5/5 | 0/5 |
| (45,8,6) | 5/5 | 4/5 |
| (49,10,8) | 5/5 | 4/5 |
| (58,8,6) | 3/5 | 1/5 |
| (62,10,8) | 2/5 | 1/5 |
| (63,10,7) | 2/5 | 0/5 |

最清楚的例子是 `(35,14,14)`：tabu+D-core 的 5 次成功時間約為 0.365、0.324、65.866、0.405、0.526 秒，其中 4 次成功時 D-core 尚未觸發；seed 1 stdout 顯示第一個 2000 步 chunk 已找到解，沒有 D-core 呼叫。GPU tabu 本身亦為 5/5，而 PT 與 PT+D-core 均為 0/5。因此該題的差距首先反映底層 tabu／PT 搜尋的差別，不能解讀成 D-core 模組單獨勝過 PT。

PT+D-core 在該題 seed 1 的日誌顯示，10 秒開始抽出的骨幹含 158 字、尚需補 6 字，候選池 23 字的精確最大 clique 只有 5 字，被判為 backbone dead；後續也有類似不可補完的骨幹。這證明低 cost 的 elite 共識不保證能延伸到目標，並不證明是 PT 的某項機制造成失敗。

程式結構上有幾個可能原因：tabu 與 PT 使用不同的候選移動與接受規則；PT 的溫度分配與交換會改變各 walks 的軌跡及 elite 快照；不同的骨幹重啟策略會改變保留與探索的區域。D-core 再從這些快照抽取共識並限制補完問題，所以底層搜尋換掉後，D-core 接收到的子問題也會改變。高溫探索可能幫助跳出局部解，也可能在特定題目花較多時間探索不利區域，沒有逐題保證優於 tabu。

以上是機制假說，不能僅由成功數認定原因。相差 1/5 的題目也可能只是少量 seeds 的波動。要分離貢獻，需在固定設定下比較 tabu、tabu+D-core、PT、PT+D-core，補跑去掉 reseed 與 pool heuristic 的消融，並記錄首次 cost=0、D-core 完成比例、pool 大小與骨幹不可補完比例。現有四組成績可描述差異，尚不足以證明 PT 與 D-core 的協同；proposal 規劃的半時 PT／半時 D-core portfolio 也應列入，推算結果需標成 virtual。

## GPU 與 CPU 差異的觀察

CPU 版將 walks 分配給 host threads，GPU 版以 CUDA 平行處理 walks 與 walk 內運算。相同 2048 walks 不代表固定時間內完成同樣搜尋量。以下為 stdout 解析的 trial 吞吐量中位數。

| 題目 | CPU moves/s 中位數 | GPU moves/s 中位數 | GPU/CPU 吞吐量比 | CPU 成功 | GPU 成功 |
|---|---:|---:|---:|---:|---:|
| (30,8,7) | 3,140,000 | 449,000,000 | 143.0 | 0/5 | 5/5 |
| (31,8,7) | 3,090,000 | 396,000,000 | 128.2 | 0/5 | 5/5 |
| (38,8,6) | 3,820,000 | 263,000,000 | 68.8 | 0/5 | 5/5 |
| (49,10,8) | 657,000 | 92,400,000 | 140.6 | 5/5 | 4/5 |

這些 trial 的執行時間與成功狀態不同，吞吐量也受初始化及 D-core 暫停影響，不能當作受控 kernel benchmark 或求解時間加速比。

根據程式結構與吞吐量，合理的解釋是 GPU 在固定時限內推進更多搜尋步數，可能更快產生供 D-core 使用的 elite snapshots；pool 補完 heuristic 也使用 GPU。CPU 同樣每 10 秒觸發 D-core，但當時累積的搜尋進展可能較少。主搜尋、pool、初始化與骨幹品質各自的貢獻仍需消融實驗量化。

## 結論適用範圍

- Set A 選自我們先前改進過的題目，偏向我們的方法，不是獨立 held-out 測試，不能推廣成對所有 constant-weight code 問題都勝出。
- interference 與 unknown trial 全數保留計分。unknown 表示監測證據不足，不等同確認有外來干擾；很短的成功 trial 可能缺少足夠取樣。具體原因保存在各 run 的 REPORT.md。
- 不同 run 的時段及 affinity 可能不同，設定以 provenance.json 為準。CPU 的部分結果不得與完整 GPU／Echols 混用分母。
- 目前支持「GPU PT+D-core 在 Set A 的固定時限下成功率較高」；尚不能據此宣稱同硬體演算法優勢或統計顯著勝出。

## 原始資料與重現

路徑相對於 repository 根目錄。`results.jsonl` 保存逐次結果，`provenance.json` 保存硬體、參數及 hash，`trials/` 保存 stdout、證書與驗證紀錄。

| 方法 | run 目錄 |
|---|---|
| Echols CPU | [setA_echols_cpu_1795625230597](../../benchmarks/echols/results/setA_echols_cpu_1795625230597) |
| GPU tabu | [setA_gpu_tabu_gpu0_1795625230597](../../benchmarks/echols/results/setA_gpu_tabu_gpu0_1795625230597) |
| GPU PT | [setA_pt_gpu1_1795625230597](../../benchmarks/echols/results/setA_pt_gpu1_1795625230597) |
| GPU tabu+D-core | [setA_dcore_gpu3_1795625230597](../../benchmarks/echols/results/setA_dcore_gpu3_1795625230597) |
| GPU PT+D-core | [gpu_setA_1795615033869](../../benchmarks/echols/results/gpu_setA_1795615033869) |
| CPU PT+D-core | [setA_cpu_pt_dcore_2048_1795663985908](../../benchmarks/echols/results/setA_cpu_pt_dcore_2048_1795663985908) |

- [五方法合併表](../../benchmarks/echols/results/setA_merged_20261126/MERGED.md)
- [Benchmark 方法與限制](../../benchmarks/echols/README.md)
- [CPU 搜尋程式](../../src/cwsa_cpu.cpp) 與 [GPU 搜尋程式](../../src/cwsa.cu)

Echols 固定上游 commit：`4f0bf18b094fb15c3634001ea8aed847e8353d1c`。GPU 原始碼 SHA-256：`a1e71a26d15c3ec7dd1bd11dde127a65a8657bfaf8161b09cb419632438c62d6`。CPU run 目錄另保存修正後的 `cwsa_cpu.cpp` 與 `cwsa_cpu`；停止訊號修正與保存背景見 [LOG.md](../LOG.md)。

## CPU 完成後的補齊項目

1. 確認 CPU 有 140 個互異的 `(case, seed)`，與 plan 一致，並檢查 ERROR、INVALID 及基礎設施錯誤。
2. 產生 CPU 完整報表，再合併六個 run：

```bash
python3 benchmarks/echols/benchmark.py --report benchmarks/echols/results/setA_cpu_pt_dcore_2048_1795663985908
python3 benchmarks/echols/merge.py --out benchmarks/echols/results/setA_merged_with_cpu_20261126 \
  benchmarks/echols/results/setA_echols_cpu_1795625230597 \
  benchmarks/echols/results/setA_gpu_tabu_gpu0_1795625230597 \
  benchmarks/echols/results/setA_pt_gpu1_1795625230597 \
  benchmarks/echols/results/setA_dcore_gpu3_1795625230597 \
  benchmarks/echols/results/gpu_setA_1795615033869 \
  benchmarks/echols/results/setA_cpu_pt_dcore_2048_1795663985908
```

`merge.py` 的輸出目錄須尚未存在；若已存在，另取新名稱。

3. 更新本報告快照時間、CPU 進度、配對比較、逐題表及吞吐量範例，將 CPU 結論改為完整 140 次比較。
4. 檢視 interference／unknown，必要時另開 run 複測，保留原成績並說明採用規則。
