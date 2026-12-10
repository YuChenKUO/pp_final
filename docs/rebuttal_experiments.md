# Rebuttal 用實驗紀錄（2026-12-08，12-09 更新 E1b-3h 最終結果）

這份文件整理 rebuttal 可以引用的實驗：每個實驗的目的、設定、結果、資料位置和限制。
寫 rebuttal 時，數字請直接從這裡或下面列出的原始檔取，**不要**引用已封存的 Phase 1 數字。

標記：**[未做]** 表示沒有資料，只能說明或承諾；**[注意]** 表示寫的時候要附帶的限制。

---

## 0. 總覽

| 代號 | 目的 | 對應問題 | 狀態 |
|---|---|---|---|
| E1 | 用 §5 最終設定重現 56 個 bounds 中的 12 個 | 56 bounds 能否重現、A(46,8,8) 花多少 GPU 時間 | 完成 |
| E1b-15m / 1h / 3h | 從**今天公開表**的最佳 code 出發，看能否超過現表 | 最終系統在 open target 上能否找到新構造 | 全部完成（3h 於 12-09 01:26 跑完） |
| E2 | CPU port（72 核）與 GPU 的成功率比較 | CPU port 對比、67×/31× 的意義 | 完成，但原始檔部分遺失（見 §5） |
| Reseed 統計 | D-core 對 tabu 為什麼沒有明顯幫助 | 是否因為頻繁 reseed | 完成（從 pairs6 log 重新統計） |
| D-core 例子 | 用真實 log 說明 D-core 怎麼選字、怎麼補完 | 請給小例子 | 完成 |
| 既有資料 | pairs6/pairs7、portfolio、消融、pause、kernel 變體 | PT+D-core 何時較好、block size、消融穩定性 | 論文已用的資料，重新整理 |

共同設定（除非另外註明）：binary `cwsa-6794cb6`（與 §5 相同），2,048 walks，restart 20,000 steps，
D-core 為非同步 `-dcore 10 -clique-budget 1000000`（每 10 秒一輪，θ 起始 0.9，host clique search 10⁶ nodes）。
每個找到的 code 都先經過獨立的 `src/verify.py` 驗證才算成功。

---

## 1. E1：最終設定能否重現 56 個 bounds

### 設定

- 硬體：meow1 GPU 2（RTX 4090，UUID `GPU-5e6faa8e-…`），**獨占**；一次只跑一格，CPU 綁 `taskset -c 24-27`。
- 時間：2026-12-03 16:58 → 12-04 05:31。
- 每格預算：**3,600 秒求解時間**（只算 solver 時間，不含驗證）。
- 起點：11-26 舊表上的紀錄 code（也就是論文「改進前」的值）。
- 每一步：目標 M = 目前大小 + 1，依序跑預先指定的 portfolio
  1. plain tabu 150 秒（`-tabu`）
  2. 若未解出，PT+D-core 150 秒（`-pt 0.3 3.0 -dcore 10 -clique-budget 1000000`）

  解出就驗證、換成新 code、再推 M+1；未解出就換 seed 重來，直到預算用完。
- 選格方式：12 個 triple，涵蓋 (8,6)、(8,7)、(8,8)、(10,7)、(10,8)，含論文舉例的 A(46,8,8)、A(47,8,8)、A(45,8,8)。

### 結果

12/12 全部至少達到附錄的值，其中 7 個超過附錄。

| triple | 舊表（起點） | 附錄值 | E1 到達 | 增加字數 | tabu 成功/嘗試 | PT+D-core 成功/嘗試 |
|---|---:|---:|---:|---:|---:|---:|
| A(46,8,8) | 9,875 | 10,002 | **10,041** | 166 | 166/173 | 0/7 |
| A(45,8,8) | 8,192 | 8,258 | **8,273** | 81 | 81/88 | 0/6 |
| A(47,8,8) | 10,672 | 10,750 | **10,753** | 81 | 81/89 | 0/7 |
| A(42,8,8) | 5,350 | 5,391 | **5,402** | 52 | 49/59 | 3/10 |
| A(63,10,8) | 4,230 | 4,232 | **4,237** | 7 | 5/18 | 2/12 |
| A(59,10,8) | 3,011 | 3,013 | **3,015** | 4 | 1/14 | 3/13 |
| A(62,10,8) | 3,741 | 3,743 | **3,744** | 3 | 0/14 | 3/13 |
| A(64,10,8) | 4,798 | 4,800 | 4,800 | 2 | 1/14 | 1/12 |
| A(60,10,7) | 638 | 639 | 639 | 1 | 1/13 | 0/12 |
| A(29,8,7) | 351 | 352 | 352 | 1 | 0/13 | 1/12 |
| A(31,8,8) | 1,352 | 1,353 | 1,353 | 1 | 1/13 | 0/12 |
| A(38,8,6) | 303 | 305 | 305 | 2 | 2/14 | 0/12 |

