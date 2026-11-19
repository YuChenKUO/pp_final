#!/usr/bin/env python3
"""Harness regression tests; simulated solver tests never enter benchmark results."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from benchmark import report, run_trial
from common import ROOT, check, read_binary, sha256, write_binary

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
        if stat.exists():
            self.assertIn(stat.read_text().split(") ")[1].split()[0], ("Z", "X"))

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
