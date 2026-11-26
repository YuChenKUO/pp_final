# 舊 constant weight code 資料庫

目前研究定位見 [研究共識](../../../docs/research-scope.md)。這份原始 147 份封存保留供追溯及重建 old_codes；新的共同參數主候選以 old_codes 為準。歷史來源不因與新資料重疊就可直接刪除。


本資料庫封存舊表格連結對應的 code，供後續固定起始輸入、選定 benchmark 使用。建立日期為 2026-11-26；每份 code 的目標定義為從 L 個碼字搜尋 L+1 個。這是候選資料庫，尚未選定正式測試集，也沒有啟動新的 solver 實驗。

## 收錄範圍

共 148 個候選檔案連結，147 份 code 通過完整驗證，涵蓋 146 組不同的 `(n,d,w)`。同一組參數可能有不同大小的歷史 code；切分調參集與測試集時應以參數分組，不能把這些檔案當成獨立題目。

| 來源群組 | 候選檔數 | 已收錄 | 選取規則 |
| --- | ---: | ---: | --- |
| snapshot_scope | 142 | 141 | 本地舊表格快照中，d 為 8 或 10、w 為 6、7 或 8、n ≤ 63、L+1 ≤ 3750 的所有不同檔案連結 |
| historical_41 | 41 | 41 | old_records.json 的全部項目，包含 Set A、pilot 及先前排除項目 |
| 聯集 | 148 | 147 | 兩群有 35 份重疊，不重複保存 |

| 最小距離 d | 已收錄檔數 |
| --- | ---: |
| 8 | 73 |
| 10 | 72 |
| 14 | 2 |

`historical_41` 有 6 份不符合 snapshot_scope 的參數或容量範圍，仍為完整保存歷史來源而保留。未依本次 solver 的成功率、執行時間或 code 是否已被我們改進來刪除 snapshot_scope 候選。

## 舊檔目前是否還在網路上

本次檢查有 147 個歷史網址仍可取得合法 code。舊檔可能不再由新版表格連結，不能因此判定原始網址已消失。所有已收錄項目均保存下載的原始位元組，後續使用不需要連線。

唯一未收錄的候選為 `a36.10.8.245H`。網址回傳 HTTP 200，但只有大小、重量及距離分布資訊，沒有碼字清單，不能作為搜尋輸入。回應內容封存在 `metadata/endpoint_response_a36.10.8.245H`，原因另記於 catalog.json。本資料庫沒有用其他來源、相同參數的 code 冒充這份歷史檔案。

## 檔案與格式

- `codes/`：147 份正規化輸入，每行一個長度 n 的 0/1 碼字，沒有標頭。字元位置 k 對應整數的 bit k。
- `raw/`：原始下載檔；可能是逐字十六進位、含 `$N=` 的 packed hexadecimal，或帶註解的 0/1 格式。
- `code_list.csv`：供檢視與篩選的索引，包含參數、起始大小、目標、群組、歷史用途、輸入路徑及 hash。
- `dataset.json`：機器可讀的合法 code 清單、實際最小距離、輸入與來源 hash；格式可供既有 benchmark harness 使用。
- `catalog.json`：全部 148 個候選的來源、HTTP 檢查結果、取得方式及缺失原因。
- `summary.json`：收錄數與群組統計。
- `metadata/andw.html`：建立候選清單所用的本地表格快照，不會在驗證時重新下載。
- `metadata/old_records.json`：原先 41 格的來源、舊值、歷史用途、排除原因及原檔 hash。
- `metadata/upstream.json`：既有 benchmark 使用的 Echols 固定版本資訊。
- `archive_tool.py`：隨資料附帶的驗證／建立工具；離線驗證只使用 Python 標準函式庫。
- `SHA256SUMS`：套件內檔案的 SHA-256。

## 驗證與來源強度

每份輸入都檢查檔名與碼字數一致、座標範圍、每字重量、無重複碼字，以及所有成對 Hamming 距離。147 份 code 的實際最小距離均等於宣告的 d，符合 Echols 由輸入推算距離的介面要求。正規化檔另與原檔轉換結果逐一核對。

41 份歷史改進項目的下載內容，全部符合 old_records.json 先前釘選的原始 SHA-256。其他項目是依舊快照連結於本次取得，並以本次 hash 凍結；沒有先前原檔 hash 的項目，不能證明網站檔案內容自快照形成後完全未變。表格快照本身也已保存 hash。

在此目錄內執行以下指令即可離線重驗：

```bash
python3 archive_tool.py --verify --out .
```

在 repository 根目錄可執行：

```bash
python3 scripts/archive_historical_codes.py --verify --out data/datasets/old_codes_archive
```

從原始來源重新建立一個新目錄：

```bash
python3 scripts/archive_historical_codes.py --out /tmp/cw-old-codes-rebuild
```

建立工具拒絕覆寫既有輸出。重新下載結果可能受網站狀態影響；本套件才是這次凍結的版本。

## 與既有 benchmark 的連接

在 repository 根目錄，可先只檢查選題及輸入，不執行 solver：

```bash
python3 benchmarks/echols/benchmark.py \
  --manifest data/datasets/old_codes_archive/dataset.json \
  --cases old_27_8_8_775H,old_44_10_6_56 \
  --methods echols --seeds 1 --seconds 300 --cpu-workers 8 --dry-run
```

完整 archive 的 suite 名稱為 `old_archive`。正式測試應另外保存選定題目的 manifest，不要直接把整份 archive 當成無偏測試集。

## 選定正式 benchmark 前的注意事項

1. 41 格歷史集合是我們曾成功的項目，4 題 pilot 也曾用於調參；manifest 的 historical_selection 保留 setA、pilot 或 excluded 標記。其餘題目的先前探索狀態尚未逐題盤點，不能直接稱為未見測試集。
2. 合法起始 code 不代表 L+1 可解。historical_41 的 L+1 有先前證書支持，其餘 known_feasible 為 null，表示未在此確認。可行證書不放入 solver 起始輸入。
3. archive 未排除已知最優或不能再增加的項目。例如原始 `a55.10.6.91` 註明 upper bound = 91、EXACT，其 L+1 目標不能作為一般可解測試。manifest 保存來源檔註明的上界；其他題目仍需另行核對，不能假設均有改進空間。
4. 尚未執行一般性的 maximality 檢查，也未因很快被解出而刪題。
5. 尚未切分 train、pilot、test，尚未抽樣、比較方法或依成績篩選。下一步應先固定題目資格與參數分層規則，再產生正式 benchmark 清單。

來源檔及其署名、註解保留於 raw；本封存不另行宣稱所有外部來源檔案具有相同授權。
