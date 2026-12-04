"""The frozen release path: the flags that choose a rehearsal or the Test-B release, the order of
the checks before Test-B is opened, and the analysis of the records a frozen run writes.

Synthetic data only. No model, GPU or dataset file is used; Test-B access is replaced by a mock.
"""
import argparse
import contextlib
import io
import json
import math
import os
from pathlib import Path
import random
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from precision_benchmark import input_data, pilot_inference, tokenizer_audit
from precision_benchmark.pilot_inference import file_hash
from scripts import analyze_development_headroom as headroom
from scripts import analyze_test_b, heldout, release_pin, score_batched, summarize_cascade_cost
from scripts import measure_cascade_cost as cost

S = heldout.SETTINGS
FROZEN, LOW = S["high_model"]["threshold"], S["low_model"]["operating_threshold"]
GATE_KEY, BAND_KEY = "gate<=0", "1.5"
PLAN = "a" * 64


class Opened(Exception):
    """Raised by the mock that stands in for the Test-B loader."""


def pinned_freeze(case, directory):
    """Write a valid freeze into the directory and pin it for the duration of the test."""
    path = Path(directory) / "freeze.json"
    path.write_text(json.dumps(heldout.build_freeze(release_pin.REVIEWERS[0], "synthetic test"), sort_keys=True), encoding="utf-8")
    patcher = patch.object(release_pin, "FREEZE_SHA256", file_hash(path))
    patcher.start()
    case.addCleanup(patcher.stop)
    return path, file_hash(path)


class ReleaseFlagTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.freeze_path, self.freeze_sha = pinned_freeze(self, self.root)
        self.test_b = MagicMock(side_effect=Opened())
        self.development = MagicMock(side_effect=AssertionError("no development data in these tests"))
        for target, name, mock in ((heldout, "load_test_b", self.test_b), (input_data, "load_development", self.development)):
            patcher = patch.object(target, name, mock)
            patcher.start()
            self.addCleanup(patcher.stop)

    def paths(self):
        return ["--output", str(self.root / "out"), "--assets", str(self.root / "assets"), "--checkpoint", str(self.root / "model.safetensors"),
                "--access", str(self.root / "access.json"), "--partitions", str(self.root / "partitions"), "--raw-dir", str(self.root / "raw")]

    def frozen(self):
        return ["--freeze", str(self.freeze_path), "--freeze-sha", self.freeze_sha]

    def main(self, *arguments):
        """Exit code of the command line; a usage error counts as its exit code."""
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            try:
                return cost.main(self.paths() + ["--mode", "cascade"] + list(arguments))
            except SystemExit as stop:
                return stop.code

    def nothing_opened(self):
        self.assertEqual((self.test_b.call_count, self.development.call_count), (0, 0))
        self.assertFalse((self.root / "out").exists())

    def test_a_frozen_run_needs_exactly_one_explicit_target(self):
        for arguments in ([], ["--rehearsal-role", ""], ["--rehearsal-role", "test_b"], ["--rehearsal-role", "test_a"],
                          ["--rehearsal-role", "eligible_validation", "--release-test-b"], ["--release-test-b", "--rehearsal-role", ""]):
            self.assertEqual(self.main(*self.frozen(), *arguments), 2, arguments)
            self.nothing_opened()

    def test_release_and_rehearsal_need_a_freeze(self):
        for arguments in (["--release-test-b"], ["--rehearsal-role", "eligible_validation"], ["--freeze", str(self.freeze_path)],
                          ["--freeze-sha", self.freeze_sha, "--release-test-b"], ["--roles", "test_b"], ["--roles", "test_a"],
                          ["--roles", "eligible_validation", "test_b"]):
            self.assertEqual(self.main("--low-threshold", "0.5", *arguments), 2, arguments)
            self.nothing_opened()

    def namespace(self, **overrides):
        values = dict(output=self.root / "out", assets=self.root / "assets", checkpoint=self.root / "model.safetensors",
                      access=self.root / "access.json", partitions=self.root / "partitions", raw_dir=self.root / "raw", mode="cascade",
                      precision=None, int8_threshold=0.0, low_threshold=None, bands=[1.5], gate=None, gate_name="learned_agreement",
                      gate_residuals=[0], high_tf32=False, freeze=self.freeze_path, freeze_sha=self.freeze_sha, rehearsal_role=None,
                      release_test_b=False, roles=list(score_batched.ROLES), token_budget=16384, max_rows=1024, trials=4,
                      device="cuda:0", limit=0)
        values.update(overrides)
        return argparse.Namespace(**values)

    def test_the_run_itself_refuses_what_the_command_line_refuses(self):
        # The same cases, handed to run() directly: the guard does not depend on the argument parser.
        for overrides in (dict(), dict(rehearsal_role=""), dict(rehearsal_role="test_b"), dict(release_test_b="yes"),
                          dict(release_test_b=1), dict(release_test_b=True, rehearsal_role="eligible_validation"),
                          dict(release_test_b=True, rehearsal_role="")):
            with self.assertRaises(cost.CostError, msg=str(overrides)):
                cost.run(self.namespace(**overrides))
            self.nothing_opened()
        for overrides in (dict(freeze=None, freeze_sha=None, release_test_b=True, low_threshold=0.5),
                          dict(freeze=None, freeze_sha=None, rehearsal_role="eligible_validation", low_threshold=0.5),
                          dict(freeze=None, freeze_sha=None, roles=["test_b"], low_threshold=0.5)):
            with self.assertRaises(cost.CostError, msg=str(overrides)):
                cost.run(self.namespace(**overrides))
            self.nothing_opened()

    def test_an_unpinned_or_altered_freeze_refuses_the_release(self):
        with patch.object(release_pin, "FREEZE_SHA256", None):
            with self.assertRaises(input_data.InputError):
                cost.run(self.namespace(release_test_b=True))
        with self.assertRaises(input_data.InputError):
            cost.run(self.namespace(release_test_b=True, freeze_sha="0" * 64))
        with patch.object(heldout, "script_hashes", lambda: {"heldout.py": "0" * 64}):
            with self.assertRaises(input_data.InputError):
                cost.run(self.namespace(release_test_b=True))
        self.nothing_opened()

    def release(self, gpu_name, cublas=heldout.REQUIRED_CUBLAS, **overrides):
        """Run the release with the assets and checkpoint checks passing and a GPU of the given name."""
        torch = MagicMock()
        torch.cuda.get_device_properties.return_value.name = gpu_name
        environment = {k: v for k, v in os.environ.items() if k != "CUBLAS_WORKSPACE_CONFIG"}
        if cublas is not None:
            environment["CUBLAS_WORKSPACE_CONFIG"] = cublas
        with patch.dict(os.environ, environment, clear=True), patch.dict(sys.modules, {"torch": torch}), \
                patch.object(tokenizer_audit, "verify_assets", lambda assets: ({"config.json": {}}, None)), \
                patch.object(pilot_inference, "verify_checkpoint", lambda checkpoint, assets: {}):
            return cost.run(self.namespace(release_test_b=True, **overrides))

    def test_test_b_is_opened_only_after_the_environment_and_the_gpu_are_checked(self):
        for cublas in (None, ":16:8"):
            with self.assertRaises(cost.CostError) as caught:
                self.release("NVIDIA A100 80GB PCIe", cublas=cublas)
            self.assertIn("CUBLAS_WORKSPACE_CONFIG", str(caught.exception))
            self.nothing_opened()
        for name in ("NVIDIA A100-SXM4-40GB", "NVIDIA H100 80GB HBM3", "NVIDIA GeForce RTX 4090"):
            with self.assertRaises(cost.CostError) as caught:
                self.release(name)
            self.assertIn("A100 80GB", str(caught.exception))
            self.nothing_opened()
        with self.assertRaises(cost.CostError):  # a policy the freeze does not list
            self.release("NVIDIA A100 80GB PCIe", mode="single", precision="fp16", high_tf32=True)
        self.nothing_opened()
        # Only with every check passed does the run reach the Test-B loader, with the freeze and its hash.
        with self.assertRaises(Opened):
            self.release("NVIDIA A100 80GB PCIe")
        self.test_b.assert_called_once_with(self.freeze_path, self.freeze_sha, self.root / "partitions", self.root / "raw")
        self.assertEqual(self.development.call_count, 0)

    def test_a_rehearsal_never_reaches_the_test_b_loader(self):
        torch = MagicMock()
        torch.cuda.get_device_properties.return_value.name = "NVIDIA A100 80GB PCIe"
        self.development.side_effect = Opened()
        with patch.dict(os.environ, {"CUBLAS_WORKSPACE_CONFIG": heldout.REQUIRED_CUBLAS}), patch.dict(sys.modules, {"torch": torch}), \
                patch.object(tokenizer_audit, "verify_assets", lambda assets: ({"config.json": {}}, None)), \
                patch.object(pilot_inference, "verify_checkpoint", lambda checkpoint, assets: {}):
            with self.assertRaises(Opened):
                cost.run(self.namespace(rehearsal_role="eligible_validation"))
        self.assertEqual(self.test_b.call_count, 0)
        self.assertEqual(self.development.call_args.args[0], "eligible_validation")


