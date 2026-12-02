#!/usr/bin/env python3
"""Harness regression tests; simulated solver tests never enter benchmark results."""

import collections
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import benchmark
import merge
import monitor
from benchmark import format_tts, median_tts, report, run_trial, terminate
from common import ROOT, check, read_binary, read_positions, sha256, write_binary
from monitor import TrialMonitor, assess, classify_gpu, parse_cwsa_log, query, spread_cpus, thread_siblings

HERE = Path(__file__).resolve().parent


class HarnessTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        seed = self.root / "input.txt"
        write_binary(seed, [7, 25, 42], 6)
        self.case = dict(
            id="small", suite="test", n=6, d=4, w=3, initial=3, target=4, path=str(seed), sha256=sha256(seed)
        )
        self.cpu = [min(os.sched_getaffinity(0))]

    def fake(self, source):
        path = self.root / "simulated_solver"
        path.write_text("#!/usr/bin/env python3\n" + source)
        path.chmod(0o755)
        return path

    def run_fake(self, binary, seconds=1):
        return run_trial(
            self.case, "pt_dcore", 1, self.root / "trial", seconds, 1, self.cpu, 32, "0", binary, binary
        )

    def test_success_is_independently_verified(self):
        binary = self.fake(
            "import sys\nfrom pathlib import Path\np=Path(sys.argv[sys.argv.index('-o')+1])\np.write_text('# n=6 d=4 w=3 M=4\\n0 1 2\\n0 3 4\\n1 3 5\\n2 4 5\\n')\n"
        )
        result = self.run_fake(binary)
        self.assertEqual(result["status"], "SUCCESS")
        self.assertTrue(Path(result["certificate"]).exists())
        self.assertLess(result["success_seconds"], 1)
        self.assertIn("OK:", (self.root / "trial/verification.log").read_text())

    def test_invalid_certificate_is_not_a_success(self):
        binary = self.fake(
            "import sys\nfrom pathlib import Path\np=Path(sys.argv[sys.argv.index('-o')+1])\np.write_text('# n=6 d=4 w=3 M=4\\n0 1 2\\n0 1 2\\n1 3 5\\n2 4 5\\n')\n"
        )
        self.assertEqual(self.run_fake(binary)["status"], "INVALID")

    def test_echols_restarts_after_no_improvement_with_exit_code_one(self):
        binary = self.fake(
            "import sys\n"
            "from pathlib import Path\n"
            "assert '--rng-seed' in sys.argv\n"
            "if sys.argv[sys.argv.index('--rng-seed') + 1] == '1':\n"
            '    print(\'SBSTResult {"success": false, "reason": "no_improvement"}\')\n'
            "    sys.exit(1)\n"
            "Path('codes/6_4_3_4.txt').write_text('111000\\n100110\\n010101\\n001011\\n')\n"
        )
        result = run_trial(
            self.case, "echols", 1, self.root / "trial", 2, 1, self.cpu, 32, "0", binary, binary
        )
        self.assertEqual(result["status"], "SUCCESS")
        self.assertEqual([attempt["returncode"] for attempt in result["attempts"]], [1, 0])

    def test_staged_portfolio_runs_second_engine_for_the_rest_of_the_budget(self):
        binary = self.fake(
            "import sys\n"
            "from pathlib import Path\n"
            "t=float(sys.argv[sys.argv.index('-time')+1])\n"
            "if '-tabu' in sys.argv:\n"
            "    assert abs(t-1.0)<1e-6, t\n"
            "    print('RESULT found=0 best=1 moves=10 secs=0.01')\n"
            "    raise SystemExit(1)\n"
            "assert '-dcore' in sys.argv and 0.5<t<2.0, t\n"
            "p=Path(sys.argv[sys.argv.index('-o')+1])\n"
            "p.write_text('# n=6 d=4 w=3 M=4\\n0 1 2\\n0 3 4\\n1 3 5\\n2 4 5\\n')\n"
        )
        result = run_trial(
            self.case, "portfolio_tabu_pt_dcore_b1m", 1, self.root / "trial", 2, 1, self.cpu, 32, "0",
            binary, binary,
        )  # fmt: skip
        self.assertEqual(result["status"], "SUCCESS")
        self.assertEqual([a["attempt"] for a in result["attempts"]], [0, 1])
        self.assertIn("-tabu", result["attempts"][0]["command"])
        self.assertIn("-dcore", result["attempts"][1]["command"])

    def test_staged_portfolio_stops_after_first_stage_success(self):
        binary = self.fake(
            "import sys\nfrom pathlib import Path\nassert '-tabu' in sys.argv\n"
            "p=Path(sys.argv[sys.argv.index('-o')+1])\np.write_text('# n=6 d=4 w=3 M=4\\n0 1 2\\n0 3 4\\n1 3 5\\n2 4 5\\n')\n"
        )
        result = run_trial(
            self.case, "portfolio_tabu_pt", 1, self.root / "trial", 2, 1, self.cpu, 32, "0", binary, binary
        )
        self.assertEqual((result["status"], len(result["attempts"])), ("SUCCESS", 1))

    def test_fixed_work_records_wall_time_without_a_time_limit(self):
        binary = self.fake(
            "import sys,time\n"
            "assert '-deterministic' in sys.argv and '-time' not in sys.argv and '-dcore' not in sys.argv\n"
            "assert sys.argv[sys.argv.index('-iters')+1]=='100'\n"
            "assert sys.argv[sys.argv.index('-dcore-iters')+1]=='20'\n"
            "assert sys.argv[sys.argv.index('-pool-iters')+1]=='50'\n"
            "time.sleep(0.05)\n"
            "print('RESULT found=0 best=1 moves=100 secs=0.05')\n"
            "raise SystemExit(1)\n"
        )
        result = run_trial(
            self.case, "pt_dcore", 1, self.root / "fixed", None, 1, self.cpu, 32, "0", binary, binary,
            iters=100, dcore_iters=20, pool_iters=50,
        )  # fmt: skip
        self.assertEqual((result["status"], result["moves"], result["iters"]), ("NOT_FOUND", 100, 100))
        self.assertIsNone(result["seconds"])
        self.assertGreaterEqual(result["wall_seconds"], 0.05)
        (self.root / "results.jsonl").write_text(json.dumps(result) + "\n")
        summary = report(self.root)[0]
        self.assertEqual(summary["median_wall_seconds"], result["wall_seconds"])
        self.assertIsNone(summary["par2_seconds"])
        self.assertIn("median wall time (s)", (self.root / "REPORT.md").read_text())

    def test_assignment_selects_one_queue_and_requires_complete_coverage(self):
        csv_path = self.root / "assignments.csv"
        csv_path.write_text("owner,gpu,queue,case_id,target\nteammate,0,1,a,4\nteammate,0,2,b,5\n")
        cases = [dict(id="a", target=4), dict(id="b", target=5)]
        self.assertEqual(benchmark.assigned_cases(csv_path, ("teammate", "0", "2"), cases), {"b"})
        with self.assertRaisesRegex(ValueError, "does not cover"):
            benchmark.assigned_cases(csv_path, ("teammate", "0", "1"), [*cases, dict(id="c", target=6)])

    def test_dual_checkpoint_outcomes_use_separate_thresholds(self):
        score = benchmark.checkpoint_results
        base = dict(status="SUCCESS", checkpoint_work_done=80, success_seconds=120)
        self.assertEqual(score(base, 100, 300), ("SUCCESS", "SUCCESS"))
        self.assertEqual(score(dict(base, success_seconds=350), 100, 300), ("SUCCESS", "NOT_FOUND"))
        self.assertEqual(score(dict(base, checkpoint_work_done=120), 100, 300), ("NOT_FOUND", "SUCCESS"))
        no_solution = dict(status="NOT_FOUND", checkpoint_work_done=120, checkpoint_search_seconds=310)
        self.assertEqual(score(no_solution, 100, 300), ("NOT_FOUND", "NOT_FOUND"))
        self.assertEqual(
            score(dict(no_solution, checkpoint_work_done=80), 100, 300), ("CENSORED", "NOT_FOUND")
        )

    def test_dual_checkpoint_keeps_running_after_time_and_scores_report(self):
        binary = self.fake(
            "import sys,time\nfrom pathlib import Path\n"
            "assert '-deterministic' in sys.argv and '-time' not in sys.argv and '-iters' not in sys.argv\n"
            "assert sys.argv[sys.argv.index('-checkpoint-iters')+1]=='100'\n"
            "assert sys.argv[sys.argv.index('-checkpoint-seconds')+1]=='0.05'\n"
            "time.sleep(0.10)\n"
            "p=Path(sys.argv[sys.argv.index('-o')+1])\n"
            "p.write_text('# n=6 d=4 w=3 M=4\\n0 1 2\\n0 3 4\\n1 3 5\\n2 4 5\\n')\n"
            "print('CHECKPOINT work_done=80 search_seconds=0.10 exhausted=0')\n"
            "print('RESULT found=1 best=0 moves=80 secs=0.10')\n"
        )
        result = run_trial(
            self.case, "pt_dcore", 1, self.root / "dual", 0.05, 1, self.cpu, 32, "0", binary, binary,
            checkpoint_iters=100,
        )  # fmt: skip
        self.assertEqual(
            (result["status"], result["work_result"], result["time_result"]),
            ("SUCCESS", "SUCCESS", "NOT_FOUND"),
        )
        self.assertGreater(result["wall_seconds"], 0.05)
        self.assertTrue(Path(result["certificate"]).is_file())
        (self.root / "results.jsonl").write_text(json.dumps(result) + "\n")
        summary = report(self.root)[0]
        self.assertEqual(
            (summary["successes"], summary["checkpoint_successes"], summary["par2_seconds"]), (0, 1, 0.10)
        )

    def test_timeout_stops_entire_process_group(self):
        binary = self.fake(
            "import subprocess,sys,time\nfrom pathlib import Path\np=subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)'])\nPath('child.pid').write_text(str(p.pid))\ntime.sleep(60)\n"
        )
        result = self.run_fake(binary, 0.3)
        self.assertEqual(result["status"], "TIMEOUT")
        self.assertLess(result["elapsed_seconds"], 2)

        child = int((self.root / "trial/child.pid").read_text())
        stat = Path(f"/proc/{child}/stat")
        # A killed process can still show R for a moment while it exits; give it up to 2 s.
        state = None
        for _ in range(100):
            try:
                state = stat.read_text().split(") ")[1].split()[0]
            except (OSError, IndexError):
                state = None  # gone: reaped by init
                break
            if state in ("Z", "X"):
                break
            time.sleep(0.02)
        self.assertIn(state, (None, "Z", "X"))

    def test_dual_checkpoint_respects_optional_outer_deadline(self):
        binary = self.fake("import time\ntime.sleep(5)\n")
        result = run_trial(
            self.case, "pt", 1, self.root / "bounded", 5, 1, self.cpu, 32, "0", binary, binary,
            monitor_interval=None, checkpoint_iters=100, wall_deadline=time.monotonic() + 0.2,
        )  # fmt: skip
        self.assertEqual(result["status"], "TIMEOUT")
        self.assertLess(result["search_seconds"], 1)

    def test_result_printed_after_sigterm_is_kept_but_late_code_is_not(self):
        # Like cwsa at the deadline: on SIGTERM it stops, writes a (valid) code and prints RESULT.
        binary = self.fake(
            "import signal,sys,time\nfrom pathlib import Path\n"
            "def stop(*_):\n"
            "    Path(sys.argv[sys.argv.index('-o')+1]).write_text('# n=6 d=4 w=3 M=4\\n0 1 2\\n0 3 4\\n1 3 5\\n2 4 5\\n')\n"
            "    print('RESULT found=0 best=3 bestEver=1 moves=10 secs=1.00', flush=True)\n"
            "    sys.exit(1)\n"
            "signal.signal(signal.SIGTERM, stop)\ntime.sleep(60)\n"
        )
        result = self.run_fake(binary, 1)
        self.assertEqual(result["status"], "TIMEOUT")  # the code was written after the deadline
        self.assertNotIn("certificate", result)
        self.assertEqual((result["best_ever"], result["final_best_cost"]), (1, 3))
        self.assertLess(result["cleanup_seconds"], benchmark.RESULT_GRACE)

    def test_code_saved_before_deadline_counts_even_if_process_runs_on(self):
        binary = self.fake(
            "import sys,time\nfrom pathlib import Path\ntime.sleep(0.3)\n"
            "Path(sys.argv[sys.argv.index('-o')+1]).write_text('# n=6 d=4 w=3 M=4\\n0 1 2\\n0 3 4\\n1 3 5\\n2 4 5\\n')\n"
            "time.sleep(60)\n"
        )
        result = self.run_fake(binary, 1)
        self.assertEqual((result["status"], result["success_seconds"]), ("SUCCESS", 1))
        self.assertIn("censored", result["time_note"])

    def test_report_keeps_infrastructure_failures_in_planned_denominator(self):
        records = []
        for status in ["SUCCESS", "TIMEOUT", "UNAVAILABLE", "INVALID"]:
            records.append(
                dict(
                    case="small",
                    suite="test",
                    method="echols",
                    seconds=1,
                    status=status,
                    success_seconds=0.1 if status == "SUCCESS" else None,
                )
            )
        (self.root / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))
        summary = report(self.root)[0]
        self.assertEqual(
            (summary["valid_runs"], summary["successes"], summary["unavailable"], summary["errors"]),
            (2, 1, 1, 1),
        )
        self.assertEqual(summary["planned"], 4)
        self.assertEqual(summary["success_rate"], 0.25)
        self.assertIsNone(summary["par2_seconds"])
        self.assertIsNone(summary["median_tts_seconds"])

    def test_real_upstream(self):
        binary = ROOT / "bin/echols_seed"
        self.assertTrue(binary.exists(), "run prepare.py first")
        result = run_trial(
            self.case,
            "echols",
            1,
            self.root / "real_trial",
            2,
            1,
            self.cpu,
            32,
            "0",
            binary,
            ROOT / "bin/cwsa",
        )
        self.assertEqual(result["status"], "SUCCESS", result)
        self.assertTrue(result["attempts"])

    def test_interrupted_report_shows_pending_trials(self):
        (self.root / "results.jsonl").write_text("")
        provenance = dict(cases=[self.case], plan=[dict(case="small", method="echols", seed=1)])
        (self.root / "provenance.json").write_text(json.dumps(provenance))
        row = report(self.root)[0]
        self.assertEqual((row["planned"], row["pending"], row["valid_runs"]), (1, 1, 0))
        self.assertIsNone(row["par2_seconds"])

    def test_monitor_accounts_solver_cpu_time(self):
        binary = self.fake(
            "import sys,time\nfrom pathlib import Path\nend=time.process_time()+0.6\nwhile time.process_time()<end: pass\n"
            "p=Path(sys.argv[sys.argv.index('-o')+1])\np.write_text('# n=6 d=4 w=3 M=4\\n0 1 2\\n0 3 4\\n1 3 5\\n2 4 5\\n')\n"
        )
        result = self.run_fake(binary, 5)
        self.assertEqual(result["status"], "SUCCESS")
        monitor = result["monitor"]
        self.assertGreater(monitor["own_cpu_seconds"], 0.5)
        self.assertGreater(monitor["effective_cpu_utilization"], 0.3)
        self.assertGreaterEqual(monitor["foreign_cpu_fraction"], 0)
        # A GPU method run without GPU sampling (monitor_interval 0) is unknown, never clean.
        self.assertEqual(monitor["gpu"]["status"], "unknown")
        self.assertIsInstance(result["interference"], list)
        self.assertEqual(result["interference_status"], "unknown")

    def test_validation_runs_after_search_and_monitoring(self):
        binary = self.fake(
            "import sys\nfrom pathlib import Path\np=Path(sys.argv[sys.argv.index('-o')+1])\np.write_text('# n=6 d=4 w=3 M=4\\n0 1 2\\n0 3 4\\n1 3 5\\n2 4 5\\n')\n"
        )
        real = benchmark.certificate

        def slow(*args):
            time.sleep(0.5)
            return real(*args)

        with mock.patch.object(benchmark, "certificate", side_effect=slow):
            result = self.run_fake(binary, 3)
        self.assertEqual(result["status"], "SUCCESS")
        self.assertLess(result["monitor"]["elapsed_seconds"], 0.45)
        self.assertLess(result["search_seconds"], 0.45)
        self.assertGreaterEqual(result["validation_seconds"], 0.5)

    def test_invalid_candidate_validated_after_stop(self):
        binary = self.fake(
            "import sys\nfrom pathlib import Path\np=Path(sys.argv[sys.argv.index('-o')+1])\np.write_text('# n=6 d=4 w=3 M=4\\n0 1 2\\n0 1 2\\n1 3 5\\n2 4 5\\n')\n"
        )
        result = self.run_fake(binary)
        self.assertEqual(result["status"], "INVALID")
        self.assertIsNone(result["success_seconds"])
        self.assertIn("monitor", result)

    def test_terminate_reports_unreapable_process(self):
        process = subprocess.Popen(["sleep", "30"], start_new_session=True)
        self.addCleanup(lambda: (process.kill(), subprocess.Popen.wait(process)))
        real_wait = process.wait

        def never(timeout=None):  # simulate uninterruptible sleep: the kill never completes
            if timeout is None:
                return real_wait()
            raise subprocess.TimeoutExpired("sleep", timeout)

        process.wait = never
        start = time.monotonic()
        self.assertFalse(terminate(process, reap_seconds=0.2))
        self.assertLess(time.monotonic() - start, 2)

    def test_stuck_solver_is_infrastructure_error(self):
        binary = self.fake("import time\ntime.sleep(30)\n")
        with mock.patch.object(benchmark, "terminate", side_effect=lambda p, *_: bool(p.kill()) and False):
            result = self.run_fake(binary, 0.3)
        self.assertEqual(result["status"], "ERROR")
        self.assertTrue(result["stuck_pids"])
        self.assertIn("SIGKILL", result["infrastructure_error"])

    def test_best_ever_only_kept_for_walk_methods(self):
        source = (
            "import sys\nprint('gpu: not found, 32 walks x 10 moves, 0.10s, 3.2e+03 moves/s')\n"
            "print('RESULT found=0 best=4 bestEver=2 moves=10 secs=0.10')\nraise SystemExit(1)\n"
        )
        result = self.run_fake(self.fake(source))  # pt_dcore
        self.assertEqual(result["status"], "NOT_FOUND")
        self.assertEqual((result["best_ever"], result["final_best_cost"]), (2, 4))
        lns = run_trial(
            self.case, "lns", 1, self.root / "lns", 1, 1, self.cpu, 32, "0", self.fake(source), self.fake(source)
        )  # fmt: skip
        self.assertIsNone(lns["best_ever"])

    def test_virtual_portfolio_runs_each_method_for_half_the_budget(self):
        def trial(method, seed, tts, status="clean"):
            return dict(
                case="c", suite="setA", method=method, seed=seed, seconds=300, walks=2048,
                status="SUCCESS" if tts else "TIMEOUT", success_seconds=tts, interference_status=status,
            )  # fmt: skip

        records = [
            trial("pt", 1, 100), trial("dcore", 1, None, "interference"),  # PT solves in its half
            trial("pt", 2, None), trial("dcore", 2, 140),  # D-core solves 140 s into its half
            trial("pt", 3, 200), trial("dcore", 3, 160),  # both only after their half
            trial("pt", 4, 50),  # no dcore trial: nothing derived
        ]  # fmt: skip
        got = {(r["method"], r["seed"]): r for r in benchmark.virtual_portfolios(records)}
        self.assertEqual(len(got), 6)
        self.assertEqual(got[("portfolio_pt_dcore", 1)]["success_seconds"], 100)
        self.assertEqual(got[("portfolio_pt_dcore", 1)]["interference_status"], "clean")  # dcore unused
        self.assertEqual(got[("portfolio_dcore_pt", 1)]["success_seconds"], 250)
        self.assertEqual(got[("portfolio_dcore_pt", 1)]["interference_status"], "interference")
        self.assertEqual(got[("portfolio_pt_dcore", 2)]["success_seconds"], 290)
        self.assertEqual(got[("portfolio_dcore_pt", 2)]["success_seconds"], 140)
        self.assertEqual(got[("portfolio_pt_dcore", 3)]["status"], "TIMEOUT")
        self.assertTrue(all(r["virtual"] for r in got.values()))

    def test_median_tts_counts_unsolved_as_infinite(self):
        def trials(*times):
            return [dict(status="SUCCESS", success_seconds=x) if x else dict(status="TIMEOUT") for x in times]

        self.assertEqual(median_tts(trials(3, 5, None)), 5)
        self.assertEqual(median_tts(trials(3, None, None)), float("inf"))
        self.assertEqual(median_tts(trials(2, 4)), 3)
        self.assertIsNone(median_tts([]))
        self.assertEqual(format_tts(float("inf"), 300), "> 300")

    def test_gpu_classification_is_never_clean_without_evidence(self):
        ok = dict(alive=True, returncode=None)
        both = dict(gpu_samples=ok, gpu_apps=ok)
        self.assertEqual(classify_gpu(10, 10, {7}, {7}, both)[0], "clean")
        self.assertEqual(classify_gpu(10, 10, {7, 9}, {7}, both)[0], "interference")
        self.assertEqual(classify_gpu(10, 10, {8, 9}, {7}, both)[0], "interference")  # namespace, 2 PIDs
        self.assertEqual(classify_gpu(10, 10, {9}, {7}, both)[0], "unknown")  # one unmatched PID
        self.assertEqual(classify_gpu(10, 10, set(), {7}, both)[0], "unknown")  # process sampler empty
        self.assertEqual(classify_gpu(2, 10, {7}, {7}, both)[0], "unknown")  # low state coverage
        dead = dict(both, gpu_apps=dict(alive=False, returncode=6))
        self.assertEqual(classify_gpu(10, 10, {7}, {7}, dead)[0], "unknown")
        # No evidence is never clean, however short the window (expected < 2 samples).
        self.assertEqual(classify_gpu(0, 0.5, set(), {7}, both)[0], "unknown")
        self.assertEqual(classify_gpu(0, 1.5, set(), {7}, both)[0], "unknown")
        self.assertEqual(classify_gpu(1, 1.5, set(), {7}, both)[0], "unknown")  # solver never seen
        self.assertEqual(classify_gpu(1, 1.5, {7}, {7}, both)[0], "clean")

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, str(HERE / "benchmark.py"), "--suite", "smoke", "--seeds", "1", "--seconds", "1", *args],
            capture_output=True, text=True, timeout=60,
        )  # fmt: skip

    def distance_manifest(self, distance):
        # Two disjoint weight-2 words have actual distance 4.
        seed = self.root / "strong_seed.txt"
        write_binary(seed, [3, 12], 6)
        case = dict(
            id="strong_seed",
            suite="smoke",
            n=6,
            d=distance,
            w=2,
            initial=2,
            target=3,
            input=seed.name,
            sha256=sha256(seed),
        )
        manifest = json.loads((HERE / "manifest.json").read_text())
        manifest["cases"] = [case]
        path = self.root / "manifest.json"
        path.write_text(json.dumps(manifest))
        return path, dict(case, path=str(seed))

    def test_cli_accepts_seed_distance_above_declared_threshold(self):
        manifest, _ = self.distance_manifest(2)
        result = self.cli(
            "--manifest",
            str(manifest),
            "--methods",
            "echols",
            "--cpu-workers",
            "1",
            "--out",
            str(self.root / "dry"),
            "--dry-run",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        provenance = json.loads((self.root / "dry/provenance.json").read_text())
        self.assertEqual(provenance["cases"][0]["d"], 2)
        self.assertEqual(provenance["cases"][0]["actual_min_distance"], 4)

    def test_cli_rejects_seed_distance_below_declared_threshold(self):
        manifest, _ = self.distance_manifest(6)
        result = self.cli(
            "--manifest",
            str(manifest),
            "--methods",
            "echols",
            "--cpu-workers",
            "1",
            "--out",
            str(self.root / "dry"),
            "--dry-run",
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("min distance 4 < 6", result.stderr)
        self.assertFalse((self.root / "dry").exists())

    def test_echols_search_uses_declared_distance_instead_of_seed_distance(self):
        binary = ROOT / "bin/echols_seed"
        subprocess.run(["make", "bin/echols_seed"], cwd=ROOT, check=True, capture_output=True)
        _, case = self.distance_manifest(2)
        result = run_trial(case, "echols", 1, self.root / "trial", 2, 1, self.cpu, 32, "0", binary, binary)
        self.assertEqual(result["status"], "SUCCESS", result)
        words = read_positions(result["certificate"], 6, 2, 2)
        self.assertEqual(len(words), 3)
        self.assertEqual(check(words, 6, 2, 2), 2)
        self.assertIn("--distance", result["attempts"][0]["command"])

    def test_cli_rejects_legacy_echols_binary(self):
        legacy = self.fake("print('Usage: sbst --seed FILE')\n")
        result = self.cli(
            "--methods", "echols", "--echols-bin", str(legacy), "--out", str(self.root / "bad"), "--dry-run"
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("unsupported explicit-distance interface", result.stderr)
        self.assertFalse((self.root / "bad").exists())

    def test_cli_builds_selected_default_before_running(self):
        # A successful make query confirms both the default source and shared parser are dependencies.
        result = self.cli("--methods", "echols", "--out", str(self.root / "fresh"), "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        probe = subprocess.run(
            [str(ROOT / "bin/echols_seed"), "--capabilities"], capture_output=True, text=True, check=True
        )
        self.assertIn("explicit-distance-v1", probe.stdout)

    def test_merge_keeps_invalid_trials_in_denominator(self):
        base = dict(case="small", config="echols", monitor="clean")
        rows = merge.summarise(
            [
                dict(base, status="SUCCESS", tts_seconds=0.1),
                dict(base, status="INVALID", tts_seconds=None),
            ]
        )
        self.assertEqual(rows[0]["planned_runs"], 2)
        self.assertEqual(rows[0]["valid_runs"], 1)
        self.assertEqual(rows[0]["success_rate"], 0.5)
        self.assertIsNone(rows[0]["median_tts_seconds"])

    def test_merge_retains_pending_trials_in_same_configuration(self):
        self.write_run({(1, "echols"): "SUCCESS"}, [(1, "echols"), (2, "echols")])
        path = self.root / "provenance.json"
        provenance = json.loads(path.read_text())
        provenance["arguments"] = dict(cpu_workers=1, seconds=1, walks=32)
        provenance["hostname"] = "test-host"
        path.write_text(json.dumps(provenance))
        trials, problems, _, _ = merge.merge([self.root])
        self.assertTrue(problems)
        rows = merge.summarise(trials)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["planned_runs"], 2)
        self.assertEqual(rows[0]["success_rate"], 0.5)
        self.assertIsNone(rows[0]["median_tts_seconds"])

    def test_virtual_portfolio_keeps_failed_parent_seeds_in_denominator(self):
        self.write_run(
            {(1, "pt"): "SUCCESS", (1, "dcore"): "TIMEOUT", (2, "pt"): "ERROR", (2, "dcore"): "TIMEOUT"}
        )
        rows = {r["method"]: r for r in report(self.root)}
        for name in benchmark.PORTFOLIOS:
            self.assertEqual(rows[name]["planned"], 2)
            self.assertEqual(rows[name]["valid_runs"], 1)
            self.assertFalse(rows[name]["complete"])
            self.assertIsNone(rows[name]["par2_seconds"])

    def test_cli_rejects_repeated_cpus(self):
        cpu = self.cpu[0]
        result = self.cli("--methods", "echols", "--cpu-workers", "2", "--cpus", f"{cpu},{cpu}", "--dry-run")
        if len(os.sched_getaffinity(0)) < 2:
            self.skipTest("needs two allowed CPUs")
        self.assertEqual(result.returncode, 2)
        self.assertIn("no repeats", result.stderr)

    def test_default_cpus_prefer_distinct_physical_cores(self):
        cores = {0: {0, 1}, 1: {0, 1}, 2: {2, 3}, 3: {2, 3}, 4: {4, 5}, 5: {4, 5}}  # 3 cores x 2 SMT
        with mock.patch.object(monitor, "thread_siblings", side_effect=lambda c: cores[c]):
            self.assertEqual(spread_cpus(range(6), 2), [0, 2])
            self.assertEqual(spread_cpus(range(6), 3), [0, 2, 4])
            self.assertEqual(spread_cpus(range(6), 4), [0, 2, 4, 1])  # siblings only when needed
            self.assertEqual(spread_cpus([1, 2, 3], 2), [1, 2])

    def test_cli_rejects_sampling_faster_than_nvidia_smi(self):
        result = self.cli("--methods", "echols", "--monitor-interval", "0.01", "--dry-run")
        self.assertEqual(result.returncode, 2)
        self.assertIn("monitor-interval", result.stderr)

    def test_monitor_uses_actual_sampler_interval(self):
        self.assertEqual(TrialMonitor(self.root, self.cpu, gpu=None, interval=0.01).interval, 0.1)
        self.assertEqual(TrialMonitor(self.root, self.cpu, gpu=None, interval=2.0).interval, 2.0)

    def test_disabled_gpu_sampling_is_unknown_not_clean(self):
        monitor = TrialMonitor(self.root, self.cpu, gpu="0", interval=0)  # starts no nvidia-smi
        time.sleep(1.1)
        summary = monitor.stop([], 1)
        self.assertEqual(summary["gpu"]["status"], "unknown")
        status, interference, unknown = assess(summary, 1.0)  # CPU check cannot flag at 100%
        self.assertEqual((status, interference), ("unknown", []))
        self.assertIn("GPU sampling disabled (--monitor-interval 0)", unknown)

    def test_sibling_load_is_interference(self):
        base = dict(elapsed_seconds=5.0, foreign_cpu_fraction=0.0, sibling_cpus=[1])
        self.assertEqual(assess(dict(base, foreign_sibling_cpu_fraction=0.02), 0.10)[0], "clean")
        self.assertEqual(assess(dict(base, foreign_sibling_cpu_fraction=None), 0.10)[0], "clean")
        status, interference, _ = assess(dict(base, foreign_sibling_cpu_fraction=0.5), 0.10)
        self.assertEqual(status, "interference")
        self.assertIn("SMT siblings [1]", interference[0])

    def test_monitor_measures_free_siblings_of_assigned_cpus(self):
        cpu = self.cpu[0]
        siblings = sorted(thread_siblings(cpu) - {cpu})
        monitor = TrialMonitor(self.root, [cpu], gpu=None, sampler_cpus=[cpu])
        time.sleep(1.1)
        summary = monitor.stop([], 1)
        self.assertEqual(summary["sibling_cpus"], siblings)
        self.assertFalse(summary["harness_on_sibling_cpus"])
        if siblings:
            self.assertGreaterEqual(summary["foreign_sibling_cpu_fraction"], 0)
        else:
            self.assertIsNone(summary["foreign_sibling_cpu_fraction"])
        # A sibling that is also assigned is a solver core, not a sibling to watch.
        both = sorted(thread_siblings(cpu))
        self.assertEqual(TrialMonitor(self.root, both, gpu=None).sibling_cpus, [])

    def test_cli_refuses_unavailable_methods_unless_allowed(self):
        missing = ["--methods", "cpu_pt_dcore", "--ours-cpu-bin", str(self.root / "missing")]
        refused = self.cli(*missing, "--out", str(self.root / "refused"))
        self.assertEqual(refused.returncode, 2)
        self.assertIn("unavailable", refused.stderr)
        self.assertFalse((self.root / "refused").exists())
        allowed = self.cli(*missing, "--allow-unavailable", "--out", str(self.root / "allowed"))
        self.assertEqual(allowed.returncode, 0, allowed.stderr)
        self.assertIn("INCOMPLETE COMPARISON", (self.root / "allowed/REPORT.md").read_text())

    def test_cpu_method_uses_cpu_build_without_gpu(self):
        gpu = self.fake("raise SystemExit(3)\n")
        cpu = self.root / "simulated_cpu_solver"
        cpu.write_text(
            "#!/usr/bin/env python3\nimport json,os,sys\nfrom pathlib import Path\n"
            "Path('env.json').write_text(json.dumps(dict(argv=sys.argv,cuda=os.environ.get('CUDA_VISIBLE_DEVICES'),"
            "omp=os.environ.get('OMP_NUM_THREADS'))))\nprint('RESULT found=0 best=9')\nraise SystemExit(1)\n"
        )
        cpu.chmod(0o755)
        result = run_trial(
            self.case, "cpu_pt_dcore", 1, self.root / "cpu_trial", 2, 1, self.cpu, 2048, "0", gpu, gpu,
            ours_cpu=cpu, cpu_walks=64,
        )  # fmt: skip
        self.assertEqual(result["status"], "NOT_FOUND")
        self.assertEqual((result["device"], result["cpu_workers"], result["walks"]), ("cpu", 1, 64))
        seen = json.loads((self.root / "cpu_trial/env.json").read_text())
        self.assertEqual((seen["cuda"], seen["omp"]), ("", "1"))
        self.assertEqual(seen["argv"][seen["argv"].index("-threads") + 1], "1")  # one per assigned core
        self.assertEqual(seen["argv"][seen["argv"].index("-walks") + 1], "64")
        self.assertEqual(seen["argv"][seen["argv"].index("-time") + 1], "2")  # the full budget

    def test_parse_cwsa_log(self):
        log = (
            "  t=40000  best cost=3  2.0s  4.1e+08 moves/s\n"
            "gpu: FOUND, 2048 walks x 120000 moves, 5.01s, 4.9e+08 moves/s\n"
            "RESULT found=1 best=0 bestEver=0 moves=120000 secs=5.01 (completed by difference core)\n"
        )
        info = parse_cwsa_log(log)
        self.assertEqual(info["moves_per_second"], 4.9e8)
        self.assertEqual((info["moves"], info["best_ever"], info["completed_by_core"]), (120000, 0, True))
        killed = parse_cwsa_log("  t=40000  best cost=3  2.0s  4.1e+08 moves/s\n")
        self.assertEqual((killed["moves_per_second"], killed["moves"]), (4.1e8, None))

    def test_report_separates_interference_unknown_and_throughput(self):
        base = dict(
            case="small", suite="test", method="pt", seconds=1, status="TIMEOUT", success_seconds=None,
            interference_status="clean", interference=[], monitor_unknown=[],
        )  # fmt: skip
        records = [
            dict(base, seed=s, moves_per_second=r) for s, r in [(1, 100.0), (2, 100.0), (3, 100.0), (4, 50.0)]
        ]
        records.append(
            dict(
                base,
                seed=5,
                interference_status="interference",
                interference=["foreign GPU process(es) [42]"],
            )
        )
        records.append(dict(base, seed=6, interference_status="unknown", monitor_unknown=["no samples"]))
        legacy = {k: v for k, v in base.items() if k not in ("interference_status", "interference")}
        records.append(dict(legacy, seed=7))  # record from before monitoring existed
        (self.root / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))
        row = report(self.root)[0]
        self.assertEqual(
            (row["valid_runs"], row["interference"], row["unknown"], row["throughput_outliers"]), (7, 1, 2, 1)
        )
        text = (self.root / "REPORT.md").read_text()
        self.assertIn("Trials to review", text)
        self.assertIn("throughput outlier (info)", text)
        self.assertNotIn("INCOMPLETE", text)

    def write_run(self, outcomes, plan=None):
        """outcomes: {(seed, method): status}; plan: list of (seed, method), default = outcomes."""
        records = [
            dict(case="small", suite="test", method=m, seed=s, seconds=1, status=st,
                 success_seconds=0.1 if st == "SUCCESS" else None)
            for (s, m), st in outcomes.items()
        ]  # fmt: skip
        (self.root / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))
        plan = [dict(case="small", seed=s, method=m) for s, m in (plan or outcomes)]
        provenance = dict(cases=[self.case], plan=plan)
        (self.root / "provenance.json").write_text(json.dumps(provenance))
        report(self.root)
        return (self.root / "REPORT.md").read_text()

    def test_report_requires_same_valid_seeds_not_just_counts(self):
        # Equal valid counts (1 each) but on different seeds: not a paired comparison.
        text = self.write_run(
            {(1, "pt"): "SUCCESS", (2, "pt"): "ERROR", (1, "echols"): "ERROR", (2, "echols"): "SUCCESS"}
        )
        self.assertIn("INCOMPLETE COMPARISON", text)
        self.assertIn("0/2 seeds valid for every method", text)
        self.assertIn("pt valid on seeds [1]", text)

    def test_report_marks_pending_trials_incomplete(self):
        plan = [(1, "pt"), (1, "echols"), (2, "pt"), (2, "echols")]
        text = self.write_run({(1, "pt"): "SUCCESS", (1, "echols"): "TIMEOUT"}, plan)
        self.assertIn("INCOMPLETE COMPARISON", text)
        self.assertIn("2 planned trial(s) have no result yet", text)

    def test_report_complete_when_fully_paired(self):
        text = self.write_run(
            {(1, "pt"): "SUCCESS", (2, "pt"): "TIMEOUT", (1, "echols"): "NOT_FOUND", (2, "echols"): "SUCCESS"}
        )
        self.assertNotIn("INCOMPLETE", text)

    def test_query_never_blocks_on_hung_command(self):
        start = time.monotonic()
        self.assertIsNone(query(["sleep", "30"], timeout=0.2))
        self.assertLess(time.monotonic() - start, 3)

    def test_frozen_inputs_and_problem_parameters(self):
        manifest = json.loads((HERE / "manifest.json").read_text())
        suites = collections.Counter(case["suite"] for case in manifest["cases"])
        self.assertEqual(
            suites, dict(smoke=1, recovery=6, known=8, frontier=8, setA=28, pilot=4)
        )  # proposal sec. 5: Set A has 28 entries
        for case in manifest["cases"]:
            if case["suite"] in ("setA", "pilot"):  # L+1 is feasible: our certificate is still there
                self.assertEqual(sha256(ROOT / case["witness"]), case["witness_sha256"])
            path = HERE / case["input"]
            self.assertEqual(sha256(path), case["sha256"])
            self.assertEqual(
                check(read_binary(path, case["n"]), case["n"], case["d"], case["w"], case["initial"]),
                case["d"],
            )
            self.assertEqual(case["target"], case["initial"] + 1)


class MergeTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.case = dict(id="c", suite="known", n=6, d=4, w=3, target=4, sha256="x")

    def run_dir(self, name, results, workers=8, seconds=30, host="gpu-box", case=None, **metadata):
        """A fake benchmark.py --out directory; results is [(method, seed, success seconds or None)]."""
        run = self.root / name
        run.mkdir()
        case = case or self.case
        records = [
            dict(
                case=case["id"], suite=case["suite"], seed=seed, method=method, seconds=seconds,
                status="SUCCESS" if tts is not None else "TIMEOUT", success_seconds=tts,
                walks=None if method == "echols" else 2048, interference_status="clean",
            )
            for method, seed, tts in results
        ]  # fmt: skip
        plan = [dict(case=r["case"], seed=r["seed"], method=r["method"]) for r in records]
        provenance = dict(
            arguments=dict(
                seconds=seconds,
                cpu_workers=workers,
                walks=2048,
                ours_bin="/checkout/bin/cwsa",
                echols_bin="/checkout/bin/echols_seed",
            ),
            cases=[case],
            plan=plan,
            hostname=host,
            cpu_model="Sample CPU",
            gpu_info=f"Sample GPU, GPU-{name}, 1.0",
            hashes={"bin/cwsa": "a" * 64, "bin/echols_seed": "e" * 64},
        )
        provenance.update(metadata)
        (run / "provenance.json").write_text(json.dumps(provenance))
        (run / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))
        return run

    def test_merges_runs_from_two_machines(self):
        gpu = self.run_dir(
            "gpu", [("echols", 1, None), ("echols", 2, 20), ("pt_dcore", 1, 2), ("pt_dcore", 2, 5)]
        )
        cpu = self.run_dir("cpu", [("echols", 1, None), ("echols", 2, None)], workers=4, host="ws3")
        trials, problems, sources, budget = merge.merge([gpu, cpu])
        self.assertEqual((problems, budget, len(sources)), ([], 30, 2))
        rows = {r["config"]: r for r in merge.summarise(trials)}
        self.assertEqual(rows["pt_dcore N=8 walks=2048 @gpu-box"]["median_tts_seconds"], 3.5)
        self.assertEqual(rows["echols N=8 @gpu-box"]["median_tts_seconds"], float("inf"))
        self.assertEqual(rows["echols N=4 @ws3"]["successes"], 0)
        merge.write(self.root / "out", trials, problems, sources, budget)
        text = (self.root / "out/MERGED.md").read_text()
        self.assertNotIn("INCOMPLETE", text)
        self.assertIn("system-level", text)
        self.assertIn("| pt_dcore N=8 walks=2048 @gpu-box | 2 | 50% | 100% | 100% | 100% |", text)

    def test_unpaired_configurations_are_incomplete(self):
        a = self.run_dir("a", [("pt_dcore", 1, 2), ("pt_dcore", 2, 5)])
        b = self.run_dir("b", [("echols", 1, None)], workers=4)
        problems = merge.merge([a, b])[1]
        self.assertEqual(len(problems), 1)
        self.assertIn("echols N=4", problems[0])
        self.assertIn("c seed 2", problems[0])

    def test_merges_same_configuration_across_disjoint_trials(self):
        a = self.run_dir("a", [("pt_dcore", 1, 2)])
        b = self.run_dir("b", [("pt_dcore", 1, None)], case=dict(self.case, id="another"))
        c = self.run_dir("c", [("pt_dcore", 2, 4)])
        trials, problems, _, _ = merge.merge([a, b, c])
        self.assertEqual(problems, [])
        self.assertEqual(len({trial["config"] for trial in trials}), 1)
        rows = {row["case"]: row for row in merge.summarise(trials)}
        self.assertEqual(rows["c"]["median_tts_seconds"], 3)
        self.assertEqual(rows["another"]["planned_runs"], 1)

    def test_refuses_same_configuration_with_incompatible_provenance(self):
        original = self.run_dir("original", [("pt_dcore", 1, 2)])
        changes = [
            ("solver SHA-256", dict(hashes={"bin/cwsa": "b" * 64})),
            ("solver SHA-256", dict(hashes={})),
            ("CPU model", dict(cpu_model="Other CPU")),
            ("GPU model", dict(gpu_info="Other GPU, GPU-b, 1.0")),
            ("GPU driver", dict(gpu_info="Sample GPU, GPU-b, 2.0")),
        ]
        for i, (field, metadata) in enumerate(changes):
            with self.subTest(field=field, metadata=metadata):
                other = self.run_dir(f"other-{i}", [("pt_dcore", 2, 4)], **metadata)
                with self.assertRaisesRegex(ValueError, f"incompatible {field}"):
                    merge.merge([original, other])

    def test_global_plan_counts_an_entire_missing_job(self):
        results = [("pt", 1, 2), ("dcore", 1, None), ("echols", 1, None)]
        a = self.run_dir("a", results)
        b = self.run_dir("b", results, case=dict(self.case, id="another"))
        plan_path = self.root / "global.json"
        plan = json.loads((a / "provenance.json").read_text())
        other = json.loads((b / "provenance.json").read_text())
        plan["cases"] += other["cases"]
        plan["plan"] += other["plan"]
        plan_path.write_text(json.dumps(plan))

        trials, problems, sources, budget = merge.merge([a], plan_path)
        pending = [row for row in trials if row["status"] == "PENDING"]
        self.assertEqual({row["case"] for row in pending}, {"another"})
        self.assertEqual({row["method"] for row in pending}, {"pt", "dcore", "echols", *benchmark.PORTFOLIOS})
        self.assertIn("global plan has 3 pending trial(s)", problems)
        merge.write(self.root / "out", trials, problems, sources, budget, plan_path)
        self.assertIn("INCOMPLETE COMPARISON", (self.root / "out/MERGED.md").read_text())

        trials, problems, _, _ = merge.merge([a, b], plan_path)
        self.assertEqual((len(trials), problems), (10, []))

    def test_global_plan_rejects_unplanned_trials_and_wrong_inputs(self):
        path = self.run_dir("plan", [("pt", 1, 2)]) / "provenance.json"
        outside = self.run_dir("outside", [("pt", 2, 2)])
        with self.assertRaisesRegex(ValueError, "outside the global plan"):
            merge.merge([outside], path)
        wrong_input = self.run_dir("wrong-input", [("pt", 1, 2)], case=dict(self.case, sha256="y"))
        with self.assertRaisesRegex(ValueError, "different input or target"):
            merge.merge([wrong_input], path)
        wrong_workers = self.run_dir("wrong-workers", [("pt", 1, 2)], workers=4)
        with self.assertRaisesRegex(ValueError, "settings that differ"):
            merge.merge([wrong_workers], path)

    def test_refuses_runs_that_cannot_be_compared(self):
        a = self.run_dir("a", [("pt_dcore", 1, 2)])
        with self.assertRaisesRegex(ValueError, "different budgets"):
            merge.merge([a, self.run_dir("b", [("echols", 1, None)], seconds=60)])
        with self.assertRaisesRegex(ValueError, "different input"):
            merge.merge([a, self.run_dir("c", [("echols", 1, None)], case=dict(self.case, sha256="y"))])
        with self.assertRaisesRegex(ValueError, "duplicate trial.*case 'c', seed 1"):
            merge.merge([a, self.run_dir("d", [("pt_dcore", 1, 3)])])


if __name__ == "__main__":
    unittest.main()
