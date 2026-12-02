# LOG2：GPU performance 量測（sslab-rtx4090）

這份紀錄由負責 GPU performance 的組員維護，對應 [pending_experiments.md](pending_experiments.md) 的 C5（throughput 部分）、C7、C8，以及 §3 的「walks 被 D-core 暫停的比例」。主紀錄見 [LOG.md](LOG.md)。

機器：sslab-rtx4090，一張 RTX 4090（24 GB，72 MB L2，driver 595.99.02），共用工作站。每個量測都單獨使用 GPU，開跑前後檢查其他使用者的 GPU process，有的話等待或標記 `foreign=1`，不拿來報速度。host 端綁在固定的實體 P-core 上。

## 12-02 19:40：GPU pool heuristic ablation 結果

- 15:27–約 19:30 跑完，93 對、186 trial，沒有錯誤；每對只看到兩邊自己的 GPU process，沒有其他使用者。
- 結果與假設相反：拿掉 heuristic 後 walks 確實多走（兩邊都沒解出的 35 對，步數中位數 1.36 倍），但成功數下降：(10,7) 30 → 24（0:6 個 target，exact sign-flip p = 0.031），(8,6) 27 → 27，合計 57 → 51（1:7，p = 0.070）。完整版有 6 次成功是 GPU heuristic 直接補出，拿掉後 host clique 只補出 3 次。
- 結論：heuristic 值得它造成的暫停；暫停成本不能解釋 D-core 對 tabu 沒有確認的效果。論文 §5.3 原本寫「consistent with the cost of pausing the walks」已改為指向這個 ablation，§5.4 新增「GPU pool heuristic」段落（exploratory）。
- `benchmark.py` 新增 method `dcore_b1m_dgpu0`（`dcore_b1m` 加 `-dgpu 0`）。分析腳本 `docs/results/gpu-performance/dgpu_ablation.py`，資料 `gpu-dgpu-ablation.csv`。

## 12-02 15:27：GPU pool heuristic ablation（`-dgpu 0`）開跑

- 目的：§3 量到未解出的 run 有 11–30% 時間 walks 在等 GPU pool heuristic（每輪跑滿 `-dgpu` 3 秒、每 10 秒一輪）。論文推測 tabu+D-core 在 (10,7) 等組稍落後 tabu 是暫停成本造成的；這組檢驗拿掉 heuristic 是否改善 tabu+D-core，也補上 ablation 中唯一沒測的元件。
- 設定：`benchmark.py --pairs dcore_b1m:dcore_b1m_dgpu0`（新增 method `dcore_b1m_dgpu0` = `dcore_b1m` 加 `-dgpu 0`），同一張 GPU 上成對同時跑，(10,7) 17 題與 (8,6) 14 題（皆 primary），seeds 1–3（與 pairs6 重疊，可對照 plain tabu），300 秒，`--cpu-workers 4 --cpus 4,6,8,10`。binary `cwsa_5d525ec`（預設流程與 `cwsa-6794cb6` 相同）。sslab-rtx4090 獨占 4090。
- 輸出 `scratch/gpu_perf/b_dgpu0_20261202/`，93 對，最壞約 7.75 小時，預計 12-02 晚上完成。屬 exploratory，以 target 層級的方向與一致性解讀。

## 12-02：ncu stall 細項，論文 abstract 與 intro 數字

- 從 ncu 報告的 raw 頁面取出 warp stall 細項（`ncu_stalls.py`，`gpu-ncu-stalls.csv`）。tabu 最終版每發一個指令等 20.6 cycles，其中一半是 block 內各階段之間的 barrier（M=62 時 66%，M=7753 時 32%），對應論文 C1「每一步工作量少、下一步要等這一步做完」，也解釋了小 M 用 128 threads 比較快。PT 的 block kernel 與 GPU pool heuristic 主要在等從 L2 回來的 global load（long scoreboard 37% 與 72%）。已寫進 §5.2 的 Nsight 段落。
- abstract 加一句 GPU 結果（M=4,233 時 tabu kernel 比最初的 GPU 版本快 6.8 倍；一張 4090 是 16 個 CPU thread 跑同一演算法的 186 倍（tabu）與 84 倍（PT），中位數）。intro 的貢獻條列改用重複量測的數字（2.6 → 17.6 at M=4,233），並填入 CPU vs GPU 吞吐量；成功率與 Echols 部分保留 `\pending{}`。