def sigmoid(value):
    return 1 / (1 + math.exp(-value))


def synthetic(rows=90, seed=3):
    """Text-free example rows with low-model margins and FP32 scores that mostly agree and are mostly right."""
    rng = random.Random(seed)
    center, high_center = headroom.logit(LOW), headroom.logit(FROZEN)
    examples, low_margins, fp32_scores = [], [], []
    for i in range(rows):
        label = i % 2
        side = (1 if label else -1) * (1 if rng.random() < 0.85 else -1)
        strength = side * rng.uniform(0.1, 7.0)
        group = i if i >= 8 else i % 4  # the first eight rows form four exact-text groups of two
        examples.append(dict(example_id="rev:test:%03d" % i, label=label, raw_text_sha256="%064x" % group,
                             effective_tokens=rng.randint(5, 600), truncated=False))
        low_margins.append(center + strength + rng.gauss(0, 0.7))
        fp32_scores.append(sigmoid(high_center + strength))
    return examples, low_margins, fp32_scores


def routing(examples, low_margins):
    gate = json.loads((heldout.ROOT / heldout.GATE_FILE).read_bytes())["gates"][S["gate"]["name"]]
    center = headroom.logit(LOW)
    values = cost.gate_scores(gate, low_margins, [e["effective_tokens"] for e in examples], [e["truncated"] for e in examples], center)
    everything = range(len(examples))
    return {GATE_KEY: [i for i in everything if values[i] >= S["gate"]["score_threshold"]],
            BAND_KEY: [i for i in everything if abs(low_margins[i] - center) <= S["baselines"]["confidence_band_logits"]]}


def finish(folder, record, role, examples, predictions):
    folder.mkdir(parents=True)
    for name, rows in (("examples", examples), ("predictions", predictions)):
        (folder / f"{name}-{role}.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf-8", newline="\n")
    record["files"] = {path.name: file_hash(path) for path in sorted(folder.glob("*.jsonl"))}
    (folder / "cost.json").write_text(json.dumps(record), encoding="utf-8")
    return folder


def base_record(mode, role, run, freeze, freeze_sha):
    held_out = role == heldout.ROLE
    return dict(purpose=cost.PURPOSE, status="complete", mode=mode, limited_to_first_rows=None, frozen_fp32_threshold=FROZEN,
                batching=dict(token_budget=16384, max_rows=1024, policy="synthetic"), trials=4,
                package_source_sha256=freeze["package_source_sha256"], cublas_workspace_config=heldout.REQUIRED_CUBLAS,
                position_ids_explicit=True, environment=dict(gpu_name="synthetic"),
                freeze=dict(sha256=freeze_sha, decision="D-019", run=run, rehearsal_role=None if held_out else role, held_out_release=held_out))


