# 專案快速入門

這個 project 從一組已知合法的 constant-weight code 出發，用 GPU 同時搜尋多條路徑，嘗試找到多一個碼字的新 code。系統由 GPU 負責探索、CPU 負責補完：多條路徑的共識選出骨幹，CPU 的 clique 搜尋嘗試補滿剩下的碼字。目前的研究重點是：**這個 GPU/CPU 混合系統怎麼讓兩邊不互相等待，以及補完在固定預算下能帶來多少額外的成功？**

這份文件用來快速理解方法與程式架構。論文定位與章節安排見 [研究定位](research_positioning.md)。研究範圍與方法名稱見 [專案說明](../README.md)，實驗規則見 [Benchmark 說明](../benchmarks/echols/README.md)。

## 1. 我們在解什麼問題？

二元 constant-weight code 是一組 0/1 字串，要求：

- 每個字串長度都是 `n`。
- 每個字串恰好有 `w` 個 1。
- 任兩個字串的 Hamming distance 至少為 `d`，也就是至少有 `d` 個位置不同。

`A(n,d,w)` 表示這樣的 code 最多能包含多少個碼字。找到一組大小為 `M` 的合法 code，就證明 `A(n,d,w) ≥ M`，即得到一個下界。

我們每次的任務是：**輸入已有的 `L` 個合法碼字，在固定時間內找到至少 `L+1` 個合法碼字。** 例如，從 `(n,d,w)=(30,8,7)`、大小 404 的 code 出發，目標是找到大小 405 的 code。搜尋時可以修改原有碼字，不要求完整保留舊 code。

## 2. 搜尋引擎：GPU 同時探索很多條路

每條搜尋路徑稱為一個 **walk**，維護自己的候選 code、隨機狀態和搜尋紀錄。既有主要實驗使用 2048 條 walks。

初始化時，以舊 code 為起點，為缺少的位置抽樣候選碼字，選擇衝突較少的填入。不同 walks 會得到不同的起始狀態。

搜尋過程允許碼字互相衝突，用以下成本衡量：
$$
E=\sum_{i<j}\max\left(0,\frac{d-\operatorname{dist}(x_i,x_j)}{2}\right).
$$
**成本降到 0，就找到合法答案。** 每次移動把某個碼字的一個 1 和一個 0 對調，因此重量 `w` 始終不變。只需更新這個碼字與其他碼字的衝突，不必每次重新計算所有成對距離。

目前有兩種主要搜尋引擎：

| 引擎 | 怎麼探索 |
| --- | --- |
| Tabu search | 記住近期操作，避免反覆走回頭路；在規則允許下也會接受暫時變差的移動 |
| PT（Parallel Tempering） | 同時跑不同溫度的 Metropolis walks：低溫偏向改善，高溫容許較多變差移動，再交換溫度標籤 |

兩者都能離開局部解。PT 的多溫度探索是否能產生更有用的共識，需要實驗確認。

GPU 做兩層平行：不同 walks 同時探索；同一個 walk 內，多個 threads 分攤候選移動的衝突計算。實作有 warp 與 block 等 kernel 版本，詳見 [吞吐量實驗](../benchmarks/throughput/README.md)。

## 3. D-core：用多條路徑的共識做補完

D-core 是目前研究的核心機制，可以接在 Tabu 或 PT 上。

```mermaid
flowchart TD
    A[已知合法 code：L 個碼字] --> B[初始化多條 walks<br/>目標 L+1 個碼字]
    B --> C[GPU Tabu 或 PT 搜尋]
    C --> D{成本是否為 0？}
    D -->|是| V[驗證並輸出]
    D -->|否| C
    C --> E[定期收集各 walk 的歷史最佳狀態]
    E --> F[選出 elite<br/>抽取高頻且相容的骨幹 B]
    F --> G[列舉與 B 相容的候選碼字]
    G --> H[GPU heuristic 嘗試補完<br/>再交給有預算的 CPU clique 搜尋]
    H -->|補完成功| V
    H -->|尚未成功，可重新播種| C
```

直覺是：**如果很多表現好的 walks 都保留某些碼字，這些共同結構可能值得留下，再集中處理剩下的部分。**

具體流程如下：

1. 收集各 walk 保存的歷史最佳快照，挑出表現好的 elite。
2. 計算碼字在 elite 中的出現頻率，從高頻碼字中貪婪選出彼此相容的骨幹 `B`。
3. 列舉與 `B` 相容的候選碼字，形成 pool。
4. 嘗試從 pool 選出至少 `L+1−|B|` 個彼此相容的碼字，與 `B` 合成答案。