## 12-02：round 4 與 ncu 完成，結果在 docs/results/gpu-performance/

- round 4 02:24–12:55 跑完，ncu 13:24–13:44 跑完（72 個 profile 成功 69 個；缺的 3 個是優化前 kernel 在兩個大題放不進 shared memory，以及一題沒觸發列舉）。所有保留的 run 都是 `foreign=0`。整理在 [gpu-performance/README.md](results/gpu-performance/README.md)。
- **⚠ 論文要改的一句。** §5.2 寫「Nsight Compute then reports 82–87% SM throughput for the tuned tabu kernel」。這次在 12 題上量到的最終版 tabu 是 39–43%；82–87% 反而接近較慢的變體（`-noslice` 76–89%、`-nearcap 1` 71–85%）。bit-sliced scan 大幅減少指令數，SM 比較不忙，速度卻翻倍，所以 SM throughput 在這裡不是效率指標。建議改寫成 occupancy 與 L2 residency 的說法（見下）。
- C7：tabu 逐項優化 12 題 × 3 次，CV ≤ 0.74%。M=4233 時優化前 2.6 → 加上限 6.2 → bit slice 13.0 → 256 threads 17.6（6.8×），和原本 2.7 → 18.1 一致。另外發現：M ≤ 215 時 `-tb 128` 比預設 256 快 1.4–1.5 倍。PT 的預設 kernel 在 12 題上都是最好或差 8% 以內。
- C8：L2 hit 約 99.9%，DRAM throughput 幾乎都 < 1%，工作集在 L2；kernel 是整數與 popcount，FP roofline 沒有意義。超過一半的 scheduler cycle 沒有可發的 warp，tabu warp 每發一個指令等約 20 cycles，屬於 latency bound。優化前 tabu 在 M ≥ 3075 的理論 occupancy 是 8.3%（每個 SM 一個 block），證實論文的說法；最終版是 67–83%。
- Walk-to-block mapping 與 per-walk memory：tabu 每條 walk 一個 256-thread block，每條 walk 12 KiB（M=62）到 1.6 MiB（M=7753），所以 M ≥ 7753 時 16,384 條 walks 會超過 24 GB。PT 在 M < 1024 每條 walk 一個 warp，之後一個 block，每個字約 12 bytes。
- §3 walks 被暫停的比例（論文設定 `-dcore 10 -clique-budget 1000000`，300 秒，23 題 × 2 seeds × 2 引擎，nsys）：中位數 tabu 0.2%、PT 0.4%，但未解出的 run 在 d=8 各組有 11–29%，(10,13) 25–30%，64_10_8 最高 48%。**幾乎全是 GPU pool heuristic**：每輪跑滿 `-dgpu` 的 3 秒上限、每 10 秒一輪，所以接近 30%；63_10_8、64_10_8 另有 17–22% 是列舉約 4×10^9 個字。把 heuristic 改成步數預算或縮短 `-dgpu` 應該能拿回這段時間（未量）。
- C5 throughput：一張 4090 對 16 個 CPU thread（8 P + 8 E），tabu 186 倍（128–269），PT 84 倍（77–111）；對 1 個 thread 分別是 1,618 倍與 516 倍。CPU port 1 → 16 threads 快 8.7 倍（tabu）與 5.9 倍（PT）。屬於系統層級比較。
- 下一步：把以上數字寫進 `paper.tex` §5.2 與 §3 的 `\pending{}`。

## 12-02：round 4 開跑（對應論文改為非同步 D-core 之後的版本）

- binary：從 `origin/main` `5d525ec` 編的 `scratch/gpu_perf/bin/cwsa_5d525ec` 與 `cwsa_cpu_5d525ec`；優化前的 tabu 用 `f838dab^` 編的 `cwsa_pre_f838dab`。`5d525ec` 相對 `0d550aa` 只新增預設關閉的 ablation flag，kernel 與預設 D-core 流程不變。
- 題目：依 d × w（≤6、7–8、≥9）× target 大小（<1000、1000–3999、≥4000）分層，非空的 12 層各抽 1 題（12 題），再各補抽 1 題（23 題；有一層只有 1 題）。固定亂數種子抽，不看求解結果。吞吐量量測用「已知最好 + 1」當 target，避免提早解出；D-core 量測用 Phase 1 target。
- 腳本：`scratch/gpu_perf/run_round4.py`，輸出在 `scratch/gpu_perf/round4_20261202/`。02:24 開跑，12:55 完成。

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
