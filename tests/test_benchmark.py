"""End-to-end synthetic study, with a fake runner and real artifact guards."""
import hashlib
import json
import math
from pathlib import Path
import unittest
from unittest.mock import patch

from tests import native_fixture, test_input_data
from precision_benchmark import benchmark, input_data, study, threshold
from precision_benchmark.pilot_inference import canonical, digest, file_hash, write_json


class FakeRunner:
    calls = []
    fail = False
    def __init__(self, precision, checkpoint, device):
        self.precision = precision
        self.loading_seconds = .01
    def environment(self):
        e = native_fixture.environment()
        return e, 'sha256:' + digest(canonical(e))
    def synthetic_checks(self, tokenizer):
        return native_fixture.evidence(self.precision, 'synthetic-checks.json')
    def precision_evidence(self):
        return native_fixture.evidence(self.precision, 'precision-evidence.json')
    def forward(self, ids, mask):
        self.calls.append(ids)
        if self.fail:
            raise RuntimeError('SENSITIVE PROVIDER TEXT')
        positive = ids[0] % 2
        return dict(score=.8 if positive else .2, logits=[0., math.log(4.) if positive else -math.log(4.)], forward_seconds=.01)


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        fixture = test_input_data.InputDataTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.root, self.fixture = fixture.root, fixture
        def rows(role, split, source):
            return [dict(example_id=f'{input_data.REVISION}:{split}:{i}', source_split=split, source_row=i,
                         data_role=role, label=item['label'], raw_text_sha256=digest(item['prompt'].encode()),
                         unicode_characters=len(item['prompt']), utf8_bytes=len(item['prompt'].encode()))
                    for i, item in enumerate(source)]
        def summary(rs, file):
            ids = [r['example_id'] for r in rs]
            return dict(file=file, rows=len(rs), ordered_id_sha256=input_data.id_hash(ids),
                        membership_sha256=input_data.id_hash(sorted(ids)), exact_text_groups=len(rs),
                        class_counts={str(c): sum(r['label'] == c for r in rs) for c in (0, 1)})
        fixture.source['validation'] = [dict(prompt=f'validation {i}', label=i%2) for i in range(4)]
        fixture.rows['eligible_validation'] = rows('eligible_validation', 'validation', fixture.source['validation'])
        sv = summary(fixture.rows['eligible_validation'], 'eligible-validation.jsonl')
        fixture.summary['populations']['eligible_validation'] = sv
        fixture.summary['original_splits']['validation']['rows'] = 4
        fixture.access['roles']['eligible_validation'].update(row_count=4, ordered_id_sha256=sv['ordered_id_sha256'])
        source = [dict(prompt=f'test {i}', label=i%2) for i in range(6)]
        raw = json.dumps(source).encode()
        (fixture.raw/'test.json').write_bytes(raw)
        test_a = rows('test_a', 'test', source[:4])
        raw_members = b''.join(canonical(r)+b'\n' for r in test_a)
        (fixture.partitions/'test-a.jsonl').write_bytes(raw_members)
        fixture.summary['populations']['test_a'] = summary(test_a, 'test-a.jsonl')
        fixture.summary['original_splits']['test'] = {'rows': 6}
        fixture.summary['original_source_sha256']['test.json'] = digest(raw)
        fixture.summary['output_files']['test-a.jsonl'] = digest(raw_members)
        fixture.persist()
        self.patch(study, 'SUMMARY_SHA', file_hash(fixture.partitions/'summary.json'))
        self.patch(study, 'ACCESS_SHA', fixture.expected)
        self.patch(benchmark.tokenizer_audit, 'verify_assets', lambda _: ({'config.json': {}}, {}))
        self.patch(benchmark.tokenizer_audit, 'load_native', lambda *a: (object(), native_fixture.runtime()))
        def encode(tokenizer, prompt, expected):
            self.assertNotIn(prompt, ('test 4', 'test 5'))
            self.assertEqual(digest(prompt.encode()), expected)
            return [int(prompt[-1])+10], [1], 1
        self.patch(benchmark.preprocessing, 'encode_prompt', encode)
        self.patch(benchmark, 'verify_checkpoint', lambda *a: native_fixture.checkpoint())
        self.checkpoint = self.root/'model.safetensors'
        self.checkpoint.write_bytes(b'synthetic')
        self.plan_path = self.root/'plan/plan.json'
        study.prepare_plan(self.plan_path.parent, 'synthetic test approval')
        self.plan_sha = file_hash(self.plan_path)
        FakeRunner.calls, FakeRunner.fail = [], False

    def patch(self, target, name, value):
        p = patch.object(target, name, value)
        p.start()
        self.addCleanup(p.stop)

    def execute(self, role='eligible_validation', precision='fp32', freeze=None):
        out = self.root/(role+'-'+precision)
        benchmark.run(out, role, self.plan_path, self.plan_sha, self.root, self.checkpoint,
                      self.fixture.access_path, self.fixture.partitions, self.fixture.raw, precision,
                      role+'-'+precision, freeze, file_hash(freeze) if freeze else None, runner_factory=FakeRunner)
        return out/'run.json'

    def native_only_freeze(self, validation_run):
        """Mock only the release boundary; full release-chain tests live separately."""
        selected = threshold.from_run(validation_run, file_hash(validation_run))
        frozen = {'threshold': selected['threshold'],
                  'execution_characteristics': study.execution_characteristics(native_fixture.environment())}
        directory = self.root / 'native-boundary-only'
        directory.mkdir()
        path = directory / 'freeze.json'
        write_json(path, frozen)
        self.patch(study, 'load_freeze', lambda *a: frozen)
        return path, frozen

    def test_three_native_runs_report_and_original_freeze_reference(self):
        path = self.execute()
        selected = threshold.from_run(path, file_hash(path))
        self.assertEqual(selected['threshold'], .8)
        freeze, _ = self.native_only_freeze(path)
        runs = [self.execute('test_a', p, freeze) for p in ('fp32', 'fp16', 'int8')]
        report = benchmark.assemble(runs, self.root/'comparison')
        self.assertIn('FROZEN TEST-A', report.read_text())
        self.assertIn('Paired uncertainty', report.read_text())
        self.assertEqual(len(FakeRunner.calls), 16)
        results = json.loads((report.parent/'results.json').read_text())
        self.assertEqual(results['uncertainty']['replicates'], 2000)
        self.assertEqual(results['quality']['fp32']['n'], 4)
        self.assertFalse((self.root/'comparison/freeze.json').exists())
        comparison = json.loads((self.root/'comparison/comparison.json').read_bytes())
        self.assertEqual((self.root/'comparison'/comparison['freeze']['path']).resolve(), freeze.resolve())
        for run in runs:
            self.assertFalse((run.parent/'freeze.json').exists())

    def test_failure_keeps_partial_run_without_completion_marker(self):
        FakeRunner.fail = True
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            self.execute()
        directory = self.root/'eligible_validation-fp32'
        self.assertFalse((directory/'run.json').exists())
        record = (directory/'execution.json').read_text()
        self.assertNotIn('SENSITIVE', record)
        self.assertEqual(json.loads(record)['status'], 'incomplete')

    def test_tampered_predictions_and_group_metadata_rejected(self):
        path = self.execute()
        predictions = path.parent/'predictions.jsonl'
        predictions.write_text(predictions.read_text()+'\n')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            threshold.from_run(path, file_hash(path))

    def test_test_b_denied_and_output_not_reused(self):
        with self.assertRaisesRegex(ValueError, 'no source opened'):
            self.execute('test_b')
        self.execute()
        with self.assertRaisesRegex(ValueError, 'new'):
            self.execute()

    def test_frozen_device_class_mismatch_stops_before_forward(self):
        path = self.execute()
        frozen_path, frozen = self.native_only_freeze(path)
        frozen['execution_characteristics']['gpu_name'] = 'NVIDIA A100-SXM4-80GB'
        before = len(FakeRunner.calls)
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            self.execute('test_a', 'fp32', frozen_path)
        self.assertEqual(len(FakeRunner.calls), before)
        job = json.loads((self.root/'test_a-fp32/execution.json').read_bytes())
        self.assertIn('execution characteristics', job['safe_reason'])

    def test_hash_consistent_wrong_score_logits_rejected_offline(self):
        path = self.execute()
        predictions = path.parent / 'predictions.jsonl'
        rows = [json.loads(line) for line in predictions.read_text().splitlines()]
        rows[0].update(score=.9, prediction=1)  # Internally consistent threshold, wrong index-one softmax.
        predictions.write_bytes(b''.join(canonical(row) + b'\n' for row in rows))
        run = json.loads(path.read_bytes())
        run['predictions']['sha256'] = file_hash(predictions)
        write_json(path, run)
        with self.assertRaisesRegex(ValueError, 'index-one softmax'):
            benchmark.validate_run(path, file_hash(path))

    def test_capture_failure_preserves_safe_id_and_completed_count(self):
        original = FakeRunner.forward
        def bad_second(runner, ids, mask):
            result = original(runner, ids, mask)
            if len(FakeRunner.calls) == 2:
                result['score'] = .7
            return result
        self.patch(FakeRunner, 'forward', bad_second)
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            self.execute()
        root = self.root / 'eligible_validation-fp32'
        job = json.loads((root / 'execution.json').read_bytes())
        self.assertEqual(job['completed_rows'], 1)
        self.assertEqual(job['current_example_id'], f'{input_data.REVISION}:validation:1')
        self.assertIn('index-one softmax', job['safe_reason'])
        self.assertEqual(len((root / 'predictions.jsonl').read_text().splitlines()), 1)
        self.assertFalse((root / 'run.json').exists())

    def test_keyboard_interrupt_preserves_partial_progress(self):
        original = FakeRunner.forward
        def stop_second(runner, ids, mask):
            if len(FakeRunner.calls) == 1:
                raise KeyboardInterrupt()
            return original(runner, ids, mask)
        self.patch(FakeRunner, 'forward', stop_second)
        with self.assertRaises(KeyboardInterrupt):
            self.execute()
        root = self.root / 'eligible_validation-fp32'
        job = json.loads((root / 'execution.json').read_bytes())
        self.assertEqual(job['status'], 'incomplete')
        self.assertEqual(job['completed_rows'], 1)
        self.assertEqual(job['safe_reason'], 'interrupted')
        self.assertFalse((root / 'run.json').exists())

    def test_hash_consistent_native_contract_mutations_rejected_offline(self):
        path = self.execute()
        original = json.loads(path.read_bytes())
        for field, value in (('token_schedule_sha256', ''), ('input_schedule_id', 'sha256:' + '0' * 64),
                             ('checkpoint', {}), ('threshold_source', 'final'), ('executed_source_sha256', {})):
            with self.subTest(field=field):
                changed = dict(original)
                changed[field] = value
                write_json(path, changed)
                with self.assertRaises(ValueError):
                    benchmark.validate_run(path, file_hash(path))
        changed = dict(original)
        changed['executed_source_sha256'] = {name: '0' * 64 for name in original['executed_source_sha256']}
        write_json(path, changed)
        with self.assertRaises(ValueError):
            benchmark.validate_run(path, file_hash(path))