最後一步轉成 **clique 問題**：每個候選碼字是一個節點，兩個碼字相容就連邊，找到足夠大的 clique 即完成補完。

對符合大小限制的 pool，先跑 GPU heuristic；未成功時再交給有節點預算的 CPU clique solver。CPU 搜尋是非同步的，因此執行時 GPU 主搜尋可以繼續。pool 太大時不進入這段補完流程，可以改用骨幹重新播種部分 walks。

要注意兩個邊界：

- clique 搜尋耗盡預算，只代表尚未找到答案，不能判定無解；只有完整搜尋結束才能證明該骨幹無法補完到目標。
- 骨幹只在補完子問題中固定。用它重啟 walks 後，搜尋仍可修改這些碼字。

CLI 的 `dcore` 實際表示 **Tabu+D-core**；`-pt … -dcore …` 才是 **PT+D-core**。D-core 並不是單獨使用的搜尋引擎。

## 4. LNS：另一種選擇修復區域的方法

LNS 從單一合法 code 出發，分析候選新字會與哪些舊字衝突，再選出最多 `K` 個舊字作為暫時移除集合 `R`。

候選池包含 `R` 本身，以及已 profile、只與 `R` 衝突的新字。接著用有預算的 clique solver 搜尋替代組合；只有找到比 `|R|` 更多的相容碼字才接受改進。原本移除的碼字也可能被選回。

| 方法 | 如何決定保留與修復的結構？ |
| --- | --- |
| D-core | 利用多條搜尋路徑的共識，選出骨幹 |
| LNS | 利用單一 code 中候選新字的衝突集合，選出移除區域 |

兩者都有「保留結構、建立候選池、搜尋補完」的觀點。兩者共用同一個精確 clique solver 與 pool 大小上限。LNS 的節點預算固定為 10^7；D-core 的預算可用 `-clique-budget` 調整（Phase 1 為 10^7）。兩者的候選生成也不同，而且只有 D-core 先跑 GPU pool heuristic，因此完整方法的差距不能全部歸因於共識。LNS 是重要比較方法，目前沒有整合成 PT+D-core 的一環。

## 5. 程式與資料怎麼分工？

主要演算法集中在一支 CUDA 程式，周圍由批次腳本、資料集、驗證器和 benchmark 工具串接。

| 位置 | 負責什麼 |
| --- | --- |
| [src/cwsa.cu](../src/cwsa.cu) | 核心：GPU Tabu、PT、D-core、候選列舉、clique solver 與 LNS；CPU host 負責協調 GPU 與補完工作 |
| [src/cwsa_cpu.cpp](../src/cwsa_cpu.cpp) | 我們方法的 CPU 版本，用 `std::thread` 做硬體與實作補充分析 |
| [Makefile](../Makefile) | 編譯 `bin/cwsa` 與 `bin/cwsa_cpu` |
| `scripts/` | 批次搜尋、反覆推進 `L+1、L+2…`、執行排程 |
| [data/datasets/](../data/datasets/README.md) | 保存起始 code、版本、來源及 hash，支援選題與追溯 |
| `data/lists/`、`data/seeds/` | 批次搜尋題目清單與起始 code |
| `results/found/` | 找到的 code 證書，每行列出一個碼字的 1 所在位置 |
| [src/verify.py](../src/verify.py)、[src/verify_submit.py](../src/verify_submit.py) | 獨立檢查輸出碼字數、重量、互異與所有成對距離 |
| `results/submit/` | 從搜尋結果轉出的 0/1 格式證書 |
| [benchmarks/echols/](../benchmarks/echols/README.md) | 統一輸入、時限、隨機 seeds、驗證及報表，比較我們的方法與外部 Echols 程式 |
| `docs/` | 研究範圍、proposal、論文草稿及實驗紀錄 |

一般搜尋的資料流是：

```text
起始 code + 題目清單
        ↓
scripts/hunt.sh 等批次腳本
        ↓
bin/cwsa：搜尋與補完
        ↓
results/found/：找到的 code
        ↓
獨立驗證 → 狀態比較／匯出證書
```

