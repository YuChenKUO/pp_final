#!/usr/bin/env python3
"""Warp stall breakdown from the Nsight Compute reports of ncu_round4.sh.

Usage: python3 -I docs/results/gpu-performance/ncu_stalls.py NCU_DIR OUT_CSV
For each NCU_DIR/*.ncu-repz (or .ncu-rep) it runs `ncu --import X --page raw --csv` and writes one row per
profiled kernel launch with the average number of cycles a warp spends in each stall reason per issued
instruction (smsp__average_warps_issue_stalled_<reason>_per_issue_active.ratio). The reasons sum to
about the "warp cycles per issued instruction" of the details page.
"""

import csv
import glob
import io
import os
import subprocess
import sys

NCU = "/usr/local/cuda/bin/ncu"
PREFIX = "smsp__average_warps_issue_stalled_"
SUFFIX = "_per_issue_active.ratio"
REASONS = [
    "barrier",
    "long_scoreboard",
    "wait",
    "short_scoreboard",
    "selected",
    "branch_resolving",
    "not_selected",
    "mio_throttle",
    "math_pipe_throttle",
    "no_instruction",
    "lg_throttle",
    "dispatch_stall",
    "misc",
    "membar",
    "sleeping",
    "tex_throttle",
    "drain",
    "imc_miss",
]


def main(ncu_dir, out_csv):
    rows = []
    reports = sorted(
        glob.glob(os.path.join(ncu_dir, "*.ncu-repz")) + glob.glob(os.path.join(ncu_dir, "*.ncu-rep"))
    )
    for rep in reports:
        name = os.path.basename(rep).rsplit(".", 1)[0]
        case = "_".join(name.split("_")[:4])
        profile = name[len(case) + 1 :]
        text = subprocess.run(
            [NCU, "--import", rep, "--page", "raw", "--csv"], capture_output=True, text=True
        ).stdout
        table = list(csv.reader(io.StringIO(text)))
        if len(table) < 3:
            continue
        header = table[0]
        for values in table[2:]:  # row 1 holds the units
            rec = dict(zip(header, values))
            row = dict(
                case=case,
                profile=profile,
                launch=rec.get("ID", ""),
                kernel=rec.get("Kernel Name", "").split("(")[0].replace("void ", ""),
            )
            total = 0.0
            for reason in REASONS:
                v = rec.get(PREFIX + reason + SUFFIX, "")
                v = float(v.replace(",", "")) if v not in ("", "n/a") else 0.0
                row[reason] = f"{v:.3f}"
                total += v
            row["sum"] = f"{total:.3f}"
            rows.append(row)
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["case", "profile", "launch", "kernel", "sum", *REASONS])
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows from {len(reports)} reports")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