（其餘 5 個 E1 到達的值與附錄相同，已對照 `paper.tex` 附錄表。）

### A(46,8,8) 的具體成本（回答「需要多少次 extension、多少 GPU 時間」）

- **E1（最終設定，可重現）**：9,875 → 10,041，共 166 次成功的 +1 extension，
  180 次嘗試（173 次 tabu、7 次 PT+D-core），3,600 秒 solver 時間，含驗證的 wall time 4,551 秒，單張 RTX 4090。
  幾乎每一步都是 tabu 在 150 秒內解出（多數只要幾秒）。
- **開發期（論文的 10,002 來源）**：`algo-opt-bounds` branch 的 LOG（11-27/28）記載：
  - 用 `scripts/auto_push.py` 在 3 張 GPU 上跑，所有格子放進優先佇列；方法（PT+D-core、tabu+D-core、LNS、xline）用 Thompson sampling 選；
    時間片從 60 秒起，失敗就倍增到最多 960 秒；另有幾條從表上紀錄重新出發的獨立路線（L3、L4）。
  - A(46,8,8) 起初只試過 PT 和 LNS 各一次，共 121 秒，都失敗；
    11-28 03:40 改用 tabu+D-core 後，以每步 1–5 秒、125 步推到 10,000；同天上午再推到 10,002。
  - **[注意]** 開發期 driver 的 `state.json` 和 log 沒有進 git，無法精確算出每一格的總 GPU 時間。
    rebuttal 建議用 E1 的數字回答成本問題，開發期只做定性描述。

### 資料位置

- meow1 `~/cw-rr/e1/`（每格的 `events.jsonl`、每一步的 code）；Murphy 備份 `/data1/ernestii26/cw-results/bounds/e1/`。
- 腳本：`/data1/ernestii26/cw-results/bounds/e1_bounds.py`。

---

## 2. E1b：從今天公開表出發，能否超過現表

### 設定

- 與 E1 相同的 portfolio 與 binary。
- 起點：**2026-12-03 公開表上目前最好的 code**（下載後驗證、正規化，`e1b-inputs/`）。
  也就是說，表上沒有 L+1 的構造，這是真正的 open target。
- 17 個 triple：(8,6) 5 個、(8,7) 7 個、(8,8) 3 個、(10,7) 1 個、(10,8) 2 個（見下表）。
- 三種預算，各自從表上的 code 重新出發（不是接續前一輪）：

| 輪次 | 每格 solver 時間 | 期間 | GPU 狀況 |
|---|---:|---|---|
| E1b-15m | 900 秒 | 12-04 05:31 → 09:47 | meow1 GPU 2；接在 E1 之後，未另外監控 |
| E1b-1h | 3,600 秒 | 12-04 14:26 → 12-05 07:26 | GPU 2，有監控；約 9% 的取樣時間有另一位使用者 |
| E1b-3h | 10,800 秒 | 12-06 22:25 → 12-09 01:26 | GPU 2，有監控；約 23% 的取樣時間有其他使用者 |

### 結果（超過現表的才列粗體）

| triple | 現表 | 15m | 1h | 3h |
|---|---:|---:|---:|---:|
| A(30,8,7) | 406 | 406 | 406 | 406 |
| A(31,8,7) | 480 | 480 | 480 | 480 |
| A(33,8,7) | 562 | 562 | 562 | 562 |
| A(34,8,7) | 611 | 611 | 611 | 611 |
| A(41,8,7) | 1,308 | 1,308 | 1,308 | 1,308 |
| A(45,8,6) | 588 | **589** | **589** | **589** |
| A(46,8,6) | 603 | 603 | 603 | **605** |
| A(48,8,6) | 722 | 722 | 722 | 722 |
| A(58,8,6) | 1,236 | **1,237** | 1,236 | **1,238** |
| A(63,8,6) | 1,601 | 1,601 | 1,601 | 1,601 |
| A(49,10,8) | 1,047 | 1,047 | 1,047 | **1,048** |
| A(50,10,8) | 1,201 | 1,201 | 1,201 | 1,201 |
| A(63,10,7) | 841 | 841 | 841 | 841 |
| A(27,8,8) | 780 | 780 | 780 | 780 |
| A(30,8,8) | 1,178 | 1,178 | **1,179** | **1,179** |
| A(31,8,8) | 1,366 | 1,366 | 1,366 | 1,366 |
| A(47,8,7) | 2,541 | 2,541 | 2,541 | 2,541 |

