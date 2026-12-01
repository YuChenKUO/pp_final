# LOG2：GPU performance 量測（sslab-rtx4090）

這份紀錄由負責 GPU performance 的組員維護，對應 [pending_experiments.md](pending_experiments.md) 的 C5（throughput 部分）、C7、C8，以及 §3 的「walks 被 D-core 暫停的比例」。主紀錄見 [LOG.md](LOG.md)。

機器：sslab-rtx4090，一張 RTX 4090（24 GB，72 MB L2，driver 595.99.02），共用工作站。每個量測都單獨使用 GPU，開跑前後檢查其他使用者的 GPU process，有的話等待或標記 `foreign=1`，不拿來報速度。host 端綁在固定的實體 P-core 上。

## 12-02：round 4 進行中（對應論文改為非同步 D-core 之後的版本）

- binary：從 `origin/main` `5d525ec` 編的 `scratch/gpu_perf/bin/cwsa_5d525ec` 與 `cwsa_cpu_5d525ec`；優化前的 tabu 用 `f838dab^` 編的 `cwsa_pre_f838dab`。`5d525ec` 相對 `0d550aa` 只新增預設關閉的 ablation flag，kernel 與預設 D-core 流程不變。
- 題目：依 d × w（≤6、7–8、≥9）× target 大小（<1000、1000–3999、≥4000）分層，非空的 12 層各抽 1 題（12 題），再各補抽 1 題（23 題；有一層只有 1 題）。固定亂數種子抽，不看求解結果。吞吐量量測用「已知最好 + 1」當 target，避免提早解出；D-core 量測用 Phase 1 target。
- 腳本：`scratch/gpu_perf/run_round4.py`，輸出在 `scratch/gpu_perf/round4_20261202/`。02:24 開跑，預計約 14.5 小時，12-02 下午 5 點左右完成。

| 步驟 | 對應 | 內容 | 規模 |
|---|---|---|---|
| k | C7 | Table 1 重複量測，加上 tabu 逐項優化拆解：優化前 → `-tb 128 -noslice`（near list 上限 512）→ `-tb 128`（加 bit-slice）→ 預設（256 threads），另有 `-tb 512`、`-nearcap 1`、`-noslice`；PT `-ptk 0/1/2/3` 與 `-ptb 64/128/256`。固定 work，兩個 `-iters` 相減得穩態吞吐量 | 12 題 × 3 次 |
| q | §3 基準 | 不含 D-core 的 tabu、PT 每條 walk 的步數／秒，60 秒 | 23 題 × seeds 1、2 |
| a | §3、M6 | 論文設定 `-dcore 10 -clique-budget 1000000`、300 秒（同 `dcore_b1m`、`pt_dcore_b1m`），全程 nsys：walks 被 D-core 暫停的時間比例、walk kernel 佔比、GPU 閒置、列舉與 pool heuristic 的 kernel 時間、每輪結果、是否解出 | 23 題 × seeds 1、2 × {tabu, PT} |
| c | C5（throughput） | CPU port 同一演算法的穩態吞吐量，1、2、4、8 個 P-core thread 與 16 thread（8 P-core + 8 E-core，不用 SMT sibling），對照 GPU | 12 題 × {tabu, PT} × 2 次 |

- C8（Nsight）：`scratch/gpu_perf/ncu_round4.sh` 以 sudo 執行（這台 `RmProfilingAdminOnly=1`），等 round 4 結束、GPU 空了才開始。12 題 × 6 種 kernel 設定（tabu 預設、`-noslice`、`-nearcap 1`、優化前；PT walk kernel；`scanKernel`、`poolStep`），section 含 SpeedOfLight、roofline chart、Memory/Compute Workload Analysis、Occupancy、LaunchStats、WarpStateStats、SchedulerStats、WorkloadDistribution。`--clock-control none`，不鎖時脈。kernel 以整數與 popcount 為主，FP roofline 參考價值有限，預計以記憶體階層頻寬當上限來比較。
- 完成後整理成 `docs/results/gpu-performance/`，數字填進 §5.2 的 `\pending{}`（Table 1 重複量測、walk-to-block mapping 與 per-walk memory、roofline、CPU vs GPU throughput）以及 §3 的暫停比例。

## 12-02：中止 round 3

- round 3 的 pipeline 量測是 deterministic 同步／overlap × 預算 10^7／10^6，論文改為非同步模式後不再需要，01:17 開跑後約 20 分鐘中止，改跑 round 4。部分輸出留在 `scratch/gpu_perf/aborted_round3_20261202/`，不使用。

## 12-01：round 1、2（已完成，見 `origin/gpu-performance` 的 `86ffcc7`）

- binary 是 `392ddad`（程式同 `f4db43a`）。kernel 與現在相同，吞吐量相關結果仍有效；D-core 相關的部分是 Phase 1 的同步模式，已隨 Phase 1 一起視為過時，不再引用。
- 仍可用的結果：
  - kernel 變體重複量測（4 種 M，3 次，CV ≤ 0.6%）與 12 題分層的 walk sweep（walks 256–16,384）。
  - 大 M 的 L2 現象：M=12649 時 PT 在 512 到 1,024 條 walks 之間從 18.6 掉到 7.0 百萬 proposals/s，每條 walk 約 152 KB，512 條約 78 MB，超過 72 MB L2。
  - 容量：M ≥ 7753 的 tabu 在 16,384 條 walks 會用完 GPU 記憶體。
  - 成功率對 walks（s7）：用的是非同步時間模式（`-dcore 10`，當時預設預算 10^7），12 題分層 × 3 seeds × 120 秒：PT 7、10、14／36，PT+D-core 8、11、18／36（walks 512、2,048、8,192）。
  - pool 列舉的 per-block 不平衡（量測專用 build，`scanwork.patch`）：max/mean 多在 2.6–4.6。
- 這台機器上 Phase 1（`teammate` 兩個 queue）的原始結果在 `benchmarks/echols/results/phase1-checkpoints-teammate.jvlETd/`，已隨 Phase 1 封存，不再引用。
