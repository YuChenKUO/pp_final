#!/usr/bin/env python3
"""Harness regression tests; simulated solver tests never enter benchmark results."""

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
import monitor
from benchmark import report, run_trial, terminate
from common import ROOT, check, read_binary, sha256, write_binary
from monitor import TrialMonitor, assess, classify_gpu, parse_cwsa_log, query, spread_cpus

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

    def test_report_excludes_infrastructure_failures(self):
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
        self.assertAlmostEqual(summary["par2_seconds"], 1.05)

    def test_real_upstream(self):
        binary = ROOT / "third_party/cwc-seeded-tabu-search/bin/sbst"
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

    def test_best_ever_only_kept_for_plain_tabu(self):
        source = (
            "import sys\nprint('gpu: not found, 32 walks x 10 moves, 0.10s, 3.2e+03 moves/s')\n"
            "print('RESULT found=0 best=4 bestEver=4 moves=10 secs=0.10')\nraise SystemExit(1)\n"
        )
        result = self.run_fake(self.fake(source))
        self.assertEqual(result["status"], "NOT_FOUND")
        self.assertEqual((result["best_ever"], result["final_best_cost"]), (None, 4))
        tabu = run_trial(
            self.case, "gpu_tabu", 1, self.root / "tabu", 1, 1, self.cpu, 32, "0", self.fake(source), self.fake(source)
        )  # fmt: skip
        self.assertEqual(tabu["best_ever"], 4)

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
        self.assertEqual(seen["argv"][seen["argv"].index("-walks") + 1], "64")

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
        self.assertEqual(len(manifest["cases"]), 23)
        for case in manifest["cases"]:
            path = HERE / case["input"]
            self.assertEqual(sha256(path), case["sha256"])
            self.assertEqual(
                check(read_binary(path, case["n"]), case["n"], case["d"], case["w"], case["initial"]),
                case["d"],
            )
            self.assertEqual(case["target"], case["initial"] + 1)


if __name__ == "__main__":
    unittest.main()
