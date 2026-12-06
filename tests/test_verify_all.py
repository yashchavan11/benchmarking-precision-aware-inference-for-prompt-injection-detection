"""Offline verifier regressions; no GPU, source dataset, or scientific rerun."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('final_verifier', ROOT/'docs/evidence/final-check-20261205/verify_all.py')
v = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(v)


class VerifyAllTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        v.results.clear()
        self.output = io.StringIO()
        self.redirect = contextlib.redirect_stdout(self.output)
        self.redirect.__enter__()
        self.addCleanup(self.redirect.__exit__, None, None, None)

    def test_roundoff_only_in_opted_in_refit_json(self):
        a, b = self.root/'new', self.root/'old'
        a.mkdir(); b.mkdir()
        base = dict(weight=[1.0], count=10, enabled=True, name='gate')
        changed = dict(base, weight=[1.0+1e-15])
        (a/'gate.json').write_text(json.dumps(changed)); (b/'gate.json').write_text(json.dumps(base))
        v.compare_dir('strict', a, b)
        self.assertEqual(v.finish(), 1)
        v.results.clear()
        v.compare_dir('refit', a, b, numeric_json={'gate.json'})
        self.assertEqual(v.finish(), 0)
        for changed in (dict(base, weight=[1.001]), dict(base, count=11), dict(base, enabled=1),
                        dict(base, weight=[float('nan')]), dict(base, weight=[float('inf')]),
                        dict(base, extra=1), dict(base, weight=[1.0, 1.0])):
            self.assertFalse(v.numeric_match(base, changed))

    def test_missing_empty_extra_and_changed_outputs_fail(self):
        a, b = self.root/'new', self.root/'old'
        a.mkdir(); b.mkdir()
        (b/'table.csv').write_text('count\n2\n')
        v.compare_dir('missing', a, b)
        self.assertEqual(v.finish(), 1)
        self.assertIn('MISSING OUTPUT', self.output.getvalue())
        (a/'table.csv').write_text('count\n3\n')
        v.results.clear(); v.compare_dir('changed', a, b)
        self.assertEqual(v.finish(), 1)
        (a/'table.csv').write_text((b/'table.csv').read_text())
        (a/'unexpected').write_text('extra')
        v.results.clear(); v.compare_dir('extra', a, b)
        self.assertEqual(v.finish(), 1)

    def test_summary_text_tolerance_keeps_counts_labels_and_structure_exact(self):
        self.assertTrue(v.numeric_text_match('fp32,10,0.7311501244937827', 'fp32,10,0.7311501244937824'))
        for bad in ('fp32,11,0.7311501244937824', 'fp16,10,0.7311501244937824',
                    'fp32,10,0.7312', 'fp32,10,nan', 'fp32,10,inf', 'fp32,10,0.7311501244937824,extra'):
            self.assertFalse(v.numeric_text_match('fp32,10,0.7311501244937827', bad))

    def test_selected_nested_csv_is_required_and_compared_to_flat_reference(self):
        a, b = self.root/'new', self.root/'old'
        (a/'quality').mkdir(parents=True); b.mkdir()
        (a/'quality/quality.csv').write_text('count,score\n10,0.5000000000000001\n')
        (b/'quality.csv').write_text('count,score\n10,0.5\n')
        v.compare_dir('nested', a, b, only={'quality/quality.csv'}, numeric_csv={'quality/quality.csv'})
        self.assertEqual(v.finish(), 0)
        (a/'quality/quality.csv').unlink()
        v.results.clear()
        v.compare_dir('nested', a, b, only={'quality/quality.csv'}, numeric_csv={'quality/quality.csv'})
        self.assertEqual(v.finish(), 1)

    def test_child_failure_reports_diagnostic_and_stops(self):
        with self.assertRaises(RuntimeError):
            v.run('broken command', ['-c', 'import sys; print("specific failure", file=sys.stderr); sys.exit(7)'])
        self.assertEqual(v.finish(), 1)
        self.assertIn('exit 7', self.output.getvalue())
        self.assertIn('specific failure', self.output.getvalue())

    def test_main_propagates_comparison_failures_and_preserves_existing_work(self):
        with patch.object(v, 'verify', side_effect=lambda: v.results.append(('bad', 'MISMATCH', 'hash'))):
            self.assertEqual(v.main([str(self.root/'work')]), 1)
        marker = self.root/'work/keep'; marker.write_text('retained')
        with patch.object(v, 'verify') as verifier:
            self.assertEqual(v.main([str(self.root/'work')]), 1)
            verifier.assert_not_called()
        self.assertEqual(marker.read_text(), 'retained')
        with patch.object(v, 'verify', side_effect=lambda: v.results.append(('good', 'MATCH', 'hash'))):
            self.assertEqual(v.main([str(self.root/'success')]), 0)

    def test_cli_returns_nonzero_for_existing_directory(self):
        result = subprocess.run([sys.executable, str(SPEC.origin), str(self.root)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn('Verification stopped', result.stdout)

    def test_full_development_runs_selected_even_with_smoke_names(self):
        # Intercept execution, but exercise the real verification orchestration and path selection.
        for folder, limited in [('cost01/smoke-01/fp32-tf32-16384', 16),
                                ('cost02/smoke2-01/cascade-gate-16384', 16),
                                ('cost01/part-a-01/fp16-16384', None),
                                ('cost01/part-a-01/fp32-tf32-16384', None),
                                ('cost02/part-c-01/cascade-gate-16384', None),
                                ('cost02/part-c-01/int8-16384', None),
                                ('cost02/part-d-01/fp32-16384', None)]:
            p = self.root/folder; p.mkdir(parents=True)
            (p/'cost.json').write_text(json.dumps({'limited_to_first_rows': limited}))
        class ReachedFullRuns(Exception):
            pass
        def run(label, args, isolated=False):
            if label == 'B. dev cost':
                records = [Path(a)/'cost.json' for a in args if isinstance(a, Path) and (a/'cost.json').exists()]
                self.assertEqual(len(records), 5)
                self.assertTrue(all(json.loads(p.read_text())['limited_to_first_rows'] is None for p in records))
                raise ReachedFullRuns()
            return 0, b'', b''
        with patch.object(v, 'REPO', ROOT), patch.object(v, 'WORK', self.root), \
             patch.object(v, 'extract', side_effect=lambda archive, name: self.root/name), \
             patch.object(v, 'compare_dir'), patch.object(v, 'compare_stdout'), patch.object(v, 'run', side_effect=run):
            with self.assertRaises(ReachedFullRuns):
                v.verify()


if __name__ == '__main__':
    unittest.main()