def write_cascade(folder, role, data, freeze, freeze_sha, tf32=False, escalation=None):
    """A cascade record built with the cost script's own bookkeeping. `escalation` overrides escalation-pass scores by row."""
    examples, low_margins, fp32_scores = data
    labels = [e["label"] for e in examples]
    low_scores = [sigmoid(m) for m in low_margins]
    low_pred, high_pred = [int(v >= LOW) for v in low_scores], [int(v >= FROZEN) for v in fp32_scores]
    bands, executed = {}, [dict() for _ in examples]
    for key, routed in routing(examples, low_margins).items():
        scores = {i: (escalation or {}).get(i, fp32_scores[i]) for i in routed}
        final, mismatched, _ = cost.assemble(low_pred, routed, scores, {i: 0.0 for i in routed}, fp32_scores, [0.0] * len(examples), FROZEN)
        bands[key] = dict(routed=len(routed), route_rate=len(routed) / len(examples), selection_seconds=0.01, cascade_forward_seconds=4.0,
                          cascade_wall_seconds=4.4, time_relative_to_always_fp32=0.4, cascade_peak_allocated_bytes=5 * 2 ** 30,
                          escalated_decisions_differing_from_the_full_high_pass=mismatched, **cost.decisions_quality(labels, final, high_pred))
        for i in routed:
            executed[i][key] = scores[i]
    trial = dict(bands=bands, always_low=cost.decisions_quality(labels, low_pred, high_pred),
                 always_fp32=cost.decisions_quality(labels, high_pred, high_pred), high_forward_seconds=10.0, high_wall_seconds=11.0,
                 low_forward_seconds=3.0, low_wall_seconds=3.3, always_low_time_relative_to_always_fp32=0.3)
    record = base_record("cascade", role, "fp32_tf32" if tf32 else "strict_fp32", freeze, freeze_sha)
    record.update(low=dict(precision="int8", int8_outlier_threshold=0.0, int8_modules_set=196, operating_threshold=LOW,
                           operating_logit=headroom.logit(LOW)),
                  high=dict(precision="fp32", tf32_matmul=tf32), bands_logits=[1.5],
                  gate=dict(name=S["gate"]["name"], score_thresholds={GATE_KEY: S["gate"]["score_threshold"]}),
                  memory_after_loading_low=dict(allocated_bytes=2 ** 30), memory_after_loading_both=dict(allocated_bytes=3 * 2 ** 30),
                  roles={role: dict(rows=len(examples), batch_plan_sha256=PLAN, trials=[dict(trial, trial=t) for t in range(4)])})
    predictions = [dict(example_id=e["example_id"], low_score=low_scores[i], low_margin=low_margins[i], fp32_score=fp32_scores[i],
                        escalated=executed[i]) for i, e in enumerate(examples)]
    return finish(Path(folder), record, role, examples, predictions)


def write_single(folder, role, data, freeze, freeze_sha, precision, shift=0.0):
    examples, _, fp32_scores = data
    scores = [sigmoid(headroom.logit(v) + shift) for v in fp32_scores]
    quality = headroom.quality([e["label"] for e in examples], [int(v >= FROZEN) for v in scores])
    record = base_record("single", role, "single:" + precision, freeze, freeze_sha)
    record.update(precision=precision, tf32_matmul=precision == "fp32-tf32", int8_outlier_threshold=0.0 if precision == "int8" else None,
                  int8_modules_set=196 if precision == "int8" else None,
                  roles={role: dict(rows=len(examples), batch_plan_sha256=PLAN, median_forward_seconds=2.5, median_wall_seconds=2.8,
                                    quality_trial_0=quality, trials=[dict(peak_allocated_bytes=3 * 2 ** 30)] * 4)})
    predictions = [dict(example_id=e["example_id"], score=scores[i], margin=headroom.logit(scores[i])) for i, e in enumerate(examples)]
    return finish(Path(folder), record, role, examples, predictions)


class FrozenAnalysisTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.freeze_path, self.freeze_sha = pinned_freeze(self, self.root)
        self.freeze = json.loads(self.freeze_path.read_bytes())
        self.data = synthetic()

    def records(self, role, name="run", **cascade):
        root = self.root / name
        return dict(cascade=write_cascade(root / "strict", role, self.data, self.freeze, self.freeze_sha, **cascade),
                    tf32=write_cascade(root / "tf32", role, self.data, self.freeze, self.freeze_sha, tf32=True),
                    fp16=write_single(root / "fp16", role, self.data, self.freeze, self.freeze_sha, "fp16", shift=0.02),
                    with_tf32=write_single(root / "with-tf32", role, self.data, self.freeze, self.freeze_sha, "fp32-tf32", shift=-0.01))

    def analyze(self, role, cascade, tf32=None, single=(), **options):
        return analyze_test_b.analyze(argparse.Namespace(freeze=self.freeze_path, cascade=cascade, cascade_tf32=tf32, single=list(single),
                                                         role=role, output=None, **options))

    def test_a_rehearsal_is_analysed_from_the_executed_decisions(self):
        r = self.records("eligible_validation")
        result = self.analyze("eligible_validation", r["cascade"], r["tf32"], [r["fp16"], r["with_tf32"]])
        examples, low_margins, fp32_scores = self.data
        routed = set(routing(examples, low_margins)[GATE_KEY])
        self.assertTrue(0 < len(routed) < len(examples))  # the synthetic rows exercise both branches of the gate
        labels = [e["label"] for e in examples]
        low = [int(sigmoid(m) >= LOW) for m in low_margins]
        high = [int(v >= FROZEN) for v in fp32_scores]
        gated = [high[i] if i in routed else low[i] for i in range(len(examples))]
        row = result["policies"]["gated_learned"]
        self.assertEqual((row["rows_escalated"], row["decisions_differing_from_fp32"]), (len(routed), sum(a != b for a, b in zip(gated, high))))
        self.assertEqual(row["helpful_escalations"], sum(1 for i in routed if low[i] != labels[i] == high[i]))
        self.assertEqual(row["harmful_escalations"], sum(1 for i in routed if low[i] == labels[i] != high[i]))
        self.assertEqual(result["policies"]["always_int8"]["decisions_differing_from_fp32"], sum(a != b for a, b in zip(low, high)))
        test = result["confirmatory_test"]
        expected = 100 * (headroom.quality(labels, gated)["macro_f1"] - headroom.quality(labels, high)["macro_f1"])
        self.assertAlmostEqual(test["estimate_pp"], expected, places=9)
        self.assertEqual(test["lower_end_above_minus_margin"], test["lower_pp"] > -S["analysis"]["non_inferiority_margin_points"])
        self.assertEqual(test["verdict"].endswith("not shown"), not test["lower_end_above_minus_margin"])
        self.assertEqual(result["intervals"]["replicates"], S["analysis"]["bootstrap"]["replicates"])
        self.assertFalse(result["held_out"])
        self.assertEqual(result["missing_secondary_records"], [])
        self.assertEqual(row["escalated_rows_deciding_differently_from_the_full_pass"], 0)
        self.assertNotIn("escalated_rows_deciding_differently_from_the_full_pass", result["policies"]["gated_confidence_matched"])
        self.assertEqual(result["policies"]["oracle_agreement"]["decisions_differing_from_fp32"], 0)
        self.assertEqual(result["secondary_tf32_cascade"]["gated_learned_tf32"]["rows_escalated"], len(routed))
        text = analyze_test_b.markdown(result)
        self.assertIn("REHEARSAL on eligible_validation", text)
        self.assertNotIn("Test-B, held out", text)
        self.assertEqual(text.count("**Result:"), 1)  # one confirmatory test

    def test_an_escalated_row_takes_the_score_its_escalation_pass_returned(self):
        examples, low_margins, fp32_scores = self.data
        routed = routing(examples, low_margins)[GATE_KEY]
        row = routed[0]
        flipped = FROZEN / 2 if fp32_scores[row] >= FROZEN else (1 + FROZEN) / 2  # the escalation pass decides the other way
        folder = write_cascade(self.root / "flip", "eligible_validation", self.data, self.freeze, self.freeze_sha, escalation={row: flipped})
        result = self.analyze("eligible_validation", folder)
        plain = self.analyze("eligible_validation", self.records("eligible_validation")["cascade"])
        self.assertEqual(result["policies"]["gated_learned"]["decisions_differing_from_fp32"],
                         plain["policies"]["gated_learned"]["decisions_differing_from_fp32"] + 1)
        check = result["execution_checks"]["strict_fp32"]["gated_learned"]
        self.assertEqual(check["escalated_decisions_differing_from_the_full_high_pass"], 1)
        self.assertEqual(result["policies"]["gated_learned"]["escalated_rows_deciding_differently_from_the_full_pass"], 1)
        # The count is recomputed from the executed scores, so a record that states another count is refused.
        record = json.loads((folder / "cost.json").read_bytes())
        for trial in record["roles"]["eligible_validation"]["trials"]:
            trial["bands"][GATE_KEY]["escalated_decisions_differing_from_the_full_high_pass"] = 0
        (folder / "cost.json").write_text(json.dumps(record), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.analyze("eligible_validation", folder)

    def test_the_tf32_cascade_separates_gate_misses_from_batch_dependence(self):
        examples, low_margins, fp32_scores = self.data
        row = routing(examples, low_margins)[GATE_KEY][0]
        flipped = FROZEN / 2 if fp32_scores[row] >= FROZEN else (1 + FROZEN) / 2
        r = self.records("eligible_validation")
        tf32 = write_cascade(self.root / "tf32-flip", "eligible_validation", self.data, self.freeze, self.freeze_sha, tf32=True,
                             escalation={row: flipped})
        result = self.analyze("eligible_validation", r["cascade"], tf32)
        secondary = result["secondary_tf32_cascade"]["gated_learned_tf32"]
        self.assertEqual(secondary["escalated_rows_deciding_differently_from_the_full_pass"], 1)
        self.assertGreaterEqual(secondary["decisions_differing_from_fp32_with_tf32"], 1)
        self.assertIn("not rows it missed", analyze_test_b.markdown(result))

    def test_records_that_are_not_the_frozen_runs_are_refused(self):
        r = self.records("eligible_validation")
        refuse = lambda *args, **kwargs: self.assertRaises(ValueError, self.analyze, *args, **kwargs)
        refuse("eligible_validation", r["tf32"])  # the TF32 cascade cannot stand in for the primary cascade
        refuse("eligible_validation", r["cascade"], r["cascade"])  # nor the strict cascade for the secondary one
        refuse("eligible_validation", r["fp16"])
        refuse(heldout.ROLE, r["cascade"], r["tf32"], [r["fp16"], r["with_tf32"]])  # a rehearsal is not the held-out release
        refuse("eligible_training", r["cascade"])
        other = dict(self.freeze, frozen_at_utc="2000-01-01T00:00:00+00:00")
        elsewhere = write_cascade(self.root / "other-freeze", "eligible_validation", self.data, other, "0" * 64)
        refuse("eligible_validation", elsewhere)

        def altered(name, change):
            folder = write_cascade(self.root / name, "eligible_validation", self.data, self.freeze, self.freeze_sha)
            record = json.loads((folder / "cost.json").read_bytes())
            change(record)
            (folder / "cost.json").write_text(json.dumps(record), encoding="utf-8")
            return folder

        changes = dict(limited=lambda r: r.update(limited_to_first_rows=96), incomplete=lambda r: r.update(status="incomplete"),
                       threshold=lambda r: r.update(frozen_fp32_threshold=0.5), budget=lambda r: r["batching"].update(token_budget=4096),
                       outlier=lambda r: r["low"].update(int8_outlier_threshold=6.0), operating=lambda r: r["low"].update(operating_threshold=0.5),
                       gate=lambda r: r["gate"].update(score_thresholds={GATE_KEY: 0.0}), band=lambda r: r.update(bands_logits=[1.0, 1.5]),
                       cublas=lambda r: r.update(cublas_workspace_config=None), positions=lambda r: r.update(position_ids_explicit=None),
                       package=lambda r: r.update(package_source_sha256={}), unbound=lambda r: r.update(files={}),
                       trials=lambda r: r.update(trials=2))
        for name, change in changes.items():
            with self.assertRaises(ValueError, msg=name):
                self.analyze("eligible_validation", altered(name, change))

    def test_score_files_are_bound_to_the_record(self):
        r = self.records("eligible_validation")
        path = r["cascade"] / "predictions-eligible_validation.jsonl"
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        escalated = next(i for i, row in enumerate(rows) if GATE_KEY in row["escalated"])
        rows[escalated]["escalated"][GATE_KEY] = FROZEN / 2 if rows[escalated]["escalated"][GATE_KEY] >= FROZEN else (1 + FROZEN) / 2
        path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8", newline="\n")
        with self.assertRaises(ValueError) as caught:
            self.analyze("eligible_validation", r["cascade"])
        self.assertIn("differs from the hash", str(caught.exception))
        # With the file hash rewritten as well, the decisions no longer reproduce the counts the run recorded.
        record = json.loads((r["cascade"] / "cost.json").read_bytes())
        record["files"][path.name] = file_hash(path)
        (r["cascade"] / "cost.json").write_text(json.dumps(record), encoding="utf-8")
        with self.assertRaises(ValueError) as caught:
            self.analyze("eligible_validation", r["cascade"])
        self.assertIn("Recorded and analysed", str(caught.exception))

    def test_a_row_the_gate_would_not_escalate_cannot_be_recorded_as_escalated(self):
        r = self.records("eligible_validation")
        path = r["cascade"] / "predictions-eligible_validation.jsonl"
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        kept = next(i for i, row in enumerate(rows) if GATE_KEY not in row["escalated"])
        rows[kept]["escalated"][GATE_KEY] = rows[kept]["fp32_score"]
        path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8", newline="\n")
        record = json.loads((r["cascade"] / "cost.json").read_bytes())
        record["files"][path.name] = file_hash(path)
        (r["cascade"] / "cost.json").write_text(json.dumps(record), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.analyze("eligible_validation", r["cascade"])

    def test_single_records_must_cover_the_same_rows_and_batches(self):
        r = self.records("eligible_validation")
        fewer = (self.data[0][:-1], self.data[1][:-1], self.data[2][:-1])
        short = write_single(self.root / "short", "eligible_validation", fewer, self.freeze, self.freeze_sha, "fp16")
        with self.assertRaises(ValueError):
            self.analyze("eligible_validation", r["cascade"], None, [short])
        with self.assertRaises(ValueError):  # the same model twice
            self.analyze("eligible_validation", r["cascade"], None, [r["fp16"], r["fp16"]])
        record = json.loads((r["with_tf32"] / "cost.json").read_bytes())
        record["roles"]["eligible_validation"]["batch_plan_sha256"] = "b" * 64
        (r["with_tf32"] / "cost.json").write_text(json.dumps(record), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.analyze("eligible_validation", r["cascade"], None, [r["with_tf32"]])

    def test_the_held_out_analysis_needs_every_frozen_record(self):
        r = self.records(heldout.ROLE, name="release")
        with self.assertRaises(ValueError):
            self.analyze(heldout.ROLE, r["cascade"])
        with self.assertRaises(ValueError):
            self.analyze(heldout.ROLE, r["cascade"], r["tf32"], [r["fp16"]])
        with self.assertRaises(ValueError):
            self.analyze(heldout.ROLE, r["cascade"], None, [r["fp16"], r["with_tf32"]])
        with self.assertRaises(ValueError):  # a held-out record is not a rehearsal
            self.analyze("eligible_validation", r["cascade"])
        # A secondary record that could not be produced does not block the confirmatory result, but the output says so.
        partial = self.analyze(heldout.ROLE, r["cascade"], None, [r["fp16"]], allow_missing_secondary=True)
        self.assertEqual(partial["missing_secondary_records"], ["the FP32-with-TF32 single record", "the TF32 cascade record"])
        self.assertIn("**INCOMPLETE: not supplied: the FP32-with-TF32 single record, the TF32 cascade record.", analyze_test_b.markdown(partial))
        result = self.analyze(heldout.ROLE, r["cascade"], r["tf32"], [r["fp16"], r["with_tf32"]])
        self.assertTrue(result["held_out"])
        self.assertEqual(result["missing_secondary_records"], [])
        self.assertEqual(partial["confirmatory_test"], result["confirmatory_test"])  # the test does not depend on the secondary records
        text = analyze_test_b.markdown(result)
        self.assertIn("Test-B, held out", text)
        self.assertNotIn("REHEARSAL", text)
        self.assertEqual(set(result["policies"]), {"always_fp32", "always_int8", "gated_learned", "gated_confidence_band",
                                                   "gated_confidence_matched", "oracle_agreement", "always_fp16", "always_fp32_tf32"})

    def test_what_zero_differing_decisions_support_depends_on_the_sample_size(self):
        level, margin = 0.025, S["analysis"]["non_inferiority_margin_points"]
        # The class counts and exact-text groups the population summary publishes for a held-out split of this dataset.
        labels = [0] * 8515 + [1] * 3243
        high = [0] * 8000 + [1] * 515 + [1] * 2600 + [0] * 643  # an always-high model with errors in both classes
        z = analyze_test_b.zero_difference_supplement(labels, high, 11702, level, margin, "macro_f1")
        self.assertAlmostEqual(z["upper_bound_on_the_share_of_groups_differing"], -math.log(level) / 11702, delta=1e-7)
        self.assertEqual(z["decisions_at_that_share"], 4)
        self.assertTrue(-margin < z["worst_case_change_pp"] < 0 and z["worst_case_inside_the_margin"])
        # Brute force: the worst of every way to turn four correct decisions into errors.
        base = analyze_test_b.metrics((8000, 515, 643, 2600))["macro_f1"]
        brute = min(analyze_test_b.metrics((8000 - (4 - j), 515 + 4 - j, 643 + j, 2600 - j))["macro_f1"] for j in range(5))
        self.assertAlmostEqual(z["worst_case_change_pp"], 100 * (brute - base), places=12)
        # A thousand rows cannot support a 0.10-point margin by showing zero differences.
        small = analyze_test_b.zero_difference_supplement([0, 1] * 500, [0, 1] * 450 + [1, 0] * 50, 1000, level, margin, "macro_f1")
        self.assertEqual(small["decisions_at_that_share"], 4)
        self.assertFalse(small["worst_case_inside_the_margin"])
        # A class with fewer correct decisions than the bound still gives a worst case.
        tiny = analyze_test_b.zero_difference_supplement([0, 0, 0, 0, 1, 1], [0, 0, 0, 0, 1, 1], 6, level, margin, "macro_f1")
        self.assertLess(tiny["worst_case_change_pp"], 0)

    def test_zero_differences_are_reported_with_the_supplement(self):
        examples, low_margins, fp32_scores = self.data
        # A low model that already decides as the high model does: the gated policy cannot differ from it.
        center, high_center = headroom.logit(LOW), headroom.logit(FROZEN)
        agreeing = [center + (headroom.logit(v) - high_center) for v in fp32_scores]
        self.data = (examples, agreeing, fp32_scores)
        result = self.analyze("eligible_validation", self.records("eligible_validation", name="agree")["cascade"])
        test = result["confirmatory_test"]
        self.assertEqual((test["decisions_differing"], test["lower_pp"], test["upper_pp"]), (0, 0.0, 0.0))
        self.assertIsNotNone(test["zero_difference_supplement"])
        text = analyze_test_b.markdown(result)
        self.assertIn("Supplement, not part of the frozen rule", text)
        self.assertIn("OUTSIDE" if not test["zero_difference_supplement"]["worst_case_inside_the_margin"] else "inside", text)

    def test_the_analysis_needs_the_pinned_freeze(self):
        r = self.records("eligible_validation")
        with patch.object(release_pin, "FREEZE_SHA256", None):
            with self.assertRaises(input_data.InputError):
                self.analyze("eligible_validation", r["cascade"])

    def test_the_cost_summary_says_what_was_measured(self):
        r = self.records("eligible_validation")
        int8 = write_single(self.root / "int8", "eligible_validation", self.data, self.freeze, self.freeze_sha, "int8")
        result = summarize_cascade_cost.summarize(r["cascade"], [r["fp16"], r["with_tf32"], int8])
        self.assertIn("REHEARSAL of the frozen configuration on eligible_validation", summarize_cascade_cost.markdown(result))
        rows = {row["key"]: row for row in result["roles"]["eligible_validation"]["policies"]}
        self.assertEqual(set(rows), {"always_high", "single:fp32-tf32", "single:fp16", "single:int8", "always_low", GATE_KEY, BAND_KEY})
        self.assertAlmostEqual(rows[GATE_KEY]["time_relative_to_fp32"], 4.0 / 10.0)  # median cascade time over median always-high time
        self.assertAlmostEqual(rows["single:fp16"]["time_relative_to_fp32"], 2.5 / 10.0)
        self.assertAlmostEqual(rows[GATE_KEY]["time_relative_to_fp16"], 4.0 / 2.5)
        self.assertIn("divides by the median of FP16's own process", summarize_cascade_cost.markdown(result))
        released = self.records(heldout.ROLE, name="release")
        text = summarize_cascade_cost.markdown(summarize_cascade_cost.summarize(released["cascade"], [released["fp16"]]))
        self.assertIn("Test-B, held out", text)
        self.assertNotIn("REHEARSAL", text)
        with self.assertRaises(ValueError):  # a rehearsal record beside a held-out cascade
            summarize_cascade_cost.summarize(released["cascade"], [r["fp16"]])


if __name__ == "__main__":
    unittest.main()
