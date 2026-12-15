"""Exercise the new Slurm wrapper with stub inference/analysis, never with a GPU."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class RehearsalPipelineTests(unittest.TestCase):
    def exercise(self, failure='', slurm=True, existing=False):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / 'env/bin').mkdir(parents=True)
            (root / 'scripts').mkdir()
            (root / 'docs/evidence/part2-freeze-20261204').mkdir(parents=True)
            (root / 'docs/evidence/part2-freeze-20261204/freeze-02.json').write_text('{}')
            (root / 'input').mkdir()
            python = root / 'env/bin/python'
            python.write_text('#!/bin/bash\necho "ANALYSIS $*" >> "$TRACE"\n[[ "$*" != *"$FAIL_STAGE"* || -z "$FAIL_STAGE" ]] || exit 9\n')
            python.chmod(0o755)
            (root / 'scripts/measure_cascade_cost.sbatch').write_text(
                '#!/bin/bash\necho "MEASURE $*" >> "$TRACE"\n[[ "$FAIL_STAGE" != measure ]] || exit 7\n')
            output = root / 'result'
            if existing:
                output.mkdir()
                (output / 'keep').write_text('retained')
            args = [str(root / 'env'), *([str(root / 'input')] * 5), str(output)]
            env = dict(os.environ, TRACE=str(root / 'trace'), FAIL_STAGE=failure)
            env.pop('SLURM_JOB_ID', None)
            if slurm:
                env['SLURM_JOB_ID'] = 'synthetic-unit-test'
            # The module function stands in for Explorer's module system, not for inference.
            result = subprocess.run(['bash', '-c', 'module() { :; }; export -f module; exec bash "$@"',
                '_', str(ROOT / 'scripts/rehearse_pipeline.sbatch'), *args], cwd=root, env=env,
                capture_output=True, text=True, timeout=30)
            trace = (root / 'trace').read_text() if (root / 'trace').exists() else ''
            status = (output / 'status.txt').read_text() if (output / 'status.txt').exists() else ''
            if existing:
                self.assertEqual((output / 'keep').read_text(), 'retained')
            return result, trace, status

    def test_runs_validation_and_reports_in_order_without_test_b_release(self):
        result, trace, status = self.exercise()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(status, 'complete\n')
        self.assertIn(' rehearsal ', trace)
        self.assertIn('--role eligible_validation', trace)
        self.assertNotIn('--release-test-b', trace)
        lines = trace.splitlines()
        self.assertEqual(len(lines), 4)
        self.assertTrue(lines[0].startswith('MEASURE'))
        self.assertIn('analyze_test_b.py', lines[1])
        self.assertTrue(all('summarize_cascade_cost.py' in line for line in lines[2:]))

    def test_failed_measurement_or_analysis_stops_following_stages(self):
        for failure, calls in [('measure', 1), ('analyze_test_b.py', 2)]:
            with self.subTest(failure=failure):
                result, trace, status = self.exercise(failure)
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(status.startswith('failed'))
                self.assertEqual(len(trace.splitlines()), calls)

    def test_requires_slurm_and_preserves_existing_output(self):
        for options in ({'slurm': False}, {'existing': True}):
            with self.subTest(options=options):
                result, trace, status = self.exercise(**options)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(trace, '')
                self.assertEqual(status, '')
