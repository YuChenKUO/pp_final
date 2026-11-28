# cwcode 實驗紀錄（branch `algo-opt-bounds`）

這個 branch 的目標是改進演算法並找新的下界，不限方法。每次嘗試的完整輸出存在 `logs/attempts/`，
摘要存在 `logs/attempts.tsv`（欄位見 `scripts/attempt_parse.py`）。這兩個目錄都不進 git。

## binary 版本

每改一次方法就複製一份 binary，每次嘗試的 `#META` 都記有 binary 名稱、sha1 和 commit。

| binary | sha1 | 原始碼 | 內容 |
|---|---|---|---|
| `bin/cwsa_base` | 9c48a684e3 | 2ae8644 | branch 起點 |
| `bin/cwsa_v2` | 9808d2a0c7 | 877b3f4 前的工作目錄 | 加 `-elite`（還帶著後來刪掉的 `-drop`） |
| `bin/cwsa_v3` | 840f16d7ff | 877b3f4 | `-elite`，不含 `-drop` |
| `bin/cwsa_v4` | eba91a6090 | 92efbd6 | PT 不配置 tabu 陣列 |
| `bin/cwsa_v5` | 1452f89b62 | def1e99 | LNS 在 repair 中途時間到也印出計數 |
| `bin/cwsa_v6` | 5338cc264d | 1e16083 | `-complete`（跨路線 D-core 的補完） |
| `bin/cwsa_v7` | f12c77b9b4 | e891cd7 | `-complete` 的 MIS 備援和 release rounds（PT／tabu 路徑和 v6 相同） |

## 11-27 18:45：最新的 Brouwer 表

- 抓了 11-27 的表（`data/table/andw_20261127.html`，解析成 `data/seeds/live/table.tsv`），
  以及 d=6、8、10、12、14、16 所有的紀錄 code（`data/seeds/live/`，不進 git）。
- 我們先前的紀錄幾乎都已經被收錄（來源標 Hu）；也有人超過我們，例如 A(57,10,8) 2864（Wu）、
  A(62,10,8) 3741（Wu）、A(34,8,7) 607。
- 試跑：從 Wu 的 A(57,10,8)=2864 出發，PT+D-core 5.4 秒就找到 2865。最近投稿的紀錄很「軟」。

## 自適應推進 driver（`scripts/auto_push.py`）

- 所有格子放進優先佇列：最近投稿者的紀錄、上下界差距大的格子優先。成功就立刻再推 M+2；失敗就換方法，
  每失敗 len(方法數) 次，時間片加倍（60 秒起跳，最多 960 秒）。
- 方法：PT+D-core、LNS（K=6，profile 太大時改 K=4）、tabu+D-core、xline（見下）。
- 每個 code 都先用 `verify.py` 驗證，並檢查 header 的 M 等於檔名的 M，通過才算成功。
- 18:58 起在 GPU 3、0 上跑，19:13 起加入 GPU 1。第一小時的成功多半來自「軟」紀錄：
  A(27,8,12) 3374 → 3385（Di，11-26 才投稿）、A(52,10,8) 1579 → 1583、A(42,8,8) 5350 → 5390。

## 負面結果

- **`-drop R`**（每條 walk 從紀錄裡拿掉某個隨機字附近的 R 個字再 greedy 補回）：A/B 測試，每格 90 秒，
  PT+D-core。A(28,8,9)：bestEver 1（不 drop）、20（R=8）、65（R=24）；A(40,8,7)：1 對 12（R=8）。
  補洞後起點太差，已從原始碼刪除。
- **循環／準循環不變 code**（`src/orbit_search.cpp`，規定自同構群，搜尋軌道代表元）：每組 40～60 秒。
  A(40,8,7)：Z40 800、Z39+1 819、Z20×2 800（紀錄 1231）。A(29,12,13)：Z29 116、Z28+1 98、
  Z14×2 98、Z7×4 91（紀錄 153）。A(29,12,14)：Z29 116（紀錄 174）。差距太大，停止。
- **shortening 推鄰格**（`scripts/neighbors.py`）：用我們的 code 和表上所有 code，對每個座標取 0／1
  並取補碼，都沒有超過表上的值。

