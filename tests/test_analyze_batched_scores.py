"""Known-answer checks for the batched-score analysis helpers (no GPU, no model)."""
import unittest

from scripts import analyze_batched_scores as analysis


class BandCascadeTests(unittest.TestCase):
    def setUp(self):
        # Threshold at logit 0. Low margins, low and high decisions, labels chosen by hand.
        self.labels = [1, 0, 1, 0, 1, 0]
        self.low_margins = [0.05, 0.2, -0.4, 0.9, 3.0, -3.0]
        self.low_pred = [1, 1, 0, 1, 1, 0]
        self.high_pred = [1, 0, 1, 1, 1, 0]
        # row 0 agree, right; row 1 low wrong, high right; row 2 low wrong, high right;
        # row 3 both wrong; rows 4 and 5 agree, right.

    def test_band_routes_by_distance_and_takes_the_high_decision(self):
        steps = analysis.band_cascade(self.labels, self.low_margins, self.low_pred, self.high_pred, 0.0, widths=(0.1, 0.25, 0.5, 5.0))
        self.assertEqual([s["routed"] for s in steps], [1, 2, 3, 6])
        self.assertEqual([s["decisions_differing_from_high"] for s in steps], [2, 1, 0, 0])
        self.assertEqual([s["helpful"] for s in steps], [0, 1, 2, 2])
        self.assertEqual([s["harmful"] for s in steps], [0, 0, 0, 0])
        self.assertEqual([s["accuracy"] for s in steps], [3 / 6, 4 / 6, 5 / 6, 5 / 6])
        self.assertEqual(steps[2]["agreement_with_high"], 1.0)

    def test_band_is_centred_on_the_given_threshold(self):
        steps = analysis.band_cascade(self.labels, self.low_margins, self.low_pred, self.high_pred, -0.4, widths=(0.05,))
        self.assertEqual(steps[0]["routed"], 1)  # only row 2, whose margin is -0.4
        self.assertEqual(steps[0]["helpful"], 1)


class RebatchingTests(unittest.TestCase):
    def test_spread_and_changing_decisions(self):
        # Three compositions of four rows. Row 1 crosses the threshold; row 2 moves without crossing.
        margins = [[2.0, 0.1, -1.0, -3.0], [2.0, -0.1, -1.3, -3.0], [2.0, 0.2, -1.1, -3.0]]
        high = [1, 1, 0, 0]
        result = analysis.rebatching(margins, 0.0, high, widths=(0.05, 0.25))
        self.assertEqual(result["rows_with_changing_low_decision"], 1)
        self.assertAlmostEqual(result["margin_spread_logits"]["maximum"], 0.3)
        self.assertEqual(result["share_with_changing_low_decision"], 0.25)
        narrow, wide = result["cascade"]
        # Band 0.05: row 1 is never escalated (distances 0.1, 0.1, 0.2), so its decision still changes.
        self.assertEqual(narrow["rows_with_changing_final_decision"], 1)
        self.assertEqual((narrow["decisions_differing_from_high_min"], narrow["decisions_differing_from_high_max"]), (0, 1))
        # Band 0.25: row 1 is always escalated and takes the high decision in every composition.
        self.assertEqual(wide["rows_with_changing_final_decision"], 0)
        self.assertEqual((wide["decisions_differing_from_high_min"], wide["decisions_differing_from_high_max"]), (0, 0))

    def test_without_a_high_model_only_the_low_statistics_are_reported(self):
        result = analysis.rebatching([[1.0, -1.0], [1.5, -1.0]], 0.0)
        self.assertNotIn("cascade", result)
        self.assertEqual(result["rows_with_changing_low_decision"], 0)


class CompareScoresTests(unittest.TestCase):
    def test_margin_difference_and_decision_changes(self):
        new = dict(ids=["a", "b", "c"], margins=[1.0, -2.0, 0.5], scores=[0.7, 0.1, 0.6])
        old = dict(ids=["a", "b", "c"], margins=[1.0, -2.5, 0.4], scores=[0.7, 0.1, 0.4])
        result = analysis.compare_scores(new, old, 0.5)
        self.assertAlmostEqual(result["max_abs_margin_difference"], 0.5)
        self.assertEqual(result["decisions_differing"], 1)
        with self.assertRaises(ValueError):
            analysis.compare_scores(new, dict(old, ids=["a", "c", "b"]), 0.5)


if __name__ == "__main__":
    unittest.main()
