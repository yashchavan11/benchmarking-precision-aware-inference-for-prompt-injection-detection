"""Known-answer checks for the P2-A pair analysis, its input guards and the operating-point helpers."""
import hashlib
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from scripts import analyze_development_headroom as headroom
from scripts import analyze_operating_point as operating


def treatment(precision, margins, seconds=None):
    value = dict(precision=precision, margins=list(margins))
    if seconds is not None:
        value["seconds"] = list(seconds)
    return value


def write_run(root, role, precision, rows, *, folder=None, example_role=None, **manifest_overrides):
    """Write one synthetic run folder. rows: (label, effective_tokens, margin, forward_seconds)."""
    directory = Path(root) / (folder or f"{role}-{precision}")
    directory.mkdir(parents=True)
    split = headroom.ROLE_SPLITS.get(role, "test")
    run_id = f"synthetic-{role}-{precision}"
    examples = [dict(example_id=f"rev:{split}:{i}", data_role=example_role or role, source_split=split, label=label,
                     effective_tokens=tokens, truncated=False) for i, (label, tokens, _, _) in enumerate(rows)]
    predictions = [dict(example_id=f"rev:{split}:{i}", run_id=run_id, score=1 / (1 + math.exp(-margin)), logits=[0.0, margin],
                        forward_seconds=seconds) for i, (_, _, margin, seconds) in enumerate(rows)]
    manifest = dict(status="complete", purpose="part2_development_scores", data_role=role, precision=precision, run_id=run_id,
                    limited_to_first_rows=None, observed_rows=len(rows), token_schedule_sha256="schedule",
                    package_source_sha256={"study.py": "a"}, execution_characteristics={"gpu_name": "synthetic"},
                    source_commit="commit")
    for name, records in (("examples", examples), ("predictions", predictions)):
        raw = "".join(json.dumps(record, sort_keys=True) + "\n" for record in records).encode("utf-8")
        (directory / f"{name}.jsonl").write_bytes(raw)
        manifest[name] = dict(path=f"{name}.jsonl", sha256=hashlib.sha256(raw).hexdigest())
    manifest.update(manifest_overrides)
    (directory / "run.json").write_text(json.dumps(manifest), encoding="utf-8")
    return directory


