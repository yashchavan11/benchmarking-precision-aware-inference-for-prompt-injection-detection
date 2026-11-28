import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from precision_benchmark import study
from precision_benchmark.pilot_inference import file_hash, write_json


class StudyTests(unittest.TestCase):
    def test_plan_roundtrip_and_code_binding(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'plan'
            original = study.prepare_plan(path, 'synthetic approval for test only')
            path /= 'plan.json'
            self.assertEqual(study.load_plan(path, file_hash(path)), original)
            with patch.object(study, 'sources', return_value={}):
                with self.assertRaisesRegex(ValueError, 'code changed'):
                    study.load_plan(path, file_hash(path))
            original['profiling']['batch_size'] = 2
            write_json(path, original)
            with self.assertRaises(ValueError):
                study.load_plan(path, file_hash(path))

    def test_test_b_denied_before_any_read(self):
        with patch.object(Path, 'read_bytes', side_effect=AssertionError('read')):
            with self.assertRaisesRegex(ValueError, 'no source opened'):
                study.load_population('test_b', None, None, None, None, None)

    def test_test_a_needs_freeze_before_source_read(self):
        with tempfile.TemporaryDirectory() as d:
            study.prepare_plan(d+'/p', 'synthetic approval')
            path = Path(d)/'p/plan.json'
            with self.assertRaisesRegex(ValueError, 'freeze required'):
                study.load_population('test_a', path, file_hash(path), 'missing', 'missing', 'missing')

    def test_plan_preserves_output(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(FileExistsError):
                study.prepare_plan(d, 'synthetic')