正式比較由 `benchmarks/echols/benchmark.py` 控制每次 trial 的時限、執行與驗證，保存原始輸出及報表。我們的 GPU Tabu 是自己的實作；外部 Echols baseline 使用固定版本、未修改的作者原程式，兩者要分開理解。

## 6. 目前進度與接下來要回答的問題

**Phase 1 已完成。** 125 個已知可延伸的目標，每題五個 seeds，比較 GPU Tabu、Tabu+D-core、PT、PT+D-core、LNS 與 CPU Echols。每次 GPU trial 同時量 100,000 步與 300 秒兩個檢查點。[逐次結果](results/phase1-trials.csv) · [分工與參數](phase1_work_split.md)

| 方法 | 100,000 步 | 300 秒 |
| --- | ---: | ---: |
| Tabu | 261/625 | 354/625 |
| Tabu+D-core | 260/625 | 321/625 |
| PT | 159/625 | 258/625 |
| PT+D-core | 202/625 | 294/625 |

D-core 對 PT 有效；對 Tabu 在固定步數下持平，在 300 秒內變差。

**Phase 1 log 找出的瓶頸。** Phase 1 用 deterministic 模式，CPU clique 搜尋執行時 walks 會停下來等。300 秒內未解出的試驗中，Tabu+D-core 中位有 44% 的時間在等，PT+D-core 有 91%。長回合的時間有 97% 花在 CPU clique 搜尋，而且用完 10^7 節點預算的回合從未補出碼。全部 37 次 CPU 補完最多只用了 385,058 個節點。[分析腳本](results/dcore_overhead.py) · [逐次資料](results/phase1-dcore-overhead.csv)

**接下來。** 以 `-clique-budget`（降低節點預算）加上 `-dcore-overlap`（CPU 搜尋與 walks 重疊）重跑 Tabu+D-core 與 PT+D-core，和 Phase 1 比較。不含 D-core 的方法程式路徑沒變，沿用 Phase 1 結果。跨批次補完與自適應排程（Phase 2/3）不在本次論文範圍。

## 7. 演算法 pseudocode：共用狀態與成本更新

以下依目前 [cwsa.cu](../src/cwsa.cu) 的主要控制流程整理，省略 CUDA 記憶體管理、平行 reduction、輸出與停止旗標。Tabu 說明採預設未加權版本，不包含實驗性的 `-weight`。pseudocode 中的集合操作表示邏輯操作，實際程式可能使用陣列、bitset 或索引。

### 7.1 一條 walk 保存什麼？

| 符號 | 意義 |
| --- | --- |
| `S[0..M−1]` | 目前的 M 個碼字；搜尋途中可有衝突或重複 |
| `pen(x,y)` | `max(0, (d−popcount(x XOR y))/2)`，一對碼字的距離不足程度 |
| `C[i]` | `sum(pen(S[i],S[j]) for j ≠ i)`，碼字 i 的衝突成本 |
| `E` | `sum(C)/2`，整組 code 的成本；除以 2 是因為每對在 C 中被算兩次 |
| `bestE, bestS` | 保存的最佳成本與快照；D-core 使用快照 |
| `tabuUntil[i,b]` | Tabu 中，碼字 i 的 bit b 到哪個 iteration 前不能動 |
| `T` | PT 中，這條 walk 目前持有的溫度 |

目前使用偶數 d，而相同重量碼字的距離一定是偶數，因此成本是整數。例如 d=8，距離 8、6、4 的 pair 分別貢獻 0、1、2。`E=1` 恰有一對距離不足 2；`E=2` 可以是兩對各不足 2，也可以是一對不足 4。

### 7.2 共用初始化：SeededInit

```text
SeededInit(seedCode, M):
    S ← copy the retained prefix of seedCode (all codewords by default)
    while |S| < M:
        candidates ← 128 random n-bit codewords of weight w
        x ← argmin over candidates of sum(pen(x,y) for y in S)
             # Break ties using random keys.
        append x to S

    C[i] ← sum(pen(S[i],S[j]) for j ≠ i)
    E ← sum(C) / 2
    clear tabu memory
    return S, C, E
```

Tabu 與 PT 共用這個 seeded 初始化。每條 walk 的隨機序列不同，因此填入的碼字可以不同。這裡是 128 個候選的抽樣選擇，沒有完整枚舉所有可能碼字。

### 7.3 一次移動的增量更新