- 合計（三輪的最好值）：**17 格中 5 格得到超過現表的已驗證構造**，共多 7 個字：
  A(45,8,6) 589、A(46,8,6) 605、A(58,8,6) 1,238、A(49,10,8) 1,048、A(30,8,8) 1,179。
  這 5 格的最好值都是 3h 那輪達到的；其餘 12 格在 3 小時內都沒有進展。
- E1b-3h 每一步的來源（第幾秒、哪個 stage）：

| triple | M | 累計 solver 秒數 | stage |
|---|---:|---:|---|
| A(45,8,6) | 589 | 433 | tabu |
| A(46,8,6) | 604 | 723 | tabu |
| A(46,8,6) | 605 | 2,727 | PT+D-core |
| A(58,8,6) | 1,237 | 2,824 | tabu |
| A(58,8,6) | 1,238 | 5,900 | tabu |
| A(49,10,8) | 1,048 | 4,406 | PT+D-core |
| A(30,8,8) | 1,179 | 6,566 | PT+D-core |

- 對照 E1：從舊表出發的格子常常一小時推幾十到上百字；從今天的表出發，即使給 3 小時，17 格中也只有 5 格推進 1–2 字，12 格完全沒有進展。
  可以直接說明：開發期的 56 個多數是「軟」紀錄（剛投稿、還有空間），現在表上的值已經接近這個方法的極限。

### [注意]

- 15m、1h、3h 是三次獨立的搜尋，不是同一個搜尋延長；所以 1h 沒有重現 15m 的 A(58,8,6) 1,237 並不矛盾（隨機性）。
- E1b-1h 和 E1b-3h 的 GPU 有一部分時間與其他使用者共用（監控 log 每分鐘一筆），條件比 E1 差；
  這只會讓結果偏保守。

### 資料位置

- meow1 `~/cw-rr/{e1b,e1b1h,e1b3h}/`；Murphy 備份 `/data1/ernestii26/cw-results/bounds/`（四輪都已備份）。
- GPU 監控：`e1b1h_gpumon.log`、`e1b3h_gpumon.log`（同目錄）。
- 起點 code：`e1b-inputs/a{n}.{d}.{w}.{L}.txt`；來源網址 `e1b_urls.txt`；表 snapshot `/data1/ernestii26/tmp/table-1203-2210/Andw.html`。

---

## 3. D-core 對 tabu 為什麼沒有明顯幫助：不是 reseed 太頻繁

### 方法

從 pairs6（論文 §5 主實驗，107 個 primary target × seed 1–5，300 秒）的每個 `stdout.log` 重新統計：
每個成功的 trial 是被誰解出的、解出前經過幾個 D-core round、有沒有 reseed。
腳本：`docs/results/reseed_counts.py`（535 個 log 全部讀到，沒有缺檔）。

### 結果

| | tabu+D-core | PT+D-core |
|---|---:|---:|
| 解出的 trial | 265 | 255 |
| 由 walk 解出（不是 D-core 直接補完） | 216 | 173 |
| … 在第一個 D-core round（10 秒）之前 | 193（中位數 1.3 秒） | 135（中位數 2.5 秒） |
| … 經過至少一個 round 後 | 23 | 38 |
| … 經過至少一次 reseed 後 | **0** | 13 |
| 所有 535 個 trial：每個 trial 的 round 數中位數 | 11 | 19 |
| 所有 535 個 trial：reseed 次數中位數 | 0 | 0 |
| 至少 reseed 一次的 trial | 183/535 | 243/535 |

### 解讀（可直接寫進 rebuttal）

1. **reseed 並不頻繁**。只有 host clique search 用完 10⁶ nodes（budget hit）時才 reseed；
   如果 exact search 證明 backbone 無解，D-core 只提高 θ、不 reseed。tabu+D-core 的 round 有 56% 是這種證明。
2. **D-core 很少有機會出手**。tabu 解出的 trial 有 89%（193/216）在第一個 round 之前就解出；
   經過 round 後才由 walk 解出的 23 個，沒有一個發生過 reseed。tabu 要嘛幾秒內解出，要嘛卡住。
