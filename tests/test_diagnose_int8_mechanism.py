"""Known-answer checks for the fixed-batch-size composition test (no GPU, no model)."""
import unittest

from scripts import diagnose_int8_mechanism as mechanism


def pool(rows=16):
    # Each row is [own value, influence value]; real rows are token lists of equal length.
    return [[float(i), float(10 * i)] for i in range(rows)]


class CompositionTests(unittest.TestCase):
    def test_independent_rows_show_no_difference(self):
        result = mechanism.composition(lambda rows: [row[0] for row in rows], pool(), 4, threshold_logit=1.5)
        self.assertEqual(set(result["max_abs_margin_diff"].values()), {0.0})
        self.assertEqual(set(result["decision_changes"].values()), {0})
        self.assertEqual(result["anchors_positive_alone"], 2)  # anchors 2 and 3 of 0..3
        self.assertEqual(result["alone_margin_range"], [0.0, 3.0])

    def test_dependence_on_the_set_of_companions_is_measured(self):
        # A row's margin is its own value plus 0.01 times the largest influence value in the batch.
        def margins(rows):
            shared = max(row[1] for row in rows)
            return [row[0] + 0.01 * shared for row in rows]

        result = mechanism.composition(margins, pool(), 1, threshold_logit=0.75)
        diff = result["max_abs_margin_diff"]
        # Anchor 0: alone 0.0; eight copies 0.0; with rows 1..7 -> 0.7; with rows 8..14 -> 1.4.
        self.assertAlmostEqual(diff["alone_vs_eight_copies"], 0.0)
        self.assertAlmostEqual(diff["alone_vs_companions_a"], 0.7)
        self.assertAlmostEqual(diff["companions_a_vs_companions_b"], 0.7)
        self.assertAlmostEqual(diff["companions_a_vs_same_companions_reordered"], 0.0)
        self.assertEqual(result["decision_changes"]["companions_a_vs_companions_b"], 1)  # 0.7 < 0.75 <= 1.4
        self.assertEqual(result["decision_changes"]["alone_vs_companions_a"], 0)

    def test_dependence_on_row_order_is_measured(self):
        # The anchor (first row) is shifted by the influence value of the row right after it.
        def margins(rows):
            return [rows[0][0] + (0.001 * rows[1][1] if len(rows) > 1 else 0.0)] + [0.0] * (len(rows) - 1)

        result = mechanism.composition(margins, pool(), 1)
        # Companions A are rows 1..7: next row is 1 (0.01) or, reversed, 7 (0.07).
        self.assertAlmostEqual(result["max_abs_margin_diff"]["companions_a_vs_same_companions_reordered"], 0.06)
        self.assertNotIn("decision_changes", result)

    def test_too_small_a_pool_is_rejected(self):
        with self.assertRaises(ValueError):
            mechanism.composition(lambda rows: [0.0] * len(rows), pool(14), 1)
        with self.assertRaises(ValueError):
            mechanism.composition(lambda rows: [0.0] * len(rows), pool(15), 16)


if __name__ == "__main__":
    unittest.main()
