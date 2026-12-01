"""Snapshot tamper/nonoverwrite guards, using invented source files only."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/part1_snapshot.py'
spec = importlib.util.spec_from_file_location('part1_snapshot', SCRIPT)
snapshot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(snapshot)


class SnapshotTests(unittest.TestCase):
    def make(self, root):
        root = Path(root)
        (root / 'precision_benchmark').mkdir()
        (root / 'scripts').mkdir()
        (root / 'precision_benchmark/study.py').write_bytes(b'# invented fixture\n')
        (root / 'scripts/run_part1.sbatch').write_bytes(b'# invented fixture\n')
        return root

    def test_roundtrip_and_changed_source_or_unexpected_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make(directory)
            receipt = snapshot.record(root, 'a' * 40)
            self.assertEqual(snapshot.check(root), receipt)
            source = root / 'precision_benchmark/study.py'
            original = source.read_bytes()
            source.write_bytes(original + b'# changed\n')
            with self.assertRaisesRegex(ValueError, 'changed'):
                snapshot.check(root)
            source.write_bytes(original)
            (root / 'unexpected.py').write_bytes(b'# added\n')
            with self.assertRaisesRegex(ValueError, 'changed'):
                snapshot.check(root)

    def test_record_never_overwrites_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make(directory)
            snapshot.record(root, 'a' * 40)
            before = (root / 'snapshot.json').read_bytes()
            with self.assertRaises(FileExistsError):
                snapshot.record(root, 'b' * 40)
            self.assertEqual((root / 'snapshot.json').read_bytes(), before)

    def test_checkout_and_bytecode_are_not_clean_export(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make(directory)
            (root / '.git').mkdir()
            with self.assertRaisesRegex(ValueError, 'exported'):
                snapshot.record(root, 'a' * 40)
            (root / '.git').rmdir()
            (root / 'artifact.pyc').write_bytes(b'invented bytecode marker')
            with self.assertRaisesRegex(ValueError, 'bytecode'):
                snapshot.record(root, 'a' * 40)
            self.assertFalse((root / 'snapshot.json').exists())

    def test_incomplete_or_unidentified_export_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'Incomplete'):
                snapshot.record(directory, 'a' * 40)
            root = self.make(directory)
            with self.assertRaisesRegex(ValueError, 'actual exported commit'):
                snapshot.record(root, 'HEAD')
            self.assertFalse((root / 'snapshot.json').exists())


if __name__ == '__main__':
    unittest.main()