## elite hand-off（`cwsa -elite FILE`）

- PT／tabu 失敗時，最好的 walk 通常只差一對衝突。拿掉衝突最多的字直到合法，得到一份和紀錄一樣大、
  但結構不同的 code，下一次 LNS 就從它出發。
- 推進 driver 前段（19:13～19:40）：LNS 從 elite 3/7 成功，從紀錄 4/13。之後（19:42～20:30）
  elite 1/18，紀錄 5/59，看不出差異。成對的受控比較（`benchmarks/elite_pair`）排在排程實驗之後跑。

## Thompson sampling 選方法（19:42 起）

- 每一類 (d, w) 記錄各方法的勝場和嘗試次數，失敗後從 Beta(1+勝, 1+敗) 抽樣選下一個方法，剛失敗的方法
  抽樣值乘 0.5，讓卡住的格子仍會輪替。19:42 時的 log：d=8、w=8 的 tabu 31/33、PT 29/43，
  所以這一類幾乎都改選 tabu；d=10、w=8 以 PT 為主。

## 記憶體：PT 不再配置 tabu 陣列（v4）

- d=6 加進 driver 後，大 M 的格子沒有任何輸出。重跑 A(28,6,9) M=11389 得到
  `CUDA out of memory at src/cwsa.cu:1982`：tabu 陣列是 walks×M×n 個 int（這裡 2.6 GB），
  但 PT 的 kernel 從不讀它，只有 `blockRestart` 會清 0。改成只有 `-tabu` 才配置。
  A(29,8,7) 512 walks、40000 步的 `-check` hash 前後相同（5bc7fe78d2df99ea）。
- driver 在大 M 時減少 tabu 的 walk 數，讓 tabu 陣列維持在 3 GB 左右，並記錄 CUDA 錯誤。
- d=6 的 21:25～22:37：GPU 0 上 65 次嘗試，0 次成功。

## 記錄格式（21:33 起）

- 每次嘗試存一個檔 `logs/attempts/<時間>_<格子>_<M>_<方法>.txt`：第一行 `#META {json}`，內容有格子、
  起點和目標 M、方法、起點來源（table／ours／elite／xline）、時間片、實際耗時、cwsa 的 seed、binary
  sha1、commit、GPU 編號，以及開始和結束時 GPU 的使用率和別人的程序數、Thompson 的各方法機率
  （2000 次抽樣）、這一類的勝場和嘗試次數；之後是完整的 cwsa 輸出。
- `scripts/attempt_parse.py` 解析出成功的元件（walk、dcore-gpu、dcore-host、dcore-mwis、
  dcore-backbone、lns-k-for-k+1、xline-*）、D-core 每一輪的 backbone/need/pool/clique/exact 或 budget、
  LNS 的計數、bestEver 和 CUDA 錯誤。`tests/test_attempt_parse.py` 用 cwsa 的實際字串格式測試。
- 21:30 起 GPU 3 上有另一位使用者的 vLLM（20:17 起），GPU 0、1 上也常有別人的程序，`gpu_others0/1` 欄位有記。

## 受控實驗（只跑這兩個，結果先存著）

- `benchmarks/push_policy`：Thompson 和固定輪替，同樣 40 格（規則選出：d=8、10，M ≤ 4000，紀錄來自
  Di/Wu/Hu/Sma/Ol/Bo，用固定種子抽 40 格）、同一個 binary（v4）、同樣從表上紀錄出發、同時跑 1.5 小時，
  rep2 交換 GPU。
  - rep1（Thompson GPU 1，輪替 GPU 3）：Thompson 114 次 31 勝、增加 31；輪替 104 次 21 勝、增加 21。
    但被別人占用的比例不同：Thompson 0.22，輪替 0.56。
  - rep2（交換 GPU）進行到 0.49 GPU 小時時：Thompson 26 勝、輪替 20 勝，兩邊都沒被占用。
- `benchmarks/elite_pair`：同一格、同 seed、同時間，LNS 從 elite 和從紀錄出發的成對比較（3 個 seed）。
  排在 rep2 之後，在 GPU 1、3 上跑。

## 獨立路線（lineage）

