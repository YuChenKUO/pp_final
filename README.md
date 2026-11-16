# cw-bounds

這是 Parallel Programming final project：用 GPU 平行搜尋 binary constant-weight code（二進位定重碼）$A(n,d,w)$ 的 lower bound（下界）。本 repo 包含搜尋程式、找到的 code、提案與實驗紀錄。

$A(n,d,w)$ 是長度為 $n$、每個碼字恰有 $w$ 個 1、任兩個碼字的 Hamming distance 至少為 $d$ 時，最多能容納的碼字數。找到大小為 $M$ 的合法碼，即可證明 $A(n,d,w) \ge M$。

## 方法概述

從既有紀錄碼出發，增加碼字後修復距離衝突；GPU 同時執行多條搜尋路徑（walk），並平行計算距離與候選移動。

- **Tabu search**：交換碼字中的一個 1 與一個 0，維持定重限制，並以禁忌移動記憶減少循環。
- **Parallel tempering（PT）**：讓不同溫度的 walk 同時探索，定期交換溫度標籤，兼顧收斂與跳出局部最佳解。
- **Consensus backbone**：收集各 walk 的歷史最佳解，將精英解中高頻出現且彼此相容的碼字固定為共識骨幹。
- **Difference core（D-core）**：GPU 列舉與骨幹相容的候選碼字，先以 GPU 啟發式搜尋補完，再視候選池大小交由 CPU 的 MCQ 精確最大 clique 求解器處理；CPU 與 GPU 非同步執行。
- **Large Neighborhood Search（LNS）**：移除一組碼字，在候選池中精確搜尋可替換的更大集合，以 $k$ 換 $k+1$ 的方式突破單字移動的瓶頸。

## 目前成果

依 [proposal.md](proposal.md)、[提案五個重點](proposal_five_points.md) 與 `code/LOG.md` 的記錄：

- 共改進 **41 格**下界，其中 **32 格已被 Brouwer 表收錄**；依距離分為 $d=8$ 的 25 格、$d=10$ 的 14 格、$d=14$ 的 2 格。
- 所有找到的碼均通過程式內建檢查與獨立 Python 驗證。
- 初步比較中，每種方法在 4 個目標上各跑 4 個 seed，每次 300 秒、2048 條 walk：PT + D-core 成功 **16/16**，PT 為 **5/16**，D-core 為 **10/16**。

上述成功率來自先前已成功過的目標，樣本有限，尚不足以證明方法間的協同效益；正式評估規劃見提案。收錄數與改進數為文件記錄，並非即時查詢 [Brouwer 表](https://aeb.win.tue.nl/codes/Andw.html) 的結果。

## 目錄

| 路徑 | 內容 |
|---|---|
| `code/` | 搜尋程式 `cwsa.cu`、執行腳本與驗證程式 |
| `code/LOG.md` | 完整實驗紀錄（各版本的改動、結果、修掉的錯誤） |
| `code/found/` | 找到的 code（cwsa 格式，每行是 1 的位置） |
| `code/submit/` | 投稿用的 0/1 格式（每格最好的版本） |
| `code/seeds/` | 從 Brouwer 表下載的紀錄 code（`fetch_seeds.sh`，不在 git 裡） |
| `lists/` | 各批搜尋的目標清單（`hunt.sh` / `lns_all.sh` 的 `LIST=`） |
| `table/` | Brouwer 表的 HTML 快照（`status.py` 比對用） |
| `neighbour_seeds/` | `transform.py` 產生的 lengthening / shortening seed（可重新產生，不在 git 裡） |

## `code/` 腳本

每個腳本開頭的註解有完整用法。

| 類別 | 腳本 | 用途 |
|---|---|---|
| 核心 | `cwsa.cu`、`Makefile` | GPU 搜尋程式本體 |
| 搜尋 | `hunt.sh` | 從紀錄碼出發找 M+1（PT / D-core） |
| | `lns_all.sh` | LNS 精確修復（`-lns K`） |
| | `exchange_all.sh` | 精確 1 換 2 / 2 換 3 交換搜尋 |
| 資料與驗證 | `fetch_seeds.sh` | 下載 Brouwer 表的紀錄碼到 `seeds/` |
| | `transform.py` | lengthening / shortening 產生鄰近 seed |
| | `verify.py`、`verify_submit.py` | 獨立驗證 cwsa 輸出 / 投稿檔 |
| | `status.py` | 驗證 `found/` 並與 Brouwer 表比對 |
| | `export_submit.sh` | 把 `found/` 每格最好的碼轉成 `submit/` 的 0/1 格式 |
| 連續推進 | `push.sh`、`push_rounds.sh`、`push_more.sh` | 從自己的紀錄持續試 M+1、M+2… |
| | `lns_rounds.sh`、`alternate.sh` | 多輪 LNS；PT + D-core 與 LNS 交替 |
| 實驗比較 | `compare.sh`、`combo.sh`、`scaling.sh`、`temp_cmp.sh` | 方法比較、walk 數 scaling、溫度比較（結果見 `LOG.md`） |
| 排程（原環境專用） | `after.sh`、`after_reset.sh`、`at_midnight.sh`、`night_hi.sh`、`quota_guard.sh` | 等程序結束 / 額度歸零後執行、保留 GPU 額度；依賴 `ws-status` 與 UTC+8 時間 |

## 常用指令

以下在 `code/` 目錄執行；先用 `./fetch_seeds.sh` 下載 seed；`GPU`、`SECONDS` 與 `xxx.txt` 請替換為裝置編號、執行秒數與目標清單。

```bash
make                                                    # 編譯 cwsa
curl -s https://aeb.win.tue.nl/codes/Andw.html -o ../table/andw_now.html
python3 -I status.py ../table/andw_now.html             # 驗證 found/ 並跟最新的表比對
python3 -I verify_submit.py submit/*                    # 獨立驗證投稿檔
BIN=./cwsa WALKS=2048 MODE="-pt 0.3 3.0 -dcore 10" LIST=../lists/xxx.txt ./hunt.sh GPU SECONDS
```

原實驗環境的 GPU 額度以 `ws-status` 查詢：每天 24 GPU-小時，0:00 歸零；使用 N 張卡且多於空閒卡數時，按 (N+0.2)×N 倍扣；保留 4 小時給使用者。
