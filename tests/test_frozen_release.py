"""The frozen release path: the flags that choose a rehearsal or the Test-B release, the order of
the checks before Test-B is opened, a whole frozen run driven with fake models, the launcher,
and the analysis of the records a frozen run writes.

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
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import MagicMock, patch

from precision_benchmark import benchmark, input_data, native_evidence, pilot_inference, tokenizer_audit
from precision_benchmark.pilot_inference import file_hash
from scripts import analyze_development_headroom as headroom
from scripts import analyze_test_b, heldout, score_batched, summarize_cascade_cost
from scripts import measure_cascade_cost as cost

S = heldout.SETTINGS
FROZEN, LOW = S["high_model"]["threshold"], S["low_model"]["operating_threshold"]
GATE_KEY, BAND_KEY = "gate<=0", "1.5"
PLAN = "a" * 64
REVIEWER = heldout.read_pin()["reviewers"][0]
LAUNCHER_SHA = heldout.source_hash(heldout.ROOT / heldout.LAUNCHER)
A100 = "NVIDIA A100 80GB PCIe"


class Opened(Exception):
    """Raised by the mock that stands in for the Test-B loader."""


def pinned_freeze(case, directory):
    """Write a valid freeze into the directory and pin it for the duration of the test."""
    path = Path(directory) / "freeze.json"
    path.write_text(json.dumps(heldout.build_freeze(REVIEWER, "synthetic test"), sort_keys=True), encoding="utf-8")
    sha = file_hash(path)
    patcher = patch.object(heldout, "read_pin", lambda: {"freeze_sha256": sha, "reviewers": [REVIEWER]})
    patcher.start()
    case.addCleanup(patcher.stop)
    return path, sha


def passing_environment(gpu=A100, environment=None, torch=None, assets=None, checkpoint=None, software=True):
    """Patches under which every check before the data is opened passes. A test then breaks exactly one of them."""
    if torch is None:
        torch = MagicMock()
        torch.cuda.get_device_properties.return_value.name = gpu
    values = {k: v for k, v in os.environ.items() if k not in ("CUBLAS_WORKSPACE_CONFIG", "PAI_LAUNCHER_SHA256") + cost.TF32_OVERRIDES}
    values.update(CUBLAS_WORKSPACE_CONFIG=heldout.REQUIRED_CUBLAS, PAI_LAUNCHER_SHA256=LAUNCHER_SHA)
    for name, value in (environment or {}).items():
        if value is None:
            values.pop(name, None)
        else:
            values[name] = value
    return [patch.dict(os.environ, values, clear=True), patch.dict(sys.modules, {"torch": torch}),
            patch.object(tokenizer_audit, "verify_assets", assets or (lambda path: ({"config.json": {}}, None))),
            patch.object(pilot_inference, "verify_checkpoint", checkpoint or (lambda path, assets: {"sha256": "synthetic"})),
            patch.object(cost, "software_is_pinned", lambda module: software)]


class ReleaseFlagTests(unittest.TestCase):
    """Every refusal is tested with all other checks passing, so it can only come from the guard under test."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.freeze_path, self.freeze_sha = pinned_freeze(self, self.root)
        self.test_b = MagicMock(side_effect=Opened())
        self.development = MagicMock(side_effect=Opened())
        for target, name, mock in ((heldout, "load_test_b", self.test_b), (input_data, "load_development", self.development)):
            patcher = patch.object(target, name, mock)
            patcher.start()
            self.addCleanup(patcher.stop)

    def paths(self):
        return ["--output", str(self.root / "out"), "--assets", str(self.root / "assets"), "--checkpoint", str(self.root / "model.safetensors"),
                "--access", str(self.root / "access.json"), "--partitions", str(self.root / "partitions"), "--raw-dir", str(self.root / "raw")]

    def frozen(self):
        return ["--freeze", str(self.freeze_path), "--freeze-sha", self.freeze_sha]

    def main(self, *arguments, **environment):
        """Exit code and error text of the command line, with every other check passing."""
        errors = io.StringIO()
        with contextlib.ExitStack() as stack:
            for item in passing_environment(**environment):
                stack.enter_context(item)
            stack.enter_context(contextlib.redirect_stderr(errors))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            try:
                code = cost.main(self.paths() + ["--mode", "cascade"] + list(arguments))
            except SystemExit as stop:
                code = stop.code
        return code, errors.getvalue()

    def nothing_opened(self):
        self.assertEqual((self.test_b.call_count, self.development.call_count), (0, 0))
        self.assertFalse((self.root / "out").exists())

    def test_the_harness_itself_reaches_the_loaders(self):
        # The positive control for every refusal below: with nothing broken, the release reaches the Test-B loader and a
        # rehearsal reaches the development loader.
        code, text = self.main(*self.frozen(), "--release-test-b")
        self.assertEqual((code, self.test_b.call_count, self.development.call_count), (2, 1, 0))
        self.assertIn("Opened", text)
        code, text = self.main(*self.frozen(), "--rehearsal-role", "eligible_validation")
        self.assertEqual((code, self.test_b.call_count, self.development.call_count), (2, 1, 1))
        self.assertEqual(self.development.call_args.args[0], "eligible_validation")

    def test_a_frozen_run_needs_exactly_one_explicit_target(self):
        cases = (([], "exactly one of --release-test-b and --rehearsal-role"),
                 (["--rehearsal-role", ""], "--rehearsal-role must name an eligible development role"),
                 (["--rehearsal-role", "test_b"], "--rehearsal-role must name an eligible development role"),
                 (["--rehearsal-role", "test_a"], "--rehearsal-role must name an eligible development role"),
                 (["--rehearsal-role", "eligible_validation", "--release-test-b"], "not allowed with argument"),
                 (["--release-test-b", "--rehearsal-role", ""], "not allowed with argument"))
        for arguments, reason in cases:
            code, text = self.main(*self.frozen(), *arguments)
            self.assertEqual(code, 2, arguments)
            self.assertIn(reason, text, arguments)
            self.nothing_opened()

    def test_release_and_rehearsal_need_a_freeze(self):
        cases = ((["--release-test-b"], "need --freeze and --freeze-sha"),
                 (["--rehearsal-role", "eligible_validation"], "need --freeze and --freeze-sha"),
                 (["--freeze", str(self.freeze_path)], "--freeze and --freeze-sha go together"),
                 (["--freeze-sha", self.freeze_sha, "--release-test-b"], "--freeze and --freeze-sha go together"),
                 (["--roles", "test_b"], "Only eligible development roles can be measured without a freeze"),
                 (["--roles", "test_a"], "Only eligible development roles can be measured without a freeze"),
                 (["--roles", "eligible_validation", "test_b"], "Only eligible development roles can be measured without a freeze"))
        for arguments, reason in cases:
            code, text = self.main("--low-threshold", "0.5", *arguments)
            self.assertEqual(code, 2, arguments)
            self.assertIn(reason, text, arguments)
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

    def run_with(self, overrides, **environment):
        with contextlib.ExitStack() as stack:
            for item in passing_environment(**environment):
                stack.enter_context(item)
            return cost.run(self.namespace(**overrides))

    def refused(self, error, reason, overrides, **environment):
        with self.assertRaises(error) as caught:
            self.run_with(overrides, **environment)
        self.assertIn(reason, str(caught.exception), (overrides, environment))
        self.nothing_opened()

    def test_the_run_itself_refuses_what_the_command_line_refuses(self):
        # The same cases handed to run() directly: the guard does not depend on the argument parser.
        one = "exactly one of --release-test-b and --rehearsal-role"
        for overrides, reason in ((dict(), one), (dict(release_test_b="yes"), one), (dict(release_test_b=1), one),
                                  (dict(release_test_b=True, rehearsal_role="eligible_validation"), one),
                                  (dict(release_test_b=True, rehearsal_role=""), one),
                                  (dict(rehearsal_role=""), "A rehearsal runs on an eligible development role"),
                                  (dict(rehearsal_role="test_b"), "A rehearsal runs on an eligible development role")):
            self.refused(cost.CostError, reason, overrides)
        without = dict(freeze=None, freeze_sha=None, low_threshold=0.5)
        for overrides in (dict(release_test_b=True), dict(rehearsal_role="eligible_validation"), dict(roles=["test_b"])):
            self.refused(cost.CostError, "Only eligible development roles can be measured without a freeze", dict(without, **overrides))

    def test_an_unpinned_or_altered_freeze_refuses_the_release(self):
        release = dict(release_test_b=True)
        with patch.object(heldout, "read_pin", lambda: {"freeze_sha256": None, "reviewers": [REVIEWER]}):
            self.refused(input_data.InputError, "not the one pinned", release)
        with patch.object(heldout, "read_pin", lambda: {"freeze_sha256": "0" * 64, "reviewers": [REVIEWER]}):
            self.refused(input_data.InputError, "not the one pinned", release)
        self.refused(input_data.InputError, "SHA-256", dict(release, freeze_sha="0" * 64))
        with patch.object(heldout, "script_hashes", lambda: {"heldout.py": "0" * 64}):
            self.refused(input_data.InputError, "release script differs", release)
        self.refused(cost.CostError, "not part of the frozen evaluation", dict(release, mode="single", precision="fp16", high_tf32=True))

    def test_test_b_is_opened_only_after_every_check_of_the_environment(self):
        release = dict(release_test_b=True)
        for value in (None, ":16:8"):
            self.refused(cost.CostError, "CUBLAS_WORKSPACE_CONFIG", release, environment={"CUBLAS_WORKSPACE_CONFIG": value})
        for name in cost.TF32_OVERRIDES:
            self.refused(cost.CostError, "overrides TF32", release, environment={name: "1"})
            self.refused(cost.CostError, "overrides TF32", release, environment={name: "0"})
        for value in (None, "0" * 64, ""):
            self.refused(cost.CostError, "frozen launcher", release, environment={"PAI_LAUNCHER_SHA256": value})

        def broken(*arguments):
            raise input_data.InputError("synthetic asset failure")

        self.refused(input_data.InputError, "synthetic asset failure", release, assets=broken)
        self.refused(input_data.InputError, "synthetic asset failure", release, checkpoint=broken)
        self.refused(cost.CostError, "pinned Part 1 software versions", release, software=False)
        for name in ("NVIDIA A100-SXM4-40GB", "NVIDIA H100 80GB HBM3", "NVIDIA GeForce RTX 4090"):
            self.refused(cost.CostError, "A100 80GB", release, gpu=name)
        # Only with every check passed does the run reach the Test-B loader, with the freeze and its hash.
        with self.assertRaises(Opened):
            self.run_with(release)
        self.test_b.assert_called_once_with(self.freeze_path, self.freeze_sha, self.root / "partitions", self.root / "raw")
        self.assertEqual(self.development.call_count, 0)

    def test_a_rehearsal_passes_the_same_checks_and_never_reaches_the_test_b_loader(self):
        rehearsal = dict(rehearsal_role="eligible_validation")
        self.refused(cost.CostError, "CUBLAS_WORKSPACE_CONFIG", rehearsal, environment={"CUBLAS_WORKSPACE_CONFIG": None})
        self.refused(cost.CostError, "frozen launcher", rehearsal, environment={"PAI_LAUNCHER_SHA256": None})
        self.refused(cost.CostError, "A100 80GB", rehearsal, gpu="NVIDIA A100-SXM4-40GB")
        with self.assertRaises(Opened):
            self.run_with(rehearsal)
        self.assertEqual(self.test_b.call_count, 0)
        self.assertEqual(self.development.call_args.args[0], "eligible_validation")

    def test_the_pinned_software_versions(self):
        torch = types.SimpleNamespace(version=types.SimpleNamespace(cuda="12.6"))
        versions = dict(cost.PINNED_VERSIONS, torch="2.9.1+cu126")
        with patch("importlib.metadata.version", lambda name: versions[name]):
            self.assertTrue(cost.software_is_pinned(torch))
            self.assertFalse(cost.software_is_pinned(types.SimpleNamespace(version=types.SimpleNamespace(cuda="12.4"))))
        for name in cost.PINNED_VERSIONS:
            with patch("importlib.metadata.version", lambda package, changed=name: "0.0.1" if package == changed else versions[package]):
                self.assertFalse(cost.software_is_pinned(torch), name)
        self.assertEqual(cost.PINNED_VERSIONS, {"torch": "2.9.1", "transformers": "4.57.1", "tokenizers": "0.22.2",
                                                "bitsandbytes": "0.48.2", "accelerate": "1.11.0"})  # D-019 item 1 and the Part 1 environment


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
                freeze=dict(sha256=freeze_sha, decision="D-019", run=run, rehearsal_role=None if held_out else role, held_out_release=held_out,
                            release_pin_sha256=heldout.pin_hash(), launcher_sha256=LAUNCHER_SHA, tf32_overrides_absent=True,
                            software_versions_pinned=True))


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
                  roles={role: dict(rows=len(examples), batch_plan_sha256=PLAN, trials=[dict(trial, trial=t) for t in range(4)],
                                    escalation_checks_passed=not any(b["escalated_decisions_differing_from_the_full_high_pass"] > 2
                                                                     for b in bands.values()))})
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
                       launcher=lambda r: r["freeze"].update(launcher_sha256="0" * 64), pin=lambda r: r["freeze"].update(release_pin_sha256="0" * 64),
                       overrides=lambda r: r["freeze"].update(tf32_overrides_absent=None), software=lambda r: r["freeze"].pop("software_versions_pinned"),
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
        with patch.object(heldout, "read_pin", lambda: {"freeze_sha256": None, "reviewers": [REVIEWER]}):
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



