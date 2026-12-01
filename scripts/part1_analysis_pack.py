"""Offline presentation pack for validated Test-A results or labelled synthetic fixtures.

The frozen package remains the authority for eligibility, freeze checks and arithmetic.
Resources come only from the validation profile bound to that freeze. No model is run.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from precision_benchmark import artifacts, input_data, report, study
from precision_benchmark.pilot_inference import file_hash, write_json

SYNTHETIC_FILES = {
    'comparison.json': 'e11debc5d5b09dbfcd5a05e735ad3ebcfc326c008665420fa5bd5bbd055d56e7',
    'examples.jsonl': '20e7be5333e2618c819a61fb6593cebbc55cb73d641cad837793196184a2e2aa',
    'fp32.run.json': 'cf32250a565d53120b33259ff2efd6e2ae8f1147e7e8e6a06069ffbf9d3e2a3d',
    'fp16.run.json': 'ccb374d9a5807aeee6a5c067cb0d18e0512ed65157919ae72a182cf75d14500d',
    'int8.run.json': '9f3bbed86ae13d5818ecf79944c5ce025c6e059e57edafaa6663b29337b54fd5',
    'fp32.jsonl': '24d65a9dbf892bb9bfa06ed0d4a570abe511a3fef1fc797eae690e028f5b583b',
    'fp16.jsonl': '3be35db65496b30e761460a4f68563a3e2a4e40e0125d27dd4cadc792cee5c3b',
    'int8.jsonl': '288fc8fb5ec91a8af5078bbafed26f82dc41f29868dc50732d421d0cc4ca5cce',
}


class PackError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise PackError(message)


def verify_synthetic_fixture(comparison_path, comparison_sha):
    require(comparison_sha == SYNTHETIC_FILES['comparison.json'],
            'Synthetic mode accepts only the pinned invented eight-example demonstration')
    for name, expected in SYNTHETIC_FILES.items():
        path = comparison_path if name == 'comparison.json' else comparison_path.parent / name
        require(not path.is_symlink() and file_hash(path) == expected,
                'Synthetic fixture inventory differs from its pinned invented bytes')


def reliability_rows(result):
    rows = []
    for precision in artifacts.PRECISIONS:
        quality = result['quality'][precision]
        bins = quality['calibration_bins']
        require(len(bins) == 10 and sum(b['count'] for b in bins) == quality['n'],
                'Reliability bins must account for every example')
        for index, item in enumerate(bins):
            require(item['lower'] == index / 10 and item['upper'] == (index + 1) / 10
                    and type(item['count']) is int and item['count'] >= 0,
                    'Expected ten equal-width reliability bins')
            rows.append(dict(precision=precision, bin=index + 1,
                             upper_inclusive=index == 9, **item))
    return rows


def reviewed_profile(comparison_path, manifest):
    """Called only after report.analyze has revalidated the complete release chain."""
    frozen_path, raw = study.checked_reference(comparison_path.parent, manifest['freeze'])
    frozen = input_data.parsed(raw)
    workflow_path, raw = study.checked_reference(frozen_path.parent, frozen['profile_workflow'])
    workflow = input_data.parsed(raw)
    resource_path, raw = study.checked_reference(workflow_path.parent, workflow['outputs']['resource'])
    resource = input_data.parsed(raw)
    require(workflow['status'] == 'complete' and workflow['stage'] == 'profile'
            and resource['plan_sha256'] == manifest['plan_sha256'] == frozen['plan_sha256']
            and frozen['plan']['primary_endpoint'] == 'macro_f1',
            'Reviewed validation profile does not match the comparison plan')
    return resource, frozen['plan'], {
        'freeze': (frozen_path, manifest['freeze']['sha256']),
        'profile_workflow': (workflow_path, frozen['profile_workflow']['sha256']),
        'validation_profile': (resource_path, workflow['outputs']['resource']['sha256']),
    }


def plot_reliability(result, output, plot_packages=None):
    if plot_packages is not None:
        require(Path(plot_packages).is_dir(), 'Plot package directory is unavailable')
        sys.path.insert(0, str(Path(plot_packages).resolve()))
    os.environ.setdefault('MPLCONFIGDIR', str((output / '.plot-cache').resolve()))
    try:
        import matplotlib
        matplotlib.use('Agg', force=True)
        from matplotlib import pyplot as plt
        from matplotlib.ticker import MaxNLocator
    except ImportError as error:
        raise PackError('Matplotlib is unavailable; supply --plot-packages or explicitly use --no-plots') from error
    synthetic = result['data_role'] == 'synthetic'
    colors = ('#0072B2', '#D55E00', '#009E73')
    with plt.rc_context({'font.family': 'DejaVu Sans', 'font.size': 9,
                         'axes.spines.top': False, 'axes.spines.right': False,
                         'svg.fonttype': 'none'}):
        fig, axes = plt.subplots(2, 3, figsize=(11.4, 6.4),
                                 gridspec_kw={'height_ratios': [3, 1.4]}, constrained_layout=True)
        for column, (precision, color) in enumerate(zip(artifacts.PRECISIONS, colors)):
            quality = result['quality'][precision]
            bins = quality['calibration_bins']
            present = [b for b in bins if b['count']]
            ax, counts = axes[0, column], axes[1, column]
            ax.plot([0, 1], [0, 1], '--', color='#888888', linewidth=1, label='Diagonal reference')
            ax.plot([b['mean_score'] for b in present], [b['fraction_positive'] for b in present],
                    'o-', color=color, linewidth=1.5, markersize=5, label='Observed bins')
            ax.set(xlim=(-.02, 1.02), ylim=(-.03, 1.03), xlabel='Mean injection score',
                   xticks=[i / 5 for i in range(6)], yticks=[i / 5 for i in range(6)],
                   title=f"{precision.upper()}  |  n={quality['n']}\nBrier {quality['brier']:.4f}  |  ECE {quality['ece_10_equal_width']:.4f}")
            ax.grid(alpha=.2)
            if column == 0:
                ax.set_ylabel('Observed injection fraction')
            bars = counts.bar([(b['lower'] + b['upper']) / 2 for b in bins],
                              [b['count'] for b in bins], width=.085, color=color, alpha=.8)
            counts.bar_label(bars, fontsize=7, padding=2)
            counts.set(xlim=(0, 1), xlabel='Injection-score bin',
                       ylabel='Examples' if column == 0 else '')
            counts.margins(y=.25)
            counts.yaxis.set_major_locator(MaxNLocator(nbins=4, integer=True))
        title = 'SYNTHETIC FIXTURE - NOT MODEL RESULTS' if synthetic else 'Frozen Test-A: injection-score reliability'
        fig.suptitle(title + '\nTen equal-width bins; dashed line is y=x; all bin counts retained', fontsize=12)
        try:
            fig.canvas.draw()
            fig.savefig(output / 'reliability.png', dpi=300, facecolor='white', bbox_inches='tight', pad_inches=.12)
            fig.savefig(output / 'reliability.svg', facecolor='white', bbox_inches='tight', pad_inches=.12,
                        metadata={'Date': None})
        finally:
            plt.close(fig)
    return {'matplotlib': matplotlib.__version__, 'graphics': ['reliability.png', 'reliability.svg']}


def interval_rows(result):
    return [dict(precision=p, metric=m, **interval)
            for p, metrics in result.get('uncertainty', {}).get('paired_vs_fp32', {}).items()
            for m, interval in metrics.items()]


def subgroup_rows(result):
    return [dict(precision=p, subgroup=group, **values)
            for p, groups in result['truncation_subgroups'].items() for group, values in groups.items()]


def render_summary(result, profile, plan, plots):
    synthetic = result['data_role'] == 'synthetic'
    title = 'SYNTHETIC DEMONSTRATION - NOT MODEL RESULTS' if synthetic else 'FROZEN TEST-A ANALYSIS PACK'
    primary = 'macro-F1 (illustrative display, not a scientific selection)' if synthetic else 'macro-F1'
    quality = [dict(precision=p, **result['quality'][p]) for p in artifacts.PRECISIONS]
    table = report.markdown_table
    lines = [f'# {title}', '',
             'All values below are invented fixtures.' if synthetic else
             'Quality is measured on the designated Test-A subset of PromptShield, after the validated release freeze.', '',
             f"Population: {report.display(result['population_id'])}.",
             f"Primary endpoint: **{primary}**. Shared threshold: {result['threshold']} (positive when score >= threshold).", '',
             '## Quality and confusion counts', '',
             'Rates are fractions; injection is class 1. Reference labels determine correctness.', '',
             table(('precision', 'n', 'macro_f1', 'accuracy', 'benign_support', 'injection_support',
                    'tn', 'fp', 'fn', 'tp', 'injection_precision', 'injection_recall', 'fpr', 'fnr', 'roc_auc'), quality), '',
             '## Paired differences', '',
             table(('precision', 'both_correct', 'introduced_errors', 'corrected_errors', 'both_wrong',
                    'disagreements', 'disagreement_rate', 'accuracy_delta_pp'),
                   [dict(precision=p, **v) for p, v in result['paired_vs_fp32'].items()]), '']
    if 'uncertainty' in result:
        u = result['uncertainty']
        lines += [f"{u['confidence']:.0%} pointwise intervals; method `{u['method']}`, {u['replicates']} draws, seed {u['seed']}.",
                  'Differences are candidate minus FP32, in percentage points. Higher FPR is worse; higher accuracy/F1/recall is better.', '',
                  table(('precision', 'metric', 'estimate_pp', 'lower_pp', 'upper_pp', 'valid_replicates'), interval_rows(result)), '',
                  *['- ' + item for item in u['limitations']], '']
    else:
        lines += ['No confidence interval is supplied for this synthetic demonstration.', '']
    lines += ['FP32 is a comparison baseline, not ground truth. Differences do not establish a gate benefit.', '',
              '## Calibration', '', table(('precision', 'n', 'brier', 'ece_10_equal_width'), quality), '',
              'Raw injection scores are not assumed calibrated. Lower Brier/ECE is better. Ten equal-width bins use',
              'lower-inclusive/upper-exclusive endpoints, except the final bin includes 1. Empty bins remain in',
              '[reliability_bins.csv](reliability_bins.csv); the curves use only nonempty bins.', '']
    if plots:
        lines += ['![Injection-score reliability and all ten bin counts](reliability.png)', '',
                  '[Vector graphic](reliability.svg)', '']
    else:
        lines += ['Graphics were explicitly omitted with `--no-plots`; bin data and counts remain available.', '']
    groups = subgroup_rows(result)
    lines += ['## Descriptive truncation groups', '',
              table(('precision', 'subgroup', 'n', 'benign_support', 'injection_support', 'macro_f1',
                     'accuracy', 'injection_recall', 'fpr'), groups) if groups else 'Token-length metadata is unavailable.', '',
              'These subgroup summaries are descriptive, without subgroup intervals or a causal truncation claim.',
              'N/A denotes an undefined metric; support and counts must accompany comparisons.', '',
              '## Error records', '',
              '[All paired error records, including shared errors](quality/error_analysis.csv) and',
              '[the original evaluator report](quality/report.md) are regenerated in this pack. They contain no prompt text.', '',
              '## Separately scoped validation resource profile', '']
    if profile is None:
        lines += ['No actual resource evidence is included. Synthetic classification fixtures do not establish latency, memory or throughput.', '']
    else:
        lines += ['These are the **reviewed eligible-validation profiling measurements** bound to the Test-A freeze,',
                  'not measurements over the Test-A quality population. No arbitrary profile is ingested.',
                  f"Profile inputs: {plan['profiling']['examples']} validation examples per trial; {plan['profiling']['repetitions']} trials per treatment.", '',
                  table(tuple(profile['summary'][0]), profile['summary']), '',
                  'Latency columns are milliseconds, memory columns MiB, and throughput examples per measured wall-clock second.', '',
                  *[f"- {key}: {value}" for key, value in profile['boundaries'].items()], '',
                  *['- ' + value for value in profile['limitations']], '',
                  '[Validated profile data and raw trial measurements](validation_profile.json)', '']
    lines += ['## Provenance and limits', '',
              '[Provenance](provenance.json) records input/reference hashes, the frozen package sources and this postprocessor.',
              'This pack performs no inference, threshold selection, annotation adjudication, release or approval.',
              'The original evaluator has no resource-ingestion step; its resource-unavailable note is separate from the reviewed profile linked here.',
              'A `complete.json` marker is written only after all requested artifacts are finished.', '']
    return '\n'.join(lines)


def build(comparison_path, output, *, plots=True, plot_packages=None):
    comparison_path, output = Path(comparison_path), Path(output)
    require(not output.exists(), 'Output directory already exists; preserve previous evidence')
    raw = comparison_path.read_bytes()
    manifest = input_data.parsed(raw)
    require(manifest.get('data_role') in ('test_a', 'synthetic'),
            'Only a frozen Test-A comparison or explicitly labelled synthetic fixture is accepted')
    if comparison_path.resolve().drive.casefold() != output.resolve().drive.casefold():
        if manifest['data_role'] == 'synthetic':
            raise PackError('Copy the complete tests/fixtures/synthetic directory onto the output volume '
                            'and use its comparison.json so evidence references remain relative.')
        raise PackError('Stage the frozen evidence on the output volume with '
                        'python scripts/stage_part1_evidence.py --bundle test-a --output NEW_DIRECTORY '
                        'and use the staged comparison.json so evidence references remain relative.')
    comparison_sha = hashlib.sha256(raw).hexdigest()
    if manifest['data_role'] == 'synthetic':
        verify_synthetic_fixture(comparison_path, comparison_sha)
    source_before, postprocessor_sha = study.sources(), file_hash(__file__)
    output.mkdir(parents=True, exist_ok=False)
    state = dict(status='incomplete', stage='validate_comparison', data_role=manifest['data_role'],
                 model_execution=False, plots_requested=plots)
    write_json(output / 'pack.json', state)
    try:
        # Test-A's canonical validator necessarily checks the hash-bound profile as part of
        # freeze validation. No independent resource ingestion occurs before this succeeds.
        result = report.analyze(comparison_path)
        require(file_hash(comparison_path) == comparison_sha and result['data_role'] == manifest['data_role'],
                'Comparison changed during validation')
        profile, plan, references = None, None, {}
        if manifest['data_role'] == 'test_a':
            state['stage'] = 'read_reviewed_validation_profile'
            write_json(output / 'pack.json', state)
            profile, plan, references = reviewed_profile(comparison_path, manifest)
        state['stage'] = 'write_analysis'
        write_json(output / 'pack.json', state)
        report.write_report(result, output / 'quality')
        bins = reliability_rows(result)
        report.write_csv(output / 'reliability_bins.csv', tuple(bins[0]), bins)
        report.write_csv(output / 'paired_intervals.csv',
                         ('precision', 'metric', 'estimate_pp', 'lower_pp', 'upper_pp', 'valid_replicates'), interval_rows(result))
        report.write_csv(output / 'truncation_groups.csv', ('precision', 'subgroup', *report.QUALITY_FIELDS[1:]), subgroup_rows(result))
        if profile is not None:
            write_json(output / 'validation_profile.json', profile)
            report.write_csv(output / 'validation_resources.csv', tuple(profile['summary'][0]), profile['summary'])
        plotting = {'graphics': [], 'omitted_by_request': not plots}
        if plots:
            state['stage'] = 'plot_reliability'
            write_json(output / 'pack.json', state)
            plotting = plot_reliability(result, output, plot_packages)
        provenance = dict(schema_version=1, data_role=result['data_role'],
                          comparison=study.file_reference(comparison_path, output, comparison_sha),
                          resource_data_role='eligible_validation' if profile is not None else None,
                          primary_endpoint=plan['primary_endpoint'] if plan is not None else None,
                          reviewed_resource_references={key: study.file_reference(path, output, sha)
                                                       for key, (path, sha) in references.items()},
                          quality_input_sha256=result['source_sha256'],
                          analysis_sources=result['analysis_sha256'],
                          canonical_analysis_sources_before=source_before,
                          canonical_analysis_sources_after=study.sources(), postprocessor_sha256=postprocessor_sha,
                          python=result['python_version'], plotting=plotting, model_execution=False,
                          created_at_utc=datetime.now(timezone.utc).isoformat())
        write_json(output / 'provenance.json', provenance)
        (output / 'report.md').write_text(render_summary(result, profile, plan, plots), encoding='utf-8', newline='\n')
        require(provenance['canonical_analysis_sources_after'] == source_before
                and study.sources() == source_before and file_hash(__file__) == postprocessor_sha,
                'Analysis sources changed during pack generation')
        state.update(status='complete', stage='complete')
        write_json(output / 'pack.json', state)
        files = {p.relative_to(output).as_posix(): file_hash(p) for p in sorted(output.rglob('*'))
                 if p.is_file() and '.plot-cache' not in p.parts}
        complete = dict(schema_version=1, status='complete', data_role=result['data_role'],
                        model_execution=False, plots_requested=plots, artifact_sha256=files)
        write_json(output / 'complete.json', complete)
        return complete
    except Exception as error:
        state.update(status='incomplete', error_type=type(error).__name__)
        if type(error) is PackError:
            state['failure_reason'] = str(error)
        write_json(output / 'pack.json', state)
        raise PackError('Analysis pack incomplete; preserve its directory and inspect pack.json') from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--comparison', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--plot-packages', type=Path)
    parser.add_argument('--no-plots', action='store_true')
    args = parser.parse_args(argv)
    try:
        value = build(args.comparison, args.output, plots=not args.no_plots, plot_packages=args.plot_packages)
    except PackError as error:
        print(str(error), file=sys.stderr)
        return 2
    except (ValueError, OSError):
        print('Analysis pack did not complete; preserve existing outputs and inspect pack.json if present.', file=sys.stderr)
        return 2
    print(json.dumps({'status': value['status'], 'data_role': value['data_role'], 'model_execution': False}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
