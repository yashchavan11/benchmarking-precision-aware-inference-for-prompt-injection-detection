"""Plot verified development resources from the retained raw profiling archive.

Standard-library verification and arithmetic precede optional Matplotlib imports.
This reporting script does not import the pinned inference package, run a model,
read protected-test data, or change a plan/freeze. Use a new output directory.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import tarfile
import tempfile

MODES = ('fp32', 'fp16', 'int8')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def close(actual, expected):
    require(math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-12), 'Published resource value differs from raw evidence')


def verified_inputs(evidence):
    receipt = json.loads((evidence / 'profiling.json').read_bytes())
    require(receipt.get('role') == 'eligible_validation'
            and receipt.get('profile_workflow_sha256') == '4c2d21dcc620bec7f57234d913c72b2bec294eaa8cfdac535398e523f43322d6',
            'Expected the reviewed November 30 validation profile')
    independent = json.loads((evidence / 'profile-independent.json').read_bytes())
    require(receipt['status'] == 'complete' and independent['status'] == 'passed', 'Development evidence is not verified complete')
    archive_path = evidence / receipt['archive']['path']
    require(digest(archive_path.read_bytes()) == receipt['archive']['sha256'], 'Profiling archive hash mismatch')
    with tarfile.open(archive_path, 'r:gz') as archive:
        members = {m.name: m for m in archive.getmembers() if m.isfile()}
        prefix = 'study/profile/'
        require(prefix + 'workflow.json' in members, 'Expected profiling archive layout is missing')
        def read(name, sha256=None):
            require(name.startswith(prefix) and '..' not in Path(name).parts, 'Only profiling evidence is supported')
            raw = archive.extractfile(members[name]).read()
            if sha256:
                require(digest(raw) == sha256, 'Hash mismatch in profiling evidence')
            return json.loads(raw)
        workflow = read(prefix + 'workflow.json', receipt['profile_workflow_sha256'])
        require(workflow.get('stage') == 'profile' and workflow.get('plan_sha256') == receipt['plan_sha256']
                and workflow['status'] == 'complete' and workflow['completed_commands'] == 18, 'Invalid profile workflow')
        resource = read(prefix + workflow['outputs']['resource']['path'], workflow['outputs']['resource']['sha256'])
        linked = {item['path']: item['sha256'] for item in workflow['outputs']['trials']}
        expected = [f'trial-{i}-{MODES[(i+j)%3]}/trial.json' for i in range(6) for j in range(3)]
        require(list(linked) == expected, 'Trial order or coverage differs')
        trials = []
        common_ids = None
        for name in expected:
            trial = read(prefix + name, linked[name])
            require(trial['status'] == 'complete' and trial['data_role'] == 'eligible_validation', 'Unsupported trial role/status')
            directory = name.rsplit('/', 1)[0] + '/'
            measured = read(prefix + directory + 'measurements.json', trial['artifact_sha256']['measurements.json'])
            samples = measured['samples']
            ids = [r['example_id'] for r in samples]
            require(len(ids) == len(set(ids)) == 128, 'Expected 128 unique measured validation IDs')
            if common_ids is None:
                common_ids = ids
            require(ids == common_ids and all(r['batch_size'] == 1 for r in samples), 'Matched batch-one workload differs')
            wall = measured['wall_seconds']
            require(math.isfinite(wall) and wall > 0 and wall >= math.fsum(r['end_to_end_seconds'] for r in samples),
                    'Invalid measured wall window')
            rate = len(samples) / wall
            close(rate, measured['throughput_examples_per_second'])
            trials.append({'precision': trial['precision'], 'trial': trial['trial'], 'requests': len(samples),
                           'wall_seconds': wall, 'examples_per_second': rate,
                           'peak_allocated_mib': measured['memory']['peak_allocated_bytes'] / 2**20})
    plotted = []
    published = {r['precision']: r for r in resource['summary']}
    for mode in MODES:
        rows = [r for r in trials if r['precision'] == mode]
        require(len(rows) == 6 and {r['trial'] for r in rows} == set(range(6)), 'Missing repeated treatment trial')
        rate = sum(r['requests'] for r in rows) / math.fsum(r['wall_seconds'] for r in rows)
        low, high = min(r['examples_per_second'] for r in rows), max(r['examples_per_second'] for r in rows)
        memory = max(r['peak_allocated_mib'] for r in rows)
        close(rate, published[mode]['end_to_end_examples_per_second'])
        close(memory, published[mode]['peak_allocated_mib'])
        reviewed = independent['summary'][mode]
        close(rate, reviewed['published_fields_recomputed']['end_to_end_examples_per_second'])
        close(memory, reviewed['published_fields_recomputed']['peak_allocated_mib'])
        close(low, reviewed['trial_rate_examples_per_second']['min'])
        close(high, reviewed['trial_rate_examples_per_second']['max'])
        plotted.append({'precision': mode, 'aggregate_examples_per_second': rate,
                        'trial_rate_min': low, 'trial_rate_max': high, 'max_peak_allocated_mib': memory})
    return {'schema_version': 1, 'scope': 'Development validation resources; no Test-A result or release approval',
            'profile_job': receipt['profile_job'], 'gpu': receipt['gpu'], 'distinct_inputs': 128,
            'trials_per_precision': 6, 'requests_per_precision': 768, 'plotted': plotted, 'trials': trials,
            'sources': {'profiling.json': digest((evidence/'profiling.json').read_bytes()),
                        'profile-independent.json': digest((evidence/'profile-independent.json').read_bytes()),
                        receipt['archive']['path']: receipt['archive']['sha256'],
                        'profile_workflow_sha256': receipt['profile_workflow_sha256']},
            'definitions': {'aggregate_rate': '768 requests / sum of six continuous serial wall windows',
                            'whiskers': 'Observed min/max of six trial rates; not confidence intervals',
                            'memory': 'Maximum post-warm-up PyTorch allocated peak across six trials, in MiB'}}


def draw(data, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    matplotlib.rcParams.update({'font.family': 'DejaVu Sans', 'svg.hashsalt': 'part1-development-resources-v1',
                               'axes.spines.top': False, 'axes.spines.right': False,
                               'axes.spines.left': False, 'axes.spines.bottom': False})
    colors = ['#246BA0', '#298473', '#B66A28']
    fig, axes = plt.subplots(1, 2, figsize=(11.6, 5.5), dpi=220)
    fig.subplots_adjust(left=.075, right=.975, bottom=.25, top=.76, wspace=.27)
    fig.suptitle('Development resources on NVIDIA A100 80GB PCIe', x=.075, y=.96, ha='left', fontsize=16, fontweight='bold')
    fig.text(.075, .885, '128 validation inputs  |  6 cyclic trials per treatment  |  batch size 1', fontsize=11, color='#414B57')
    rows = data['plotted']
    x = list(range(3))
    rates = [r['aggregate_examples_per_second'] for r in rows]
    axes[0].bar(x, rates, width=.58, color=colors, zorder=2)
    axes[0].errorbar(x, rates, yerr=[[r['aggregate_examples_per_second']-r['trial_rate_min'] for r in rows],
                                   [r['trial_rate_max']-r['aggregate_examples_per_second'] for r in rows]],
                     fmt='none', ecolor='#18222C', capsize=5, elinewidth=1.3, zorder=3)
    axes[0].set_ylim(0, 37)
    axes[0].set_yticks([0, 10, 20, 30])
    axes[0].set_ylabel('Completed requests / wall second', fontsize=10)
    axes[0].set_title('A  Serial end-to-end throughput', loc='left', fontsize=12, pad=13)
    axes[0].set_xticks(x, [r['precision'].upper() + f"\nrange {r['trial_rate_min']:.2f}–{r['trial_rate_max']:.2f}" for r in rows], fontsize=9)
    for i, rate in enumerate(rates):
        axes[0].text(i, rate+1.2, f'{rate:.2f}', ha='center', fontsize=12, fontweight='bold', color='#18222C')
    memories = [r['max_peak_allocated_mib'] for r in rows]
    axes[1].bar(x, memories, width=.58, color=colors, zorder=2)
    axes[1].set_ylim(0, 3000)
    axes[1].set_yticks([0, 1000, 2000, 3000])
    axes[1].set_ylabel('Peak allocated GPU memory (MiB)', fontsize=10)
    axes[1].set_title('B  Maximum memory across six trials', loc='left', fontsize=12, pad=13)
    axes[1].set_xticks(x, [r['precision'].upper() for r in rows], fontsize=10)
    for i, memory in enumerate(memories):
        axes[1].text(i, memory+85, f'{memory:,.2f}', ha='center', fontsize=12, fontweight='bold', color='#18222C')
    for ax in axes:
        ax.set_axisbelow(True)
        ax.grid(axis='y', color='#DCE1E5', linewidth=.7)
        ax.tick_params(axis='both', length=0, labelcolor='#414B57')
    fig.text(.075, .125, 'Whiskers show the observed trial range, not a confidence interval. Memory is the post-warm-up allocator peak.',
             fontsize=9.2, color='#414B57')
    fig.text(.075, .075, '768 timed requests per treatment reuse 128 distinct inputs. Loading and file I/O are excluded. Development evidence only.',
             fontsize=9.2, color='#414B57')
    output.mkdir(parents=True, exist_ok=False)
    for suffix in ('png', 'svg'):
        fig.savefig(output / ('development-resources.' + suffix), metadata={'Date': None} if suffix == 'svg' else None)
    svg = output / 'development-resources.svg'
    lines = svg.read_text(encoding='utf-8').splitlines()
    svg.write_text(''.join(line.rstrip() + '\n' for line in lines), encoding='utf-8', newline='\n')
    plt.close(fig)
    data['plotting'] = {'matplotlib': matplotlib.__version__,
                        'generator_lf_sha256': digest(Path(__file__).read_bytes().replace(b'\r\n', b'\n'))}
    (output/'development-resource-inputs.json').write_text(json.dumps(data, indent=2, sort_keys=True) + '\n', encoding='utf-8', newline='\n')


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, default=root/'docs/evidence/part1-20261130')
    parser.add_argument('--output', type=Path, required=True, help='New figure directory; existing files are preserved')
    args = parser.parse_args()
    require(not args.output.exists(), 'Use a new output directory')
    data = verified_inputs(args.evidence)
    with tempfile.TemporaryDirectory(prefix='pai-plot-') as cache:
        os.environ['MPLCONFIGDIR'] = cache
        draw(data, args.output)
    print(json.dumps({'status': 'complete', 'output': str(args.output), 'verified_raw_trials': 18}))


if __name__ == '__main__':
    main()