3. **tabu 卡住時，效果因類別而異**（pairs6）：

   | (d,w) | tabu | tabu+D-core |
   |---|---:|---:|
   | (10,8) | 37/75 | 50/75 |
   | (10,7) | 48/85 | 44/85 |
   | 全部 primary | 254/535 | 265/535（p = 0.215） |

4. **walk 被暫停也不是原因**（`docs/results/gpu-performance/README.md` §5、§9）：
   - 沒解出的 run 中，D-core 讓 walk 暫停 11–29%（中位數，依類別），幾乎都花在 GPU pool heuristic（每輪上限 3 秒）。
   - 在獨占 4090 上把 heuristic 拿掉（`-dgpu 0`，(10,7) 17 格 + (8,6) 14 格，seed 1–3，93 對）：
     walk 步數多 1.36 倍，但成功從 57 降到 51（targets 1 好 / 7 差，p = 0.070）。heuristic 值得它的暫停時間。
5. **單純 reseed 也幫不了 tabu**（消融，(10,8) 19 個 target）：完整 completion 64 vs 只 reseed 53（原始，0/6，p = 0.031）；
   12-10 在單一 RTX 4090 重跑為 64 vs 52（0/4，p = 0.125，不顯著）。兩次都沒有任何 target 是只 reseed 較好，
   rebuttal 只寫「兩次獨立重跑中只 reseed 從未在任何 target 勝過完整 completion」，不要再引用 p = 0.031。
   增益來自 consensus + completion，而不是 reseed 或暫停。

---

## 4. D-core 小例子（真實 log）

來源：`/data1/ernestii26/cw-results/pairs6/benchmarks/echols/results/pairs6-L1/trials/old233_29_8_7/seed4/pt_dcore_b1m/stdout.log`
（A(29,8,7)，起點 L = 351 字，目標 M = 352，PT+D-core，seed 4）。

每 10 秒：

1. **選 elite**：cost 最低的 walk（這裡約 285–299 條，cost 1–2）。
2. **選要保留的字（backbone）**：一個字若出現在至少 θ 比例的 elite walk 中就保留。保留的字兩兩相容。
3. **找剩下的字**：在 GPU 上列舉所有和整個 backbone 距離都 ≥ d 的 weight-w 字（pool），
   需要在 pool 裡找到 need = M − |backbone| 個兩兩相容的字（clique）。
   先跑 quick exact check，再跑 GPU pool heuristic（3 秒），最後 host 上的 exact clique search（10⁶ nodes，背景執行）。
4. **結果**：找到 → code 補完；exact search 證明最大 clique < need → backbone 無解，θ 提高到 1 − (1 − θ)/2；
   budget 用完 → 從 backbone reseed walks。

| 時間 | θ | backbone | need | pool | 結果 |
|---|---|---:|---:|---:|---|
| 10 s | 0.900 | 338 | 14 | 42 | 最大 clique 13（exact）→ 無解 |
| 20 s | 0.950 | 326 | 26 | 101 | 25 → 無解 |
| 30 s | 0.975 | 323 | 29 | 109 | 28 → 無解 |
| 40 s | 0.988 | 316 | 36 | 139 | 35 → 無解 |
| 50 s | 0.994 | 302 | 50 | 202 | 49 → 無解 |
| 60.8 s | 0.997 | 284 | 68 | 331 | **GPU pool heuristic 找到 68 個 → code 補完** |

重點：每一輪都**差一個字**（最大 clique = need − 1）。每次證明無解後 θ 提高，backbone 變小、pool 變大，
搜尋空間逐步放寬，直到第 6 輪補完。

另一個由 budget hit 觸發 reseed 的例子（A(56,8,6)，`pairs6-T1/.../old233_56_8_6/seed5/pt_dcore_b1m/stdout.log`）：
θ 0.95，backbone 1,143，need 21，pool 1,497，clique search 找到 20 個後用完 10⁶ nodes → 從 backbone 1,143 reseed walks。
這格 300 秒內 29 輪都沒補完。

---

## 5. E2：CPU port 與 GPU 的成功率

### 設定

- CPU：ws2–ws6（Intel Xeon Platinum 8352V，雙 socket 72 核），binary `cwsa_cpu-0b16a94`（g++ -O3 -mpopcnt），
  2,048 walks，300 秒，107 個 primary target × seed 1–5。兩個 arm：CPU tabu、CPU PT+D-core。