- 受控實驗從表上紀錄重新出發，有 6 格比主線推得更遠，例如 A(52,10,8) 1583 → 1585、
  A(51,10,8) 1377 → 1379。主線一直從自己最新的 code 往上推，容易卡在同一條路線上。
- `scripts/merge_found.py` 把其他目錄裡更大的 code 驗證後合併進 `results/found`。
- 22:40～00:20 GPU 0 跑了一條從表上紀錄出發的獨立路線 L2（`results/lineages/L2`，不進 git）。

## 跨路線 D-core（xline，`cwsa -complete`，v6）

- 想法來自 CMSA：多條路線各自最好的 code，取至少 90% 的路線都有的字當 backbone，把路線之間有爭議的
  區域整個釋放，再直接補完。
- 門檻：用過半數時，A(52,10,8) 的 backbone 是 1579 字，等於共同祖先（表上紀錄）；取 0.9（4 條路線即交集）
  只剩 1501 字。
- 原本的 greedy 補法（cwsa `-init` 用 128 個候選字補）補 87 個字，30 秒後 cost 還停在 131。
- `-complete`：GPU 列出所有和 backbone 相容的字（pool），pool ≤ 2000 用 GPU pool heuristic 再加 host 的
  精確 clique，更大的 pool 用 MIS 局部搜尋。A(52,10,8)：backbone 1501、need 87、pool 8749，
  MIS 31.6 秒補完，**1588**（主線原本 1587）。
- driver 的 `xline` 方法：路線少於 3 條就退回 PT。同時發現 driver 原本都沒傳 `-seed`，
  所以每次都用 cwsa 預設的 seed 1，重複的嘗試會重播同一條軌跡；現在每次都抽新的 seed，記在 `rseed`。
- 00:24 起主 driver 在 GPU 0 用 v6 跑，方法包含 xline。

## 目前的紀錄（對照 11-27 的表，`python3 -I src/status.py data/table/andw_20261127.html`）

00:25 時有 27 格超過表上的值，例如：A(42,8,8) 5350 → 5390、A(28,10,14) 817 → 828、
A(27,8,12) 3374 → 3385、A(43,8,8) 6421 → 6432、A(44,8,8) 7738 → 7749、A(52,10,8) 1579 → 1588、
A(51,10,8) 1376 → 1382、A(47,8,8) 10672 → 10680、A(57,10,8) 2864 → 2871、A(55,10,8) 2424 → 2430。

## 可重現性（11-28 整理）

固定 seed 時各部分的情況：

- **可重現**（seed 和步數固定時完全相同）：PT 的 walk（亂數由 seed 和 walk 編號決定，溫度交換用固定 seed 的
  host 亂數；v3 和 v4 的 `-check` hash 相同）、seeded 初始化的 greedy 補字（比較 key 含隨機位元和執行緒編號，
  不會平手）、D-core pool 和 LNS profile（GPU 用 atomic 寫入，但之後都排序）、`-elite`。
- **不可重現**：
  - tabu：near list 用 atomicAdd 建，順序會變，平手時的 move 跟著變（原始碼註解也寫明）。
  - D-core 的時機：按牆鐘時間觸發（`-dcore 10` = 每 10 秒），host clique 非同步執行，完成和重新播種的時機
    取決於實際速度；GPU 被別人占用時 PT+D-core 的軌跡就會分岔。
  - `-time` 上限：步數、LNS 迭代、MIS、clique 的截止點都由時間決定，同一個 seed 在慢的 GPU 上可能來不及。
- **driver**：Thompson 抽樣和每次嘗試的 cwsa seed 都是隨機的；主 driver 沒有傳 `--seed`，排程不可重現。
  每次嘗試的 seed 記在 META 的 `rseed`，完整指令在 attempt 檔裡，可以單獨重跑（受上面的限制）。
- 找到的 code 都經過 `verify.py` 獨立驗證，下界不受影響；受影響的只有「多久找到」這類統計。

**待辦（正式比較之前）**：改用固定步數停止（`-iters` 而不是 `-time`），D-core 改成按步數觸發，並修掉 tabu
near list 的 atomic 順序，讓凍結版本的比較可以完全重現。

## 11-28 01:24 檢查

