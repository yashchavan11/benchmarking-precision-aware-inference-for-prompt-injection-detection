"""Orchestration failures and real offline smoke checks; never executes a model."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import reproduce
from scripts import run_tests

ROOT = Path(__file__).resolve().parents[1]


class ReproductionTests(unittest.TestCase):
    def test_failed_stage_records_exit_and_stops(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            receipt = {'stages': []}
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, 'exit 7'):
                reproduce.run_stage('failure', [sys.executable, '-c',
                    'import sys; print("retained failure"); sys.exit(7)'], output, receipt, dict(os.environ))
            self.assertEqual(receipt['stages'][0]['returncode'], 7)
            self.assertIn('retained failure', (output / 'failure.log').read_text())

    def test_output_restrictions_preserve_existing_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            existing = root / 'outputs/existing'
            existing.mkdir(parents=True)
            (existing / 'keep').write_text('retained')
            with patch.object(reproduce, 'ROOT', root), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(reproduce.main(['--output', str(existing)]), 1)
                with self.assertRaises(SystemExit) as error:
                    reproduce.main(['--output', str(root / 'docs')])
                self.assertEqual(error.exception.code, 2)
            self.assertEqual((existing / 'keep').read_text(), 'retained')

    def test_install_failure_leaves_receipt_and_does_not_run_analysis(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            output = root / 'outputs/failure'
            with patch.object(reproduce, 'ROOT', root), patch.object(reproduce, 'protected_files', return_value={'frozen': 'hash'}), \
                 patch.object(reproduce.venv.EnvBuilder, 'create'), \
                 patch.object(reproduce, 'run_stage', side_effect=RuntimeError('install failed')) as stage, \
                 contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(reproduce.main(['--output', str(output)]), 1)
            self.assertEqual(stage.call_count, 1)
            receipt = json.loads((output / 'receipt.json').read_text())
            self.assertEqual(receipt['status'], 'failed')
            self.assertTrue(receipt['protected_inputs_unchanged'])
            self.assertFalse((output / 'synthetic').exists())

    def test_smoke_mode_omits_replay_and_integrity_change_fails(self):
        for changed in (False, True):
            with self.subTest(changed=changed), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                output = root / 'outputs/smoke'
                names = []
                def stage(name, command, output, receipt, env):
                    names.append(name)
                    if name == 'synthetic-smoke':
                        (output / 'synthetic/quality').mkdir(parents=True)
                        (output / 'synthetic/complete.json').write_text(json.dumps({'model_execution': False, 'data_role': 'synthetic'}))
                        for path in ('quality/results.json', 'quality/quality.csv', 'reliability.png', 'reliability.svg'):
                            (output / 'synthetic' / path).touch()
                snapshots = [{'frozen': 'a'}, {'frozen': 'b' if changed else 'a'}]
                with patch.object(reproduce, 'ROOT', root), patch.object(reproduce, 'protected_files', side_effect=snapshots), \
                     patch.object(reproduce.venv.EnvBuilder, 'create'), patch.object(reproduce, 'run_stage', side_effect=stage), \
                     contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(reproduce.main(['--output', str(output), '--smoke']), int(changed))
                self.assertNotIn('evidence-replay', names)
                self.assertNotIn('claims', names)
                self.assertEqual(json.loads((output / 'receipt.json').read_text())['status'], 'failed' if changed else 'complete')

    def test_strict_suite_rejects_skipped_tests(self):
        class Skipped(unittest.TestCase):
            @unittest.skip('intentional missing prerequisite')
            def test_missing(self):
                pass
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'tests.json'
            suite = unittest.defaultTestLoader.loadTestsFromTestCase(Skipped)
            with patch.object(unittest.defaultTestLoader, 'discover', return_value=suite), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(run_tests.run(output), 1)
            self.assertEqual(json.loads(output.read_text())['status'], 'failed')

    def test_real_synthetic_reporting_command(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'smoke'
            result = subprocess.run([sys.executable, str(ROOT / 'scripts/part1_analysis_pack.py'),
                '--comparison', str(ROOT / 'tests/fixtures/synthetic/comparison.json'), '--output', str(output), '--no-plots'],
                cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            marker = json.loads((output / 'complete.json').read_text())
            self.assertEqual(marker['data_role'], 'synthetic')
            self.assertFalse(marker['model_execution'])
            for name, sha in marker['artifact_sha256'].items():
                self.assertEqual(reproduce.digest(output / name), sha)

    def test_claim_checker_fails_on_changed_report(self):
        checks = ROOT / 'docs/evidence/final-check-20261205'
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / 'report.txt'
            original = (checks / 'deliverables/report-text.txt').read_text()
            self.assertIn('0.62', original)
            report.write_text(original.replace('0.62', '9.99'))
            result = subprocess.run([sys.executable, '-I', str(checks / 'claims_check.py'), str(ROOT),
                str(checks / 'deliverables'), str(report)], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn('FAIL', result.stdout)
            self.assertIn('claims checked:', result.stdout)


if __name__ == '__main__':
    unittest.main()
