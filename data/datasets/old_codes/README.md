# 233 組參數的較小版本 code 資料集

目前研究定位見 [專案說明](../../../README.md)。這份 233 組資料是較小起始 code 的來源庫；117 組嚴格較小者是新 benchmark 的主候選。117 組候選全數保留，包含 4 組歷史 pilot，仍非正式、未見或預先註冊測試集；不再套用舊有的 3750 目標大小門檻。


這是原先 147 份舊 code 資料庫的擴充版本，使用現行 d=8、10 資料集相同的 233 組 `(n,d,w)`，每組從已收集的合法 code 選碼字數最小的一份。原先 147 份封存保持不變；其中不屬於這 233 組的項目，例如 d=14，仍保存在原資料庫。

目的為模擬「從較早、較小的 code 出發再找 L+1」。來源跨越不同版本與時間，因此不是某一天整張歷史紀錄表的重建。沒有刪字生成起始 code，也沒有把同大小版本假稱為較小歷史版本。

## 數量與主要清單

| 類別 | d=8 | d=10 | 合計 |
| --- | ---: | ---: | ---: |
| 與現行資料集相同的參數組 | 123 | 110 | 233 |
| 找到嚴格較小的版本 | 69 | 48 | 117 |
| 沒找到更小的版本 | 54 | 62 | 116 |

- `dataset.json`：完整 233 組，每組一份起始 code，suite 為 `old233_d8_d10`。
- `smaller_codes.json`：117 組起始大小嚴格小於現行 code 的子集。
- `same_size_codes.json`：116 組沒有找到更小版本的子集，不應當成已找回舊版的題目。
- `phase1_candidates.json`：保留 117 組原有輸入，另納入 `same_size_codes.json` 中已有較大本地證書的 8 組。每組新增候選記錄證書路徑、commit、SHA-256、大小、最小距離及本團隊曾搜尋的證據。證書路徑相對於 repo 根目錄，快照大小欄位沿用原資料。
- `code_list.csv`／`code_list.json`：完整對照，包含起始大小 L、目標 L+1、現行大小、差距、來源、候選數及版本狀態。

共檢查 437 份不同來源候選，436 份合法；同內容來源的別名保留在 candidates.json。唯一無法作為 code 的回應是 `a36.10.8.245H` 的距離分布說明；該參數組仍有固定版本 Echols repo 的合法證書可用。

## 選取規則

參數組集合固定為 `current_codes/dataset.json` 的 233 組。候選來源包括：

1. 原先舊 code 封存中的合法 code。
2. 現行封存中的全部合法版本，包括同組較小的版本。
3. 本地 `data/seeds/d10` 保存的來源 code。
4. Echols repo 固定 commit `4f0bf18b094fb15c3634001ea8aed847e8353d1c` 的原始 `codes/`。
5. 舊表格快照中屬於這 233 組、但尚未由上述來源覆蓋的歷史網址；本次另外檢查 23 個連結。

每組在合法候選中依 `(碼字數 L, 來源 URL, 原檔 SHA-256)` 由小至大排序，選第一份。沒有依 solver 成功率、找到時間或方法偏好選題。同大小候選只是依固定規則打破平手，不表示選出的 code 在時間上更早。

「最小」限於這次實際收集並驗證的來源，不宣稱已找遍網路或所有歷史檔案。沒有更小候選時保留同大小的合法來源，並設 `version_status=no_smaller_code_found`。

## 大小對照範例

| 參數 | 選定 L | 現行大小 | 搜尋目標 |
| --- | ---: | ---: | ---: |
| (27,8,8) | 775 | 776 | 776 |
| (29,8,8) | 1062 | 1068 | 1063 |
| (31,8,7) | 475 | 480 | 476 |
| (26,8,11) | 2030 | 2044 | 2031 |
| (27,8,10) | 1704 | 1762 | 1705 |
| (59,10,8) | 2999 | 3011 | 3000 |
| (55,10,6) | 91 | 91 | 92 |
| (36,10,8) | 245 | 245 | 246 |

目標固定為 L+1，不是要求一步追到現行大小。117 組嚴格較小項目的 L+1 已知可解，因為來源中存在更大的合法 code；這只證明目標大小存在，不保證能直接在指定起始 code 加入一字而不修改其他字。

## 檔案與來源追溯

- `codes/`：233 份正規化 0/1 輸入，每行一個長度 n 的碼字，沒有標頭；字元位置 k 對應整數 bit k。
- `raw/`：233 份選定起始 code 的原始來源內容。
- `candidate_raw/`、`candidates.json`：全部候選內容、來源別名、合法性與實際最小距離；可核對每組的最小版本選擇。
- `metadata/old_table.html`、`metadata/current_table.html`：舊與現行表格快照。
- `metadata/old_manifest.json`、`metadata/current_manifest.json`：兩份來源封存的 manifest。
- `metadata/old_records.json`：先前 41 格的歷史來源與用途。
- `metadata/upstream.json`、`metadata/echols_LICENSE`：Echols 固定版本與授權。
- `summary.json`：統計數量；`fetch_failures.json` 保存額外歷史網址的下載失敗紀錄，本次為空。
- `archive_tool.py`、`code_formats.py`：隨資料附帶的驗證工具，只依賴 Python 標準函式庫。
- `SHA256SUMS`：套件各檔案的 SHA-256。

## 驗證與使用

來源封存先檢查 SHA-256；新增候選檢查大小、重量、碼字互異、座標範圍及所有成對距離。此封存中 233 份選定 code 的實際最小距離皆等於 d；benchmark 接受實際最小距離大於等於 d 的合法輸入。

在資料集目錄內執行以下指令可離線重驗選定的全部輸入、候選選擇規則、233 組參數一致性、來源與輸入 hash，以及兩份子集的分組：

```bash
python3 archive_tool.py --verify --out .
```

在 repository 根目錄執行：

```bash
python3 scripts/build_old_codes.py --verify --out data/datasets/old_codes
```

只檢查 harness 能否載入，不執行 solver：

```bash
python3 benchmarks/echols/benchmark.py \
  --manifest data/datasets/old_codes/smaller_codes.json \
  --cases old233_27_8_8,old233_59_10_8 \
  --methods echols --seeds 1 --seconds 300 --cpu-workers 8 --dry-run
```

重新建立至新目錄：

```bash
python3 scripts/build_old_codes.py --out /tmp/cw-old233-rebuild
```

建立工具拒絕覆寫原目錄，需要兩份來源封存、本地 seed、舊快照及固定版本 Echols checkout。重新下載的檔案可能改變；本封存的 hash 定義這次版本。

## 正式比較前仍需固定的規則

1. 完整 233 組保留共同參數範圍；若要明確測試「較小舊版到 L+1」，使用 117 組子集，但它是歷史可恢復性的篩選結果，不是隨機抽樣。
2. 116 組同大小項目不保證 L+1 可解。例如 `(55,10,6)` 原檔註明 91 為最優，不能把找不到 92 視為搜尋能力差。
3. GPU tabu 已支援 near list 的 global-memory overflow，3750 不再是固定容量上限。summary.json 的 targets_above_3750（25 組）僅保留為封存時的門檻統計，不作為目前的排除依據。實際可執行容量依方法、設定與 GPU 記憶體確認；後續排除需保留原因。
4. 尚未做一般性的 maximality 檢查，部分較小 code 可能容易直接補一字。沒有因容易而事後刪題。
5. 這些來源含過去探索與 pilot 調參題，尚未切分新的調參／測試集，也不能宣稱是未見資料。

原檔署名與來源授權資訊保留；不另外宣稱所有外部檔案具有相同授權。
