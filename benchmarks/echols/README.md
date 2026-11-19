# Echols 與我們的 CW 搜尋比較

這套腳本比較 [Echols 的論文程式](https://github.com/williamechols/cwc-seeded-tabu-search)
與 `src/cwsa.cu`。雙方使用相同 seed code、相同目標 M+1、相同每次 wall-clock 上限。
作者的程式保持原樣，固定在 commit `4f0bf18b094fb15c3634001ea8aed847e8353d1c`。

## 檔案在哪裡

| 檔案 | 用途 |
|---|---|
| `benchmarks/echols/run.sh` | 一次準備、編譯並執行比較 |
| `benchmarks/echols/benchmark.py` | 統一計時、執行、驗證與產生報表 |
| `benchmarks/echols/prepare.py` | 下載固定版本作者程式、編譯、產生固定輸入 |
| `benchmarks/echols/manifest.json` | 23 題的參數、目標、來源及 SHA-256 |
| `benchmarks/echols/data/` | 雙方共用的 0/1 格式輸入，已保存於 repo |
| `third_party/cwc-seeded-tabu-search/src/` | 作者原始 C 程式；setup 下載，未修改 |
| `third_party/cwc-seeded-tabu-search/bin/sbst` | 作者編譯出的執行檔 |
| `src/cwsa.cu` / `bin/cwsa` | 我們的 CUDA 原始碼 / 執行檔 |

以下指令都從 repository 根目錄執行：

```bash
cd /tmp2/b12902056/cw
```

需求為 Linux、Python 3.10+、git、gcc/make；跑我們的 GPU 方法還需要 nvcc、可用的 NVIDIA driver、
以及相符架構的 GPU。目前 Makefile 編譯 sm_86 / sm_89（3090 / 4090）。Python 不需要額外套件。

## 最快開始

先在有 GPU 的機器跑小型正例，確認兩套程式都能找到並驗證答案：

```bash
bash benchmarks/echols/run.sh --suite smoke --seeds 1,2 --seconds 2 --cpu-workers 1 --walks 32 --gpu 0
```

`run.sh` 會自動準備並編譯。如果只需要編譯而先不跑：

```bash
python3 benchmarks/echols/prepare.py
```

作者程式會下載到 `third_party/`，而 `data/` 與 manifest 會按固定規則重新產生。若作者 checkout
已有修改或不是指定 commit，setup 會停止，保留那些檔案，不會強制覆寫。

## 正式比較

預設比較 `echols` 和 `pt_dcore`。建議先跑兩題、兩個 seeds、每次 30 秒的短測，
搜尋預算上限約 4 分鐘；每次只會執行一個方法：

```bash
python3 benchmarks/echols/benchmark.py \
  --cases known_29_8_7_351,known_30_8_7_404 \
  --seeds 1,2 --seconds 30 --cpu-workers 4 --walks 2048 --gpu 0
```

完整已知可解組有 8 題。下列是 8 題 × 5 seeds × 2 方法 × 300 秒，
搜尋預算上限約 **6 小時 40 分鐘**，成功提早結束會縮短時間：

```bash
python3 benchmarks/echols/benchmark.py \
  --suite known --methods echols,pt_dcore \
  --seeds 1,2,3,4,5 --seconds 300 --cpu-workers 8 --walks 2048 --gpu 0
```

測試是否能繼續突破本地最佳值，把 `--suite known` 改成 `--suite frontier`。
只排定計畫、不執行 solver，可加 `--dry-run`。GPU 指定的是傳給 `CUDA_VISIBLE_DEVICES` 的實體 index 或 UUID。

可選的方法：

| `--methods` 名稱 | 程式 / 設定 |
|---|---|
| `echols` | 作者原版 seeded bit-swap tabu；使用 N 個獨立 CPU worker |
| `gpu_tabu` | 我們的 `-tabu` |
| `pt` | 我們的 `-pt 0.3 3.0` |
| `dcore` | 我們的 `-dcore 10` |
| `pt_dcore` | 我們的 `-pt 0.3 3.0 -dcore 10` |
| `lns` | 我們的 `-lns 6` |

例如消融比較：

```bash
python3 benchmarks/echols/benchmark.py \
  --suite known --methods echols,gpu_tabu,pt,dcore,pt_dcore,lns \
  --seeds 1,2,3,4,5 --seconds 300 --cpu-workers 8 --walks 2048 --gpu 0
```

D-core 每 10 秒觸發，2 秒 smoke 僅驗證啟動、搜尋與輸出流程，不能用來評估 D-core 效果。

## Benchmark 題目怎麼選

| suite | 題數 | 定義 | 用途 |
|---|---:|---|---|
| `smoke` | 1 | A(6,4,3)：3 → 4，答案已知 | 介面與驗證正例 |
| `known` | 8 | 作者 repo 的**完整**證書，目標多一字；本地有合法證書證明可解 | 主要成功率比較 |
| `frontier` | 8 | 本地最佳證書，目標再多一字 | 繼續找解；不保證存在 |
| `recovery` | 6 | 作者證書固定刪掉一字，要求補回 | 校準，可能只要直接補回，不能當主要優勢證據 |

`known` 的目標為 A(27,8,8)≥776、A(29,8,7)≥352、A(30,8,7)≥405、A(31,8,7)≥476、
A(33,8,7)≥558、A(31,8,8)≥1353、A(38,8,6)≥304、A(40,8,7)≥1231。
來源 certificate、已知解 witness、移除索引（recovery）與所有 hash 都在 manifest 中。

這些 known 題目已被我們的方法解過，因此選題偏向我們；frontier 也是先前測試過的本地難題。
這套資料不是全新、獨立的 held-out test，不能直接推出對所有 CW 問題的優越性。
`frontier` 的「最佳」指本地準備時的值，不代表已核對最新全球紀錄。
`--suite all` 會選 known、frontier、recovery；主比較建議分開跑 known 與 frontier。

## 公平性與計時

* 每個 `(target, seed)` 內的方法順序固定隨機打散；雙方讀取同一份輸入副本。
  同樣的 seed 編號是配對重複實驗，不代表不同程式產生相同隨機軌跡。
* 計時包含程式啟動、初始化、作者的最小 deficit 全列舉、搜尋，以及 CPU worker 重試。
  編譯、準備資料與獨立驗證不計入搜尋預算。
* 作者程式沒有 timeout 參數，由 Python 在期限結束時停止整個 process group。
  我們的程式同時有內部 `-time` 與相同的外部 deadline。停止、回收程序會有少量額外時間。
* `--cpu-workers N` 啟動 N 個作者原版獨立程序，各綁定一個允許的 CPU 核心；任何一個成功就停止其他 worker。
  原版若提早結束且未找到解，會在剩餘時間內用新 RNG seed 重新啟動；所有 attempt 與 RNG seed 都會記錄。
  worker 0 第一個 seed 就是 CLI seed，其餘按固定公式衍生。
* 我們的方法一次使用一張 GPU，host threads 的 affinity 也限制在相同 N 個 CPU 核心。
  因此是 **N CPU cores 與 1 GPU + N host CPU cores 的系統比較**，不能把時間比直接稱為同硬體的演算法加速比。
* 雙方保留各自的初始化演算法：作者完整找 minimal-deficit library，我們使用 GPU minimal-deficit sampling。
  這是在比較完整方法，不是只比較相同初始狀態下的 bit-swap kernel。
* 原版會從 0/1 seed 自行推算 d；腳本強制 seed 的實際最小距離等於題目 d，避免悄悄解成不同問題。
* 每個成功結果都檢查大小、長度、重量、互異與所有成對距離，並另外呼叫 `src/verify.py`。
  找到比 target 更多字也算成功。原始結果、統一格式結果與驗證 log 都會保留。
* 父程序約每 20 ms 觀測一次完成情形，因此成功時間有觀測誤差；deadline 邊界的合法輸出會另外標記。

如果 GPU 或 binary 不可用，記為 `UNAVAILABLE`，不算演算法失敗，也不會產生假的 GPU 成績。
`nvidia-smi` 能看到 GPU 但 CUDA 執行出錯時，會是 `ERROR`，並保留原始 log。

## 輸出與判讀

預設結果保存在 `benchmarks/echols/results/<時間_PID>/`，也可指定新的 `--out` 路徑。
若路徑已存在會停止，避免覆蓋舊實驗；沒有自動 resume。
中斷後可以用 `--report` 整理已完成的部分，尚未執行的 trial 會列為 pending。

| 輸出 | 內容 |
|---|---|
| `REPORT.md` | 每題、每方法成功數／有效次數、缺測、錯誤、PAR-2 |
| `summary.csv` | 相同彙總，可匯入試算表 |
| `results.jsonl` | 每次實驗與 CPU attempts 的完整資料 |
| `provenance.json` | 方法執行順序、參數、CPU affinity、GPU、程式 hash、上游 commit |
| `inputs/`、`manifest.json` | 該次實驗選中的固定輸入副本與可重跑 manifest |
| `trials/<case>/seed<S>/<method>/` | 每次執行的 `result.json`、stdout 與成功證書 |
| `certificate.positions`、`verification.log` | 成功結果與獨立驗證紀錄 |

PAR-2 使用成功時間；`TIMEOUT` 或 `NOT_FOUND` 計為兩倍時限。
`ERROR`、`INVALID`、`UNAVAILABLE` 分開列出並排除計分，不能把缺測方法當成輸家。
統計推論應以 target 為單位處理多個 seeds；這套報表不自動宣稱顯著勝出。

重新產生報表：

```bash
python3 benchmarks/echols/benchmark.py --report benchmarks/echols/results/<時間_PID>
```

用已保存的輸入重跑（另選新的輸出目錄）：

```bash
python3 benchmarks/echols/benchmark.py \
  --manifest benchmarks/echols/results/<時間_PID>/manifest.json \
  --suite known --methods echols,pt_dcore --seeds 1,2 --seconds 30
```

重跑時，原實驗的完整參數以 `provenance.json` 為準；上例只示範如何使用凍結輸入。

## 沒有 GPU 的機器

仍可編譯並執行作者 baseline：

```bash
python3 benchmarks/echols/prepare.py --skip-gpu-build
python3 benchmarks/echols/benchmark.py --suite smoke --methods echols --seeds 1,2 --seconds 2
```

2026-11-19 的本機驗證：兩套程式編譯成功；作者 smoke 2/2 成功並通過獨立驗證；
三題 known、每題 5 秒、兩個 CPU workers 的測試皆正常到時停止。
本機 NVIDIA driver 無法使用，所以尚無這套 harness 的真實 GPU 比較結果。
這些短測只證明腳本可用，不是兩種方法的效能結論。

回歸測試（含真實作者正例；模擬 solver 只用來檢查 harness，不會寫入實驗成績）：

```bash
python3 benchmarks/echols/test_benchmark.py -v
```

上游程式使用 MIT，證書使用 CC0；原始授權保留於 `third_party/` 下載目錄。
