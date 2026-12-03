"""Development score collection with a fake runner and the real guarded loader."""
import json
import math
import unittest
from unittest.mock import patch

from tests import native_fixture, test_input_data
from precision_benchmark import input_data, study
from precision_benchmark.pilot_inference import canonical, digest, file_hash
from scripts import collect_development_scores as collect


class FakeRunner:
    calls = []
    fail_at = None

    def __init__(self, precision, checkpoint, device):
        self.precision = precision

    def environment(self):
        value = native_fixture.environment()
        return value, 'sha256:' + digest(canonical(value))

    def synthetic_checks(self, tokenizer):
        return native_fixture.evidence(self.precision, 'synthetic-checks.json')

    def precision_evidence(self):
        return native_fixture.evidence(self.precision, 'precision-evidence.json')

    def forward(self, ids, mask):
        self.calls.append(ids)
        if self.fail_at == len(self.calls):
            raise RuntimeError('SENSITIVE PROVIDER TEXT')
        positive = ids[0] % 2
        return dict(score=.8 if positive else .2, logits=[0., math.log(4.) if positive else -math.log(4.)],
                    forward_seconds=.01)


class CollectDevelopmentScoresTests(unittest.TestCase):
    def setUp(self):
        fixture = test_input_data.InputDataTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.root, self.fixture = fixture.root, fixture
        self.patch(study, 'ACCESS_SHA', fixture.expected)
        self.patch(collect.tokenizer_audit, 'verify_assets', lambda _: ({'config.json': {}}, {}))
        self.patch(collect.tokenizer_audit, 'load_native', lambda *a: (object(), native_fixture.runtime()))
        self.patch(collect.benchmark.preprocessing, 'encode_prompt',
                   lambda tokenizer, prompt, expected: ([len(prompt) + 10], [1], 1))
        self.patch(collect, 'verify_checkpoint', lambda *a: native_fixture.checkpoint())
        self.checkpoint = self.root / 'model.safetensors'
        self.checkpoint.write_bytes(b'synthetic')
        FakeRunner.calls, FakeRunner.fail_at = [], None

    def patch(self, target, name, value):
        patcher = patch.object(target, name, value)
        patcher.start()
        self.addCleanup(patcher.stop)

    def execute(self, role='eligible_training', precision='int8', name=None, **extra):
        out = self.root / (name or role + '-' + precision)
        collect.run(out, role, precision, role + '-' + precision, self.root, self.checkpoint,
                    self.fixture.access_path, self.fixture.partitions, self.fixture.raw,
                    runner_factory=FakeRunner, **extra)
        return out

    def test_scores_every_development_row_without_a_threshold(self):
        out = self.execute()
        run = json.loads((out / 'run.json').read_bytes())
        self.assertEqual((run['status'], run['purpose'], run['data_role'], run['precision']),
                         ('complete', 'part2_development_scores', 'eligible_training', 'int8'))
        self.assertEqual(run['observed_rows'], 2)
        self.assertIsNone(run['threshold_applied'])
        rows = [json.loads(line) for line in (out / 'predictions.jsonl').read_text().splitlines()]
        examples = [json.loads(line) for line in (out / 'examples.jsonl').read_text().splitlines()]
        self.assertEqual([r['example_id'] for r in rows], [e['example_id'] for e in examples])
        self.assertEqual([r['example_id'] for r in rows],
                         [f'{input_data.REVISION}:train:0', f'{input_data.REVISION}:train:2'])
        for row in rows:
            self.assertEqual(set(row), {'example_id', 'run_id', 'score', 'logits', 'forward_seconds'})
        self.assertEqual(run['predictions']['sha256'], file_hash(out / 'predictions.jsonl'))
        self.assertEqual(run['package_source_sha256'], collect.study_source.sources())

    def test_held_out_roles_are_refused_before_any_read(self):
        for role in ('test_a', 'test_b', 'official_test'):
            with self.subTest(role=role):
                with self.assertRaisesRegex(ValueError, 'no source was opened'):
                    self.execute(role=role)
                self.assertFalse((self.root / (role + '-int8')).exists())
        self.assertEqual(FakeRunner.calls, [])

    def test_output_is_never_reused_and_limit_is_recorded(self):
        out = self.execute(limit=1)
        run = json.loads((out / 'run.json').read_bytes())
        self.assertEqual((run['observed_rows'], run['limited_to_first_rows'], run['token_schedule_sha256']), (1, 1, None))
        with self.assertRaisesRegex(ValueError, 'new'):
            self.execute(limit=1)

    def test_failure_keeps_partial_rows_and_no_completion_marker(self):
        FakeRunner.fail_at = 2
        with self.assertRaises(RuntimeError):
            self.execute()
        out = self.root / 'eligible_training-int8'
        self.assertFalse((out / 'run.json').exists())
        record = (out / 'execution.json').read_text()
        self.assertNotIn('SENSITIVE', record)
        job = json.loads(record)
        self.assertEqual((job['status'], job['completed_rows']), ('incomplete', 1))

    def test_other_gpu_family_is_refused_unless_allowed(self):
        other = native_fixture.environment()
        other['gpu_name'] = 'NVIDIA L40S'
        self.patch(FakeRunner, 'environment', lambda runner: (other, 'sha256:' + digest(canonical(other))))
        with self.assertRaisesRegex(ValueError, 'A100'):
            self.execute()
        self.assertEqual(FakeRunner.calls, [])
        self.execute(name='allowed', allow_other_gpu=True)


if __name__ == '__main__':
    unittest.main()
