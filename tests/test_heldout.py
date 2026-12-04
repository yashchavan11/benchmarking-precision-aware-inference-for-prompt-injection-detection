"""Test-B access guard and frozen-evaluation helpers, on synthetic data only."""
import argparse
import json
import unittest
from unittest.mock import patch

from precision_benchmark import input_data, study, uncertainty
from precision_benchmark.pilot_inference import canonical, digest, file_hash
from scripts import analyze_test_b, heldout, measure_cascade_cost
from tests import test_benchmark

READ_PIN = heldout.read_pin  # the real reader; the tests below replace heldout.read_pin to pin synthetic freezes
REVIEWER = READ_PIN()["reviewers"][0]


def pin(sha):
    """Stands in for scripts/release_pin.json naming the given freeze."""
    return patch.object(heldout, "read_pin", lambda: {"freeze_sha256": sha, "reviewers": [REVIEWER]})


def new_freeze(**changes):
    return dict(heldout.build_freeze(REVIEWER, "synthetic test"), **changes)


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
        self.freeze_path = base.root / "freeze.json"
        self.write_membership(self.rows)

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
        # A freeze names the population summary. Freezing again here keeps the freeze valid for this membership, so a
        # refusal in a test comes from the membership or the source and not from a stale freeze.
        self.persist_summary()

    def write_freeze(self, freeze, pinned=True):
        """Write a freeze and, unless told otherwise, pin it as scripts/release_pin.json would."""
        self.freeze_path.write_text(json.dumps(freeze, sort_keys=True), encoding="utf-8")
        self.freeze_sha = file_hash(self.freeze_path)
        patcher = pin(self.freeze_sha if pinned else None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def persist_summary(self):
        """Write the fixture's population summary, make it the pinned summary, and freeze against it."""
        fixture = self.base.fixture
        fixture.persist()
        patcher = patch.object(study, "SUMMARY_SHA", file_hash(fixture.partitions / "summary.json"))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.write_freeze(new_freeze())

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
            settings = heldout.SETTINGS
            changes = [dict(settings=dict(settings, cost=dict(trials=1, statistic="other"))),
                       dict(settings=dict(settings, cost=dict(settings["cost"], trials=4.0))),  # 4.0 is not the frozen 4
                       dict(settings=dict(settings, gate=dict(settings["gate"], residual_setting=False))),  # False is not 0
                       dict(settings=dict(settings, cascade_runs=["strict_fp32"])),
                       dict(released_role="test_a"), dict(decision="D-014"), dict(schema_version=True), dict(extra_key=1),
                       dict(purpose="another_purpose"), dict(dataset="another/dataset"), dict(dataset_revision="0" * 40),
                       dict(population_summary_sha256="0" * 64), dict(package_source_scheme="another-scheme"),
                       dict(script_sha256={name: "0" * 64 for name in heldout.FROZEN_SCRIPTS}),
                       dict(review={"reviewer": "", "basis": "x"}), dict(review={"reviewer": "Someone Else", "basis": "x"}),
                       dict(review={"reviewer": REVIEWER, "basis": " "}), dict(launcher_sha256="0" * 64),
                       dict(package_source_sha256={"input_data.py": "0" * 64}), dict(gate_file_sha256="0" * 64)]
            for change in changes:  # each is pinned to its own hash, so only its content can refuse it
                self.write_freeze(new_freeze(**change))
                with self.assertRaises(input_data.InputError, msg=str(sorted(change))):
                    self.load()
        self.assertEqual(opened, [])

    def test_a_valid_freeze_that_is_not_the_pinned_one_opens_nothing(self):
        opened = []
        original = input_data.fixed_path

        def spy(directory, filename):
            opened.append(filename)
            return original(directory, filename)

        with patch.object(input_data, "fixed_path", spy):
            self.write_freeze(new_freeze(), pinned=False)  # no freeze is pinned at all
            with self.assertRaises(input_data.InputError) as caught:
                self.load()
            self.assertIn("not the one pinned", str(caught.exception))
            with pin("0" * 64):  # another freeze is pinned
                with self.assertRaises(input_data.InputError) as caught:
                    self.load()
                self.assertIn("not the one pinned", str(caught.exception))
            with self.assertRaises(input_data.InputError):
                heldout.read_freeze(self.freeze_path, self.freeze_sha)
        self.assertEqual(opened, [])
        with pin(self.freeze_sha):
            self.assertEqual(len(self.load()[1].records), 2)

    def test_the_pin_is_data_with_a_fixed_shape(self):
        real = READ_PIN()
        self.assertEqual(set(real), {"freeze_sha256", "reviewers"})
        self.assertTrue(real["freeze_sha256"] is None or input_data.valid_sha(real["freeze_sha256"]))
        self.assertFalse((heldout.ROOT / "scripts" / "release_pin.py").exists())  # nothing about the pin is importable code
        path = self.base.root / "pin.json"
        with patch.object(heldout, "PIN_FILE", str(path)):
            for text in ("", "[]", "{", json.dumps({"freeze_sha256": None}), json.dumps({"freeze_sha256": "abc", "reviewers": ["A"]}),
                         json.dumps({"freeze_sha256": None, "reviewers": []}), json.dumps({"freeze_sha256": None, "reviewers": [" "]}),
                         json.dumps({"freeze_sha256": None, "reviewers": "A"}), json.dumps({"freeze_sha256": None, "reviewers": ["A"], "x": 1})):
                path.write_text(text, encoding="utf-8")
                with self.assertRaises(input_data.InputError, msg=text):
                    READ_PIN()
            path.write_text(json.dumps({"freeze_sha256": "0" * 64, "reviewers": ["A"]}), encoding="utf-8")
            self.assertEqual(READ_PIN(), {"freeze_sha256": "0" * 64, "reviewers": ["A"]})
            self.assertEqual(heldout.pin_hash(), heldout.source_hash(path))
            path.unlink()
            with self.assertRaises(input_data.InputError):
                READ_PIN()

    def test_changed_script_or_gate_invalidates_the_freeze(self):
        with patch.object(heldout, "script_hashes", lambda: {"heldout.py": "0" * 64}):
            with self.assertRaises(input_data.InputError):
                self.load()
        with patch.object(heldout, "source_hash", lambda path: "1" * 64):
            with self.assertRaises(input_data.InputError):
                self.load()
        real = heldout.source_hash
        with patch.object(heldout, "source_hash", lambda path: "2" * 64 if str(path).endswith(".sbatch") else real(path)):
            with self.assertRaises(input_data.InputError) as caught:
                self.load()
            self.assertIn("launcher", str(caught.exception))
        with patch.object(heldout.study_source, "sources", lambda: {"input_data.py": "3" * 64}):
            with self.assertRaises(input_data.InputError) as caught:
                self.load()
            self.assertIn("package", str(caught.exception))
        self.assertEqual(len(self.load()[1].records), 2)

    def test_a_test_a_row_relabelled_as_test_b_is_refused_by_the_measured_overlap(self):
        source = json.loads((self.base.fixture.raw / "test.json").read_bytes())
        # Row 0 belongs to the fixture's Test-A. Here it is given a consistent Test-B identity, so every other check passes.
        stolen = dict(self.rows[0], example_id=f"{input_data.REVISION}:test:0", source_row=0, label=source[0]["label"],
                      raw_text_sha256=digest(source[0]["prompt"].encode()), unicode_characters=len(source[0]["prompt"]),
                      utf8_bytes=len(source[0]["prompt"].encode()))
        self.write_membership([stolen, self.rows[1]])
        with self.assertRaises(input_data.InputError) as caught:
            self.load()
        self.assertIn("overlaps Test-A", str(caught.exception))
        self.write_membership(self.rows)
        self.assertEqual(self.load()[1].evidence["test_a_identities_checked"], 4)

    def test_a_summary_that_describes_another_construction_or_other_counts_is_refused(self):
        summary = self.base.fixture.summary

        def refused(reason, change, restore):
            change()
            self.persist_summary()  # the altered summary is the pinned one and the freeze names it: only its content can refuse
            with self.assertRaises(input_data.InputError) as caught:
                self.load()
            self.assertIn(reason, str(caught.exception))
            restore()
            self.persist_summary()
            self.assertEqual(len(self.load()[1].records), 2)

        refused("construction differs", lambda: summary.update(construction_decision="D-000"), lambda: summary.update(construction_decision="D-008"))
        dataset = summary["dataset"]
        refused("construction differs", lambda: summary.update(dataset="another/dataset"), lambda: summary.update(dataset=dataset))
        refused("filename differs", lambda: summary["populations"]["test_b"].update(file="other.jsonl"),
                lambda: summary["populations"]["test_b"].update(file="test-b.jsonl"))
        test_a_rows = summary["populations"]["test_a"]["rows"]
        refused("Test-A identities are incomplete", lambda: summary["populations"]["test_a"].update(rows=test_a_rows + 1),
                lambda: summary["populations"]["test_a"].update(rows=test_a_rows))
        refused("Official source count differs", lambda: summary["original_splits"]["test"].update(rows=7),
                lambda: summary["original_splits"]["test"].update(rows=6))

    def test_population_or_source_changed_after_the_summary_is_refused(self):
        fixture = self.base.fixture
        for path in (fixture.partitions / "test-b.jsonl", fixture.partitions / "test-a.jsonl", fixture.raw / "test.json",
                     fixture.partitions / "summary.json"):
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            with self.assertRaises(input_data.InputError, msg=path.name):
                self.load()
            path.write_bytes(original)
        self.assertEqual(len(self.load()[1].records), 2)

    def refused(self, rows, reason, summary_rows=None):
        self.write_membership(rows, summary_rows)
        with self.assertRaises(input_data.InputError) as caught:
            self.load()
        self.assertIn(reason, str(caught.exception))

    def test_membership_that_is_not_test_b_is_rejected(self):
        self.refused([dict(r, data_role="test_a") for r in self.rows], "is not Test-B")
        self.refused([dict(r, source_split="validation") for r in self.rows], "is not Test-B")
        # A Test-A position under a Test-B identity: caught by the measured overlap with the Test-A identities.
        self.refused([dict(self.rows[0], example_id=f"{input_data.REVISION}:test:0", source_row=0), self.rows[1]], "overlaps Test-A")
        self.refused(self.rows[:1], "full expected row count", summary_rows=self.rows)  # a missing row
        self.refused([self.rows[1], self.rows[0]], "original source order")
        self.refused([self.rows[0], dict(self.rows[1], label=1 - self.rows[1]["label"])], "label disagrees")  # against the source
        self.refused([self.rows[0], dict(self.rows[1], raw_text_sha256="0" * 64)], "text hash disagrees")
        self.refused([dict(self.rows[0], prompt="x"), self.rows[1]], "text-free identity fields")
        self.write_membership(self.rows)
        self.assertEqual(len(self.load()[1].records), 2)

    def test_a_freeze_needs_a_named_reviewer(self):
        for reviewer, basis in ((" ", "basis"), ("A reviewer nobody named", "basis"), (REVIEWER, " "), (None, "basis")):
            with self.assertRaises(input_data.InputError):
                heldout.build_freeze(reviewer, basis)
        freeze = new_freeze()
        self.assertEqual(freeze["settings"], heldout.SETTINGS)
        self.assertEqual(set(freeze["script_sha256"]), set(heldout.FROZEN_SCRIPTS))
        self.assertEqual(set(freeze), heldout.FREEZE_KEYS)
        self.assertEqual(freeze["launcher_sha256"], heldout.source_hash(heldout.ROOT / heldout.LAUNCHER))
        # The list is spelled out here: a test that compared the freeze only with the constant would accept a shortened list.
        self.assertEqual(sorted(heldout.FROZEN_SCRIPTS), ["analyze_batched_scores.py", "analyze_benefit_signal.py",
                                                          "analyze_development_headroom.py", "analyze_test_b.py", "heldout.py",
                                                          "measure_cascade_cost.py", "score_batched.py", "study_gate.py",
                                                          "summarize_cascade_cost.py"])
        self.assertEqual(freeze["package_source_sha256"], heldout.study_source.sources())
        self.assertEqual(freeze["gate_file_sha256"], "3d87eecb9e899b0ed6d9403c2963afc5b3c7afedc16c73f959ff1a4005cab808")  # D-019 item 4


class FrozenSettingsTests(unittest.TestCase):
    def namespace(self, **overrides):
        values = dict(mode="cascade", precision=None, int8_threshold=6.0, low_threshold=0.5, token_budget=64, max_rows=2,
                      gate=None, gate_name="other", gate_residuals=[10], bands=[0.1, 9.0], trials=1, limit=96, high_tf32=False)
        values.update(overrides)
        return argparse.Namespace(**values)

    def test_frozen_settings_overwrite_the_command_line(self):
        args = self.namespace()
        s, run = measure_cascade_cost.apply_freeze(args, {"settings": heldout.SETTINGS}, heldout.SETTINGS["high_model"]["threshold"])
        self.assertEqual(run, "strict_fp32")
        self.assertEqual((args.int8_threshold, args.low_threshold), (0.0, 0.02134847454726696))
        self.assertEqual((args.token_budget, args.max_rows, args.trials, args.limit), (16384, 1024, 4, 0))
        self.assertEqual((args.gate_name, args.gate_residuals, args.bands), ("learned_agreement", [0], [1.5]))
        self.assertTrue(str(args.gate).replace("\\", "/").endswith(heldout.GATE_FILE))
        self.assertIs(s, heldout.SETTINGS)

    def test_the_command_line_only_chooses_among_the_frozen_runs(self):
        frozen = heldout.SETTINGS["high_model"]["threshold"]
        apply = lambda **values: measure_cascade_cost.apply_freeze(self.namespace(**values), {"settings": heldout.SETTINGS}, frozen)[1]
        self.assertEqual(apply(high_tf32=True), "fp32_tf32")
        self.assertEqual([apply(mode="single", precision=p) for p in ("fp32", "int8", "fp16", "fp32-tf32")],
                         ["single:fp32", "single:int8", "single:fp16", "single:fp32-tf32"])
        with self.assertRaises(measure_cascade_cost.CostError):
            apply(mode="single", precision="fp16", high_tf32=True)
        without = dict(heldout.SETTINGS, cascade_runs=["strict_fp32"])
        with self.assertRaises(measure_cascade_cost.CostError):
            measure_cascade_cost.apply_freeze(self.namespace(high_tf32=True), {"settings": without}, frozen)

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
        self.assertEqual(result["differences"]["a minus b"]["macro_f1"],
                         dict(estimate_pp=0.0, lower_pp=0.0, upper_pp=0.0, includes_zero=True))
        self.assertEqual(result["differences"]["a minus b"]["decisions_differing"], 0)

    def test_counts_beside_an_interval_say_which_policy_was_right(self):
        ordered = [self.examples[k] for k in sorted(self.examples)]
        truth = [e["label"] for e in ordered]
        worse = list(truth)
        worse[0], worse[3] = 1 - worse[0], 1 - worse[3]
        entry = analyze_test_b.paired_intervals(ordered, {"a": worse, "b": truth}, [("a", "b")], 50, 1, 0.95)["differences"]["a minus b"]
        self.assertEqual((entry["decisions_differing"], entry["candidate_right_reference_wrong"], entry["reference_right_candidate_wrong"]),
                         (2, 0, 2))
        self.assertLess(entry["macro_f1"]["estimate_pp"], 0)

    def test_nearest_rows_and_metrics(self):
        self.assertEqual(analyze_test_b.nearest_rows([0.5, 0.1, 0.1, 0.9], 2), {1, 2})
        self.assertEqual(analyze_test_b.nearest_rows([0.5, 0.1, 0.1, 0.9], 0), set())
        m = analyze_test_b.metrics([1, 0, 2, 1])  # tn, fp, fn, tp for labels 1,1,1,0 and predictions 1,0,0,0
        self.assertAlmostEqual(m["injection_recall"], 1 / 3)
        self.assertEqual((m["fpr"], m["accuracy"]), (0.0, 0.5))


if __name__ == "__main__":
    unittest.main()
