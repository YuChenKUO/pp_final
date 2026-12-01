
## 12-01：大題的降預算與 overlap 測試（meow1 GPU 3）

- Phase 1 裡 CPU 補出碼的 4 個大題（M 3,731–7,392）：只降預算到 10^6 結果和原設定相同；overlap 兩次結果相同，但補完晚一個間隔套用，每題慢 1–2.5 秒。
- 長時間卡在 D-core 的 4 個大題（見 [missing_experiments.md](missing_experiments.md) 第 6 項）：只降預算快 2–7 倍且結果相同；overlap 再多省 2–15 秒。

## 12-01：Set A 與 Phase 1 的設定差異

- 18 個共同題、每方法 90 次的 300 秒成功數：Set A（按秒觸發 `-dcore 10`）PT+D-core 65、Tabu 46；Phase 1（deterministic 每 20,000 步）PT+D-core 47、Tabu 57。原版 PT 53 對 54 幾乎不變。
- 原版引擎 10 秒走的步數：Tabu 中位 122k（24k–346k），PT 中位 696k（19k–5.1M）。Phase 1 的 20,000 步間隔對 PT 中位約 0.3 秒觸發一次。
- 56 個下界的產生方式：`scripts/auto_push.py` 用 `-dcore 10`；`logs/attempts.tsv` 有 33 個最終步的紀錄（PT+D-core 22、Tabu+D-core 8、跨批次 3）。
