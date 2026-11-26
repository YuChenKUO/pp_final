# 檔案用途與可能刪除的清單

判定基準為 [目前研究共識](research-scope.md)：GPU 平行搜尋、跨 walk 共識補完，以及 tabu／PT／LNS 的方法比較。「可刪候選」指與目前主線關聯較低或可再生，不表示內容沒有價值。這次只分類和修正文件，沒有刪除下列檔案。

## 主線需要保留

| 檔案或目錄 | 用途 |
| --- | --- |
| src/cwsa.cu、Makefile | GPU tabu、PT、D-core、LNS 的實作 |
| src/verify.py、src/verify_submit.py | 獨立驗證；結果正確性的必要證據 |
| benchmarks/echols/benchmark.py、common.py、monitor.py、merge.py、test_benchmark.py | 固定輸入、計時、驗證、干擾記錄及彙整 |
| benchmarks/echols/data、manifest.json、old_records.json、upstream.json | 已有 Set A／pilot 等實驗的固定來源 |
| third_party/cwc-seeded-tabu-search | Echols 外部基準與部分歷史證書的固定版本來源 |
| data/datasets/old_codes | 新舊版共同參數下的較小起始 code 及所有候選來源 |
| data/datasets/current_codes | 現行大小對照，以及部分較小版來源；建立 old_codes 仍會用到 |
| scripts/build_old_codes.py、archive_current_codes.py、archive_historical_codes.py | 資料集建立與離線驗證 |
| scripts/lns_all.sh | LNS 比較方法的執行入口，不能因不是主方法就刪除 |
| results/found、results/submit | 已發現的 code 證書與輸出，不是可隨意刪除的執行快取 |
| benchmarks/echols/results/ 的正式 run | 已報成績的原始輸出、證書與 provenance；論文可追溯性所需 |
| docs/research-scope.md、proposal.md、paper.tex、references.bib、benchmark-report-2026-11-26.md | 現行主題、計畫、草稿與證據 |

## 與主線較遠但建議先封存

| 檔案或目錄 | 目前定位 | 若要移出工作區，先確認 |
| --- | --- | --- |
| docs/future-direction.md | PaInleSS／nogood／sharing 的未來想法 | 保留一份即可，別混入本輪必做工作 |
| src/sat_repair.py、src/pool_sat.py、src/cpu_clique.cpp | 替換局部補完 solver 的支線 | 2026-11-26 已移到本地 `local_archive/src/`（從未進 git）；要引用實測時再搬回 |
| experiments/sat_clique/ | SAT／CPU clique 的舊 CNF、pool、log、測試輸出 | 2026-11-26 已整包移到本地 `local_archive/experiments/sat_clique/`（從未進 git） |
| scripts/alternate.sh、lns_rounds.sh | 多輪 PT+D-core／LNS 交替推進紀錄 | 若論文引用新下界的發現過程，仍需留執行方式 |
| scripts/push.sh、push_more.sh、push_rounds.sh | 持續從目前最佳值推 M+1、M+2 | 屬紀錄探索，與固定舊 code benchmark 分開 |
| scripts/exchange_all.sh | 1 換 2／2 換 3 的特定交換支線 | 可能用於容易案例或 maximality 分析，不應當成一般完整檢查 |
| data/lists/d6_big.txt、d6_near.txt、cw_hi*.txt、hi_overflow.txt、cw_big*.txt | d=6、高距離或大尺寸探索清單 | 先確認 shell driver 是否引用；不在新的共同容量主測試內 |
| data/lists/cw_scan2*.txt | 額外歷史掃描／LNS 探索批次 | 2026-11-26 已移到本地 `local_archive/data/lists/`（從未 commit、無引用） |
| data/datasets/old_codes_archive | 原始 147 份舊檔封存，有部分內容已被新資料集收錄 | build_old_codes.py 仍依賴它，且包含 d=14 等範圍外來源；不是目前可直接刪的重複目錄 |
| docs/LOG.md、LOG2.md、docs/archive/ | 開發歷史、原 proposal 與早期報告 | 不列為優先刪除；目前靠頁首狀態說明避免與現行共識混淆 |
| src/cwsa_cpu.cpp | CPU port 與硬體補充分析 | 雖非主題核心，已有 140 次結果及驗證需求，建議保留 |

## 可再生或環境專用的刪除候選

| 候選 | 可以考慮移除的原因 | 刪除前條件 |
| --- | --- | --- |
| bin/、__pycache__/、.ruff_cache/ | 執行檔、Python 與 lint 快取可重建 | 確認沒有正在使用；已發表結果對應的 binary／source 快照另存 |
| data/neighbour_seeds/ | lengthening／shortening 衍生輸入 | 保留原始 seed 與 src/transform.py，確認沒有不可再生的手動修改 |
| data/datasets/*.tar.gz | 與完整目錄重複的交付壓縮包 | 至少保留一個可驗證版本；README／下載連結若引用要同步改 |
| scripts/after.sh、after_reset.sh、at_midnight.sh、night_hi.sh、quota_guard.sh | 原環境的排程與 GPU quota 輔助，非研究方法 | 確認沒有排程／driver 使用，且之後不需回到原環境 |
| 舊 smoke、dry-run、ablation_plan 輸出 | 多為流程校準、規劃快照，與正式成績無直接關係 | 逐個比對報告引用；目錄名不能單獨證明可刪，也不能把 ERROR run 一律刪掉 |
| mail/ | 投稿往來，非方法實作 | 未檢查內容；需自行確認是否涉及投稿、署名或紀錄採認，不建議自動刪除 |

本清單不會把證書、原始來源、正式 trial、LNS 主比較或必要驗證工具當成可丟棄資料。若目的是讓日常工作區簡潔，先依本文分類導覽或封存支線，比直接刪除更容易保留研究可追溯性。
