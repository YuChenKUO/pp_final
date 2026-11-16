# cw-bounds

Parallel Programming final project: a GPU-parallel search for lower bounds on binary constant-weight codes $A(n,d,w)$. This repo contains the search program, the codes found, the proposal and the experiment log.

$A(n,d,w)$ is the maximum number of codewords of length $n$, each with exactly $w$ ones, such that any two codewords are at Hamming distance at least $d$. Finding a valid code of size $M$ proves $A(n,d,w) \ge M$.

## Method overview

Start from an existing record code, add codewords, then repair the distance conflicts. The GPU runs many search paths (walks) at once and computes distances and candidate moves in parallel.

- **Tabu search**: swap a 1 and a 0 within a codeword, keeping the weight constant; a tabu memory of recent moves reduces cycling.
- **Parallel tempering (PT)**: walks at different temperatures explore simultaneously and periodically swap temperature labels, balancing convergence against escaping local optima.
- **Consensus backbone**: collect each walk's historical best; codewords that appear frequently in elite solutions and are mutually compatible are fixed as a consensus backbone.
- **Difference core (D-core)**: the GPU enumerates candidate codewords compatible with the backbone and first completes the code with a GPU heuristic; depending on the pool size, it then hands off to the CPU MCQ exact maximum-clique solver. CPU and GPU run asynchronously.
- **Large Neighborhood Search (LNS)**: remove a set of codewords and search the candidate pool exactly for a larger replacement set, trading $k$ for $k+1$ to get past the limits of single-word moves.

## Results so far

As recorded in [proposal.md](proposal.md), [the proposal's five key points](proposal_five_points.md) and `code/LOG.md`:

- **41 entries** improved, of which **32 are already listed in Brouwer's table**; by distance: 25 with $d=8$, 14 with $d=10$ and 2 with $d=14$.
- Every code found passes the program's built-in check and an independent Python verifier.
- In a preliminary comparison (each method on 4 targets × 4 seeds, 300 s per run, 2048 walks): PT + D-core succeeded **16/16**, PT **5/16**, D-core **10/16**.

These success rates come from targets that had been solved before and the sample is small, so they do not yet prove a synergy between the methods; the formal evaluation plan is in the proposal. The improved and listed counts are as documented, not a live query of [Brouwer's table](https://aeb.win.tue.nl/codes/Andw.html).

## Layout

| Path | Contents |
|---|---|
| `code/` | Search program `cwsa.cu`, run scripts and verifiers |
| `code/LOG.md` | Full experiment log (changes per version, results, bugs fixed) |
| `code/found/` | Codes found (cwsa format: each line lists the positions of the 1s) |
| `code/submit/` | Submission files in 0/1 format (best version of each entry) |
| `code/seeds/` | Record codes downloaded from Brouwer's table (`fetch_seeds.sh`, not in git) |
| `lists/` | Target lists for each search batch (`LIST=` for `hunt.sh` / `lns_all.sh`) |
| `table/` | HTML snapshots of Brouwer's table (used by `status.py`) |
| `neighbour_seeds/` | Lengthening / shortening seeds produced by `transform.py` (regenerable, not in git) |

## Scripts in `code/`

The comment at the top of each script gives its full usage.

| Category | Scripts | Purpose |
|---|---|---|
| Core | `cwsa.cu`, `Makefile` | The GPU search program |
| Search | `hunt.sh` | From a record code, look for M+1 (PT / D-core) |
| | `lns_all.sh` | LNS exact repair (`-lns K`) |
| | `exchange_all.sh` | Exact 1-for-2 / 2-for-3 exchange search |
| Data and verification | `fetch_seeds.sh` | Download record codes from Brouwer's table into `seeds/` |
| | `transform.py` | Make neighbouring seeds by lengthening / shortening |
| | `verify.py`, `verify_submit.py` | Independently verify cwsa output / submission files |
| | `status.py` | Verify `found/` and compare with Brouwer's table |
| | `export_submit.sh` | Convert the best code of each entry in `found/` to 0/1 format in `submit/` |
| Pushing further | `push.sh`, `push_rounds.sh`, `push_more.sh` | Keep trying M+1, M+2, … from our own records |
| | `lns_rounds.sh`, `alternate.sh` | Repeated LNS; alternate PT + D-core with LNS |
| Experiments | `compare.sh`, `combo.sh`, `scaling.sh`, `temp_cmp.sh` | Method comparison, walk-count scaling, temperature comparison (results in `LOG.md`) |
| Scheduling (original environment only) | `after.sh`, `after_reset.sh`, `at_midnight.sh`, `night_hi.sh`, `quota_guard.sh` | Run after a process exits / after the quota resets, keep a GPU quota reserve; depend on `ws-status` and UTC+8 time |

## Common commands

Run these in `code/`. Download seeds first with `./fetch_seeds.sh`; replace `GPU`, `SECONDS` and `xxx.txt` with the device index, run time in seconds and target list.

```bash
make                                                    # build cwsa
curl -s https://aeb.win.tue.nl/codes/Andw.html -o ../table/andw_now.html
python3 -I status.py ../table/andw_now.html             # verify found/ and compare with the latest table
python3 -I verify_submit.py submit/*                    # independently verify submission files
BIN=./cwsa WALKS=2048 MODE="-pt 0.3 3.0 -dcore 10" LIST=../lists/xxx.txt ./hunt.sh GPU SECONDS
```

In the original environment the GPU quota is checked with `ws-status`: 24 GPU-hours per day, reset at 0:00; when using N GPUs and N exceeds the number of idle GPUs, usage is charged at (N+0.2)×N; 4 hours are kept in reserve for the user.
