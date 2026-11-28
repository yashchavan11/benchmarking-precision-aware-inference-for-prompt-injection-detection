"""End-to-end synthetic study, with a fake runner and real artifact guards."""
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from tests import test_input_data
from precision_benchmark import benchmark, input_data, study, threshold
from precision_benchmark.pilot_inference import canonical, digest, file_hash, write_json


class FakeRunner:
    calls = []
    fail = False
    def __init__(self, precision, checkpoint, device):
        self.precision = precision
        self.loading_seconds = .01
    def environment(self):
        e = dict(gpu_uuid='synthetic-device', allocation_id='synthetic-allocation', flags={}, versions={})
        return e, 'sha256:' + digest(canonical(e))
    def synthetic_checks(self, tokenizer):
        return {'status': 'passed'}
    def precision_evidence(self):
        return dict(precision=self.precision, all_parameters_frozen=True, all_modules_eval=True)
    def forward(self, ids, mask):
        self.calls.append(ids)
        if self.fail:
            raise RuntimeError('SENSITIVE PROVIDER TEXT')
        return dict(score=.8 if ids[0] % 2 else .2, logits=[0., 1.], forward_seconds=.01)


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
        self.patch(benchmark.tokenizer_audit, 'load_native', lambda *a: (object(), {}))
        def encode(tokenizer, prompt, expected):
            self.assertNotIn(prompt, ('test 4', 'test 5'))
            self.assertEqual(digest(prompt.encode()), expected)
            return [int(prompt[-1])+10], [1], 1
        self.patch(benchmark.preprocessing, 'encode_prompt', encode)
        self.patch(benchmark, 'verify_checkpoint', lambda *a: {})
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

    def test_validation_freeze_three_runs_and_full_report(self):
        path = self.execute()
        selected = threshold.from_run(path, file_hash(path))
        self.assertEqual(selected['threshold'], .8)
        study.freeze(self.plan_path, self.plan_sha, path, file_hash(path), self.root/'locked', 'synthetic review')
        freeze = self.root/'locked/freeze.json'
        runs = [self.execute('test_a', p, freeze) for p in ('fp32', 'fp16', 'int8')]
        report = benchmark.assemble(runs, self.root/'comparison')
        self.assertIn('FROZEN TEST-A', report.read_text())
        self.assertIn('Paired uncertainty', report.read_text())
        self.assertEqual(len(FakeRunner.calls), 16)
        results = json.loads((report.parent/'results.json').read_text())
        self.assertEqual(results['uncertainty']['replicates'], 2000)
        self.assertEqual(results['quality']['fp32']['n'], 4)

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

    def test_inconsistent_freeze_evidence_rejected(self):
        import copy
        path = self.execute()
        original = study.freeze(self.plan_path, self.plan_sha, path, file_hash(path), self.root/'locked', 'synthetic review')
        frozen = self.root/'locked/freeze.json'
        changed = copy.deepcopy(original)
        changed['plan']['primary_endpoint'] = 'accuracy'
        write_json(frozen, changed)
        with self.assertRaisesRegex(ValueError, 'Embedded frozen plan'):
            study.load_freeze(frozen, file_hash(frozen), self.plan_sha)
        changed = copy.deepcopy(original)
        changed['selection']['selected'] = changed['selection']['candidates'][0]
        write_json(frozen, changed)
        with self.assertRaisesRegex(ValueError, 'selected candidate'):
            study.load_freeze(frozen, file_hash(frozen), self.plan_sha)
