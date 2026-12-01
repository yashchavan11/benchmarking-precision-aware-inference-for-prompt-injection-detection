"""Presentation/guard checks using invented fixtures only; no real Test-A release."""
import copy
import csv
from contextlib import redirect_stderr
from io import StringIO
import json
from pathlib import Path, PureWindowsPath
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import part1_analysis_pack as target

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT/'tests/fixtures/synthetic'
PLOT_PACKAGES = ROOT/'outputs/review-fixes-20261118/plot-packages'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def resource_fixture(root):
    """Minimal invented linkage for unit-testing post-validation presentation only.

    The canonical release validator is mocked explicitly in callers. This fixture is
    neither a valid freeze nor an approval and contains no review record or real data.
    """
    profile_dir = root/'profile'
    profile_dir.mkdir()
    plan_sha = 'a'*64
    resource = dict(plan_sha256=plan_sha,
                    summary=[dict(precision=p, trials=6, requests=768, batch_size=1,
                                  end_to_end_examples_per_second=12., peak_allocated_mib=20.,
                                  peak_reserved_mib=24., forward_median_ms=30., forward_p95_ms=40.,
                                  end_to_end_median_ms=35., end_to_end_p95_ms=45.)
                             for p in target.artifacts.PRECISIONS],
                    boundaries={'forward': 'invented forward boundary', 'end_to_end': 'invented end-to-end boundary'},
                    limitations=['Invented unit-test profile only.'])
    target.write_json(profile_dir/'resource.json', resource)
    workflow = dict(status='complete', stage='profile', outputs={
        'resource': target.study.file_reference(profile_dir/'resource.json', profile_dir)})
    target.write_json(profile_dir/'workflow.json', workflow)
    frozen = dict(plan_sha256=plan_sha,
                  plan={'primary_endpoint': 'macro_f1', 'profiling': {'examples': 128, 'repetitions': 6}},
                  profile_workflow=target.study.file_reference(profile_dir/'workflow.json', root))
    target.write_json(root/'freeze.json', frozen)
    manifest = dict(data_role='test_a', plan_sha256=plan_sha,
                    freeze=target.study.file_reference(root/'freeze.json', root))
    path = root/'comparison.json'
    target.write_json(path, manifest)
    result = copy.deepcopy(target.report.analyze(FIXTURE/'comparison.json'))
    result['data_role'] = 'test_a'
    result['population_id'] = 'invented-unit-test-comparison-not-an-actual-release'
    result['uncertainty'] = dict(confidence=.95, replicates=2000, seed=20261128,
                                method='invented-display-fixture',
                                paired_vs_fp32={'int8': {'macro_f1': dict(estimate_pp=25., lower_pp=0.,
                                                                        upper_pp=50., valid_replicates=2000)}},
                                limitations=['Invented interval for a display test only.'])
    return path, result, profile_dir/'resource.json'