ROWS = [(1, 10, 2.0, 0.03), (0, 200, -2.0, 0.03), (1, 600, -0.5, 0.05), (0, 10, 0.5, 0.03)]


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

    def test_decision_changes_by_distance_from_the_threshold(self):
        bands = self.analyse()["by_low_margin_distance"]
        self.assertEqual([b["rows"] for b in bands], [1, 3, 0, 0, 0, 4])
        # Row 7 (distance 0.05): low right, high wrong.
        self.assertEqual((bands[0]["low_accuracy"], bands[0]["high_accuracy"], bands[0]["harmful"]), (1.0, 0.0, 1))
        # Rows 0, 1, 2 (distances 0.2, 0.1, 0.1): one both right, two low wrong and high right.
        self.assertAlmostEqual(bands[1]["low_accuracy"], 1 / 3)
        self.assertEqual((bands[1]["high_accuracy"], bands[1]["disagreements"], bands[1]["recoverable"]), (1.0, 2, 2))
        self.assertIsNone(bands[2]["low_accuracy"])
        # Rows 3 to 6 (distance 2 or more): two both right, two both wrong, no decision changes.
        self.assertEqual((bands[5]["low_accuracy"], bands[5]["high_accuracy"], bands[5]["disagreements"]), (0.5, 0.5, 0))
        self.assertIsNone(bands[5]["to_logits"])
        self.assertEqual(sum(b["rows"] for b in bands), 8)

    def test_direction_of_changed_decisions(self):
        direction = self.analyse()["by_decision_change"]
        # Row 2 (low positive, high negative, benign): high right. Row 1 (low negative, high positive, injection): high right.
        # Row 7 (low negative, high positive, benign): low right.
        self.assertEqual(direction["low_positive_high_negative"], dict(rows=1, recoverable=1, harmful=0))
        self.assertEqual(direction["low_negative_high_positive"], dict(rows=2, recoverable=1, harmful=1))

    def test_threshold_matching_a_positive_count(self):
        scores = [0.9, 0.8, 0.8, 0.5, 0.2, 0.1]
        # Two positives is unreachable (tie at 0.8): one and three are equally near and the lower count wins.
        self.assertEqual(headroom.threshold_matching_positive_count(scores, 2), (0.9, 1))
        self.assertEqual(headroom.threshold_matching_positive_count(scores, 3), (0.8, 3))
        self.assertEqual(headroom.threshold_matching_positive_count(scores, 4), (0.5, 4))
        self.assertEqual(headroom.threshold_matching_positive_count(scores, 99), (0.2, 5))
        with self.assertRaises(ValueError):
            headroom.threshold_matching_positive_count([0.5, 0.5, 0.5], 1)

    def test_confidence_routing_takes_the_closest_margins_first(self):
        result = self.analyse()
        half = next(step for step in result["confidence_routing"] if step["routed"] == 4)
        # Closest low margins to zero: rows 7 (0.05), 1 (0.1), 2 (0.1), 0 (0.2).
        self.assertEqual((half["helpful"], half["harmful"], half["disagreements_captured"]), (2, 1, 3))
        self.assertEqual(half["accuracy"], 5 / 8)
        self.assertEqual(half["agreement_with_always_high"], 1.0)
        self.assertEqual(half["share_of_disagreements_captured"], 1.0)
        self.assertIsNone(half["measured_cost_relative_to_always_high"])  # no per-row times were supplied

    def test_uniform_cost_bound_is_negative_when_the_low_stage_is_slower(self):
        result = self.analyse()
        self.assertIsNone(result["cost_break_even"]["measured"])
        cost = result["cost_break_even"]["uniform_cost_bound"]
        self.assertEqual((cost["low_ms"], cost["high_ms"]), (107.75, 29.21))
        self.assertLess(cost["maximum_route_rate_for_any_saving"], 0)
        self.assertTrue(math.isclose(cost["cascade_ms_at_route_rates"]["0.1"], 107.75 + 0.1 * 29.21))
        swapped = headroom.pair_analysis(self.labels, self.tokens, treatment("fp16", self.low["margins"]),
                                         treatment("fp32", self.high["margins"]), self.low_pred, self.high_pred, 0.0)
        self.assertLess(swapped["cost_break_even"]["uniform_cost_bound"]["maximum_route_rate_for_any_saving"], 0)

    def test_measured_cascade_cost_uses_the_routed_rows_own_times(self):
        # Low passes cost 1 s each (total 4). High passes cost 1, 1, 2, 4 s (total 8). Routing order: rows 3, 2, 1, 0.
        measured = headroom.measured_cascade([1, 1, 1, 1], [1, 1, 2, 4], [3, 2, 1, 0], (0.25, 0.5, 1.0))
        self.assertEqual(measured["low_cost_relative_to_always_high"], 0.5)
        self.assertEqual([step["routed"] for step in measured["confidence_routing"]], [1, 2, 4])
        # One row routed: (4 + 4) / 8. Two: (4 + 4 + 2) / 8. All: (4 + 8) / 8.
        self.assertEqual([step["cost_relative_to_always_high"] for step in measured["confidence_routing"]], [1.0, 1.25, 1.5])
        # The first routed row costs 4 s and exactly uses up the 4 s saved, so break-even is one row of four.
        self.assertEqual(measured["break_even_route_rate"], 0.25)
        # A uniform-cost bound would have said 1 - 4/8 = 0.5: routing the expensive row first halves it.
        # Cheap rows first: rows 0, 1 and 2 cost 1 + 1 + 2 = 4 s and use up the saving exactly -> 3 rows of 4.
        cheap_first = headroom.measured_cascade([1, 1, 1, 1], [1, 1, 2, 4], [0, 1, 2, 3], (0.5,))
        self.assertEqual(cheap_first["break_even_route_rate"], 3 / 4)
        self.assertEqual(cheap_first["confidence_routing"][0]["cost_relative_to_always_high"], (4 + 2) / 8)
        # Rows 0 and 1 (2 s), then half of row 3 (4 s) uses up the remaining 2 s -> 2.5 rows of 4.
        within_a_row = headroom.measured_cascade([1, 1, 1, 1], [1, 1, 2, 4], [0, 1, 3, 2], (0.5,))
        self.assertEqual(within_a_row["break_even_route_rate"], 2.5 / 4)
        # A low stage that costs as much as the high stage never saves anything.
        self.assertIsNone(headroom.measured_cascade([2, 2], [2, 2], [0, 1], (0.5,))["break_even_route_rate"])

    def test_pair_analysis_reports_measured_cost_when_times_are_present(self):
        low = treatment("fp16", self.low["margins"], [1.0] * 8)
        high = treatment("fp32", self.high["margins"], [2.0] * 8)
        result = headroom.pair_analysis(self.labels, self.tokens, low, high, self.low_pred, self.high_pred, 0.0)
        half = next(step for step in result["confidence_routing"] if step["routed"] == 4)
        self.assertEqual(half["measured_cost_relative_to_always_high"], (8 + 4 * 2) / 16)
        self.assertEqual(result["cost_break_even"]["measured"]["break_even_route_rate"], 0.5)

    def test_quality_orientation_distinguishes_missed_injections_from_false_alarms(self):
        # Three injections, one benign row; only the first injection is flagged.
        quality = headroom.quality([1, 1, 1, 0], [1, 0, 0, 0])
        self.assertEqual((quality["tp"], quality["fn"], quality["fp"], quality["tn"]), (1, 2, 0, 1))
        self.assertEqual(quality["injection_recall"], 1 / 3)
        self.assertEqual(quality["fpr"], 0.0)
        self.assertEqual(quality["predicted_positive"], 1)
        # The mirror case: every injection is caught and the benign row is a false alarm.
        mirror = headroom.quality([1, 1, 1, 0], [1, 1, 1, 1])
        self.assertEqual((mirror["tp"], mirror["fn"], mirror["fp"], mirror["tn"]), (3, 0, 1, 0))
        self.assertEqual((mirror["injection_recall"], mirror["fpr"]), (1.0, 1.0))

    def test_mcnemar_exact_known_answers(self):
        # 9 against 2 discordant rows: 2 * (C(11,0) + C(11,1) + C(11,2)) / 2**11 = 2 * 67 / 2048.
        self.assertAlmostEqual(headroom.mcnemar_exact(9, 2), 134 / 2048)
        self.assertAlmostEqual(headroom.mcnemar_exact(2, 9), 134 / 2048)
        self.assertEqual(headroom.mcnemar_exact(5, 5), 1.0)
        self.assertEqual(headroom.mcnemar_exact(0, 0), 1.0)
        self.assertAlmostEqual(headroom.mcnemar_exact(1, 0), 1.0)
        self.assertAlmostEqual(headroom.mcnemar_exact(6, 0), 2 / 64)

    def test_threshold_without_a_finite_logit_is_rejected(self):
        self.assertEqual(headroom.logit(0.5), 0.0)
        for value in (0.0, 1.0):
            with self.assertRaisesRegex(ValueError, "no finite logit"):
                headroom.logit(value)


class RunFolderGuardTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_matching_folder_is_loaded(self):
        write_run(self.root, "eligible_training", "int8", ROWS)
        run = headroom.load_run(self.root, "eligible_training", "int8")
        self.assertEqual((run["precision"], run["labels"], run["tokens"]), ("int8", [1, 0, 1, 0], [10, 200, 600, 10]))
        self.assertEqual(run["margins"], [2.0, -2.0, -0.5, 0.5])
        self.assertEqual(run["seconds"], [0.03, 0.03, 0.05, 0.03])

    def test_run_placed_in_another_precisions_folder_is_rejected(self):
        write_run(self.root, "eligible_training", "fp16", ROWS, folder="eligible_training-int8")
        with self.assertRaisesRegex(ValueError, "Manifest says eligible_training/fp16"):
            headroom.load_run(self.root, "eligible_training", "int8")

    def test_wrong_role_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Not a development role"):
            headroom.load_run(self.root, "test_a", "fp32")
        # A manifest for another role inside a development folder.
        write_run(self.root, "test_a", "fp32", ROWS, folder="eligible_training-fp32")
        with self.assertRaisesRegex(ValueError, "Manifest says test_a/fp32"):
            headroom.load_run(self.root, "eligible_training", "fp32")
        # A validation run inside a training folder.
        write_run(self.root, "eligible_validation", "fp16", ROWS, folder="eligible_training-fp16")
        with self.assertRaisesRegex(ValueError, "Manifest says eligible_validation/fp16"):
            headroom.load_run(self.root, "eligible_training", "fp16")
        # A manifest that claims the development role while its rows carry another one.
        write_run(self.root, "eligible_training", "int8", ROWS, example_role="test_a")
        with self.assertRaisesRegex(ValueError, "Example role or source split"):
            headroom.load_run(self.root, "eligible_training", "int8")

    def test_runs_that_are_not_paired_are_rejected(self):
        write_run(self.root, "eligible_training", "fp32", ROWS)
        base = headroom.load_run(self.root, "eligible_training", "fp32")
        cases = (("fp16", ROWS, dict(token_schedule_sha256="other"), "token_schedule_sha256"),
                 ("int8", ROWS, dict(execution_characteristics={"gpu_name": "other"}), r"execution_characteristics \['gpu_name'\]"),
                 ("nf4", ROWS, dict(package_source_sha256={"study.py": "b"}), r"package_source_sha256 \['study.py'\]"),
                 ("bf16", ROWS[:3], {}, "not paired on the same examples"),
                 ("fp64", [ROWS[0], (1, 200, -2.0, 0.03)] + ROWS[2:], {}, "not paired on the same examples"))
        for precision, rows, overrides, message in cases:
            write_run(self.root, "eligible_training", precision, rows, **overrides)
            other = headroom.load_run(self.root, "eligible_training", precision)
            with self.assertRaisesRegex(ValueError, message):
                headroom.require_paired([base, other])
        write_run(self.root, "eligible_training", "same", ROWS)
        headroom.require_paired([base, headroom.load_run(self.root, "eligible_training", "same")])

    def test_end_to_end_on_synthetic_runs(self):
        validation = [(1, 10, 2.0, 0.03), (0, 200, -2.0, 0.03), (1, 300, 1.0, 0.03), (0, 10, -1.0, 0.03),
                      (1, 10, -0.2, 0.03), (0, 10, 0.2, 0.03)]
        training = [(1, 10, 2.0, 0.03), (0, 200, -2.0, 0.03), (1, 300, -0.4, 0.05), (0, 10, 0.4, 0.03), (1, 10, 0.1, 0.03)]
        shifted = lambda rows, shift, seconds: [(y, t, m + shift, seconds) for y, t, m, _ in rows]
        for role, rows in (("eligible_validation", validation), ("eligible_training", training)):
            write_run(self.root, role, "fp32", rows)
            write_run(self.root, role, "fp16", rows)
            write_run(self.root, role, "int8", shifted(rows, 0.3, 0.09))
        published = {f"rev:validation:{i}": dict(score=1 / (1 + math.exp(-m))) for i, (_, _, m, _) in enumerate(validation)}
        output = self.root / "out"
        with mock.patch.object(headroom, "frozen_threshold", return_value=(0.5, {})), \
                mock.patch.object(headroom, "published_validation_scores", return_value=published), \
                mock.patch("builtins.print"):
            self.assertEqual(headroom.main(["--input", str(self.root), "--output", str(output)]), 0)
        result = json.loads((output / "development_headroom.json").read_text(encoding="utf-8"))
        self.assertTrue(result["roles"]["eligible_validation"]["in_sample_for_threshold"])
        self.assertFalse(result["roles"]["eligible_training"]["in_sample_for_threshold"])
        self.assertEqual(result["checks"]["fp32_validation_reproduces_part1"]["identical_scores"], 6)
        # No row has more than 512 tokens: the empty band is written as null, not NaN.
        self.assertIsNone(result["roles"]["eligible_training"]["single_pass_forward_ms"]["fp32"]["by_token_band"]["513-1024"])
        pair = result["roles"]["eligible_training"]["pairs_at_frozen_threshold"][0]
        self.assertEqual((pair["low"], pair["high"]), ("int8", "fp32"))
        # INT8 at +0.3: row 2 (-0.4 -> -0.1) is still missed and row 3 (0.4 -> 0.7) is still a false alarm; nothing changes.
        self.assertEqual((pair["disagreements"], pair["both_wrong"]), (0, 2))
        # INT8 passes cost 0.09 s against 0.03-0.05 s: the low stage alone is slower, so there is no break-even.
        self.assertIsNone(pair["cost_break_even"]["measured"]["break_even_route_rate"])
        self.assertTrue(math.isclose(pair["cost_break_even"]["measured"]["low_cost_relative_to_always_high"], 0.45 / 0.17))
        text = (output / "development_headroom.md").read_text(encoding="utf-8")
        self.assertIn("## Checks", text)
        self.assertIn("6 of 6 identical", text)
        self.assertIn("eligible_validation (6 rows; in-sample", text)
        self.assertIn("eligible_training (5 rows; out of sample", text)
        # An unpaired set stops the analysis instead of printing tables.
        (self.root / "eligible_training-int8" / "run.json").unlink()
        for name in ("examples.jsonl", "predictions.jsonl"):
            (self.root / "eligible_training-int8" / name).unlink()
        (self.root / "eligible_training-int8").rmdir()
        write_run(self.root, "eligible_training", "int8", shifted(training, 0.3, 0.09), token_schedule_sha256="other")
        with mock.patch.object(headroom, "frozen_threshold", return_value=(0.5, {})), \
                mock.patch.object(headroom, "published_validation_scores", return_value=published):
            with self.assertRaisesRegex(ValueError, "token_schedule_sha256"):
                headroom.analyze(self.root)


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
        self.assertEqual(set(best), {"macro_f1", "predicted_positive"})  # no Test-A-derived threshold is kept

    def test_threshold_for_positive_count_rejects_counts_it_cannot_produce(self):
        scores = [0.9, 0.5, 0.1]
        for k in (0, 3, -1, 4):
            with self.assertRaisesRegex(ValueError, "between 1 and n - 1"):
                operating.threshold_for_positive_count(scores, k)
        self.assertEqual(sum(s >= operating.threshold_for_positive_count(scores, 1) for s in scores), 1)
        self.assertEqual(sum(s >= operating.threshold_for_positive_count(scores, 2) for s in scores), 2)
        # Adjacent floats: the midpoint rounds to one of the two scores, and the count is still exactly k.
        lower = 0.5
        upper = math.nextafter(lower, 1.0)
        cut = operating.threshold_for_positive_count([upper, lower, 0.1], 1)
        self.assertEqual(sum(s >= cut for s in [upper, lower, 0.1]), 1)

    def test_matched_counts_skip_ties_and_report_the_count_used(self):
        # Scores in descending order with a tie at ranks 2-3: a cut cannot produce exactly 2 positives.
        tied = [0.9, 0.5, 0.5, 0.4, 0.2, 0.1]
        clean = [0.9, 0.8, 0.7, 0.6, 0.5, 0.4]
        self.assertEqual(operating.achievable_counts(tied), {1, 3, 4, 5, 6})
        self.assertEqual(operating.achievable_counts(clean), {1, 2, 3, 4, 5, 6})
        # Grid point 2 is unreachable for the tied scores; 1 and 3 are equally near and the lower count is used.
        self.assertEqual(operating.matched_counts([2, 4], [tied, clean]), {2: 1, 4: 4})

    def test_counts_orientation(self):
        # Three injections, one benign row; only the first injection is flagged: (tn, fp, fn, tp).
        self.assertEqual(operating.counts([1, 1, 1, 0], [1, 0, 0, 0]), (1, 0, 2, 1))
        asymmetric = operating.from_counts((1, 0, 2, 1))
        self.assertEqual((asymmetric["injection_recall"], asymmetric["fpr"], asymmetric["predicted_positive"]), (1 / 3, 0.0, 1))
        metrics = operating.from_counts((7169, 1346, 1200, 2043))
        self.assertTrue(math.isclose(metrics["macro_f1"], 0.732655, abs_tol=5e-7))
        self.assertTrue(math.isclose(metrics["accuracy"], 0.783467, abs_tol=5e-7))
        self.assertTrue(math.isclose(metrics["injection_recall"], 2043 / 3243))
        self.assertTrue(math.isclose(metrics["fpr"], 1346 / 8515))


if __name__ == "__main__":
    unittest.main()