```text
EvaluateSwap(S, i, a, b):
    # Bit a of S[i] is 1; bit b is 0.
    old ← S[i]
    new ← old XOR (1 << a) XOR (1 << b)
    for j ≠ i:
        dp[j] ← pen(new,S[j]) − pen(old,S[j])
    delta ← sum(dp)
    return new, dp, delta

ApplySwap(S, C, E, i, new, dp, delta):
    for j ≠ i:
        C[j] ← C[j] + dp[j]
    C[i] ← C[i] + delta
    S[i] ← new
    E ← E + delta
```

例如 `E=3, delta=−1`，移動後成本是 2；`delta=+1` 則變成 4。一次 delta 評估直接算需 O(M)，不必重算 O(M²) 的所有 pairs。實際 Tabu 還有 near-list 最佳化：只看移動前距離 `≤ d` 的其他碼字。因為一個 swap 最多使距離改變 2，而距離為偶數，原本距離 `> d` 的 pair 不會在這一步變成衝突。

## 8. 搜尋引擎 pseudocode

### 8.1 Tabu：選衝突 pair，枚舉兩字的所有 swaps

對應 `tabuKernel`、`buildNear` 與 `blockRestart`。

```text
TabuChunk(walk, startIteration, steps):
    for t from startIteration to startIteration + steps − 1:
        if E = 0: return FOUND

        if t − lastImprovement > restartThreshold:
            S,C,E ← SeededInit(currentRestartSeed, M)
            lastImprovement ← t
            update bestE,bestS if E improves bestE
            continue

        x ← random index among {i : C[i] > 0}
        y ← random index among {j ≠ x : dist(S[x],S[j]) < d}
        moves ← empty list

        for i in [x,y]:
            near ← {j ≠ i : dist(S[i],S[j]) ≤ d}
            for a in all 1-bit positions of S[i]:
                for b in all 0-bit positions of S[i]:
                    delta ← cost change of swapping a,b, evaluated using near
                    isTabu ← tabuUntil[i,a] > t OR tabuUntil[i,b] > t
                    if isTabu AND E + delta ≥ bestE:
                        continue
                    # Aspiration: override tabu if the move sets a new walk best.
                    append move(i,a,b,delta) to moves

        if moves is empty: continue
        m ← move with minimum delta, breaking ties randomly
        ApplySwap(m)
        tenure ← random integer in 5..15
        tabuUntil[m.i,m.a] ← t + tenure
        tabuUntil[m.i,m.b] ← t + tenure

        if E < bestE:
            bestE,bestS ← E,copy(S)
            lastImprovement ← t
```

每個被選碼字有 `w(n−w)` 個 swaps，每步最多比較 `2w(n−w)` 個移動，**最後只修改其中一個碼字**。即使最佳合法移動的 delta 是正數，也會執行，這是 Tabu 能離開局部解的原因之一。

### 8.2 PT：每步抽一個 swap，再依溫度決定是否接受

對應 `annealKernel` 的 PT 分支與各 PT kernel 版本；這裡保留共同的演算法規則。

```text
MetropolisChunk(walk, steps):
    repeat steps times:
        if E = 0: return FOUND
        i ← random index among {j : C[j] > 0}
        a ← random 1-bit position of S[i]
        b ← random 0-bit position of S[i]
        new,dp,delta ← EvaluateSwap(S,i,a,b)

        if delta ≤ 0 OR Uniform(0,1) < exp(−delta/T):
            ApplySwap(S,C,E,i,new,dp,delta)
            if E < bestE:
                bestE,bestS ← E,copy(S)
```

例如 delta=1，T=0.3 時接受率約 3.6%，T=3 時約 71.7%。因此高溫比較容易接受變差移動。這與 Tabu 枚舉多個移動後取最佳者的規則不同。

每個 temperature ladder 最多 32 條 walks，溫度由 Tmin 到 Tmax 幾何排列。每執行一個 chunk 後，CPU host 嘗試交換相鄰溫度：

```text
ExchangeTemperatures(ladder, round):
    # Alternate pairs (0,1),(2,3),... and (1,2),(3,4),... across rounds.
    for adjacent temperature positions k,k+1 paired by round parity:
        a ← walk currently holding T[k]
        b ← walk currently holding T[k+1]
        logRatio ← (1/T[k] − 1/T[k+1]) * (E[a] − E[b])
        if logRatio ≥ 0 OR Uniform(0,1) < exp(logRatio):
            swap temperature labels of a,b
            update the temperature-position-to-walk mapping
```

