import copy
import unittest
from unittest.mock import patch
from precision_benchmark import profiling, study
from precision_benchmark.pilot_inference import file_hash, write_json
from tests import test_benchmark


class ProfilingTests(unittest.TestCase):
    def setUp(self):
        self.fixture = test_benchmark.BenchmarkTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        profile = {**study.PROFILE, 'examples': 4, 'repetitions': 3}
        p = patch.object(study, 'PROFILE', profile)
        p.start()
        self.addCleanup(p.stop)
        self.plan = self.root/'profile-plan/plan.json'
        study.prepare_plan(self.plan.parent, 'synthetic profile approval')
        self.sha = file_hash(self.plan)
        self.fixture.patch(profiling, 'verify_checkpoint', lambda *a: {})
        self.fixture.patch(profiling.tokenizer_audit, 'encode', lambda tokenizer, prompts, cap: ([[int(prompts[0][-1])+10]], [[1]]))
        class Runner(test_benchmark.FakeRunner):
            def forward(self, ids, mask):
                value = super().forward(ids, mask)
                value['forward_seconds'] = 1e-9
                return value
            def synchronize(self):
                pass
            def start_measurement(self):
                return dict(allocated_bytes=100, reserved_bytes=200)
            def memory(self):
                return dict(peak_allocated_bytes=1000, peak_reserved_bytes=2000)
        self.runner = Runner

    def trials(self):
        paths = []
        f = self.fixture
        for index in range(study.PROFILE['repetitions']):
            for p in profiling.order(index):
                out = self.root/f'trial-{index}-{p}'
                profiling.run_trial(out, self.plan, self.sha, self.root, f.checkpoint, f.fixture.access_path,
                                    f.fixture.partitions, f.fixture.raw, p, index, runner_factory=self.runner)
                paths.append(out/'trial.json')
        return paths

    def test_rotated_trials_shape_warmup_and_real_wall_rates(self):
        paths = self.trials()
        result = profiling.aggregate(paths)
        self.assertEqual(len(result['trials']), 9)
        for row in result['summary']:
            self.assertEqual(row['requests'], 12)
            self.assertEqual(row['trials'], 3)
            self.assertGreater(row['end_to_end_examples_per_second'], 0)
        for t in result['trials']:
            self.assertEqual(t['measurements']['warmup']['requests'], 8)
        with self.assertRaisesRegex(ValueError, 'Missing'):
            profiling.aggregate(paths[:-1])
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            profiling.aggregate(paths+[paths[0]])

    def test_tamper_and_order_are_rejected(self):
        paths = self.trials()
        first = paths[0]
        original = profiling.artifacts.read_json(first)
        changed = copy.deepcopy(original)
        changed['boundaries']['end_to_end'] = 'forward only'
        write_json(first, changed)
        with self.assertRaisesRegex(ValueError, 'boundaries'):
            profiling.aggregate(paths)
        changed = copy.deepcopy(original)
        changed['started_at_utc'] = '2000-01-01T00:00:00+00:00'
        changed['completed_at_utc'] = '2099-01-01T00:00:00+00:00'
        write_json(first, changed)
        with self.assertRaisesRegex(ValueError, 'overlap'):
            profiling.aggregate(paths)
        write_json(first, original)
        (first.parent/'measurements.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            profiling.aggregate(paths)

    def test_shape_mismatch_fails_warmup(self):
        from precision_benchmark.input_data import InputRecord
        record = InputRecord('synthetic', 'validation', 0, 'a'*64, 'validation 0')
        with self.assertRaisesRegex(ValueError, 'Warmup token'):
            profiling.measure(self.runner('fp32', None, None), None, [record], [('synthetic', [99], [1])], 1)

    def test_consistently_wrong_population_rejected(self):
        paths = self.trials()
        for path in paths:
            trial = profiling.artifacts.read_json(path)
            trial['examples'][0]['raw_text_sha256'] = 'a'*64
            write_json(path, trial)
        with self.assertRaisesRegex(ValueError, 'Registered profiling subset'):
            profiling.aggregate(paths)
