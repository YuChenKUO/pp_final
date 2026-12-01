# LOG

12-02 以前的紀錄（含 Phase 1、Set A 的數字）已封存到 `~/cw-archive/docs-2026-12-02/LOG.md`，不要再引用。

## 12-02：封存 Phase 1 與 Set A，論文改為待補

- 使用者判定 Phase 1（同步 D-core、10^7 節點預算）與 Set A 的結果會誤導，原始資料封存到 `~/cw-archive/phase1-old/`，過時文件與清理前的 `paper.tex` 封存到 `~/cw-archive/docs-2026-12-02/`。`paper.tex` 中相關數字、表格與圖改為 `\pending{}`。
- 保留：`phase1_candidates.json`（125 題清單）、`phase1-cpu8*`（CPU port）、`phase1-echols-rerun-*`。
- 進行中的新實驗（非同步 D-core，`-dcore 10 -clique-budget 1000000`，binary `cwsa-6794cb6`）：
  - `pairs6`：125 題，`gpu_tabu:dcore_b1m` 與 `pt:pt_dcore_b1m`，Leibniz L1/L2/L5、Turing T1/T2/T5（`~/cw-pairs-leibniz`）。
  - `pairs7-m1`：`gpu_tabu:pt_dcore_b1m` 同時配對，(10,7) 18 題與 (10,8) 19 題交錯，meow1 GPU 2（獨占 4090，`~/cw-pairs` on meow1），約 15 小時。
  - Ablation（`~/cw-ablation`，binary `cwsa-718589f`）：slot D、L3、Lb 進行中；slot J 因 Joule 12-01 約 22:15 重開機中斷，m6tabu_ro 的 `old233_62_10_8` 及 m6tabu_si、m3pt_e5、m3pt_e7 尚未跑。
