"""Exercise the offline verifier against copies of the published V-053 evidence."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


EVIDENCE = Path(__file__).resolve().parents[1] / "docs" / "evidence"
SCRIPT = "part1-resource-recheck-20261201.py"
ARCHIVE = Path("part1-20261130/profiling-evidence.tgz")


class ResourceRecheckTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        evidence = Path(directory.name) / "docs" / "evidence"
        (evidence / ARCHIVE).parent.mkdir(parents=True)
        self.script = evidence / SCRIPT
        self.receipt = self.script.with_suffix(".json")
        self.output = Path(directory.name) / "recheck.json"
        for path in (Path(SCRIPT), Path(self.receipt.name), ARCHIVE):
            shutil.copyfile(EVIDENCE / path, evidence / path)

    def verify(self, *args):
        return subprocess.run([sys.executable, "-I", str(self.script), *map(str, args)],
                              capture_output=True, text=True)

    def test_read_only_default_and_fresh_output(self):
        original = self.receipt.read_bytes()
        mtime = self.receipt.stat().st_mtime_ns
        run = self.verify()
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("81 checks passed", run.stdout)
        self.assertEqual(self.receipt.stat().st_mtime_ns, mtime)

        run = self.verify("--output", self.output)
        self.assertEqual(run.returncode, 0, run.stderr)
        fresh = self.output.read_bytes()
        expected, actual = json.loads(original), json.loads(fresh)
        del expected["generated_utc"], actual["generated_utc"]
        self.assertEqual(expected, actual)
        for target in (self.receipt, self.output):
            with self.subTest(target=target.name):
                self.assertNotEqual(self.verify("--output", target).returncode, 0)
        self.assertEqual(self.receipt.read_bytes(), original)
        self.assertEqual(self.output.read_bytes(), fresh)

    def test_changed_retained_result_prevents_output(self):
        record = json.loads(self.receipt.read_bytes())
        record["treatments"]["fp32"]["end_to_end_median_ms"] += 1
        tampered = json.dumps(record).encode("utf-8")
        self.receipt.write_bytes(tampered)
        run = self.verify("--output", self.output)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("Recomputed evidence differs", run.stderr)
        self.assertEqual(self.receipt.read_bytes(), tampered)
        self.assertFalse(self.output.exists())