- push_policy rep2 跑完（各 1.5 GPU 小時）：Thompson 117 次 31 勝、增加 31，被占用比例 0.00；輪替 110 次
  28 勝、增加 28，被占用比例 0.17。兩次 rep 加起來 Thompson 62 勝、輪替 49 勝。這個實驗到此為止，不再接續。
- 主 driver 00:24～01:24 共 60 次嘗試，1 勝：A(61,10,8) 3313 → 3314（PT，walk）。xline 一次都沒有真的跑：
  大部分格子的路線少於 3 條，退回 PT。
- GPU 0 上另一位使用者占了約 21 GB，tabu 在大 M（例如 A(60,8,7) M=7207，1728 條 walk，tabu 陣列 3 GB）
  開不起來：`CUDA out of memory at src/cwsa.cu:2063`。driver 改成依照開始時 GPU 剩下的記憶體決定 tabu 的
  walk 數（不超過剩餘的一半），`gpu_load` 也記下 `free_mib`（commit 8fc986f，cwsa 沒改，仍是 v6）。
  01:28 重新啟動主 driver。
- elite_pair 進行中（GPU 1、3，各 60 對），01:24 時完成 35 對。

## 11-28 03:10～03:40：elite_pair 結果、時間分配和 v7

- **elite_pair 跑完**（40 格 × 3 seed）：PT 自己成功 21/120。PT 失敗的 99 對裡，LNS 從 elite 和從紀錄出發都是
  0 勝。driver 改成 LNS 的 Thompson 抽樣值乘 0.3（`--lns-weight`）。
- **時間分配**：還沒超過的 Bo/Sma/Di/Wu/Hu 格子，每格累計只試過 120～180 秒。driver 改成曾經成功、或上次
  PT/tabu 到過 cost ≤ 1 的格子拿 4 倍時間片（上限 960 秒）。GPU 3 空出來，主 driver 改在 GPU 0、3 上跑，
  d 擴到 4～18（408 格）。
- **`-mwis` 在 PT+D-core**：driver 沒傳 `-mwis`，pool 超過 2000 字的 D-core 回合都直接跳過（d=10 w=6、7 和
  d=12 的小 M 格子大多如此）。加上 `-mwis 8` 後那些 pool 會跑 MIS，但結果都是差 1 個字（A(55,10,7)：
  need 33 得 32、need 39 得 38），和精確 clique 一樣。12 對 A/B（各 120 秒）兩邊都是 0 勝，moves 幾乎相同。
  因為沒有壞處，driver 保留 `--dcore-extra "-mwis 8"`。
- **D-core 的「差 1」很普遍**：attempts.tsv 裡 d=10 的 D-core 回合，clique 幾乎都剛好是 need−1
  （例如 A(60,10,8)：3062/27/110/26、3016/73/332/72、2934/155/909/154）。釋放的區域補回去剛好還是 M 個字，
  局部非常僵硬。
- **v7 `-complete`**：精確 clique 超出預算時改跑 MIS（剩餘時間的一半），之後做 release rounds（再放掉某個
  pool 字附近的 R 個 backbone 字，重新補完）。A(55,10,8) 跨路線 backbone 2392、need 41、pool 485：
  v6 精確 clique 38/41；v7 MIS 40/41，7 輪 release 後仍差 1（兩個 seed 都一樣）。
- **xline 改成 2 條路線就能跑**（backbone 取交集）。GPU 1 上開了獨立路線 L3（`results/lineages/L3`，
  log 在 `logs/lineage3/`），只跑我們已經超過的 30 格，從表上紀錄重新出發，提供更多路線給 xline。
- **TTS 調參**（`benchmarks/tune/run.py`，8 個以前 10～60 秒解出的 M→M+1，GPU 2 和別人共用，上限 90 秒）：
  base（`-pt 0.3 3.0`、2048 walks、`-dcore 10`）6/6、平均 47 秒；`-pt 0.2 2.0` 5/6、70 秒；`-pt 0.5 5.0`
  0/4；4096 walks 2/4；不用 D-core 1/4。幾乎所有成功都來自 D-core，所以第二輪調 D-core 的參數。