- GPU 對照：pairs6 同 target、同 seed 的 GPU 結果（RTX 3090，兩個 arm 共用一張）。

### 結果（reviewer session 先前從原始檔算出）

| | CPU（72 核） | GPU | GPU 較好 / 較差的 target | sign-flip p |
|---|---:|---:|---:|---:|
| tabu | 192/535 | 254/535 | 23 / 0 | 2.4×10⁻⁷ |
| PT+D-core | 220/535 | 255/535 | 23 / 9 | 0.003 |

排除有外部負載的 ws3 後結論不變。

### [注意] 原始檔部分遺失

12-08 檢查時，ws2、ws3 的 `/tmp/ernestii26-e2` 只剩空目錄，ws5、ws6 的目錄已不存在（/tmp 被清掉）。
只有 ws4 的部分完整（21 個 target × 5 seeds × 2 arms，210 個 log），已備份到 `/data1/ernestii26/cw-results/e2/`。
**上表的 192/220 目前無法從原始檔重新驗證**。rebuttal 引用時可以用，但要知道無法重算；
如果之後需要重新驗證，只能重跑（需要先問使用者，ws 有管理員的使用限制）。

---

## 6. 67×／31× 對上 bit-sliced、NUMA-aware 的 CPU port

**[未做]** 沒有實作這樣的 CPU port。以下是根據現有量測的估算，rebuttal 要明確標為估算。

現有 port：沒有 bit slicing，用 `taskset` 綁前 t 個實體核（先 socket 0），記憶體 first-touch、沒有 `numactl`，
72 核時 tabu 37×、PT 26×（相對單核），平行效率 51% / 36%。

| 假設 | tabu 比值 | PT 比值 |
|---|---:|---:|
| 現在（論文） | 67× | 31× |
| CPU 也得到 bit slicing 的 1.5–2.3× | 29–45× | 31×（PT proposal 不用 bit slicing） |
| 再假設 72 核完美擴展（tabu 再 ×1.95、PT 再 ×2.77） | 15–23× | 約 11× |

- 即使兩項都達到最理想，GPU 仍有約 10 倍以上的 throughput 優勢。
- throughput 比不等於成功率比：E2 中 72 核 CPU 的成功率差距（192 vs 254、220 vs 255）遠小於 67×/31×。
- **[未做]** 沒有量能耗或成本。

---

## 7. 什麼時候用 PT+D-core、什麼時候用 tabu

### 單一方法：依 (d,w) 類別選

| (d,w) | tabu | PT+D-core | 來源 |
|---|---:|---:|---|
| (10,8) | 37/75 | 49/75 | pairs6（共用 3090） |
| (10,8) | 41/75 | 51/75（0/10 對 discordant 偏 PT+D-core，p = 0.002） | pairs7（獨占 4090） |
| (10,7) | 48/85 | 25/85 | pairs6 |
| (10,7) | 48/85 | 33/85（p = 0.006，偏 tabu） | pairs7 |
| (8,7) | 47/115 | 60/115 | pairs6 |
| (10,9)、(8,14) | 0/5、0/5 | 5/5、4/5 | pairs6 |
| (10,14) | 5/5 | 0/5 | pairs6 |
| 全部 primary | 254/535 | 255/535 | pairs6 |

E1 也一致：大的 (8,8) 系列（A(45..47,8,8)）幾乎每步都是 tabu 推進；(10,8) 的 A(59,10,8)、A(62,10,8) 多數步驟是 PT+D-core。

### 不知道類別時：用 portfolio

真實的單一 process portfolio（port2，新的 seed 6–10，RTX 4090）：
tabu 150 秒 → PT+D-core 150 秒 解 **302/535**，tabu 150 秒 → 純 PT 150 秒 解 281/535
（+3.9 個百分點，95% CI +0.9 到 +7.1；13/4 個 target，sign-flip p = 0.017）。
資料：`docs/results/port2-summary.md`。

---

## 8. 小 M 時一個 block 跑多條 walk？

- **[未做]** tabu 沒有 warp-per-walk 或 multi-walk-per-block 的版本。
- 已有量測（`docs/results/gpu-performance/gpu-strat-kernel-variants.csv`）：
  - tabu 在 M ≤ 215（107 個 primary 中 14 個）時，barrier 占 stall 的 63–66%，128 threads 比 256 快 1.4–1.5×。
  - PT 在 M < 1,024 已經是 warp-per-walk，且在 12 個 target 上都在 6 種 layout 最佳值的 8% 以內。
