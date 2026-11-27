# 第二份資料集 現行表格全部 d 等於 8 與 10 的 code

目前研究定位見 [專案說明](../../../README.md)。這份現行快照用於來源與大小對照，不與舊版起始 code 混算成功率，也不自動當作已知可解的 L+1 測試集。


本資料集依 2026-11-26 18:00:30（Asia/Taipei）取得的 Brouwer 線上表格建立，涵蓋有直接 code 檔案連結的全部 233 組 `(n,d,w)`。這是現行表格的 code 封存，與第一份舊 code 資料庫分開保存，沒有啟動新的 solver 實驗。

## 收錄規則與數量

從固定 HTML 快照取得全部 `cwc/d8/a...` 與 `cwc/d10/a...` 直接連結，按 `(n,d,w)` 分組。沒有根據 w、n、大小、過往成功或是否容易改進來刪題。

| d | 參數組數 | 原表格不重複檔案連結 |
| --- | ---: | ---: |
| 8 | 123 | 127 |
| 10 | 110 | 111 |
| 合計 | 233 | 238 |

233 組均有合法主要輸入。233 份主要 code 的 n 範圍為 16–64，w 為 5–16，起始大小 L 為 12–12647。每組目標欄位定義為 L+1，但不代表該目標已知可解。

表格提供的 238 個連結有 237 份可驗證的 code，加上 1 份明確標示的替代來源，總計保存 238 份合法 code，以及 1 份不含碼字的原表格回應。也就是 239 份來源檔案；所有原表格回應均保留。

## 同一參數有多個版本時

所有合法版本保存在 `codes/`，不覆寫也不丟棄。同組以碼字數 L 最大的一份作為主要輸入；大小相同時按來源 URL 字典序選取。每組只在主要 manifest 出現一次，避免多份 code 造成參數組重複計分。

這裡的 L 是「表格連結中最大合法證書的大小」，不額外宣稱它一定等於所有已知構造能達到的最大下界。

## 兩個特殊來源

1. `a22.10.10.46` 提供 `$EXEC orbit` 軌道描述。工具將置換與代表字當成資料，展開成 46 個碼字，並檢查所有成對距離。沒有執行來源檔中的命令。
2. `a36.10.8.245H` 原網址只回傳距離分布，沒有碼字。此組使用 Echols repo 固定 commit `4f0bf18b094fb15c3634001ea8aed847e8353d1c` 中的 `codes/36_10_8_245.txt`，提供同參數、同大小的合法 code。這是替代證書，不宣稱與表格原證書內容相同。索引與 manifest 的 `source_kind` 標為 `pinned_echols_alternate_certificate`，其原始內容、commit 與來源 URL 另存；原表格回應也保留。

## 檔案索引

- `code_list.csv`／`code_list.json`：233 組參數，每組一列，列出主要版本、L、目標 L+1、來源種類、輸入路徑與 SHA-256。
- `dataset.json`：233 個主要輸入，可由既有 benchmark harness 載入；suite 名稱是 `current_d8_d10`。
- `files.csv`／`files.json`：239 份來源檔案的完整紀錄，包含原表格 238 個連結及 1 份替代來源。未提供碼字的回應標為 `unusable_response`。
- `codes/`：238 份合法 code 的正規化 0/1 輸入，每行一字、每行長 n，字元位置 k 對應整數 bit k。
- `raw/`：原始回應、軌道描述及替代來源證書。
- `metadata/Andw.html`：本次固定的完整線上表格快照。
- `metadata/source.json`：表格網址、下載時間、HTTP 狀態、快照 hash 與選取規則。
- `metadata/upstream.json`、`metadata/echols_LICENSE`：替代來源的固定版本與授權資訊。
- `summary.json`：收錄與驗證數量。
- `archive_tool.py`：建立與離線驗證工具，只依賴 Python 標準函式庫；替代來源重建另外需要 git 及固定版本 checkout。
- `SHA256SUMS`：套件內各檔案的 SHA-256。

## 驗證方式

所有合法來源均檢查碼字數、碼字互異、每字重量、座標範圍及所有成對 Hamming 距離。233 份主要輸入的實際最小距離均等於宣告的 d。每份正規化輸入另與原始來源轉換結果核對。

在資料集目錄執行離線驗證：

```bash
python3 archive_tool.py --verify --out .
```

驗證會先檢查套件 hash，再以最多 4 個 CPU processes 重驗所有合法版本的成對距離；不需要網站連線。

在 repository 根目錄，可以檢查既有 harness 是否能載入一般輸入、軌道輸入及替代來源：

```bash
python3 benchmarks/echols/benchmark.py \
  --manifest data/datasets/current_codes/dataset.json \
  --cases current_27_8_8,current_22_10_10,current_36_10_8 \
  --methods echols --seeds 1 --seconds 300 --cpu-workers 8 --dry-run
```

重新封存至新目錄：

```bash
python3 scripts/archive_current_codes.py --out /tmp/cw-current-codes-rebuild
```

工具拒絕覆寫既有輸出，且會檢查線上表格仍有 233 組、238 個連結；若數量改變，停止建立。即使數量相同，線上內容仍可能改變，因此本次封存的 hash 才是這一版本的身分。

## 用於正式實驗前

- 這是現行 code，與第一份保存的歷史起始 code 不同，不能混用兩者的 L 或成功率。
- 此集合包含過往探索與調參題，也可能包含我們提交後已收錄的 code；不能視為未見測試集。
- 有 26 個主要輸入的目標大於 3750；這只是舊門檻的統計，不作為目前的排除依據。GPU tabu 已支援 near list 的 global-memory overflow，實際容量依方法、設定與 GPU 記憶體確認。
- archive 不排除已知最優項目。例如 `(55,10,6)` 的來源註明大小 91 為最優，不能把找不到 92 解釋成方法表現差。manifest 保留來源明載的上界，但尚未核對所有表格上界。
- 未執行一般性的 maximality 檢查，未建立 train、pilot、test 切分，亦未根據 solver 成績篩選。
- 論文若要以此作 benchmark，應另外凍結容量、可解性與調參題的處理規則，保留所有排除原因。

本資料集保存來源署名、原始內容及替代來源授權，不另行宣稱所有外部檔案具有相同授權。