class World:
    """Synthetic rows with per-model margins, for driving the real run() with fake models."""
    def __init__(self, role, rows=240, seed=5):
        rng = random.Random(seed)
        center, high_center = headroom.logit(LOW), headroom.logit(FROZEN)
        self.role, self.references, self.tokens, self.margin = role, [], [], {"int8": {}, "fp32": {}, "fp16": {}}
        for i in range(rows):
            label = i % 2
            strength = (1 if label else -1) * (1 if rng.random() < 0.85 else -1) * rng.uniform(0.1, 7.0)
            self.references.append(dict(example_id="rev:synthetic:%d" % i, source_split="synthetic", source_row=i, data_role=role, label=label,
                                        raw_text_sha256="%064x" % i, unicode_characters=10, utf8_bytes=10))
            self.tokens.append([i + 10] + [7] * (rng.randint(5, 300) - 1))  # the first token identifies the row
            self.margin["int8"][i + 10] = center + strength + rng.gauss(0, 0.7)
            self.margin["fp32"][i + 10] = high_center + strength
            self.margin["fp16"][i + 10] = high_center + strength + 0.001
        self.noise = None       # callable(precision, row key, batch rows) -> margin added in that batch
        self.fail_after = None  # the FP32 model raises after this many forward calls
        self.calls = {"int8": 0, "fp32": 0, "fp16": 0}
        self.tf32_seen = []     # (precision, matmul flag, cudnn flag) at every forward

    def population(self):
        records = [input_data.InputRecord(r["example_id"], r["source_split"], r["source_row"], r["raw_text_sha256"], "synthetic")
                   for r in self.references]
        return input_data.LoadedDevelopment(tuple(records), tuple(self.references), dict(data_role=self.role, synthetic=True))

    def prepare(self, tokenizer, population):
        prepared = [(r["example_id"], row, [1] * len(row)) for r, row in zip(self.references, self.tokens)]
        examples = [{**r, "original_tokens": len(row), "effective_tokens": len(row), "truncated": False}
                    for r, row in zip(self.references, self.tokens)]
        return prepared, examples, "0" * 64


