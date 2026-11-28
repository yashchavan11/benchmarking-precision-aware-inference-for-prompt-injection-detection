import copy
import hashlib
import unittest
from precision_benchmark.uncertainty import paired_intervals, percentile
from precision_benchmark.evaluation import metrics


def fixture():
    labels = [0, 0, 0, 1, 1, 1]
    groups = ['a', 'a', 'b', 'c', 'd', 'd']
    examples = {str(i): dict(label=y, raw_text_sha256=hashlib.sha256(g.encode()).hexdigest())
                for i, (y, g) in enumerate(zip(labels, groups))}
    predictions = {'fp32': dict(zip(examples, [.8, .8, .2, .2, .8, .8])),
                   'fp16': dict(zip(examples, [.8, .8, .2, .2, .8, .8])),
                   'int8': dict(zip(examples, [.2, .2, .2, .8, .8, .8]))}
    return examples, predictions


class UncertaintyTests(unittest.TestCase):
    def test_paired_groups_and_point_estimates(self):
        examples, predictions = fixture()
        r = paired_intervals(examples, predictions, .5, replicates=100)
        self.assertEqual(r['groups_per_class'], [2, 2])
        for m, interval in r['paired_vs_fp32']['fp16'].items():
            self.assertEqual((interval['lower_pp'], interval['upper_pp']), (0, 0))
        self.assertEqual(r, paired_intervals(examples, predictions, .5, replicates=100))
        labels = [x['label'] for x in examples.values()]
        ref = metrics(labels, list(predictions['fp32'].values()), .5)
        low = metrics(labels, list(predictions['int8'].values()), .5)
        for m, interval in r['paired_vs_fp32']['int8'].items():
            self.assertAlmostEqual(interval['estimate_pp'], 100 * (low[m] - ref[m]))
            self.assertEqual(interval['valid_replicates'], 100)
        # Two groups per stratum, not independent sampling of six rows.
        self.assertEqual(r['paired_vs_fp32']['int8']['accuracy']['lower_pp'], 0)
        self.assertEqual(r['paired_vs_fp32']['int8']['accuracy']['upper_pp'], 100)

    def test_conflicting_or_missing_groups_fail(self):
        examples, predictions = fixture()
        examples['3']['raw_text_sha256'] = examples['0']['raw_text_sha256']
        with self.assertRaisesRegex(ValueError, 'Conflicting'):
            paired_intervals(examples, predictions, .5)
        examples['3'].pop('raw_text_sha256')
        with self.assertRaises(ValueError):
            paired_intervals(examples, predictions, .5)

    def test_missing_prediction_and_small_support(self):
        examples, predictions = fixture()
        bad = copy.deepcopy(predictions)
        del bad['int8']['0']
        with self.assertRaisesRegex(ValueError, 'coverage'):
            paired_intervals(examples, bad, .5)
        examples['2']['raw_text_sha256'] = examples['0']['raw_text_sha256']
        with self.assertRaisesRegex(ValueError, 'two independent'):
            paired_intervals(examples, predictions, .5)

    def test_percentile_interpolation(self):
        self.assertEqual(percentile([10, 0, 20], .25), 5)
