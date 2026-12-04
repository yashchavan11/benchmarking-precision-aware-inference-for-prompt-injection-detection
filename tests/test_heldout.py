"""Test-B access guard and frozen-evaluation helpers, on synthetic data only."""
import argparse
import json
import unittest
from unittest.mock import patch

from precision_benchmark import input_data, study, uncertainty
from precision_benchmark.pilot_inference import canonical, digest, file_hash
from scripts import analyze_test_b, heldout, measure_cascade_cost
from tests import test_benchmark


class TestBLoaderTests(unittest.TestCase):
    def setUp(self):
        base = test_benchmark.BenchmarkTests()
        base.setUp()
        self.addCleanup(base.doCleanups)
        self.base, fixture = base, base.fixture
        source = json.loads((fixture.raw / "test.json").read_bytes())  # six rows; the fixture's Test-A is rows 0 to 3
        self.rows = [dict(example_id=f"{input_data.REVISION}:test:{i}", source_split="test", source_row=i, data_role="test_b",
                          label=source[i]["label"], raw_text_sha256=digest(source[i]["prompt"].encode()),
                          unicode_characters=len(source[i]["prompt"]), utf8_bytes=len(source[i]["prompt"].encode()))
                     for i in (4, 5)]
        self.write_membership(self.rows)
        self.freeze_path = base.root / "freeze.json"
        self.write_freeze(heldout.build_freeze("A reviewer", "synthetic test"))

    def write_membership(self, rows, summary_rows=None):
        fixture = self.base.fixture
        raw = b"".join(canonical(r) + b"\n" for r in rows)
        (fixture.partitions / "test-b.jsonl").write_bytes(raw)
        described = rows if summary_rows is None else summary_rows
        ids = [r["example_id"] for r in described]
        fixture.summary["populations"]["test_b"] = dict(
            file="test-b.jsonl", rows=len(described), ordered_id_sha256=input_data.id_hash(ids),
            membership_sha256=input_data.id_hash(sorted(ids)), exact_text_groups=len(described),
            class_counts={str(c): sum(r["label"] == c for r in described) for c in (0, 1)})
        fixture.summary["output_files"]["test-b.jsonl"] = digest(raw)
        fixture.persist()
        patcher = patch.object(study, "SUMMARY_SHA", file_hash(fixture.partitions / "summary.json"))
        patcher.start()
        self.addCleanup(patcher.stop)

    def write_freeze(self, freeze):
        self.freeze_path.write_text(json.dumps(freeze, sort_keys=True), encoding="utf-8")
        self.freeze_sha = file_hash(self.freeze_path)

    def load(self):
        return heldout.load_test_b(self.freeze_path, self.freeze_sha, self.base.fixture.partitions, self.base.fixture.raw)

    def test_only_test_b_rows_are_returned(self):
        freeze, population = self.load()
        self.assertEqual([r.prompt for r in population.records], ["test 4", "test 5"])
        self.assertEqual([r["data_role"] for r in population.references], ["test_b", "test_b"])
        self.assertEqual(population.evidence["test_a_rows_returned"], 0)
        self.assertEqual(population.evidence["freeze_sha256"], self.freeze_sha)
        self.assertEqual(freeze["decision"], "D-019")
        self.assertNotIn("test 4", repr(population))  # prompts stay out of representations

    def test_wrong_or_missing_freeze_stops_before_any_population_read(self):
        opened = []
        original = input_data.fixed_path

        def spy(directory, filename):
            opened.append(filename)
            return original(directory, filename)

        with patch.object(input_data, "fixed_path", spy):
            with self.assertRaises(input_data.InputError):
                heldout.load_test_b(self.freeze_path, "0" * 64, self.base.fixture.partitions, self.base.fixture.raw)
            with self.assertRaises(input_data.InputError):
                heldout.load_test_b(self.base.root / "missing.json", self.freeze_sha, self.base.fixture.partitions, self.base.fixture.raw)
            changed = heldout.build_freeze("A reviewer", "synthetic test")
            changed["settings"] = dict(changed["settings"], cost=dict(trials=1, statistic="other"))
            self.write_freeze(changed)
            with self.assertRaises(input_data.InputError):
                self.load()
            for key, value in (("released_role", "test_a"), ("review", {"reviewer": "", "basis": "x"}), ("decision", "D-014")):
                self.write_freeze(dict(heldout.build_freeze("A reviewer", "synthetic test"), **{key: value}))
                with self.assertRaises(input_data.InputError):
                    self.load()
        self.assertEqual(opened, [])

    def test_changed_script_or_gate_invalidates_the_freeze(self):
        with patch.object(heldout, "script_hashes", lambda: {"heldout.py": "0" * 64}):
            with self.assertRaises(input_data.InputError):
                self.load()
        with patch.object(heldout, "source_hash", lambda path: "1" * 64):
            with self.assertRaises(input_data.InputError):
                self.load()

    def test_membership_that_is_not_test_b_is_rejected(self):
        relabelled = [dict(r, data_role="test_a") for r in self.rows]
        self.write_membership(relabelled)
        with self.assertRaises(input_data.InputError):
            self.load()
        from_a = [dict(self.rows[0], example_id=f"{input_data.REVISION}:test:0", source_row=0), self.rows[1]]
        self.write_membership(from_a)  # row 0 belongs to Test-A: its text hash and label cannot match the Test-B identity
        with self.assertRaises(input_data.InputError):
            self.load()
        self.write_membership(self.rows[:1], summary_rows=self.rows)  # a missing row
        with self.assertRaises(input_data.InputError):
            self.load()
        self.write_membership(self.rows)
        self.assertEqual(len(self.load()[1].records), 2)

    def test_a_freeze_needs_a_named_reviewer(self):
        with self.assertRaises(input_data.InputError):
            heldout.build_freeze(" ", "basis")
        freeze = heldout.build_freeze("A reviewer", "synthetic test")
        self.assertEqual(freeze["settings"], heldout.SETTINGS)
        self.assertEqual(set(freeze["script_sha256"]), set(heldout.FROZEN_SCRIPTS))


