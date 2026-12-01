"""Reproduce the Phase 1 D-core overhead figure and audit its CPU clique times."""

import argparse
import csv
import re
from collections import defaultdict
from pathlib import Path
from statistics import median

from dcore_overhead import LIMIT, ROUND

RESULTS = Path(__file__).resolve().parent
HOST_TIMES = RESULTS / "phase1-host-clique-times.csv"
OUTPUT = RESULTS.parent / "figures" / "phase1-overhead.pdf"
METHODS = (
    ("dcore", "Tabu+D-core", "#0072B2"),
    ("pt_dcore", "PT+D-core", "#D55E00"),
)
KEY = ("case", "seed", "method")
HANDOFF = re.compile(r"^\s*dcore ([\d.]+)s: .*MCQ on host")


def trial_key(row):
    return tuple(row[column] for column in KEY)


def host_time(log):
    """Sum intervals from logged CPU handoffs to results in the same round."""
    seconds = 0.0
    handoff = None
    with log.open(errors="replace") as stream:
        for line in stream:
            if line.lstrip().startswith("dcore stages: copy"):
                handoff = None
            elif match := HANDOFF.match(line):
                handoff = float(match[1])
            elif match := ROUND.match(line):
                end, start = map(float, match.groups())
                if start < LIMIT and handoff is not None:
                    seconds += max(0.0, min(end, LIMIT) - handoff)
                handoff = None
    return seconds


def validate_trials(expected, times):
    if expected != times.keys():
        missing = sorted(expected - times.keys())
        extra = sorted(times.keys() - expected)
        raise ValueError(
            f"Missing {len(missing)} trials {missing[:3]}, extra {len(extra)} trials {extra[:3]}"
        )


def replay_logs(roots, expected):
    times = {}
    for root in roots:
        if not root.is_dir():
            raise ValueError(f"Log directory does not exist: {root}")
        for log in root.glob("**/trials/*/seed*/*/stdout.log"):
            case, seed, method = log.parts[-4:-1]
            key = (case, seed.removeprefix("seed"), method)
            if key not in expected:
                continue
            if key in times:
                raise ValueError(f"Duplicate trial log: {log}")
            times[key] = host_time(log)
    validate_trials(expected, times)
    return times


def plot(rows, targets, host_seconds, output):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    blocked = defaultdict(lambda: defaultdict(list))
    host = defaultdict(lambda: defaultdict(list))
    for row in rows:
        if row["timed_success"] == "0":
            case, seed, method = trial_key(row)
            blocked[method][case].append(float(row["dcore_blocked_300s"]) / LIMIT)
            host[method][case].append(host_seconds[case, seed, method] / LIMIT)

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "pdf.fonttype": 42})
    fig, axes = plt.subplots(2, 1, figsize=(3.33, 2.65), sharex=True, sharey=True, layout="constrained")
    for ax, (method, label, color) in zip(axes, METHODS, strict=True):
        points = blocked[method]
        sizes = [targets[case] for case in points]
        ax.scatter(
            sizes,
            [median(values) for values in points.values()],
            s=10,
            color=color,
            alpha=0.74,
            linewidths=0,
            label="Logged D-core",
        )
        ax.scatter(
            sizes,
            [median(host[method][case]) for case in points],
            s=15,
            marker="+",
            color="#242424",
            alpha=0.7,
            linewidths=0.55,
            label="Timed CPU clique",
        )
        ax.set_title(f"{label} ({len(points)} targets)", loc="left", fontsize=8)
        ax.set_xscale("log")
        ax.set_ylim(-0.05, 1.05)
        ax.set_yticks([0, 0.5, 1])
        ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        ax.grid(axis="y", alpha=0.25, linewidth=0.6)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].legend(
        loc="upper center",
        bbox_to_anchor=(0.5, 1.65),
        ncol=2,
        fontsize=7,
        frameon=False,
        handletextpad=0.15,
        columnspacing=0.75,
    )
    axes[-1].set_xlabel("Target code size")
    fig.supylabel("Share of 300 s budget", fontsize=8)
    fig.savefig(
        output,
        metadata={
            "Title": "Logged synchronous D-core time across targets",
            "Author": "",
            "CreationDate": None,
        },
    )
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT, help="output PDF")
    parser.add_argument("--log-root", action="append", type=Path, help="replay raw logs from this root")
    parser.add_argument("--write-host-csv", type=Path, help="save the replayed per-trial CPU times")
    args = parser.parse_args()
    if args.write_host_csv and not args.log_root:
        parser.error("--write-host-csv requires --log-root")

    methods = {method for method, _, _ in METHODS}
    with (RESULTS / "phase1-dcore-overhead.csv").open(newline="") as stream:
        rows = [row for row in csv.DictReader(stream) if row["method"] in methods]
    expected = {trial_key(row) for row in rows}
    with (RESULTS / "phase1-trials.csv").open(newline="") as stream:
        targets = {row["case"]: int(row["target"]) for row in csv.DictReader(stream)}

    if args.log_root:
        times = replay_logs(args.log_root, expected)
    else:
        with HOST_TIMES.open(newline="") as stream:
            times = {trial_key(row): float(row["host_seconds"]) for row in csv.DictReader(stream)}
        validate_trials(expected, times)

    if args.write_host_csv:
        with args.write_host_csv.open("w", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow((*KEY, "host_seconds"))
            writer.writerows((*key, times[key]) for key in sorted(times))
    plot(rows, targets, times, args.output)


if __name__ == "__main__":
    main()