- **TTS 第二輪**（D-core 參數，v7，每個變體 10～12 次）：`-dcore 5` 6/12、base 5/12、`-dtheta 0.95` 5/11、
  `-dtheta 0.8` 5/12、不 restart 5/10、`-dcore 20` 4/12、1024 walks 3/10。差異都在雜訊內，預設值不改。
  吞吐量（kernel）和 PT/D-core 參數都已經到頭，之後的進展要靠時間分配和新方法。
- **從零開始搜沒有 code 的格子**（A4，28 格，n ≤ 31）：PT 從隨機起點出發，d=6 的 bestEver 停在 66～884，
  d ≥ 8 小格子最接近的是 A(21,10,10) 差 2、A(23,8,6) 差 3、A(18,8,8) 差 4。停止。
- **A(46,8,8)**（紀錄 9875，Sma）：03:40 起 tabu+D-core 一路推到 10000（+125，每步 1～5 秒）。
  這一格之前只試過 2 次共 121 秒（PT 和 LNS），Thompson 依 (8,8) 類的勝率改選 tabu 後才開始成功。
- **L3 路線**：從表上紀錄重新出發，04:20 時 A(52,10,8) 1589、A(55,10,8) 2432 追平主線，
  **A(54,10,8) 2108 超過主線的 2107**（已用 `merge_found.py` 合併；之後每 10 分鐘自動合併一次）。
- 04:25 起：主 driver 在 GPU 0、3、2（v7、`-mwis 8`、LNS 權重 0.3），L3 在 GPU 1。
- **覆蓋優先**：408 格裡有 199 格從沒跑過 tabu、143 格沒跑過 PT。driver 改成每一格先各跑一次 PT 和 tabu，
  之後才交給 Thompson（`state.json` 的 `tried`，舊紀錄整理在 `logs/tried.json`）。04:28 重啟。
- **每格自己的方法統計**：Thompson 原本只看 (d, w) 類別。A(46,8,8) tabu 125 勝之後失敗一次，類別層級的抽樣就把它
  送去 PT/xline（tabu 機率 0.03）。現在每格的勝場和嘗試次數（`mstats`）加在類別的計數上。04:30 重啟。
- 04:51：A(59,8,7) 6507（主線）、A(57,10,8) 2872（L3，自動合併）。對照 11-27 的表，31 格超過，共多 284 個字。
- **L4 路線**（04:52 起，GPU 3，31 格已超過的格子，同樣從表上紀錄出發；主 driver 改在 GPU 0、2）。
- 05:25：L3 從表上紀錄出發，A(45,8,8) 推到 8230（主線一直卡在 8196）、A(43,8,8) 6434（主線 6432）；
  主線 A(60,10,7) 639。合併後主線從新的 code 繼續推。**從表上紀錄重新出發的獨立路線比主線自己往上推更有效**：
  主線卡住的格子，換一條路線常常能越過。32 格超過，共多 321 個字。
- 07:28：主線 A(47,8,8) 10719→10723（之前 10680）、新格子 A(63,10,8) 4232（表 4230）、A(48,8,8) 12662（表 12647，
  覆蓋規則下第一次跑 tabu 就成功）；L3 A(59,8,7) 6512。34 格超過，共多 412 個字。d=8 w=8、n=42～48 這一族
  （紀錄多來自 Sma/Bo）用 tabu+D-core 一直推得動。
- 08:15：L4 停掉（多半落後 L3，三條路線都在推 A(47,8,8)），GPU 3 還給主 driver（GPU 0、2、3），加快覆蓋：
  還有 97 格沒跑過 tabu、48 格沒跑過 PT。A(47,8,8) 10736、A(52,8,7) 3827。34 格超過，共多 430 個字。
- 09:00：L3 A(51,10,8) 1386（主線 1382）、A(52,10,8) 1590。主 driver 08:15～09:00 跑了 91 次覆蓋為主的嘗試，0 勝。
  34 格超過，共多 435 個字。
- **d=6 漂移測試**（09:00～09:30，4 格 Di 紀錄 A(27..36,6,5)，各 150 秒）：base、`-pt 0.5 5.0` 不 restart、
  `-pt 1.0 8.0` 不 restart，12 次全敗，bestEver 都是 1～2。加熱或不 restart 都沒有讓 walk 離開紀錄的盆地。
