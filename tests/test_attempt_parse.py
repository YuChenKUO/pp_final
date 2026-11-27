"""Component attribution in scripts/attempt_parse.py, on output lines in cwsa's exact formats."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from attempt_parse import parse  # noqa: E402

HOST = (
    "  dcore 13.6s (started 10.0s): theta 0.900, 141 elite (best 1..2), backbone 1217, need 15, pool 180, "
    "clique {c} (exact){tail}\n"
)


def test_walk():
    r = parse(
        "gpu: FOUND, 2048 walks x 254000 moves, 5.37s, 9.68e+07 moves/s\n"
        "RESULT found=1 best=0 bestEver=0 moves=254000 secs=5.37\n"
    )
    assert (r["result"], r["component"], r["best_ever"]) == ("WIN", "walk", "0")


def test_dcore_host_and_dead_round():
    txt = HOST.format(c=14, tail="  -> backbone dead") + HOST.format(c=15, tail="  -> CODE COMPLETED")
    txt += "RESULT found=1 best=1 bestEver=1 moves=9 secs=20.0 (completed by difference core)\n"
    r = parse(txt)
    assert r["component"] == "dcore-host"
    assert (r["dcore_rounds"], r["dcore_dead"], r["dcore_completed"]) == (2, 1, 1)
    assert r["dcore"] == "1217/15/180/14/exact 1217/15/180/15/exact"


def test_dcore_gpu_and_budget():
    txt = (
        "  dcore 13.6s (started 10.0s): theta 0.950, 142 elite (best 1..2), backbone 1198, need 34, "
        "pool 338, clique 33 (budget hit, lower bound)\n"
        "  dcore 25.0s: theta 0.950, backbone 1200, need 32, pool 300: GPU pool search found it  -> CODE COMPLETED\n"
        "RESULT found=1 best=2 bestEver=1 moves=9 secs=25.0 (completed by difference core)\n"
    )
    r = parse(txt)
    assert r["component"] == "dcore-gpu"
    assert r["dcore"] == "1198/34/338/33/budget 1200/32/300/-/gpu"


def test_lns():
    r = parse(
        "profile: 18643560 words in 0.38s, by #conflicts: 1:45 2:775\n"
        "lns: 6-for-7 exchange after 26532 iterations, 3.8s: code 3384 -> 3385\n"
        "RESULT found=1 best=3385\n"
    )
    assert (r["result"], r["component"], r["lns_iters"], r["profile"]) == (
        "WIN",
        "lns-6-for-7",
        "26532",
        "1:45 2:775",
    )


def test_failure_and_cuda():
    r = parse("CUDA out of memory at src/cwsa.cu:1982\n")
    assert (r["result"], r["cuda_error"], r["component"]) == ("fail", 1, "")
    r = parse(
        "lns: 100 iterations in 60.0s (3 pools > 2000 skipped, 2 hit the node budget), clique-|R| "
        "histogram: <0:1 =0:2\nRESULT found=0 best=1231\n"
    )
    assert (r["lns_iters"], r["lns_skipped"], r["lns_budget_hit"]) == ("100", "3", "2")


def test_complete():
    r = parse(
        "complete: backbone 1501, need 87, pool 8749, 0.65s\n"
        "complete: mwis 87 of 87 after 441400 ILS iterations (graph build 0.34s)\n"
        "complete: backbone 1501 + 87 pool words  -> CODE COMPLETED by mwis\n"
        "RESULT found=1 best=0 secs=31.59\n"
    )
    assert (r["result"], r["component"], r["complete"]) == ("WIN", "xline-mwis", "1501/87/8749")