def fake_torch():
    space = types.SimpleNamespace
    torch = types.ModuleType("torch")
    torch.device = lambda name: name
    torch.backends = space(cuda=space(matmul=space(allow_tf32=False)), cudnn=space(allow_tf32=False))
    torch.cuda = space(get_device_properties=lambda device: space(name=A100), memory_allocated=lambda device: 1,
                       max_memory_allocated=lambda device: 2, max_memory_reserved=lambda device: 3,
                       reset_peak_memory_stats=lambda device: None)
    return torch


def drive(world, namespace, held_out=None):
    """Call the real run() with fake models. Returns (record, torch, the Test-B loader mock, the development loader mock)."""
    torch = fake_torch()

    class Runner:
        def __init__(self, precision, checkpoint_dir, device):
            self.precision, self.torch, self.device = precision, torch, device
            torch.backends.cuda.matmul.allow_tf32 = torch.backends.cudnn.allow_tf32 = False  # as TorchRunner does at every load

        def environment(self):
            return dict(gpu_name=A100), "identity"

    class Model:
        def __init__(self, runner):
            self.torch, self.precision, self.accepts_positions, self.keep_hidden, self.last_hidden = torch, runner.precision, True, False, None

        def sync(self):
            pass

        def set_int8_threshold(self, value):
            return 196

        def forward(self, rows):
            world.calls[self.precision] += 1
            world.tf32_seen.append((self.precision, torch.backends.cuda.matmul.allow_tf32, torch.backends.cudnn.allow_tf32))
            if world.fail_after is not None and self.precision == "fp32" and world.calls["fp32"] > world.fail_after:
                raise RuntimeError("synthetic device failure")
            margins = [world.margin[self.precision][row[0]] + (world.noise(self.precision, row[0], rows) if world.noise else 0.0)
                       for row in rows]
            return [[0.0, m] for m in margins], [sigmoid(m) for m in margins], 0.01 * len(rows)

    if held_out is None:
        held_out = world.role == heldout.ROLE
    refuse = AssertionError("the wrong loader was called")
    test_b = MagicMock(side_effect=(lambda *arguments: (None, world.population())) if held_out else refuse)
    development = MagicMock(side_effect=refuse if held_out else (lambda role, *rest: world.population()))
    with contextlib.ExitStack() as stack:
        for item in passing_environment(torch=torch) + [
                patch.object(tokenizer_audit, "load_native", lambda assets, config: (None, {})),
                patch.object(native_evidence, "check_tokenizer", lambda runtime: None),
                patch.object(benchmark, "prepare", world.prepare), patch.object(pilot_inference, "TorchRunner", Runner),
                patch.object(score_batched, "BatchedModel", Model), patch.object(heldout, "load_test_b", test_b),
                patch.object(input_data, "load_development", development)]:
            stack.enter_context(item)
        return cost.run(namespace), torch, test_b, development