class FrozenSettingsTests(unittest.TestCase):
    def namespace(self, **overrides):
        values = dict(mode="cascade", precision=None, int8_threshold=6.0, low_threshold=0.5, token_budget=64, max_rows=2,
                      gate=None, gate_name="other", gate_residuals=[10], bands=[0.1, 9.0], trials=1, limit=96)
        values.update(overrides)
        return argparse.Namespace(**values)

    def test_frozen_settings_overwrite_the_command_line(self):
        args = self.namespace()
        s = measure_cascade_cost.apply_freeze(args, {"settings": heldout.SETTINGS}, heldout.SETTINGS["high_model"]["threshold"])
        self.assertEqual((args.int8_threshold, args.low_threshold), (0.0, 0.02134847454726696))
        self.assertEqual((args.token_budget, args.max_rows, args.trials, args.limit), (16384, 1024, 4, 0))
        self.assertEqual((args.gate_name, args.gate_residuals, args.bands), ("learned_agreement", [0], [1.5]))
        self.assertTrue(str(args.gate).replace("\\", "/").endswith(heldout.GATE_FILE))
        self.assertIs(s, heldout.SETTINGS)

    def test_other_thresholds_or_policies_are_refused(self):
        with self.assertRaises(ValueError):
            measure_cascade_cost.apply_freeze(self.namespace(), {"settings": heldout.SETTINGS}, 0.5)
        with self.assertRaises(ValueError):
            measure_cascade_cost.apply_freeze(self.namespace(mode="single", precision="nf4"), {"settings": heldout.SETTINGS},
                                              heldout.SETTINGS["high_model"]["threshold"])

    def test_the_frozen_gate_threshold_is_the_gate_files_zero_setting(self):
        gate = json.loads((heldout.ROOT / heldout.GATE_FILE).read_bytes())
        self.assertEqual(gate["low_operating_threshold"], heldout.SETTINGS["low_model"]["operating_threshold"])
        self.assertEqual(gate["gates"]["learned_agreement"]["thresholds_from_out_of_fold_scores"]["0"]["score_threshold"],
                         heldout.SETTINGS["gate"]["score_threshold"])
        self.assertEqual(gate["frozen_fp32_threshold"], heldout.SETTINGS["high_model"]["threshold"])


class PairedIntervalTests(unittest.TestCase):
    def setUp(self):
        # Twelve rows in ten exact-text groups; scores chosen so the three treatments differ on a few rows.
        self.examples, self.scores = {}, {"fp32": {}, "fp16": {}, "int8": {}}
        for i in range(12):
            key = "id-%02d" % i
            group = "%064x" % (i if i < 10 else i - 10)  # rows 10 and 11 share the texts of rows 0 and 1
            label = (i if i < 10 else i - 10) % 2
            self.examples[key] = dict(example_id=key, label=label, raw_text_sha256=group)
            self.scores["fp32"][key] = 0.9 if label else 0.1
            self.scores["fp16"][key] = 0.9 if label else (0.6 if i == 2 else 0.1)
            self.scores["int8"][key] = (0.4 if i in (1, 5) else 0.9) if label else (0.7 if i in (0, 4) else 0.1)

    def test_same_numbers_as_the_part1_bootstrap(self):
        expected = uncertainty.paired_intervals(self.examples, self.scores, 0.5, replicates=200, seed=7)
        ordered = [self.examples[k] for k in sorted(self.examples)]
        policies = {p: [int(self.scores[p][e["example_id"]] >= 0.5) for e in ordered] for p in self.scores}
        result = analyze_test_b.paired_intervals(ordered, policies, [("int8", "fp32"), ("fp16", "fp32")], 200, 7, 0.95)
        for precision in ("int8", "fp16"):
            for metric in ("accuracy", "macro_f1", "injection_recall", "fpr"):
                mine = result["differences"]["%s minus fp32" % precision][metric]
                theirs = expected["paired_vs_fp32"][precision][metric]
                for key in ("estimate_pp", "lower_pp", "upper_pp"):
                    self.assertAlmostEqual(mine[key], theirs[key], places=9)
        self.assertEqual(result["groups_per_class"], expected["groups_per_class"])

    def test_identical_policies_have_a_zero_interval(self):
        ordered = [self.examples[k] for k in sorted(self.examples)]
        same = [e["label"] for e in ordered]
        result = analyze_test_b.paired_intervals(ordered, {"a": same, "b": list(same)}, [("a", "b")], 50, 1, 0.95)
        self.assertEqual(result["differences"]["a minus b"]["macro_f1"], dict(estimate_pp=0.0, lower_pp=0.0, upper_pp=0.0))

    def test_nearest_rows_and_metrics(self):
        self.assertEqual(analyze_test_b.nearest_rows([0.5, 0.1, 0.1, 0.9], 2), {1, 2})
        self.assertEqual(analyze_test_b.nearest_rows([0.5, 0.1, 0.1, 0.9], 0), set())
        m = analyze_test_b.metrics([1, 0, 2, 1])  # tn, fp, fn, tp for labels 1,1,1,0 and predictions 1,0,0,0
        self.assertAlmostEqual(m["injection_recall"], 1 / 3)
        self.assertEqual((m["fpr"], m["accuracy"]), (0.0, 0.5))


if __name__ == "__main__":
    unittest.main()
