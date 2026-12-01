import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import stage_part1_evidence as staging


class StageEvidenceTests(unittest.TestCase):
    def test_relocated_pilot_preserves_hashes_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory) / "replay"
            manifest = staging.stage("pilot", workspace)
            bundle = json.loads(manifest.read_bytes())
            for reference in [bundle["examples"], *bundle["runs"]]:
                data = (manifest.parent / reference["path"]).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), reference["sha256"])
            with self.assertRaises(FileExistsError):
                staging.stage("pilot", workspace)

    def test_bad_archive_never_publishes_a_partial_evidence_tree(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            packet = root / "part1-20261130"
            packet.mkdir()
            receipt = {"path": "validation-evidence.tgz", "bytes": 5, "sha256": "0" * 64}
            (packet / "validation.json").write_text(json.dumps({"archive": receipt}))
            (packet / receipt["path"]).write_bytes(b"wrong")
            workspace = root / "replay"
            with patch.object(staging, "EVIDENCE", root):
                with self.assertRaisesRegex(ValueError, "differs from its receipt"):
                    staging.stage("test-a", workspace)
            self.assertEqual(list(workspace.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