class FrozenRunEndToEndTests(unittest.TestCase):
    """The real run() on synthetic rows: what a frozen run writes, and what it does when something goes wrong."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.freeze_path, self.freeze_sha = pinned_freeze(self, self.root)

    def namespace(self, output, **overrides):
        # Hostile values for everything the freeze must overwrite.
        values = dict(output=self.root / output, assets=self.root / "assets", checkpoint=self.root / "checkpoint" / "model.safetensors",
                      access=self.root / "access.json", partitions=self.root / "partitions", raw_dir=self.root / "raw", mode="cascade",
                      precision=None, int8_threshold=6.0, low_threshold=None, bands=[1.0, 1.5, 2.0], gate=None, gate_name="another",
                      gate_residuals=[0, 3, 10], high_tf32=False, freeze=self.freeze_path, freeze_sha=self.freeze_sha, rehearsal_role=None,
                      release_test_b=False, roles=["test_b", "eligible_training"], token_budget=4096, max_rows=7, trials=1,
                      device="cuda:0", limit=5)
        values.update(overrides)
        return argparse.Namespace(**values)

    def six(self, world, name, **target):
        runs = dict(strict=dict(), tf32=dict(high_tf32=True), fp16=dict(mode="single", precision="fp16"),
                    with_tf32=dict(mode="single", precision="fp32-tf32"), int8=dict(mode="single", precision="int8"),
                    fp32=dict(mode="single", precision="fp32"))
        return {key: drive(world, self.namespace(f"{name}/{key}", **target, **options)) for key, options in runs.items()}

    def analyze(self, role, name, **options):
        folder = self.root / name
        return analyze_test_b.analyze(argparse.Namespace(
            freeze=self.freeze_path, cascade=folder / "strict", cascade_tf32=folder / "tf32", role=role, output=None,
            single=[folder / "fp16", folder / "with_tf32", folder / "int8", folder / "fp32"], **options))

    def alone(self, role, folder):
        return analyze_test_b.analyze(argparse.Namespace(freeze=self.freeze_path, cascade=self.root / folder, cascade_tf32=None, single=[],
                                                         role=role, output=None, allow_missing_secondary=True))

    def test_a_synthetic_release_writes_records_the_analysis_accepts(self):
        world = World(heldout.ROLE)
        runs = self.six(world, "release", release_test_b=True)
        for key, (record, torch, test_b, development) in runs.items():
            test_b.assert_called_once_with(self.freeze_path, self.freeze_sha, self.root / "partitions", self.root / "raw")
            self.assertEqual(development.call_count, 0, key)
            self.assertEqual((record["status"], record["trials"], record["limited_to_first_rows"], list(record["roles"])),
                             ("complete", 4, None, [heldout.ROLE]), key)
            self.assertEqual((record["batching"]["token_budget"], record["batching"]["max_rows"]), (16384, 1024), key)
            tag = record["freeze"]
            self.assertEqual((tag["sha256"], tag["held_out_release"], tag["rehearsal_role"], tag["launcher_sha256"]),
                             (self.freeze_sha, True, None, LAUNCHER_SHA), key)
            folder = self.root / "release" / key
            saved = record["roles"][heldout.ROLE]["trial_0_scores"]
            self.assertEqual(saved, dict(file="predictions-test_b.jsonl", sha256=file_hash(folder / "predictions-test_b.jsonl")), key)
            self.assertEqual(record["files"], {name: file_hash(folder / name) for name in ("examples-test_b.jsonl", "predictions-test_b.jsonl")})
        strict, tf32 = runs["strict"][0], runs["tf32"][0]
        block = strict["roles"][heldout.ROLE]
        self.assertEqual(sorted(block["trials"][0]["bands"]), [BAND_KEY, GATE_KEY])  # no consistency-check bands on the held-out role
        self.assertNotIn("checks", block["trials"][0])
        self.assertEqual([t["order"] for t in block["trials"]], ["low first", "high first", "low first", "high first"])
        self.assertEqual((strict["low"]["int8_outlier_threshold"], strict["low"]["operating_threshold"], strict["low"]["int8_modules_set"]),
                         (0.0, LOW, 196))
        self.assertEqual(strict["gate"]["score_thresholds"], {GATE_KEY: S["gate"]["score_threshold"]})
        self.assertEqual((strict["high"]["tf32_matmul"], tf32["high"]["tf32_matmul"], block["escalation_checks_passed"]), (False, True, True))
        result = self.analyze(heldout.ROLE, "release")
        self.assertEqual((result["held_out"], result["missing_secondary_records"], result["rows"]), (True, [], 240))
        self.assertTrue(0 < result["gate"]["rows_escalated"] < 240)
        self.assertIn("Test-B, held out", analyze_test_b.markdown(result))
        self.assertNotIn("WARNING", analyze_test_b.markdown(result))
        json.dumps(result, allow_nan=False)
        folder = self.root / "release"
        summary = summarize_cascade_cost.summarize(folder / "strict", [folder / k for k in ("fp16", "with_tf32", "int8", "fp32")])
        self.assertEqual([row["key"] for row in summary["roles"][heldout.ROLE]["policies"]],
                         ["always_high", "single:fp32", "single:fp32-tf32", "single:fp16", "single:int8", "always_low", GATE_KEY, BAND_KEY])
        self.assertIn("Test-B, held out", summarize_cascade_cost.markdown(summary))
        self.assertIn("FP32 with TF32 enabled", summarize_cascade_cost.markdown(
            summarize_cascade_cost.summarize(folder / "tf32", [folder / "with_tf32"])))

    def test_tf32_is_on_only_in_the_fp32_forwards_of_the_tf32_runs(self):
        strict, other, single = World(heldout.ROLE), World(heldout.ROLE), World(heldout.ROLE)
        drive(strict, self.namespace("strict", release_test_b=True))
        _, torch, _, _ = drive(other, self.namespace("tf32", release_test_b=True, high_tf32=True))
        self.assertTrue(strict.tf32_seen and all(not (a or b) for _, a, b in strict.tf32_seen))
        self.assertTrue(all(a and b for precision, a, b in other.tf32_seen if precision == "fp32"))
        self.assertTrue(all(not (a or b) for precision, a, b in other.tf32_seen if precision == "int8"))
        self.assertEqual({precision for precision, _, _ in other.tf32_seen}, {"int8", "fp32"})
        self.assertFalse(torch.backends.cuda.matmul.allow_tf32 or torch.backends.cudnn.allow_tf32)  # restored after the run
        record, _, _, _ = drive(single, self.namespace("single", release_test_b=True, mode="single", precision="fp32-tf32"))
        self.assertTrue(record["tf32_matmul"] and all(a and b for _, a, b in single.tf32_seen))
        for precision in ("fp32", "fp16", "int8"):
            world = World(heldout.ROLE)
            record, _, _, _ = drive(world, self.namespace("single-" + precision, release_test_b=True, mode="single", precision=precision))
            self.assertFalse(record["tf32_matmul"] or any(a or b for _, a, b in world.tf32_seen), precision)

    def test_a_synthetic_rehearsal_has_the_check_bands_and_never_opens_test_b(self):
        world = World("eligible_validation")
        runs = self.six(world, "rehearsal", rehearsal_role="eligible_validation")
        for key, (record, _, test_b, development) in runs.items():
            self.assertEqual((test_b.call_count, development.call_count), (0, 1), key)
            self.assertEqual((record["freeze"]["held_out_release"], record["freeze"]["rehearsal_role"], list(record["roles"])),
                             (False, "eligible_validation", ["eligible_validation"]), key)
        trial = runs["strict"][0]["roles"]["eligible_validation"]["trials"][0]
        self.assertEqual(sorted(trial["bands"]), ["0.0", BAND_KEY, "1000000000.0", GATE_KEY])
        self.assertEqual(trial["checks"], dict(no_escalation_equals_always_low=True, full_escalation_equals_always_fp32=True))
        result = self.analyze("eligible_validation", "rehearsal")
        self.assertEqual((result["held_out"], result["missing_secondary_records"]), (False, []))
        self.assertIn("REHEARSAL on eligible_validation", analyze_test_b.markdown(result))
        with self.assertRaises(ValueError):  # a rehearsal can never be analysed as the held-out release
            self.analyze(heldout.ROLE, "rehearsal")

    def disturbed(self, role, delta):
        """A world in which one escalated row's FP32 margin moves by delta in the gate's escalation pass only."""
        target = dict(release_test_b=True) if role == heldout.ROLE else dict(rehearsal_role=role)
        drive(World(role), self.namespace("probe-" + role, **target))
        rows = [json.loads(line) for line in (self.root / ("probe-" + role) / f"predictions-{role}.jsonl").read_text().splitlines()]
        routed = {i + 10 for i, row in enumerate(rows) if GATE_KEY in row["escalated"]}
        shutil.rmtree(self.root / ("probe-" + role))
        victim = min(routed)
        world = World(role)
        world.noise = lambda precision, key, batch: delta if precision == "fp32" and key == victim and all(r[0] in routed for r in batch) else 0.0
        return world

    def test_a_failed_escalation_check_in_a_frozen_run_is_recorded_and_the_scores_are_kept(self):
        world = self.disturbed(heldout.ROLE, 2e-3)  # above the run's 1e-3 logit tolerance; no decision changes
        record, _, _, _ = drive(world, self.namespace("flagged", release_test_b=True))
        block = record["roles"][heldout.ROLE]
        self.assertEqual((record["status"], block["escalation_checks_passed"]), ("complete", False))
        item = block["trials"][0]["bands"][GATE_KEY]
        self.assertEqual((item["escalation_check_passed"], item["escalated_decisions_differing_from_the_full_high_pass"]), (False, 0))
        self.assertAlmostEqual(item["largest_escalated_margin_difference_from_the_full_high_pass"], 2e-3, places=9)
        self.assertEqual(block["trial_0_scores"]["sha256"], file_hash(self.root / "flagged" / "predictions-test_b.jsonl"))
        result = self.alone(heldout.ROLE, "flagged")
        self.assertIs(result["execution_checks"]["strict_fp32"]["escalation_checks_passed_in_every_trial"], False)
        self.assertIn("**WARNING: in the cascade run(s) strict_fp32", analyze_test_b.markdown(result))
        drive(World(heldout.ROLE), self.namespace("clean", release_test_b=True))
        undisturbed = self.alone(heldout.ROLE, "clean")
        self.assertNotIn("WARNING", analyze_test_b.markdown(undisturbed))
        self.assertEqual(result["confirmatory_test"]["estimate_pp"], undisturbed["confirmatory_test"]["estimate_pp"])
        # Below the tolerance nothing is flagged.
        small, _, _, _ = drive(self.disturbed(heldout.ROLE, 5e-4), self.namespace("small", release_test_b=True))
        self.assertTrue(small["roles"][heldout.ROLE]["escalation_checks_passed"])

    def test_outside_a_freeze_a_failed_escalation_check_stops_the_job_but_the_scores_are_already_saved(self):
        world = self.disturbed("eligible_validation", 2e-3)
        arguments = self.namespace("development", freeze=None, freeze_sha=None, roles=["eligible_validation"], low_threshold=LOW,
                                   gate=heldout.ROOT / heldout.GATE_FILE, gate_name=S["gate"]["name"], gate_residuals=[0], bands=[1.5],
                                   int8_threshold=0.0, token_budget=16384, max_rows=1024, trials=2, limit=0)
        with self.assertRaises(cost.CostError) as caught:
            drive(world, arguments, held_out=False)
        self.assertIn("Escalation pass disagrees", str(caught.exception))
        folder = self.root / "development"
        record = json.loads((folder / "cost.json").read_bytes())
        self.assertEqual(record["status"], "incomplete")
        self.assertEqual(record["roles"]["eligible_validation"]["trial_0_scores"]["sha256"], file_hash(folder / "predictions-eligible_validation.jsonl"))
        self.assertEqual(len((folder / "predictions-eligible_validation.jsonl").read_text().splitlines()), 240)

    def test_a_failure_in_a_later_trial_leaves_the_scores_of_the_first(self):
        count = World(heldout.ROLE)
        drive(count, self.namespace("count", release_test_b=True))
        world = World(heldout.ROLE)
        world.fail_after = int(count.calls["fp32"] * 0.6)
        with self.assertRaises(RuntimeError):
            drive(world, self.namespace("late", release_test_b=True))
        folder = self.root / "late"
        record = json.loads((folder / "cost.json").read_bytes())
        self.assertEqual((record["status"], "files" in record), ("incomplete", False))
        self.assertEqual(record["roles"][heldout.ROLE]["trial_0_scores"]["sha256"], file_hash(folder / "predictions-test_b.jsonl"))
        with self.assertRaises(ValueError):  # an incomplete record is not analysed; it is rerun unchanged and compared (D-019 item 10)
            self.alone(heldout.ROLE, "late")


class FreezeCoverageTests(unittest.TestCase):
    def test_every_repository_module_a_frozen_run_loads_is_hashed_by_the_freeze(self):
        # A fresh interpreter, so modules imported by other tests neither hide nor add anything.
        code = ("import json, sys; from pathlib import Path; root = Path(sys.argv[1]).resolve(); sys.path.insert(0, str(root));"
                "from scripts import heldout, measure_cascade_cost, analyze_test_b, summarize_cascade_cost, study_gate;"
                "from precision_benchmark import benchmark, native_evidence, tokenizer_audit, pilot_inference;"
                "loaded = sorted(Path(m.__file__).resolve().relative_to(root).as_posix() for m in list(sys.modules.values())"
                " if getattr(m, '__file__', None) and Path(m.__file__).resolve().is_relative_to(root)"
                " and Path(m.__file__).resolve().relative_to(root).parts[0] in ('scripts', 'precision_benchmark'));"
                "print(json.dumps(loaded))")
        done = subprocess.run([sys.executable, "-c", code, str(heldout.ROOT)], capture_output=True, text=True, check=True)
        loaded = set(json.loads(done.stdout))
        covered = {"scripts/" + name for name in heldout.FROZEN_SCRIPTS} | {"precision_benchmark/" + name for name in heldout.study_source.sources()}
        self.assertTrue({"scripts/measure_cascade_cost.py", "scripts/heldout.py", "scripts/score_batched.py", "scripts/study_gate.py",
                         "scripts/analyze_test_b.py", "precision_benchmark/input_data.py"} <= loaded)
        self.assertEqual(loaded - covered, set())


def find_bash():
    """A POSIX bash with sha256sum, or None. On Windows the system bash.exe may be the WSL launcher, so Git's is preferred."""
    candidates = ["C:/Program Files/Git/bin/bash.exe", "C:/Program Files/Git/usr/bin/bash.exe"] if os.name == "nt" else []
    for candidate in candidates + [shutil.which("bash")]:
        if candidate and Path(candidate).exists():
            try:
                probe = subprocess.run([candidate, "-c", "command -v sha256sum >/dev/null && echo ok"], capture_output=True, text=True, timeout=60)
            except (OSError, subprocess.SubprocessError):
                continue
            if probe.stdout.strip() == "ok":
                return candidate
    return None


