import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from precision_benchmark import study, study_workflow
from precision_benchmark.pilot_inference import file_hash


class WorkflowTests(unittest.TestCase):
    def test_worker_failure_is_recorded_and_stops_subsequent_jobs(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            study.prepare_plan(root/'plan', 'synthetic approval')
            plan = root/'plan/plan.json'
            seen = []
            def fail(command, **kwargs):
                seen.append(command)
                raise subprocess.CalledProcessError(2, command)
            with self.assertRaisesRegex(ValueError, 'incomplete'):
                study_workflow.execute('profile', root/'out', plan, file_hash(plan), root, root, root, root, root, launch=fail)
            self.assertEqual(len(seen), 1)
            self.assertIn('precision_benchmark.profiling', seen[0])
            self.assertIn('fp32', seen[0])
            job = json.loads((root/'out/workflow.json').read_text())
            self.assertEqual(job['status'], 'incomplete')
            self.assertEqual(job['completed_commands'], 0)
            with self.assertRaises(FileExistsError):
                study_workflow.execute('profile', root/'out', plan, file_hash(plan), root, root, root, root, root, launch=fail)

    def test_test_a_requires_freeze_before_subprocess_or_output(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            study.prepare_plan(root/'plan', 'synthetic approval')
            plan = root/'plan/plan.json'
            with patch('subprocess.run', side_effect=AssertionError('launched')):
                with self.assertRaisesRegex(ValueError, 'explicit frozen'):
                    study_workflow.execute('test-a', root/'out', plan, file_hash(plan), root, root, root, root, root)
            self.assertFalse((root/'out').exists())

    def test_rotation_balances_each_position(self):
        orders = [study_workflow.profiling.order(i) for i in range(6)]
        for position in range(3):
            self.assertEqual(sorted(row[position] for row in orders), ['fp16']*2+['fp32']*2+['int8']*2)
