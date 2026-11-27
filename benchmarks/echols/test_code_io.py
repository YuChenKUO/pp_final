"""Regression checks for the seed reader shared by CPU and CUDA builds."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from common import ROOT


class CodeIOTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        source = cls.root / "reader.cpp"
        source.write_text("""#include "code_io.h"
#include <iostream>
int main(int argc, char** argv) {
    try {
        auto code = readCodeFile(argv[1], 6, 2, 2);
        std::cout << code.size();
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what();
        return 2;
    }
}
""")
        cls.binary = cls.root / "reader"
        subprocess.run(
            [
                "g++",
                "-std=c++17",
                "-O1",
                "-fsanitize=undefined",
                "-I",
                str(ROOT / "src"),
                str(source),
                "-o",
                str(cls.binary),
            ],
            check=True,
            capture_output=True,
        )

    def parse(self, text):
        path = self.root / "seed.txt"
        path.write_text(text)
        return subprocess.run([str(self.binary), str(path)], capture_output=True, text=True)

    def test_accepts_binary_hex_packed_and_stronger_header(self):
        for text in (
            "110000\n001100\n",
            "$BASE=16\n03\n0c\n",
            "$BASE=16\n$N=6\n03 0c\n",
            "# n=6 d=4 w=2 M=2\n0 1\n2 3\n",
        ):
            with self.subTest(text=text):
                result = self.parse(text)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, "2")

    def test_rejects_malformed_seed_without_undefined_shifts(self):
        cases = [
            "1100000\n0011000\n",
            "11000x\n001100\n",
            "# n=6 d=2 w=2 M=2\n0 -1\n2 3\n",
            "# n=6 d=2 w=2 M=2\n0 64\n2 3\n",
            "# n=6 d=2 w=2 M=2\n0 0 1\n2 3\n",
            "# n=7 d=2 w=2 M=2\n0 1\n2 3\n",
            "# n=6 d=2 w=2 M=3\n0 1\n2 3\n",
            "$BASE=16\n$N=7\n03 0c\n",
            "$BASE=16\n$N=6\n030\n",
            "$BASE=16\n03garbage\n0c\n",
            "110000\n110000\n",
            "",
        ]
        for text in cases:
            with self.subTest(text=text):
                result = self.parse(text)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertNotIn("runtime error:", result.stderr)


class ExportTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for folder in ("scripts", "src", "results/found", "results/submit"):
            (self.root / folder).mkdir(parents=True, exist_ok=True)
        for name in ("scripts/export_submit.sh", "src/verify.py"):
            (self.root / name).write_bytes((ROOT / name).read_bytes())

    def export(self):
        return subprocess.run(
            ["bash", str(self.root / "scripts/export_submit.sh")], capture_output=True, text=True
        )

    def test_failed_verification_preserves_existing_submission(self):
        old = self.root / "results/submit/a6.2.2.2"
        old.write_text("existing certificate\n")
        (self.root / "results/found/a6.2.2.3").write_text("# n=6 d=2 w=2 M=3\n0 0 1\n2 3\n4 5\n")
        result = self.export()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(old.read_text(), "existing certificate\n")
        self.assertFalse((old.parent / "a6.2.2.3").exists())
        self.assertFalse(list(old.parent.glob(".export-*")))

    def test_largest_numeric_version_replaces_old_submission(self):
        import itertools

        pairs = list(itertools.combinations(range(6), 2))
        for size in (9, 10):
            (self.root / f"results/found/a6.2.2.{size}").write_text(
                f"# n=6 d=2 w=2 M={size}\n" + "".join(f"{a} {b}\n" for a, b in pairs[:size])
            )
        old = self.root / "results/submit/a6.2.2.2"
        old.write_text("previous\n")
        result = self.export()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(old.exists())
        self.assertEqual(len((old.parent / "a6.2.2.10").read_text().splitlines()), 10)
        self.assertFalse((old.parent / "a6.2.2.9").exists())


if __name__ == "__main__":
    unittest.main()