BASH = find_bash()
STUB = r"""#!/bin/bash
# Stands in for the Python interpreter: logs the call and the environment the launcher gave it.
label=""; previous=""
for argument in "$@"; do [ "$previous" = "--output" ] && label="$(basename "$argument")"; previous="$argument"; done
echo "CALL $*" >> "$STUB_LOG"
echo "ENV $label launcher=${PAI_LAUNCHER_SHA256:-} pycache=${PYTHONPYCACHEPREFIX:-} cublas=${CUBLAS_WORKSPACE_CONFIG:-} tf32=${TORCH_ALLOW_TF32_CUBLAS_OVERRIDE:-unset}/${NVIDIA_TF32_OVERRIDE:-unset}" >> "$STUB_LOG"
[ "$label" = "${STUB_FAIL:-none}" ] && exit 1
exit 0
"""
MARKER = "inputs/test-b-release-started.txt"


@unittest.skipIf(BASH is None, "needs a POSIX bash with sha256sum")
class LauncherTests(unittest.TestCase):
    """The launcher's own logic, run with a stub in place of the interpreter. No job is submitted and no data is read."""
    ALL = ["cascade-strict-fp32", "cascade-fp32-tf32", "single-fp16", "single-fp32-tf32", "single-int8", "single-fp32"]

    def posix(self, path):
        return subprocess.run([BASH, "-c", 'cd "$1" && pwd -P', "_", str(path)], capture_output=True, text=True, check=True).stdout.strip()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.local = Path(tmp.name)
        for name in ("env/bin", "inputs", "code"):
            (self.local / name).mkdir(parents=True)
        self.root = self.posix(self.local)  # the POSIX spelling of the path, which the launcher requires
        (self.local / "env/bin/python").write_text(STUB, encoding="utf-8", newline="\n")
        (self.local / "inputs/freeze.json").write_text("{}", encoding="utf-8")
        subprocess.run([BASH, "-c", 'chmod +x "$1"', "_", self.root + "/env/bin/python"], check=True)
        self.launcher = self.posix(heldout.ROOT / "scripts") + "/measure_cascade_cost.sbatch"
        self.count = 0

    def launch(self, part, *extra, output=None, slurm="123", fail=None, environment=None):
        self.count += 1
        output = output or "out-%d" % self.count
        log = self.local / ("log-%d.txt" % self.count)
        log.write_text("", encoding="utf-8")
        values = dict(os.environ, STUB_LOG="%s/log-%d.txt" % (self.root, self.count), STUB_FAIL=fail or "none", **(environment or {}))
        values.pop("SLURM_JOB_ID", None)
        if slurm:
            values["SLURM_JOB_ID"] = slurm
        root = self.root
        arguments = [root + "/env", root + "/inputs/model.safetensors", root + "/inputs", root + "/inputs/access.json", root + "/inputs",
                     root + "/inputs", root + "/" + output, part, root + "/inputs/freeze.json", "a" * 64, *extra]
        done = subprocess.run([BASH, self.launcher, *arguments], capture_output=True, text=True, cwd=self.local / "code", env=values, timeout=300)
        lines = log.read_text(encoding="utf-8").splitlines()
        environments = [line for line in lines if line.startswith("ENV ")]
        return done.returncode, [line for line in lines if line.startswith("CALL ")], [line.split()[1] for line in environments], environments, done.stderr

    def test_a_release_runs_six_measurements_once_and_a_second_full_release_is_refused(self):
        code, calls, labels, environments, _ = self.launch("release", environment={"TORCH_ALLOW_TF32_CUBLAS_OVERRIDE": "1", "NVIDIA_TF32_OVERRIDE": "0"})
        self.assertEqual((code, labels), (0, self.ALL))
        frozen = "--freeze %s/inputs/freeze.json --freeze-sha %s --release-test-b" % (self.root, "a" * 64)
        self.assertTrue(all(frozen in call and "--rehearsal-role" not in call and "--low-threshold" not in call for call in calls))
        self.assertEqual([("--high-tf32" in call, "--mode single" in call) for call in calls],
                         [(False, False), (True, False), (False, True), (False, True), (False, True), (False, True)])
        raw = (heldout.ROOT / heldout.LAUNCHER).read_bytes()
        for line in environments:
            self.assertIn("cublas=:4096:8", line)
            self.assertIn("tf32=unset/unset", line)  # overrides set in the submitting shell do not reach the run
            self.assertIn("pycache=%s/out-1/pycache" % self.root, line)
            self.assertIn("launcher=" + file_hash(heldout.ROOT / heldout.LAUNCHER), line)  # the hash of the script being executed
        self.assertNotIn(b"\r\n", raw)  # the launcher keeps LF, so that hash is also the freeze's normalized hash
        self.assertEqual(file_hash(heldout.ROOT / heldout.LAUNCHER), LAUNCHER_SHA)
        self.assertTrue((self.local / MARKER).exists())
        # A second full release from the same inputs, under another output name, does not run.
        code, calls, _, _, errors = self.launch("release")
        self.assertEqual((code, calls), (2, []))
        self.assertIn("already been started", errors)
        # Recovery: only the named measurements, and only because a release was started.
        code, _, labels, _, _ = self.launch("release", "single-fp16,single-int8")
        self.assertEqual((code, labels), (0, ["single-fp16", "single-int8"]))
        code, _, labels, _, _ = self.launch("release", "single-fp32")  # an exact name: not also single-fp32-tf32
        self.assertEqual((code, labels), (0, ["single-fp32"]))
        self.assertEqual(len((self.local / MARKER).read_text().splitlines()), 3)

    def test_a_malformed_or_empty_measurement_list_never_means_everything(self):
        (self.local / MARKER).write_text("job 1 started\n", encoding="utf-8")
        for value in ("", ",", "single-fp16, single-int8", "single-fp16 single-int8", "*", "single-fp1?", "single-fp1", "cascade", "single-fp16,",
                      ",single-fp16", "SINGLE-FP16"):
            for part in ("release", "rehearsal"):
                code, calls, _, _, _ = self.launch(part, value)
                self.assertEqual((code, calls), (2, []), (part, value))
        code, calls, _, _, _ = self.launch("smoke2", "single-fp16")  # only a frozen part takes a list
        self.assertEqual((code, calls), (2, []))

    def test_a_recovery_needs_a_started_release(self):
        code, calls, _, _, errors = self.launch("release", "single-fp16")
        self.assertEqual((code, calls), (2, []))
        self.assertIn("recovery after a started release", errors)

    def test_a_rehearsal_never_passes_the_release_flag_and_leaves_no_marker(self):
        code, calls, labels, _, _ = self.launch("rehearsal")
        self.assertEqual((code, labels), (0, self.ALL))
        self.assertTrue(all("--rehearsal-role eligible_validation" in call and "--release-test-b" not in call for call in calls))
        self.assertFalse((self.local / MARKER).exists())
        code, _, labels, _, _ = self.launch("rehearsal")  # a rehearsal can be repeated
        self.assertEqual((code, labels), (0, self.ALL))
        code, _, labels, _, _ = self.launch("rehearsal", "cascade-fp32-tf32")
        self.assertEqual((code, labels), (0, ["cascade-fp32-tf32"]))

    def test_the_first_failure_stops_the_measurements_that_follow(self):
        code, _, labels, _, _ = self.launch("release", fail="cascade-strict-fp32")
        self.assertEqual((code, labels), (1, ["cascade-strict-fp32"]))
        self.assertEqual((self.local / "out-1/sequence.txt").read_text(encoding="utf-8").count("skipped"), 5)
        code, _, labels, _, _ = self.launch("rehearsal", fail="single-fp16")
        self.assertEqual((code, labels), (1, ["cascade-strict-fp32", "cascade-fp32-tf32", "single-fp16"]))

    def test_refusals_before_anything_runs(self):
        code, calls, _, _, errors = self.launch("release", slurm=None)
        self.assertEqual((code, calls), (2, []))
        self.assertIn("Run under Slurm", errors)
        (self.local / "taken").mkdir()
        code, calls, _, _, _ = self.launch("release", output="taken")
        self.assertEqual((code, calls), (2, []))
        code, calls, _, _, _ = self.launch("publish")
        self.assertEqual((code, calls), (2, []))
        self.assertFalse((self.local / MARKER).exists())  # a refused submission starts nothing


if __name__ == "__main__":
    unittest.main()