交換的是溫度標籤，碼字陣列仍留在原 walk。PT 本身沒有 Tabu 那種停滯後自動 restart；PT+D-core 可透過 D-core 重新播種。

## 9. D-core pseudocode：主搜尋與補完如何合作

### 9.1 整體控制流程

```text
Search(seedCode, engine, useDcore, timeBudget):
    M ← |seedCode| + 1
    initialize W walks in parallel using SeededInit(seedCode,M)
    initialize bestE,bestS for each walk
    if engine = PT: build temperature ladders
    theta ← 0.9
    pendingCliqueJob ← NONE

    while time and iteration budgets remain AND no stop signal is received:
        run one TabuChunk or MetropolisChunk per walk in parallel on the GPU
        if any walk has E = 0:
            return VerifyAndOutput(S of that walk)
        if engine = PT: ExchangeTemperatures(...)
        if NOT useDcore: continue

        if pendingCliqueJob exists AND its result is due:   # see the modes below
            B,pool,Q,completed ← retrieve its result (wait if not finished)
            need ← M − |B|
            if |Q| ≥ need: return VerifyAndOutput(B + first need codewords of Q)
            if completed:
                theta ← 1 − (1−theta)/2   # Example: 0.9 → 0.95.
            else if reseeding is enabled:
                ReseedSomeWalks(B)
            pendingCliqueJob ← NONE

        if no job is pending AND time since the last D-core trigger > period:
            B,pool,enumerationOK ← BuildCore(walks,theta)
            need ← M − |B|
            if need ≤ 0: return VerifyAndOutput(first M codewords of B)

            if enumerationOK AND |pool| ≤ 2000:
                if the GPU pool heuristic is enabled:
                    Q ← try to select need compatible candidates within its time budget
                    if successful: return VerifyAndOutput(B + Q)
                pendingCliqueJob ← launch ColorClique(pool,nodeBudget)   # default 10^7
            else if B is nonempty AND reseeding is enabled:
                ReseedSomeWalks(B)

    return NOT_FOUND_WITHIN_BUDGET
```

這裡的 `completed` 表示 clique 子問題完整搜尋結束，沒有被節點預算或停止訊號中斷。完整搜尋仍找不到足夠大的 clique，才能判定這個固定骨幹不可補完。提高 theta 會要求更強的共識，通常使骨幹縮小，讓補完保留更多自由度。

CPU clique job 何時交回結果，取決於執行模式；一次只保留一個 pending job：

| 模式 | CPU clique 搜尋時 walks 是否繼續 | 結果何時套用 | 可重現 |
| --- | --- | --- | --- |
| 按秒觸發（`-dcore period`） | 繼續 | 做完的那一刻 | 否 |
| deterministic（Phase 1） | **停下來等** | 立刻 | 是 |
| deterministic + `-dcore-overlap` | 繼續 | 下一次觸發；還沒做完才等 | 是 |

`nodeBudget` 預設 10^7，可用 `-clique-budget N` 調整，加上這個旗標時也會在 log 印出每回合用掉的節點數。骨幹抽取、GPU pool 枚舉與 GPU pool heuristic 位於觸發流程中，在三種模式下都不與主搜尋重疊。

### 9.2 如何抽取骨幹與候選池？

```text
BuildCore(walks,theta):
    order ← walks sorted by bestE in ascending order
    elite ← empty list
    add walks in order, up to W/2 walks:
        include the first 8 walks, subject to the W/2 limit
        then include only walks with bestE ≤ global minimum bestE + 1

    freq[x] ← number of occurrences of x in the bestS snapshots of elite
    frequent ← {x : freq[x] ≥ theta * |elite|}
    sort frequent by occurrence count in descending order
    B ← empty list
    for x in frequent:
        if dist(x,y) ≥ d for every y in B:
            append x to B

    enumerate all n-bit codewords x of weight w on the GPU:
        append x to pool if dist(x,y) ≥ d for every y in B
    enumerationOK ← whether the output fits within the enumeration buffer
    return B,pool,enumerationOK
```

elite 的快照仍可能有衝突，所以「高頻」本身不保證相容，必須再做骨幹的貪婪相容性檢查。程式直接統計快照中的碼字出現次數；未先對每條快照去重。

重新播種的方式也依引擎不同：PT 選每個 ladder 中目前持有較熱半邊溫度的 walks，從 B 初始化並重設其最佳紀錄；Tabu 則將偶數索引 walks 標記為需 restart，重設其最佳成本，待下一個 kernel 從 B 初始化。其他 walks 保留原路徑，維持多樣性。

