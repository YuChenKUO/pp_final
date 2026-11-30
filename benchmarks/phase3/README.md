# Phase 3 policy comparison

## Known-feasible comparison

Use the 125 historical starts from the [Phase 2 dataset builder](../phase2/README.md). Thompson sampling and fixed rotation each receive 300 seconds per instance with 15-second slices. They take turns on one GPU and alternate arm order across instances. Each arm has two lineages and uses PT+D-core, tabu+D-core, and cross-batch completion when eligible, matching the method set of the Phase 2 known-feasible comparison. Class statistics accumulate across instances within each arm. Each instance starts from its frozen historical code.

```bash
python3 benchmarks/phase3/known_feasible.py --manifest "$work/dataset/manifest.json" \
    --out "$work/phase3" --solver bin/cwsa --gpu 4 --seconds 300 --slice-seconds 15
```

Both arms record their first verified extension and keep searching until the shared deadline for that arm. Each lineage retains its successful code and attempts the next size. The primary result is the paired difference in final gain over the historical starting size. The summary also reports first-extension success, TTS and PAR-2, instances with method switches after failures, and per-method selection, time, and verified-win counts. It attributes each final gain to the method that first reaches the final verified size. Execution errors are listed separately.

## Frontier pilot

Use the [Phase 2 dataset builder](../phase2/README.md) to materialize the frontier starting codes. The comparison uses the frontier entries without an exclusion in the prepared manifest. Freeze the eligible cases, prior-exposure labels, solver binary, initial pools, and budgets before a formal run.

The two policies share the instance order, starting codes, initial pools, per-attempt slice, and wall budget. Both start each instance with PT+D-core and keep a successful method for the next extension if it remains available. After failure, fixed rotation tries the next available method. Thompson sampling uses the instance and its `(d,w)` class outcomes, with the same weights for LNS and the last failed method as the exploratory scheduler. Each repetition starts with fresh policy state. The runner alternates assignments across two distinct GPUs of the same model.

Both arms can run PT+D-core, tabu+D-core, LNS, and cross-pool completion. They save their own verified results and retain an eligible elite for LNS hand-off. For each target, completion intersects the distinct, near-size codes in the arm's pool. It is available when at least two such codes share a nonempty backbone. Both arms start with the archived code in their pools. The optional `--initial-pools` argument loads verified size-`L` sources from a Phase 2 frontier pilot's `results.jsonl`.

To exercise both policies in a temporary directory, choose two available GPUs of the same model and run from the repository root:

```bash
work=$(mktemp -d)
python3 benchmarks/phase2/dataset.py --out "$work/dataset" --cases \
    current_27_8_5 current_29_8_6 current_37_10_6
python3 benchmarks/phase2/pilot.py --manifest "$work/dataset/manifest.json" \
    --out "$work/pools" --solver bin/cwsa --gpu 0 --seconds 4 --source-drop 6
python3 benchmarks/phase3/compare.py --manifest "$work/dataset/manifest.json" \
    --out "$work/comparison" --solver bin/cwsa --gpus 0 3 \
    --seconds 35 --slice-seconds 3 --initial-pools "$work/pools/results.jsonl"
```

The comparison writes per-attempt JSONL, solver logs, certificates, and summaries. The summary reports improved instances, total gain from the fixed starting sizes, and gain per allocated GPU hour. It also reports method selections, solver wall time, verified wins, and success components, plus the first verified win and final certificate for each improved instance. It records the GPU processes visible before and after each arm. A solver stopped by the arm deadline is marked separately in the attempt log.
