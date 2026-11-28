import itertools
import tempfile
import unittest
from pathlib import Path
from precision_benchmark import threshold
from precision_benchmark.evaluation import metrics
from precision_benchmark.pilot_inference import write_json, file_hash


class ThresholdTests(unittest.TestCase):
    def test_sweep_matches_exhaustive_reference(self):
        for labels in itertools.product((0, 1), repeat=4):
            if len(set(labels)) != 2:
                continue
            for scores in itertools.product((0, .5, 1), repeat=4):
                result = threshold.select(labels, scores)
                rows = [(metrics(labels, scores, t), t) for t in sorted(set(scores) | {0, 1})]
                best, t = max(rows, key=lambda row: (row[0]['macro_f1'], -row[0]['fpr'], row[1]))
                self.assertEqual(result['threshold'], t)
                self.assertAlmostEqual(result['selected']['macro_f1'], best['macro_f1'])

    def test_ties_and_threshold_equality(self):
        r = threshold.select([0, 1], [.2, .8])
        self.assertEqual(r['threshold'], .8)
        self.assertEqual(r['selected']['tp'], 1)
        self.assertEqual(threshold.select([0, 1], [.5, .5])['threshold'], 1)

    def test_invalid_vectors(self):
        for labels, scores in [([], []), ([1], [.4]), ([0, 1], [.5]), ([False, 1], [.2, .5]), ([0, 1], [float('nan'), .5])]:
            with self.assertRaises(ValueError):
                threshold.select(labels, scores)

    def test_reject_wrong_role_before_prediction_read(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'run.json'
            for role, precision in [('test_a', 'fp32'), ('eligible_training', 'fp32'), ('eligible_validation', 'int8')]:
                write_json(path, dict(data_role=role, precision=precision, status='complete'))
                with self.assertRaisesRegex(ValueError, 'FP32 validation'):
                    threshold.from_run(path, file_hash(path))