- **d=12 大 pool 測試**（09:30～10:15，9 格 Bo 等紀錄，各 150 秒）：`-mwis 8` 和 `-mwis 8 -mwiscap 200000` 18 次全敗，
  bestEver 1～5（多半 ≥ 2）。這些格子連 cost 1 都很少到，補完 pool 放大沒有用。
- 10:16：覆蓋只剩 36 格沒跑過 tabu，PT 全部跑過。主線 A(43,8,8) 6446、A(45,8,8) 8249、新格子 A(27,10,13) 427（表 425，E）。
  35 格超過，共多 445 個字。
- 13:35：覆蓋完成 404/408（剩 4 格排在佇列後面）。新格子 A(60,10,8) 3098（表 3088），A(61,10,8) 3316；
  L3 A(55,8,7) 5279、A(44,8,8) 7752、A(58,8,7) 6246。

## 11-28 小結（03:10～13:35）

- 對照 11-27 的表：**36 格超過，共多 480 個字**（03:10 時 30 格、約 280 個字）。d=8 19 格、d=10 16 格、d=12 1 格。
- 調參：kernel 吞吐量和 PT/D-core 參數（溫度、walks、D-core 週期和門檻、restart）兩輪 TTS 測試都沒有比預設好，
  預設維持。新的補完方法（`-mwis`、v7 `-complete` 的 MIS 和 release rounds、更大的 MIS pool）都沒有帶來新紀錄：
  失敗的 D-core 補完幾乎都剛好差 1 個字。
- 有效的是時間分配：獨立路線（L3）從表上紀錄重新出發、xline 兩條路線就能跑、每格先各跑一次 PT 和 tabu、
  每格自己的方法統計。A(46,8,8)、A(48,8,8)、A(27,10,13)、A(60,10,8)、A(63,10,8) 這些新格子都是覆蓋規則下找到的。
- 沒有進展的：d=6（walk 離不開紀錄的盆地，加熱和不 restart 都沒用）、d=12/14 的小 M 格子（bestEver 多半 ≥ 2）、
  沒有 code 的格子從零開始搜。
- 仍在跑：主 driver（GPU 0、2、3）、L3（GPU 1）、每 10 分鐘的合併。
- **覆蓋最後 4 格**（A(26,10,13)、A(63,10,7)、A(23,6,5)、A(29,6,8)，tabu 2048 walks，各 240 秒）：都失敗，
  bestEver 1～3。覆蓋 408/408。
- **加權 tabu（`-weight`，breakout 式的衝突加權）**：13 格 d=6/d=12，各 150 秒，和一般 tabu 成對比較。兩邊都 0 勝，
  bestEver 每格相同，`-weight` 的步數只有一半。不採用。
- 14:19：**第一個 d=6 紀錄 A(36,6,5) 631**（表 628，Di；PT+D-core，長時間片下的主 driver）。A(47,8,8) 10749、
  L3 A(52,8,7) 3828。37 格超過，共多 497 個字（d=6 1、d=8 19、d=10 16、d=12 1）。
- **xline（交叉）有效，但主要在路線上**：兩條路線的 code 取交集當 backbone，再補完。L3 46/103 勝、L4 29/35 勝
  （A(43,8,8) 連續 12 次：backbone 6167～6342、need 96～260、pool 3900～7600），主線 1/16。主線已經在最高處，
  其他路線的 code 都比較小，交集補完很少能超過。
- **d=6 時間片 ×4**（14:25 起）：d=6 到目前共約 5.3 GPU 小時、3 勝，唯一的紀錄 A(36,6,5) 是在 480 秒的時間片裡
  找到的（之前 60～240 秒都失敗）。driver 的 `BASE_MULT = {6: 4}`，d=6 每次 240～960 秒。
- 15:22：新格子 A(49,8,6) 741（表 740，Bo），L3 A(42,8,8) 5391、A(53,8,7) 4256。d=6 改成 ×4 時間片後一小時只排到
  1 次（d=6 的格子失敗次數多，排在佇列後面），效果還看不出來。
