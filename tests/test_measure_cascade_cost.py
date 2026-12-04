"""Known-answer checks for the cascade cost helpers and the gate-study evaluation (no GPU, no model)."""
import unittest

import numpy as np

from scripts import measure_cascade_cost as cost
from scripts import study_gate


class FakeModel:
    """Margin of a row is its token count; every batch takes 0.25 s."""
    def __init__(self):
        self.batches = []

    def sync(self):
        pass

    def forward(self, rows):
        self.batches.append([len(row) for row in rows])
        return [[0.0, float(len(row))] for row in rows], [0.5] * len(rows), 0.25


class TimedPassTests(unittest.TestCase):
    def test_rows_are_batched_by_length_and_results_keep_their_row_index(self):
        tokens = [[1] * 5, [1] * 2, [1] * 6, [1] * 9, [1] * 3]  # all lengths distinct, so a swapped row would show
        ids = ["a", "b", "c", "d", "e"]
        model = FakeModel()
        margins, scores, forward, wall, batches = cost.timed_pass(model, tokens, ids, [0, 1, 3, 4], token_budget=10, max_rows=8)
        self.assertEqual(margins, {0: 5.0, 1: 2.0, 3: 9.0, 4: 3.0})  # row 2 was not requested
        # Sorted lengths 2, 3, 5, 9 under a 10-token budget: [2, 3] costs 6; adding 5 would cost 15; adding 9 would cost 18.
        self.assertEqual(sorted(map(sorted, model.batches)), [[2, 3], [5], [9]])
        self.assertEqual((batches, forward), (3, 0.75))
        self.assertGreaterEqual(wall, 0.0)

    def test_no_rows_costs_nothing(self):
        self.assertEqual(cost.timed_pass(FakeModel(), [[1]], ["a"], [], 10, 8)[2:], (0.0, 0.0, 0))

    def test_decisions_quality_counts_differences_from_the_reference(self):
        result = cost.decisions_quality([1, 0, 1, 0], [1, 1, 0, 0], [1, 0, 1, 0])
        self.assertEqual(result["decisions_differing_from_fp32"], 2)
        self.assertEqual(result["accuracy"], 0.5)


class AssembleTests(unittest.TestCase):
    def setUp(self):
        self.low_pred = [1, 0, 1, 0, 1]
        self.high_scores = {0: 0.9, 1: 0.8, 2: 0.1, 3: 0.2, 4: 0.7}   # high decisions at 0.5: 1, 1, 0, 0, 1
        self.high_margins = {0: 2.0, 1: 1.5, 2: -2.0, 3: -1.5, 4: 1.0}

    def test_partial_routing_takes_the_high_decision_only_for_routed_rows(self):
        routed = [1, 2]
        final, mismatched, largest = cost.assemble(self.low_pred, routed, {1: 0.8, 2: 0.1}, {1: 1.5, 2: -2.0},
                                                   self.high_scores, self.high_margins, 0.5)
        self.assertEqual(final, [1, 1, 0, 0, 1])
        self.assertEqual((mismatched, largest), (0, 0.0))

    def test_empty_and_full_routing(self):
        final, mismatched, _ = cost.assemble(self.low_pred, [], {}, {}, self.high_scores, self.high_margins, 0.5)
        self.assertEqual((final, mismatched), (self.low_pred, 0))
        final, mismatched, _ = cost.assemble(self.low_pred, [0, 1, 2, 3, 4], self.high_scores, self.high_margins,
                                             self.high_scores, self.high_margins, 0.5)
        self.assertEqual((final, mismatched), ([1, 1, 0, 0, 1], 0))

    def test_results_attached_to_the_wrong_rows_are_detected(self):
        # The escalation results of rows 1 and 2 swapped: both routed rows now disagree with the full pass.
        final, mismatched, largest = cost.assemble(self.low_pred, [1, 2], {1: 0.1, 2: 0.8}, {1: -2.0, 2: 1.5},
                                                   self.high_scores, self.high_margins, 0.5)
        self.assertEqual(mismatched, 2)
        self.assertEqual(largest, 3.5)
        self.assertEqual(final, [1, 0, 1, 0, 1])


class ExportedGateTests(unittest.TestCase):
    def test_the_cost_script_scores_rows_exactly_as_the_gate_study_does(self):
        from scripts.analyze_benefit_signal import fit_softmax
        rng = np.random.default_rng(7)
        margins, tokens = rng.normal(-4.0, 2.0, 400), rng.integers(5, 900, 400)
        truncated = (tokens > 800).astype(float)
        hidden = rng.normal(0.0, 1.0, (400, 12))
        base = study_gate.base_features(margins, tokens, truncated, -3.5)
        target = (np.abs(margins + 3.5) < 0.7).astype(int)
        for with_hidden in (False, True):
            pca = study_gate.pca_fit(hidden, components=3) if with_hidden else None
            x = np.column_stack([base, study_gate.pca_apply(pca, hidden)]) if with_hidden else base
            model = fit_softmax(x, target, classes=2)
            gate = study_gate.export_gate(model, pca, {})
            expected = study_gate.linear_score(model, x)
            observed = cost.gate_scores(gate, list(margins), list(tokens), list(truncated), -3.5, hidden if with_hidden else None)
            np.testing.assert_allclose(observed, expected, rtol=1e-9, atol=1e-9)
            self.assertEqual(len(gate["features"]), 6 + (3 if with_hidden else 0))


class GateEvaluationTests(unittest.TestCase):
    def test_residual_differences_accuracy_and_needed_route_rate(self):
        block = dict(n=6, disagree=np.array([True, False, True, False, False, False]),
                     benefit=np.array([1, 0, -1, 0, 0, 0]), low_correct=4)
        result = study_gate.evaluate(np.array([5.0, 4.0, 3.0, 2.0, 1.0, 0.0]), block, rates=(1 / 6, 2 / 6, 3 / 6), residuals=(0, 1, 2))
        steps = result["at_route_rates"]
        self.assertEqual([s["decisions_differing_from_fp32"] for s in steps], [1, 1, 0])
        self.assertEqual([(s["helpful"], s["harmful"]) for s in steps], [(1, 0), (1, 0), (1, 1)])
        self.assertEqual([s["accuracy"] for s in steps], [5 / 6, 5 / 6, 4 / 6])
        needed = result["route_rate_needed_for_at_most_this_many_differing_decisions"]
        self.assertEqual((needed["0"]["routed"], needed["1"]["routed"], needed["2"]["routed"]), (3, 1, 0))


if __name__ == "__main__":
    unittest.main()
