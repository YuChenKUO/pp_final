# Phase 2 experiments

The dataset builder uses the [125 known-feasible inputs](../../data/datasets/old_codes/phase1_candidates.json) and [233 frontier candidates](../../data/datasets/current_codes/dataset.json). It writes a manifest with input hashes and materializes position files into the requested directory. For each frontier candidate it keeps the larger verified input from the Brouwer archive and certificate revision `16e6d26`. Ties use the archive. The known-feasible inputs stay at their archived starting size.

The manifest records upper bounds from explicit ranges in the archived table and upper bounds recorded in the certificate archive metadata. A case that meets a recorded upper bound stays in the manifest with an exclusion reason. The prior-exposure field records evidence from the pinned repository certificates. Other cases have unknown exposure. A formal frontier run still needs a capacity check and a frozen list of eligible cases and prior-exposure labels.

From the repository root, prepare both datasets with:

```bash
work=$(mktemp -d)
python3 benchmarks/phase2/dataset.py --out "$work/dataset"
```

For a short GPU pilot, prepare a small subset in a separate directory:

```bash
pilot=$(mktemp -d)
python3 benchmarks/phase2/dataset.py --out "$pilot/dataset" --cases \
    old233_29_8_6 current_27_8_5 current_55_10_6
python3 benchmarks/phase2/pilot.py --manifest "$pilot/dataset/manifest.json" \
    --out "$pilot/run" --solver bin/cwsa --gpu 0 --seconds 5 --source-drop 6
```

For the paired replay, both groups start from the same subset of the size-`L` code and generate two size-`L` sources each within equal per-attempt budgets. One group uses PT+D-core and tabu+D-core. The other uses two PT+D-core attempts. Source generation ends before either group attempts `L+1`. If both groups have two distinct sources, the same completion method extends each intersection. The frontier pilot prepares one initial pool and exercises one scheduled slot with completion enabled and with PT+D-core as the fallback.

The pilot writes one JSONL record per case with per-attempt budgets, elapsed times, solver commands, source hashes, counts of distinct sources, backbone and candidate-pool sizes, and independently verified outcomes. It records skips for insufficient sources, empty backbones, and cases at an upper bound. Output goes into a new directory and can be discarded after inspecting it.

## Paired replay

Use the full prepared manifest and select the replay suite. The source and completion budgets apply to each attempt. Both source groups have the same number of attempts and the same allocation.

```bash
python3 benchmarks/phase2/pilot.py --manifest "$work/dataset/manifest.json" \
    --out "$work/replay" --solver bin/cwsa --gpu 1 --suite replay \
    --source-seconds 60 --seconds 300 --source-drop 6
```

## Frontier pool comparison

Freeze a sample before running the solver. The selector keeps the audit trail for all 233 candidates, including the capacity screen, selection stratum, and available evidence of prior exposure. The sample is drawn across distance, weight, and starting-size strata. The initial run uses 24 cases, with a 4,000-word capacity limit and at most `2^23` candidate words per case.

```bash
python3 benchmarks/phase2/select_frontier.py --manifest "$work/dataset/manifest.json" \
    --out "$work/dataset/frontier.json" --limit 24 --seed 1
python3 benchmarks/phase2/frontier.py --manifest "$work/dataset/frontier.json" \
    --out "$work/frontier" --solver bin/cwsa --gpus 2 3 \
    --seconds 3600 --slice-seconds 15 --repetitions 2
```

Both arms start two lineages per instance from the same frozen code, retain their own verified results, and use fixed rotation. A completion slot in the enabled arm requires a distinct eligible code from the other lineage and a nonempty backbone. Both arms use PT+D-core when completion is unavailable, and the disabled arm uses that fallback for every completion slot. The summary uses each instance's largest verified code across its two lineages and the same GPU-hour denominator for both arms. The attempt log records scheduled and executed methods. See the [Phase 2 experiment design](../../docs/research_positioning.md#phase-2--reuse-across-methods-through-solution-pools).

## Known-feasible pool comparison

Run the same pool toggle on the 125 known-feasible targets. Both arms start from the same size-`L` code and each gets 300 seconds to reach `L+1` using 15-second slices. They take turns on one GPU and alternate which arm runs first across instances. Each arm starts two lineages and rotates through PT+D-core, tabu+D-core, and a completion slot. The disabled arm runs PT+D-core in that slot. The enabled arm also falls back to PT+D-core when eligible cross-lineage sources are unavailable. Each arm stops at its first verified extension. The larger feasibility certificate stays outside the search inputs.

```bash
python3 benchmarks/phase2/known_feasible.py --manifest "$work/dataset/manifest.json" \
    --out "$work/known-feasible" --solver bin/cwsa --gpu 2 \
    --seconds 300 --slice-seconds 15
```

The per-instance JSONL records both arms' outcomes, elapsed times, first certificates, method counts, and GPU process snapshots. The final summary counts pairs solved by both arms, each arm alone, or neither arm, and reports execution errors separately.
