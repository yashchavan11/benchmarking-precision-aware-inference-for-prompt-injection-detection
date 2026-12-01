import hashlib
import tempfile
import unittest
from pathlib import Path

from precision_benchmark import study_source


class StudySourceTests(unittest.TestCase):
    def test_portable_identity_tracks_code_and_exact_identity_tracks_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "module.py"
            original = b"# shared source\nvalue = 1\n"
            path.write_bytes(original)
            expected = {path.name: hashlib.sha256(original).hexdigest()}
            self.assertEqual(study_source.sources(root), expected)
            self.assertEqual(study_source.raw_sources(root), expected)
            path.write_bytes(original.replace(b"\n", b"\r\n"))
            self.assertEqual(study_source.sources(root), expected)
            self.assertNotEqual(study_source.raw_sources(root), expected)
            study_source.check_raw_sources(expected, root)
            crlf_inventory = study_source.raw_sources(root)
            path.write_bytes(original)
            study_source.check_raw_sources(crlf_inventory, root)
            path.write_bytes(original.replace(b"1", b"2"))
            self.assertNotEqual(study_source.sources(root), expected)
            with self.assertRaisesRegex(ValueError, "Executed source differs"):
                study_source.check_raw_sources(crlf_inventory, root)