class AnalysisPackTests(unittest.TestCase):
    def test_pinned_synthetic_pack_has_counts_metrics_errors_and_no_resource_claim(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture = shutil.copytree(FIXTURE, root/'fixture')/'comparison.json'
            output = root/'pack'
            with patch.object(target, 'reviewed_profile', side_effect=AssertionError('No resource reads')):
                value = target.build(fixture, output, plots=False)
            self.assertEqual(value['status'], 'complete')
            self.assertEqual(value['data_role'], 'synthetic')
            text = (output/'report.md').read_text(encoding='utf-8')
            for phrase in ('SYNTHETIC DEMONSTRATION', 'NOT MODEL RESULTS', 'macro-F1', 'Calibration',
                           'Descriptive truncation', 'No actual resource evidence'):
                self.assertIn(phrase, text)
            self.assertFalse((output/'validation_profile.json').exists())
            self.assertFalse((output/'reliability.png').exists())
            with (output/'reliability_bins.csv').open(newline='', encoding='utf-8') as handle:
                bins = list(csv.DictReader(handle))
            self.assertEqual(len(bins), 30)
            for precision in target.artifacts.PRECISIONS:
                group = [r for r in bins if r['precision'] == precision]
                self.assertEqual(sum(int(r['count']) for r in group), 8)
                self.assertEqual(sum(r['upper_inclusive'] == 'True' for r in group), 1)
                self.assertTrue(all(r['mean_score'] == '' for r in group if r['count'] == '0'))
            quality = read(output/'quality/results.json')
            self.assertEqual(quality['quality']['fp32']['macro_f1'], .5)
            self.assertEqual(quality['quality']['int8']['macro_f1'], .75)
            self.assertEqual(len(quality['errors']), 12)
            provenance = read(output/'provenance.json')
            self.assertIsNone(provenance['resource_data_role'])
            self.assertEqual(provenance['comparison']['path'], '../fixture/comparison.json')
            self.assertEqual(target.study.checked_reference(output, provenance['comparison'])[1], fixture.read_bytes())
            self.assertEqual(provenance['canonical_analysis_sources_before'], provenance['canonical_analysis_sources_after'])
            for name, expected in value['artifact_sha256'].items():
                self.assertEqual(target.file_hash(output/name), expected)
            before = (output/'complete.json').read_bytes()
            with self.assertRaises(target.PackError):
                target.build(fixture, output, plots=False)
            self.assertEqual((output/'complete.json').read_bytes(), before)

    def test_cross_volume_cli_explains_staging_before_analysis_or_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for role, expected in [('test_a', '--bundle test-a'), ('synthetic', 'tests/fixtures/synthetic')]:
                with self.subTest(role=role):
                    comparison = root/(role+'.json')
                    target.write_json(comparison, {'data_role': role})
                    output = root/role
                    errors = StringIO()
                    # Supply the two resolved Windows paths without mounting a second volume.
                    resolved = [PureWindowsPath('C:/inputs/file'), PureWindowsPath('D:/outputs/pack')]
                    with (
                        patch.object(Path, 'resolve', side_effect=resolved),
                        patch.object(target.report, 'analyze', side_effect=AssertionError('No analysis')),
                        redirect_stderr(errors),
                    ):
                        self.assertEqual(target.main(['--comparison', str(comparison), '--output', str(output)]), 2)
                    self.assertIn(expected, errors.getvalue())
                    self.assertFalse(output.exists())

    def test_roles_and_relabelled_synthetic_inputs_fail_before_referenced_reads(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for role in ('test_b', 'eligible_training', 'eligible_validation', 'synthetic'):
                path = root/(role+'.json')
                target.write_json(path, {'data_role': role, 'examples': {'path': 'must-not-open.json'}})
                with patch.object(target.report, 'analyze', side_effect=AssertionError('Referenced reads forbidden')):
                    with self.assertRaises(target.PackError):
                        target.build(path, root/(role+'-output'), plots=False)
                self.assertFalse((root/(role+'-output')).exists())

    def test_byte_identical_relocated_fixture_passes_but_altered_prediction_does_not(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(FIXTURE, root/'fixture')
            target.build(root/'fixture/comparison.json', root/'okay', plots=False)
            (root/'fixture/fp32.jsonl').write_text('altered invented data')
            with self.assertRaisesRegex(target.PackError, 'inventory'):
                target.build(root/'fixture/comparison.json', root/'bad', plots=False)
            self.assertFalse((root/'bad').exists())

    def test_missing_test_a_freeze_fails_canonical_validation_before_profile_ingestion(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target.write_json(root/'comparison.json', {'schema_version': 1, 'data_role': 'test_a',
                'freeze': {'path': 'absent.json', 'sha256': '0'*64}, 'plan_sha256': '0'*64})
            with patch.object(target, 'reviewed_profile', side_effect=AssertionError('Resource ingestion forbidden')):
                with self.assertRaises(target.PackError):
                    target.build(root/'comparison.json', root/'failed', plots=False)
            state = read(root/'failed/pack.json')
            self.assertEqual(state['stage'], 'validate_comparison')
            self.assertEqual(state['status'], 'incomplete')
            self.assertFalse((root/'failed/complete.json').exists())

    def test_reviewed_profile_linkage_and_ci_display_follow_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path, result, _ = resource_fixture(root)
            events = []
            original = target.reviewed_profile
            def validate(path):
                events.append('canonical-validation')
                return result
            def profile(path, manifest):
                self.assertEqual(events, ['canonical-validation'])
                events.append('reviewed-profile')
                return original(path, manifest)
            with patch.object(target.report, 'analyze', side_effect=validate), patch.object(target, 'reviewed_profile', side_effect=profile):
                target.build(path, root/'pack', plots=False)
            self.assertEqual(events, ['canonical-validation', 'reviewed-profile'])
            text = (root/'pack/report.md').read_text(encoding='utf-8')
            self.assertIn('reviewed eligible-validation profiling measurements', text)
            self.assertIn('not measurements over the Test-A quality population', text)
            self.assertIn('pointwise intervals', text)
            self.assertIn('candidate minus FP32', text)
            self.assertEqual(read(root/'pack/provenance.json')['resource_data_role'], 'eligible_validation')
            self.assertEqual(read(root/'pack/provenance.json')['primary_endpoint'], 'macro_f1')

    def test_changed_hash_bound_profile_is_rejected_and_preserved_as_failed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path, result, resource = resource_fixture(root)
            resource.write_text('{}')
            with patch.object(target.report, 'analyze', return_value=result):
                with self.assertRaises(target.PackError):
                    target.build(path, root/'failed', plots=False)
            self.assertEqual(read(root/'failed/pack.json')['stage'], 'read_reviewed_validation_profile')
            self.assertFalse((root/'failed/complete.json').exists())
            self.assertFalse((root/'failed/quality').exists())

    def test_plot_failure_and_changed_code_do_not_get_completion_markers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture = shutil.copytree(FIXTURE, root/'fixture')/'comparison.json'
            with patch.object(target, 'plot_reliability', side_effect=RuntimeError('synthetic rendering failure')):
                with self.assertRaises(target.PackError):
                    target.build(fixture, root/'plot-failure')
            self.assertTrue((root/'plot-failure/quality/results.json').exists())
            self.assertEqual(read(root/'plot-failure/pack.json')['stage'], 'plot_reliability')
            self.assertFalse((root/'plot-failure/complete.json').exists())
            with patch.object(target.study, 'sources', side_effect=[{'synthetic.py': 'a'}, {'synthetic.py': 'b'}]):
                with self.assertRaises(target.PackError):
                    target.build(fixture, root/'code-failure', plots=False)
            self.assertFalse((root/'code-failure/complete.json').exists())

    @unittest.skipUnless(PLOT_PACKAGES.is_dir(), 'Optional plotting packages are unavailable')
    def test_reliability_plot_has_three_treatments_and_explicit_synthetic_label(self):
        result = target.report.analyze(FIXTURE/'comparison.json')
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            target.plot_reliability(result, output, PLOT_PACKAGES)
            self.assertTrue((output/'reliability.png').read_bytes().startswith(b'\x89PNG\r\n\x1a\n'))
            svg = (output/'reliability.svg').read_text(encoding='utf-8')
            for phrase in ('SYNTHETIC FIXTURE - NOT MODEL RESULTS', 'FP32', 'FP16', 'INT8', 'n=8', 'Examples'):
                self.assertIn(phrase, svg)

    def test_cli_rehearsal_is_offline_and_unmistakably_synthetic(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture = shutil.copytree(FIXTURE, root/'fixture')/'comparison.json'
            output = root/'cli'
            result = subprocess.run([sys.executable, '-B', str(ROOT/'scripts/part1_analysis_pack.py'),
                '--comparison', str(fixture), '--output', str(output), '--no-plots'],
                capture_output=True, text=True, cwd=ROOT)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)['data_role'], 'synthetic')
            self.assertFalse(json.loads(result.stdout)['model_execution'])


if __name__ == '__main__':
    unittest.main()
