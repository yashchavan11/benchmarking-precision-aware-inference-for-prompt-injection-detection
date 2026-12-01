"""Release checks using invented inputs and fake native workers, never real data/jobs."""
import copy
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from precision_benchmark import benchmark, profiling, study, study_workflow, threshold
from precision_benchmark.pilot_inference import canonical, digest, file_hash, write_json
from tests import test_benchmark, test_profiling


class FreezeReleaseTests(unittest.TestCase):
    def setUp(self):
        self.fixture = test_profiling.ProfilingTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        profile = {**study.PROFILE, 'repetitions': 6}
        guard = patch.object(study, 'PROFILE', profile)
        guard.start()
        self.addCleanup(guard.stop)
        self.plan = self.root/'release-plan/plan.json'
        study.prepare_plan(self.plan.parent, 'Synthetic approved decision for tests only')
        self.plan_sha = file_hash(self.plan)
        base_runner = self.fixture.runner

        class SeparateAllocationRunner(base_runner):
            def environment(self):
                environment, _ = super().environment()
                environment = copy.deepcopy(environment)
                environment.update(gpu_uuid='synthetic-profile-gpu', allocation_id='synthetic-profile-allocation')
                return environment, 'sha256:' + digest(canonical(environment))

        self.profile_runner = SeparateAllocationRunner
        f = self.fixture.fixture

        def launch(command, **unused):
            # Execute only the synthetic fixtures in-process. No subprocess/native model runs.
            module = command[command.index('-m') + 1]
            options = command[4:]
            args = {options[i][2:]: options[i + 1] for i in range(0, len(options), 2)}
            if module == 'precision_benchmark.benchmark':
                benchmark.run(args['output'], args['role'], args['plan'], args['plan-sha256'],
                              args['assets'], args['checkpoint'], args['access'], args['partitions'],
                              args['raw-dir'], args['precision'], args['run-id'], device=args['device'],
                              runner_factory=test_benchmark.FakeRunner)
            elif module == 'precision_benchmark.profiling':
                profiling.run_trial(args['output'], args['plan'], args['plan-sha256'], args['assets'],
                                    args['checkpoint'], args['access'], args['partitions'], args['raw-dir'],
                                    args['precision'], int(args['trial']), device=args['device'],
                                    runner_factory=self.profile_runner)
            else:
                raise AssertionError('Unexpected synthetic worker')
            return subprocess.CompletedProcess(command, 0)

        for stage, directory in (('validate', 'validation'), ('profile', 'profile')):
            study_workflow.execute(stage, self.root/directory, self.plan, self.plan_sha,
                                   self.root, f.checkpoint, f.fixture.access_path,
                                   f.fixture.partitions, f.fixture.raw, launch=launch)
        self.validation = self.root/'validation/workflow.json'
        self.profile = self.root/'profile/workflow.json'
        self.review = self.root/'release-review.json'
        self.write_review()

    def write_review(self, **changes):
        review = dict(schema_version=1, purpose='part1_release_review', status='approved',
                      review_type='human', reviewers=list(study.EXECUTION_DESIGN['required_reviewers']),
                      review_reference='Synthetic review for fixture only', plan_sha256=self.plan_sha,
                      validation_workflow_sha256=file_hash(self.validation),
                      profile_workflow_sha256=file_hash(self.profile))
        review.update(changes)
        write_json(self.review, review)

    def freeze(self):
        value = study.freeze(self.plan, self.plan_sha, self.validation, file_hash(self.validation),
                             self.profile, file_hash(self.profile), self.review, file_hash(self.review),
                             self.root/'freeze')
        return self.root/'freeze/freeze.json', value

    def test_complete_eighteen_trial_chain_and_relocated_release(self):
        frozen, value = self.freeze()
        self.assertEqual(len(json.loads(self.profile.read_text())['outputs']['trials']), 18)
        self.assertEqual(value['schema_version'], 2)
        self.assertEqual(study.load_freeze(frozen, file_hash(frozen), self.plan_sha), value)
        self.assertNotIn('gpu_uuid', value['execution_characteristics'])
        self.assertNotIn('allocation_id', value['execution_characteristics'])
        self.assertEqual(sorted(p.name for p in frozen.parent.iterdir()), ['freeze.json'])
        fixture = self.fixture.fixture
        for precision in ('fp32', 'fp16', 'int8'):
            benchmark.run(self.root/'test-a'/precision, 'test_a', self.plan, self.plan_sha,
                          self.root, fixture.checkpoint, fixture.fixture.access_path,
                          fixture.fixture.partitions, fixture.fixture.raw, precision,
                          'synthetic-test-a-' + precision, frozen, file_hash(frozen),
                          runner_factory=test_benchmark.FakeRunner)
            self.assertFalse((self.root/'test-a'/precision/'freeze.json').exists())
        with tempfile.TemporaryDirectory() as directory:
            moved = Path(directory)/'relocated-study'
            shutil.copytree(self.root, moved)
            moved_freeze = moved/'freeze/freeze.json'
            original_bytes, original_text = Path.read_bytes, Path.read_text

            def refuse_original(path):
                self.assertFalse(path.resolve().is_relative_to(self.root.resolve()),
                                 'Relocated evidence read the original study tree')

            def read_bytes(path):
                refuse_original(path)
                return original_bytes(path)

            def read_text(path, *args, **kwargs):
                refuse_original(path)
                return original_text(path, *args, **kwargs)

            with patch.object(Path, 'read_bytes', read_bytes), patch.object(Path, 'read_text', read_text):
                self.assertEqual(study.load_freeze(moved_freeze, file_hash(moved_freeze), self.plan_sha), value)
                # Normal compare CLI entry point; population/native fixtures remain synthetic.
                args = ['compare', '--runs', *[str(moved/'test-a'/p/'run.json') for p in ('fp32', 'fp16', 'int8')],
                        '--output', str(moved/'comparison-relocated')]
                self.assertEqual(benchmark.main(args), 0)
                self.assertIn('FROZEN TEST-A', (moved/'comparison-relocated/analysis/report.md').read_text())
                self.assertFalse((moved/'comparison-relocated/freeze.json').exists())

    def test_self_consistent_candidate_rewrite_with_new_freeze_hash_is_rejected(self):
        frozen, value = self.freeze()
        altered = copy.deepcopy(value)
        # This is internally valid threshold arithmetic but is not the reviewed validation output.
        replacement = threshold.select([0, 1, 0, 1], [.1, .1, .1, .1])
        altered['selection'].update(replacement)
        altered['threshold'] = replacement['threshold']
        self.assertNotEqual(altered['threshold'], value['threshold'])
        write_json(frozen, altered)
        with self.assertRaisesRegex(ValueError, 'rederived validation'):
            study.load_freeze(frozen, file_hash(frozen), self.plan_sha)

    def test_incomplete_validation_or_profile_cannot_create_freeze(self):
        for workflow in (self.validation, self.profile):
            original = workflow.read_bytes()
            changed = json.loads(original)
            changed['status'] = 'incomplete'
            write_json(workflow, changed)
            self.write_review()
            with self.assertRaisesRegex(ValueError, 'completed workflow'):
                self.freeze()
            self.assertFalse((self.root/'freeze').exists())
            workflow.write_bytes(original)

    def test_missing_trial_rejected_even_with_rebound_workflow_and_review_hashes(self):
        changed = json.loads(self.profile.read_text())
        changed['outputs']['trials'].pop()
        write_json(self.profile, changed)
        self.write_review()
        with self.assertRaisesRegex(ValueError, 'every treatment trial'):
            self.freeze()

    def test_profile_summary_is_rederived_not_merely_hash_checked(self):
        path = self.root/'profile/resource.json'
        changed = json.loads(path.read_text())
        changed['summary'][0]['end_to_end_examples_per_second'] += 1
        write_json(path, changed)
        workflow = json.loads(self.profile.read_text())
        workflow['outputs']['resource'] = study.file_reference(path, self.profile.parent)
        write_json(self.profile, workflow)
        self.write_review()
        with self.assertRaisesRegex(ValueError, 'summary differs'):
            self.freeze()

    def test_validation_selection_is_rederived_from_predictions(self):
        path = self.root/'validation/threshold.json'
        changed = json.loads(path.read_text())
        changed['threshold'] = 1.
        write_json(path, changed)
        workflow = json.loads(self.validation.read_text())
        workflow['outputs']['threshold'] = study.file_reference(path, self.validation.parent)
        write_json(self.validation, workflow)
        self.write_review()
        with self.assertRaisesRegex(ValueError, 'rederived predictions'):
            self.freeze()

    def test_human_review_and_matching_reviewed_digests_are_required(self):
        for changes in ({'review_type': 'independent_automated'},
                        {'reviewers': ['Yash Chavan']},
                        {'profile_workflow_sha256': '0'*64},
                        {'review_reference': 'REPLACE with real review'}):
            with self.subTest(changes=changes):
                self.write_review(**changes)
                with self.assertRaises(ValueError):
                    self.freeze()
                self.assertFalse((self.root/'freeze').exists())

    def test_dependency_tamper_is_rechecked_at_every_release(self):
        frozen, _ = self.freeze()
        (self.root/'profile/trial-0-fp32/measurements.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            study.load_freeze(frozen, file_hash(frozen), self.plan_sha)

    def test_matched_a100_family_and_backend_characteristics(self):
        validation_env = json.loads((self.root/'validation/fp32/environment.json').read_text())
        profile_env = json.loads((self.root/'profile/trial-0-fp32/environment.json').read_text())
        self.assertNotEqual(validation_env['gpu_uuid'], profile_env['gpu_uuid'])
        self.assertEqual(study.execution_characteristics(validation_env), study.execution_characteristics(profile_env))
        changed = copy.deepcopy(profile_env)
        changed['gpu_name'] = 'NVIDIA L40S'
        with self.assertRaisesRegex(ValueError, 'A100 family'):
            study.check_execution_environment(changed, json.loads(self.plan.read_text()))
        changed = copy.deepcopy(profile_env)
        changed['flags']['attention'] = 'different backend'
        self.assertNotEqual(study.execution_characteristics(validation_env), study.execution_characteristics(changed))

    def test_rebound_profile_on_different_a100_configuration_cannot_freeze(self):
        workflow = json.loads(self.profile.read_text())
        trial_path, raw = study.checked_reference(self.profile.parent, workflow['outputs']['trials'][0])
        trial = json.loads(raw)
        environment_path = trial_path.parent/'environment.json'
        environment = json.loads(environment_path.read_text())
        environment['gpu_name'] = 'NVIDIA A100-SXM4-80GB'
        environment['gpu_total_memory'] *= 2
        write_json(environment_path, environment)
        trial['artifact_sha256']['environment.json'] = file_hash(environment_path)
        trial['environment_id'] = 'sha256:' + digest(canonical(environment))
        write_json(trial_path, trial)
        workflow['outputs']['trials'][0] = study.file_reference(trial_path, self.profile.parent)
        write_json(self.profile, workflow)
        self.write_review()
        with self.assertRaisesRegex(ValueError, 'scientific execution characteristics differ'):
            self.freeze()


if __name__ == '__main__':
    unittest.main()
