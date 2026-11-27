# 研究共識與實驗範圍

更新日期：2026-11-26。這份文件定義目前論文的研究問題、方法名稱、資料定位與工作範圍。proposal、論文草稿與 README 應依此對齊；歷史日誌保留當時的說法與結果。

## 核心研究問題

在 GPU 平行搜尋二元 constant-weight codes 時，能否利用多條搜尋路徑的共識，選出值得補完的局部問題，讓既有合法 code 更容易增加一個碼字？

給定參數 `(n,d,w)` 與含 L 個碼字的合法 code，目標是在固定 wall-clock 預算內找到至少 L+1 個碼字的合法 code。主題是跨 walk 共識與局部補完的效益；CPU 能否勝過 Echols、持續推進目前最佳紀錄與求出 A(n,d,w) 精確值，不是這篇論文的主要要求。

## 方法敘述與名稱

設計脈絡為 GPU seeded tabu → tabu+D-core → 研究 PT 與 D-core 的結合。這是組織方法比較的順序，不宣稱每增加一個機制就必然更好，也不取代實際開發日誌。

| 論文名稱 | CLI 方法或設定 | 定位 |
| --- | --- | --- |
| GPU tabu | gpu_tabu／-tabu | GPU 平行搜尋基礎 |
| GPU tabu+D-core | dcore／-dcore 10 | 在 tabu 上加入跨 walk 共識補完 |
| GPU PT | pt／-pt 0.3 3.0 | 多溫度 Metropolis 搜尋，交換溫度標籤 |
| GPU PT+D-core | pt_dcore／-pt 0.3 3.0 -dcore 10 | 主要研究方法 |
| LNS | lns／-lns K | 從單一 code 選擇修復區域的比較方法 |
| Echols seeded tabu | echols | 作者原版 CPU 程式，外部系統基準 |
| CPU PT+D-core | cpu_pt_dcore | 我們的 CPU port，硬體與實作補充分析 |

`dcore` 是保留的 CLI 名稱，實際包含 tabu；論文不要寫成「純 D-core」。我們的 GPU tabu 是自己的實作，不能直接稱為未修改的 Echols GPU port。Echols baseline 才是固定版本作者原程式。

Tabu、PT 與 LNS 都能離開局部解。Tabu 使用近期操作記憶並可接受變差移動；PT 用不同溫度與溫度交換控制探索；LNS 一次替換多個碼字。不能把「只有 PT 能跳出局部解」當作論述。

## D-core 與 LNS 的關係

D-core 從各 walk 保存的好解選出 elite，抽取高頻且彼此相容的骨幹 B，列舉與 B 相容的候選池，再嘗試補足目標。補完先用 GPU heuristic，合適大小的池再交給有節點預算的 CPU clique 搜尋。精確搜尋程序若耗盡預算，不能宣稱已證明該骨幹可補完或不可補完。骨幹在補完子問題中固定；從骨幹重啟的 walks 仍可改動這些字。

LNS 從單一合法 code 出發，先分析候選新字的衝突集合，以此選出最多 K 個暫時移除的舊字 R。候選池包含 R 本身及所有已 profile、只與 R 衝突的新字；有預算的 clique 搜尋決定最後保留的組合。只有找到多於 |R| 個相容碼字時才接受改進，原本移除的字也可能選回。這是以候選衝突引導的破壞與修復，不是任意刪字。

兩者共享「保留結構、建立候選池、搜尋補完」的觀點。LNS 因此是重要比較方法，不是待刪除的支線。兩者現在使用同一個精確 clique solver、相同的池大小上限與節點預算（2026-11-27 對齊），但候選生成仍不同，且只有 D-core 在精確搜尋前先跑 GPU pool heuristic，完整方法的成績差距不能單獨歸因於共識。將 LNS 再接入 PT+D-core 的新混合系統，暫不納入本輪。

PT 的多溫度探索可能改善 elite 與骨幹，但多樣性太高也可能縮小骨幹、放大候選池。現階段這是機制假說；不預設 D-core 必然更適合 PT。

## 資料集與正式選題

