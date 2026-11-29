# Phase 1 要跑的資料、程式與分工

**完整跑 125 題，每次同時量 100,000 步與 300 秒。** 每題跑 GPU tabu、tabu+D-core、PT、PT+D-core 和 LNS，各五個 seeds，共 **3,125 次 GPU trial**。組員的一張 RTX 4090 跑 50 題，你的四張 RTX 4090 跑 75 題。你另外負責全部 125 題的 Echols CPU baseline。

## 直接開跑

兩邊使用同一個 Git commit，從 repo 根目錄執行各自的指令。

| 誰跑 | 指令 | 會啟動什麼 |
| --- | --- | --- |
| 組員 | `bash benchmarks/echols/run_phase1.sh teammate` | GPU 0 上同時啟動兩個工作，各 25 題，使用不同的 CPU 核心和輸出目錄 |
| 你 | `bash benchmarks/echols/run_phase1.sh local` | 你的 GPU 0–3 各啟動一個工作，跑分到的 19、19、19、18 題 |

兩條指令讀同一份題單和分工 CSV，使用同一套五種方法的參數。只想確認排程時，把 `--dry-run` 加在指令最後。單獨重跑一批可用 `python3 benchmarks/echols/benchmark.py --assignment teammate:0:1`，把代號換成分工表的 `owner:gpu:queue`。

交回 launcher 印出的整個結果目錄。每批都有 `REPORT.md`、`results.jsonl`、`provenance.json` 和逐次日誌。每筆結果有 `work_result`、`time_result`、實際完成步數和外層量到的 `wall_seconds`。Provenance 保留 Git commit、題單與分工表的雜湊、實際參數及執行檔雜湊。

## 資料和程式在哪裡

所有指令從 repo 根目錄執行。

| 要用的東西 | 路徑 |
| --- | --- |
| 125 題候選題單，含題目 ID、參數、目標和起始碼路徑 | [phase1_candidates.json](../data/datasets/old_codes/phase1_candidates.json) |
| 交給程式的起始碼檔案 | [data/datasets/old_codes/codes/](../data/datasets/old_codes/codes/) |
| 五張 GPU 各自要跑的題目 ID | [phase1_gpu_assignments.csv](phase1_gpu_assignments.csv) |
| GPU 搜尋程式 | `bin/cwsa`，兩邊在同一個 Git commit 下用 `make bin/cwsa` 編譯 |

例如 `old233_27_8_8` 讀取 `data/datasets/old_codes/codes/old233_27_8_8.txt`，從 775 個碼字找至少 776 個碼字。

## 要跑的組和共用參數

每題跑兩組 D-core 配對，再跑 LNS。五個 GPU 方法的 seeds 都是 **`1,2,3,4,5`**，並共用 **`-deterministic -checkpoint-iters 100000 -checkpoint-seconds 300`**。Tabu 和 PT 的四個版本另外用 `-walks 2048 -restart 20000`。D-core 仍每 20,000 moves 觸發。

| 比較組 | 一般版 | D-core 版 |
| --- | --- | --- |
| Tabu | `-tabu` | `-tabu -dcore-iters 20000 -pool-iters 5000 -dtheta 0.9` |
| PT | `-pt 0.3 3.0` | `-pt 0.3 3.0 -dcore-iters 20000 -pool-iters 5000 -dtheta 0.9` |

下面是 `old233_27_8_8` 的 **Tabu+D-core、seed 1**。`27 8 8 776` 依序是 `n d w target`，`-keep 775` 是起始碼的大小。換題時按題單替換這些值和 `-init` 路徑。換方法時只換表中的方法旗標。每個題目、方法和 seed 用自己的輸出檔。

```bash
make bin/cwsa
mkdir -p benchmarks/echols/results/phase1-checkpoints
RUN=benchmarks/echols/results/phase1-checkpoints/old233_27_8_8-dcore-seed1
TIMEFORMAT='wall_seconds=%3R'
{
  time CUDA_VISIBLE_DEVICES=0 bin/cwsa 27 8 8 776 \
    -init data/datasets/old_codes/codes/old233_27_8_8.txt -keep 775 \
    -deterministic -checkpoint-iters 100000 -checkpoint-seconds 300 \
    -walks 2048 -restart 20000 -seed 1 \
    -tabu -dcore-iters 20000 -pool-iters 5000 -dtheta 0.9 \
    -o "$RUN.positions" > "$RUN.log" 2>&1
} 2> "$RUN.time"
```

### LNS 版本