### 9.3 GPU pool heuristic 與 CPU clique solver

GPU pool heuristic 的狀態是 pool 中固定數量 `need` 個候選字，與主搜尋的「對碼字改 bit」不同：

```text
PoolHeuristic(pool,need):
    build the conflict graph: x,y conflict if dist(x,y) < d
    start multiple pool walks, each selecting need distinct random candidates as S
    cost ← number of conflicting pairs within S
    repeat until the time budget expires or cost = 0:
        u ← random conflicting member of S
        enumerate all v in pool \ S
        delta(v) ← change in conflict count when replacing u with v
        exclude tabu moves unless they set a new walk best
        apply the replacement with minimum delta, breaking ties randomly
        forbid reinserting u temporarily (tenure 10..19)
    if cost = 0: return the need selected candidates
```

注意這裡 cost 計算的是**衝突 pair 數量**；主搜尋 E 計算的是距離不足程度，兩者定義不同。

CPU 的 `ColorClique` 使用 greedy coloring 上界與 branch-and-bound：

```text
ColorClique(pool,nodeBudget):
    build compatibility graph G: connect x,y if dist(x,y) ≥ d
    best ← empty list
    Expand(cur=empty list, P=all vertices)
    return best, whether the search completed without interruption

Expand(cur,P):
    consume one node of the budget; return if exhausted or a stop signal is received
    order,colorBound ← GreedyColor(P)
        # Each prefix of order can be colored with colorBound colors.
        # A clique contains at most one vertex of each color.
    for v in reverse order:
        if |cur| + colorBound[v] ≤ |best|: return  # No improvement is possible.
        next ← P ∩ Neighbors(v)
        if next is empty:
            update best if cur + [v] is larger
        else:
            Expand(cur + [v],next)
        remove v from P
```

實作使用 bitsets 加速交集。找到足夠大的 clique 就能提供合法證書，不需要先證明它最大；但目前 CPU solver 仍按最大 clique 搜尋流程執行到完成或預算中斷，再將結果交回 host。

## 10. LNS pseudocode：由候選衝突集合挑選移除區域

對應 `profileKKernel` 與 `main()` 的 LNS 分支，目前 `K ≤ 6`。

```text
LNS(base,K,timeBudget):
    enumerate all candidate codewords x of weight w on the GPU:
        Conf[x] ← {i : dist(x,base[i]) < d}
        retain x only if 1 ≤ |Conf[x]| ≤ K AND x is not in base
    prof ← retained candidates sorted by codeword value
    byCode[i] ← {x in prof : i in Conf[x]}

    while time remains:
        u ← random candidate from prof
        R ← Conf[u]
        repeat at most 64 times while |R| < K:
            i ← random codeword index from R
            v ← random candidate from byCode[i]
            if dist(v,u) < d: continue
            if |R ∪ Conf[v]| ≤ K:
                R ← R ∪ Conf[v]

        pool ← {base[i] : i in R}
                ∪ {x in prof : Conf[x] ⊆ R}
        if |pool| > 2000: continue
        Q ← best clique returned by ColorClique(pool,10^7 nodes)
        if |Q| > |R|:
            answer ← base with codewords indexed by R removed, followed by Q
            return VerifyAndOutput(answer)

    return NOT_FOUND_WITHIN_BUDGET
```

擴張 R 時只檢查 v 與最初的 u 相容，不保證所有候選新字兩兩相容；最終由 clique solver 選擇。因為 pool 保留了原本 R 的碼字，修復可以把舊字選回。目前 profile 不收零衝突字，因此這段 LNS 沒有順便做直接加入零衝突字的掃描；`-scan` 是另外的模式。

LNS 一次呼叫在首次成功後便輸出並結束；要繼續改善，交由外層批次腳本重新啟動。沒有成功時 base 保持原樣，下輪改試另一個 R。

## 建議閱讀順序

1. [專案說明](../README.md)：確認目前研究問題與範圍。
2. [論文草稿](paper.tex)：了解比較方法與評估設計。
3. [核心程式](../src/cwsa.cu)：由 `main()` 的參數處理與搜尋迴圈，追到 Tabu／PT kernels 和 D-core 流程。
4. [Benchmark 說明](../benchmarks/echols/README.md)：了解如何重現比較及獨立驗證。