| 資料或題組 | 定位 |
| --- | --- |
| [old_codes](../data/datasets/old_codes/README.md) | 233 組共同參數，每組選已收集來源中最小的合法 code；混合來源，不是單一歷史日期的表格重建 |
| old_codes/smaller_codes.json | 117 組嚴格小於現行大小，作為已知可解 L+1 的主候選來源 |
| old_codes/same_size_codes.json | 116 組未找到更小版本；不假定 L+1 可解 |
| [current_codes](../data/datasets/current_codes/README.md) | 同樣 233 組參數的現行快照，用於大小對照與來源追溯 |
| [old_codes_archive](../data/datasets/old_codes_archive/README.md) | 原始 147 份封存、146 組參數，保留歷史來源，含 d=14 |
| Set A | 28 題先前成功項目的回溯測試；既有成績屬探索性結果 |
| Pilot | 4 題既有調參題；不再當成未見測試題 |

新主候選涵蓋 d=8、10；不再套用曾討論但未採用的固定 24 題抽樣或 w=6–8 限制。233 組資料實際涵蓋 w=5–16、n=16–64。d=14 的歷史成果可補充呈現，不混入新的 d=8、10 主測試。

正式 benchmark 尚未凍結。選題前需固定共同實作容量、起始 code 合法性、先前調參／探索狀態與目標可行性的處理規則，保留逐題納入／排除原因。對現有 117 題先按共同 GPU tabu 容量 `L+1 ≤ 3750` 並排除 4 題 pilot，可得到 97 題候選；97 仍不是已選定、未見或預先註冊的正式測試集，也不是本次要求開跑的清單。

不得根據 solver 新跑出的成功率、耗時或失敗情形事後刪題。短時間成功本身不能證明起始 code 非 maximal。相同參數的不同版本不能分別跨入調參與測試集。對已看過的 Set A，不事後宣稱預先註冊；新 benchmark 的規則只能在新測試開始前固定。

## 比較與分析

主比較保留 GPU tabu、tabu+D-core、PT、PT+D-core 與 LNS。Echols 作外部參照；CPU port、吞吐量與新下界證書為補充。PT+D-core 與等總時間的 PT／tabu+D-core portfolio 比較，用於檢查合作是否優於分開配置時間；由原 trial 推算的 portfolio 必須標示 virtual，且不包含第二次啟動開銷。

同一題使用相同合法起始 code 與 L+1 目標，但不強迫所有方法使用同樣的衝突初始化狀態：LNS 從合法 code 修復，PT／tabu 允許中間衝突，這些都是完整方法的一部分。預算包含各方法啟動、初始化、profile／enumeration 與搜尋。

沿用的比較基準為每次 300 秒、5 seeds；GPU walks=2048 來自既有 pilot，並非 CPU 最佳化結果。正式選題、方法參數與統計方案須在新比較前一併固定。主指標為每題固定時限成功率，輔以含未解出的 TTS 與 PAR-2。seeds 是題內重複，不把 140 trials 當成 140 道獨立題目。

若要解釋原因，記錄骨幹大小、pool 大小、補完成功比例、不可補完比例及各階段耗時。去掉 reseed、pool heuristic 的消融可分離元件影響；完整方法成功數本身不能證明因果或協同。

## 已有證據與未完成工作

Set A 六個 run 均已完成 140 次：GPU tabu 73、tabu+D-core 85、PT 69、PT+D-core 98、Echols 42、CPU PT+D-core 51 次成功。見 [完整實驗報告](benchmark-report-2026-11-26.md)。這些是不同 run、不完全相同時段的系統結果，包含干擾與選題偏差，尚未建立一般化或統計顯著結論。

Set A 沒有本輪 LNS 的對應結果；不能把未測列成失敗。新 233／117 題資料尚未完成上述正式方法比較。歷史 41 格改進來自多種方法，近期 code 證書也不自動代表新的全球紀錄，不能全部歸功於 PT+D-core。

目前優先事項是固定 benchmark 規則、補齊主要方法及 portfolio 的比較，再撰寫結論。暫不擴展 PaInleSS/nogood sharing、新 SAT/CP-SAT solver、多輪混合系統或專門 CPU 調參。原先 Set B、OpenMP 與固定總 GPU 時數的承諾已不作為本輪必做項目；CPU port 實際使用 std::thread。

## 文件入口

- [Proposal](proposal.md)：現行研究計畫。
- [論文草稿](paper.tex)：對齊本主題的可編輯稿。
- [檔案用途與刪除候選](cleanup-candidates.md)：相對於主線的檔案分類，不代表已授權刪除。
- [LOG.md](LOG.md)、[LOG2.md](LOG2.md) 與 [archive](archive/README.md)：歷史實驗與原始計畫；其中舊方法簡稱、進度與承諾不覆蓋本文件。