LNS 使用 **`-lns 6`** 和相同的雙門檻參數。每次先做 conflict profiling，再進入 repair。100,000 以 repair 次數計，每次最多移除 6 個碼字。範例用同一題、seed 1。 [固定工作量參數](../README.md#fixed-work-searches)

```bash
mkdir -p benchmarks/echols/results/phase1-checkpoints
RUN=benchmarks/echols/results/phase1-checkpoints/old233_27_8_8-lns-seed1
TIMEFORMAT='wall_seconds=%3R'
{
  time CUDA_VISIBLE_DEVICES=0 bin/cwsa 27 8 8 776 \
    -init data/datasets/old_codes/codes/old233_27_8_8.txt \
    -lns 6 -deterministic -checkpoint-iters 100000 -checkpoint-seconds 300 -seed 1 \
    -o "$RUN.positions" > "$RUN.log" 2>&1
} 2> "$RUN.time"
```

上面的手動單次範例把 wall-clock 秒數寫進 `.time`。用 launcher 批次跑時，直接讀 `results.jsonl` 的 `wall_seconds`，包含初始化、LNS profiling、搜尋與輸出，獨立證書驗證另計。Tabu 和 PT 的 solver 日誌另有 `secs`，LNS 日誌也印出 profiling 與 repair 的耗時。

### 停止條件與兩種結果

找到解就提早結束。還沒解時，必須 **走到 100,000 步且經過 300 秒**才結束，先到的門檻不會停止搜尋。Tabu 和 PT 在第 100,000 步若有 D-core 輪次，會先完成該輪。

| 找到解時的步數和證書產出時間 | `work_result` | `time_result` |
| --- | --- | --- |
| 80,000 步、120 秒 | `SUCCESS` | `SUCCESS` |
| 120,000 步、120 秒 | `NOT_FOUND` | `SUCCESS` |
| 80,000 步、350 秒 | `SUCCESS` | `NOT_FOUND` |
| 兩個門檻都到達，仍未找到解 | `NOT_FOUND` | `NOT_FOUND` |

時間從 harness 啟動 solver 前算起，以證書檔的輸出時間判定。證書事後獨立驗證。已寫入結果但未觀察完的門檻記為 `CENSORED`，整個 harness 中斷時未寫入的 trial 保留為 pending。CUDA 錯誤和無效證書另記。兩種成功率都由報表列出，TTS 和 PAR-2 使用 300 秒的結果。

## 完整 125 題怎麼分工

| 誰跑 | 分工表中的 GPU | 佇列 | 題數 | Trial 數 |
| --- | --- | --- | ---: | ---: |
| 你 | `local,0` | 1 | 19 | 475 |
| 你 | `local,1` | 1 | 19 | 475 |
| 你 | `local,2` | 1 | 19 | 475 |
| 你 | `local,3` | 1 | 18 | 450 |
| 組員 | `teammate,0` | 1、2 | 50 | 1,250 |

一天跑完的話，組員的 GPU 需要合計約 **52 次 trial／小時**，你的四張卡合計約 **78 次 trial／小時**。未解的 trial 至少跑 300 秒，實際工期依提早找到解的比例和併跑速度而定。先用大題確認同卡併跑的顯存與速度。LNS 的容量測試也納入 `old233_64_10_8`，它在 125 題中要掃描的候選碼字最多。

每題核對 25 次 GPU trial。彙整時保留題目、方法、seed、兩個結果欄、實際 moves 或 repairs、實際秒數與同卡的 process 數。Harness 會獨立驗證成功證書，手動跑的結果可用 `python3 -I src/verify.py <證書路徑>` 驗證。

## CPU 補充組 由你跑 Echols

Echols 走固定 **300 秒、8 個 CPU workers、seeds `1,2,3,4,5`**，也沿用完整 125 題。從 [benchmark.py](../benchmarks/echols/benchmark.py) 用 `--methods echols` 啟動，程式會呼叫 `bin/echols_seed`。下面用一題檢查指令與排程。跑全部 125 題時，移除 `--cases` 和 `--dry-run`，並指定新的輸出目錄。CPU 組共 625 次 trial，單一 job 的搜尋預算上限是 52 小時 5 分鐘。

```bash
python3 benchmarks/echols/benchmark.py \
  --manifest data/datasets/old_codes/phase1_candidates.json \
  --cases old233_27_8_8 --methods echols \
  --seeds 1,2,3,4,5 --seconds 300 --cpu-workers 8 \
  --out benchmarks/echols/results/phase1-echols-plan --dry-run
```

## 這份分工能回答什麼

六個方法此次都排進 125 題。雙門檻 GPU 結果可用於兩組 D-core 的固定步數配對，也可報 300 秒成功率、TTS 和 PAR-2。這套 GPU 方法維持 deterministic，D-core 按步數觸發。Echols 另以 300 秒預算提供系統比較。 [Phase 1 研究計畫](research_positioning.md#phase-1--單次延伸與方法各自的強項)
