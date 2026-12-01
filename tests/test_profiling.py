import copy
import json
import unittest
from unittest.mock import patch
from precision_benchmark import profiling, study
from precision_benchmark.pilot_inference import file_hash, write_json
from tests import native_fixture, test_benchmark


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
        self.fixture.patch(profiling, 'verify_checkpoint', lambda *a: native_fixture.checkpoint())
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

    def test_hash_consistent_native_memory_and_schedule_failures_rejected(self):
        paths = self.trials()
        path = paths[0]
        original = profiling.artifacts.read_json(path)
        names = ('environment.json', 'precision-evidence.json', 'synthetic-checks.json', 'measurements.json')
        originals = {name: (path.parent/name).read_bytes() for name in names}
        mutations = [lambda t, e: e['synthetic-checks.json'].update(status='failed'),
                     lambda t, e: e['precision-evidence.json'].update(head_dtype='torch.float64', parameters=[]),
                     lambda t, e: t.update(token_schedule_sha256='', input_schedule_id='sha256:'),
                     lambda t, e: t.update(checkpoint={}),
                     lambda t, e: t.update(executed_source_sha256={name: '0' * 64 for name in t['executed_source_sha256']}),
                     lambda t, e: e['measurements.json']['memory'].update(peak_allocated_bytes=2**40, peak_reserved_bytes=1),
                     lambda t, e: e['measurements.json']['memory_baseline_after_warmup'].update(allocated_bytes=-1),
                     lambda t, e: e['measurements.json']['samples'][0].update(batch_size=True),
                     lambda t, e: t['examples'][0].update(original_tokens=-1)]
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                trial = copy.deepcopy(original)
                files = {name: json.loads(raw) for name, raw in originals.items()}
                mutate(trial, files)
                for name, value in files.items():
                    write_json(path.parent/name, value)
                    trial['artifact_sha256'][name] = file_hash(path.parent/name)
                write_json(path, trial)
                with self.assertRaises(ValueError):
                    profiling.aggregate(paths)

    def test_interrupt_retains_warmup_and_partial_measurements(self):
        class Interrupted(self.runner):
            requests = 0
            def forward(runner, ids, mask):
                runner.requests += 1
                if runner.requests == 10:  # Eight warm-ups and one completed measured request.
                    raise KeyboardInterrupt()
                return super().forward(ids, mask)
        out = self.root / 'interrupted-profile'
        f = self.fixture
        with self.assertRaises(KeyboardInterrupt):
            profiling.run_trial(out, self.plan, self.sha, self.root, f.checkpoint, f.fixture.access_path,
                                f.fixture.partitions, f.fixture.raw, 'fp32', 0, runner_factory=Interrupted)
        job = json.loads((out/'execution.json').read_bytes())
        self.assertEqual(job['status'], 'incomplete')
        self.assertEqual(job['completed_warmup_requests'], 8)
        self.assertEqual(job['completed_rows'], 1)
        self.assertTrue(job['current_example_id'].endswith(':validation:1'))
        self.assertEqual(job['safe_reason'], 'interrupted')
        self.assertEqual(len(json.loads((out/'partial-measurements.json').read_bytes())['samples']), 1)
        self.assertFalse((out/'trial.json').exists())