- 可以回答：方向是合理的，PT 已經證明它在小 M 有效；tabu 的版本列為 future work。
  所有 confirmatory run 用固定 kernel 設定是刻意的（避免 kernel 選擇和 target 大小交互影響結果）。

---

## 9. 消融在單一 GPU 型號上是否穩定（12-10 重跑）

- 原始消融（`docs/results/ablation-summary.md`）跑在 RTX 2080 Ti、3080、4060 Ti、共用的 3090／5090 上；
  每一對兩個 arm 在同一張 GPU 上同時跑，比較本身是配對的，但不同 target 落在不同型號。
- **12-09 23:02 – 12-10 13:59 重跑**：B2（consensus vs 同大小單一 walk）和 B3（completion vs 只 reseed），PT 和 tabu 各一組，
  (10,8) 19 target × 5 seed、每對 300 秒，用原本的 binary（B2：cwsa-33cb59b；B3：cwsa-718589f）和原本的設定。
  全部在 RTX 4090：meow1 GPU 3；B2 tabu 的 case 63、64 移到 Murphy GPU 2、3 以提早跑完。
- 結果（`docs/results/ablation_ded_analysis.py`，資料在 Murphy `cw-results/ablation-ded/`）：

| 消融（19 target，95 對） | 原始（混合 GPU） | 重跑（RTX 4090） |
|---|---|---|
| B2 consensus vs 單一 walk，PT | 64 vs 46，0/8，p = 0.0078 | **67 vs 46**，0/9，p = 0.0039 |
| B3 completion vs 只 reseed，PT | 65 vs 47，0/7，p = 0.016 | **65 vs 47**，1/8，p = 0.020 |
| B3 completion vs 只 reseed，tabu | 64 vs 53，0/6，p = 0.031 | **64 vs 52**，0/4，p = 0.125 |
| B2 consensus vs 單一 walk，tabu | 66 vs 54，1/5，p = 0.16 | **64 vs 55**，1/5，p = 0.22 |

  （「0/8」= variant 較好／較差的 target 數。primary 15：B2 PT p = 0.016，B3 PT p = 0.039，B3 tabu p = 0.25，B2 tabu p = 0.375。）
- 結論：PT 的兩個消融幾乎完全重現且仍顯著；tabu 的兩個方向相同但都不顯著，和論文「D-core 對 tabu 沒有確認的效果」一致。

---

## 10. 和 56 bounds 相關的更正（寫 rebuttal 時必須一起處理）

12-03 對照 11-26 表 snapshot 和目前的表：

- 56 個中，38 個目前表上的值等於我們的。
- **13 個在 11-26 的 snapshot 上其實已經有他人更大的值**，論文「相對 11-26 表的改進」對這 13 個不成立。
- 4 個在 11-26 時是最佳，之後被他人超過。
- 1 個（A(40,8,6)）不在表上。

論文的「56」怎麼改由使用者和 reviewer session 決定。建議 rebuttal 以 E1（最終設定在固定預算下可重現並超過附錄）
和 E1b（從現表出發找到 5 個新構造）作為主要證據，開發期的數字只做背景說明。
腳本：`docs/results/bounds_check.py`；表 snapshot：`data/datasets/old_codes/metadata/table_2026-11-27.html`、`table_2026-12-03.html`。

---

## 附：資料與腳本索引

| 內容 | 位置 |
|---|---|
| E1、E1b-15m、E1b-1h、E1b-3h、腳本、GPU 監控 | Murphy `/data1/ernestii26/cw-results/bounds/` |
| E2（只剩 ws4） | Murphy `/data1/ernestii26/cw-results/e2/` |
| pairs6、pairs7、port2 原始 log | Murphy `/data1/ernestii26/cw-results/{pairs6,pairs7,port2}/` |
| reseed 統計 | `docs/results/reseed_counts.py` |
| D-core round 統計 | `docs/results/dcore_rounds.py`、`dcore-rounds.md` |
| 配對結果 | `docs/results/pairs_analysis.py`、`pairs-summary.md` |
| portfolio | `docs/results/port2_analysis.py`、`port2-summary.md` |
| 消融 | `docs/results/ablation_analysis.py`、`ablation-summary.md` |
| GPU 效能、pause、heuristic 消融、kernel 變體 | `docs/results/gpu-performance/README.md` 與同目錄 csv |
| CPU scaling | `docs/results/cpu-scaling/` |
| 開發期紀錄（A(46,8,8) 歷史） | `git show 04d25d7:docs/LOG.md` |
