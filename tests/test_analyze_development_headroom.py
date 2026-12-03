"""Known-answer checks for the P2-A pair analysis and the operating-point helpers."""
import math
import unittest

from scripts import analyze_development_headroom as headroom
from scripts import analyze_operating_point as operating


def treatment(precision, margins):
    return dict(precision=precision, margins=list(margins))


class PairAnalysisTests(unittest.TestCase):
    def setUp(self):
        # Threshold at logit 0. Eight rows: labels, low and high margins chosen by hand.
        self.labels = [1, 1, 0, 0, 1, 0, 1, 0]
        self.tokens = [10, 200, 600, 10, 10, 10, 10, 10]
        low = [0.2, -0.1, 0.1, -3.0, -2.0, 2.0, 3.0, -0.05]
        high = [0.3, 0.1, -0.1, -3.0, -2.0, 2.0, 3.0, 0.05]
        # rows: 0 both right; 1 low wrong/high right; 2 low wrong/high right; 3 both right;
        #       4 both wrong; 5 both wrong; 6 both right; 7 low right/high wrong.
        self.low, self.high = treatment("int8", low), treatment("fp32", high)
        self.low_pred = [int(m >= 0) for m in low]
        self.high_pred = [int(m >= 0) for m in high]

    def analyse(self):
        return headroom.pair_analysis(self.labels, self.tokens, self.low, self.high, self.low_pred, self.high_pred, 0.0)

    def test_benefit_counts_and_oracle(self):
        result = self.analyse()
        self.assertEqual((result["both_right"], result["both_wrong"], result["recoverable_low_wrong_high_right"],
                          result["harmful_low_right_high_wrong"], result["disagreements"]), (3, 2, 2, 1, 3))
        self.assertEqual(result["always_low"]["accuracy"], 4 / 8)
        self.assertEqual(result["always_high"]["accuracy"], 5 / 8)
        self.assertEqual(result["oracle"]["accuracy"], 6 / 8)
        self.assertEqual(result["net_accuracy_change_if_always_escalated_pp"], 12.5)
        self.assertEqual(result["by_token_band"]["129-512"]["recoverable"], 1)
        self.assertEqual(result["by_token_band"]["513-1024"]["recoverable"], 1)
        self.assertEqual(result["by_label"]["0"]["harmful"], 1)

    def test_confidence_routing_takes_the_closest_margins_first(self):
        result = self.analyse()
        half = next(step for step in result["confidence_routing"] if step["routed"] == 4)
        # Closest low margins to zero: rows 7 (0.05), 1 (0.1), 2 (0.1), 0 (0.2).
        self.assertEqual((half["helpful"], half["harmful"], half["disagreements_captured"]), (2, 1, 3))
        self.assertEqual(half["accuracy"], 5 / 8)
        self.assertEqual(half["agreement_with_always_high"], 1.0)
        self.assertEqual(half["share_of_disagreements_captured"], 1.0)

    def test_break_even_is_negative_when_the_low_stage_is_slower(self):
        result = self.analyse()
        cost = result["cost_break_even"]
        self.assertEqual((cost["low_ms"], cost["high_ms"]), (107.75, 29.21))
        self.assertLess(cost["maximum_route_rate_for_any_saving"], 0)
        self.assertTrue(math.isclose(cost["cascade_ms_at_route_rates"]["0.1"], 107.75 + 0.1 * 29.21))
        swapped = headroom.pair_analysis(self.labels, self.tokens, treatment("fp16", self.low["margins"]),
                                         treatment("fp32", self.high["margins"]), self.low_pred, self.high_pred, 0.0)
        self.assertLess(swapped["cost_break_even"]["maximum_route_rate_for_any_saving"], 0)

    def test_inconsistent_predictions_are_rejected(self):
        # Routed accuracy bookkeeping must stay consistent with the supplied predictions.
        quality = headroom.quality([1, 0, 1, 0], [1, 0, 0, 1])
        self.assertEqual((quality["tp"], quality["tn"], quality["fn"], quality["fp"]), (1, 1, 1, 1))
        self.assertEqual(quality["macro_f1"], 0.5)


class OperatingPointHelperTests(unittest.TestCase):
    def test_threshold_for_positive_count_and_curve(self):
        scores = [0.9, 0.8, 0.4, 0.3, 0.1]
        labels = [1, 0, 1, 0, 0]
        cut = operating.threshold_for_positive_count(scores, 3)
        self.assertTrue(0.3 < cut < 0.4)
        self.assertEqual(sum(s >= cut for s in scores), 3)
        with self.assertRaisesRegex(ValueError, "Tie"):
            operating.threshold_for_positive_count([0.5, 0.5, 0.1], 1)
        curve = operating.macro_f1_curve(labels, scores, [1, 3])
        # k=1: tp=1 fp=0 fn=1 tn=3 -> F1+ = 2/3, F1- = 6/7.
        self.assertTrue(math.isclose(curve[1], (2 / 3 + 6 / 7) / 2))
        # k=3: tp=2 fp=1 fn=0 tn=2 -> F1+ = 4/5, F1- = 4/5.
        self.assertTrue(math.isclose(curve[3], 0.8))
        # By hand over k = 1..5: 0.7619, 0.5833, 0.8, 0.5833, 0.2857. The maximum is k = 3.
        best = operating.best_macro_f1(labels, scores)
        self.assertTrue(math.isclose(best["macro_f1"], 0.8))
        self.assertEqual(best["predicted_positive"], 3)

    def test_counts_orientation(self):
        self.assertEqual(operating.counts([1, 1, 0, 0], [1, 0, 1, 0]), (1, 1, 1, 1))
        metrics = operating.from_counts((7169, 1346, 1200, 2043))
        self.assertTrue(math.isclose(metrics["macro_f1"], 0.732655, abs_tol=5e-7))
        self.assertTrue(math.isclose(metrics["accuracy"], 0.783467, abs_tol=5e-7))


if __name__ == "__main__":
    unittest.main()
