"""Launch fresh processes for one Part 1 stage; never auto-release Test-A.

Validation, profiling, and Test-A each use a new output directory. Run the explicit
study freeze command only after reviewing validation and profiling evidence.
"""
import argparse
from pathlib import Path
import subprocess
import sys

from . import benchmark, profiling, study, threshold
from .pilot_inference import file_hash, write_json
from .report import write_csv


def execute(stage, output, plan, plan_sha, assets, checkpoint, access, partitions, raw_dir,
            freeze=None, freeze_sha=None, device='cuda:0', launch=subprocess.run):
    if stage not in ('validate', 'profile', 'test-a'):
        raise ValueError('Unsupported study stage')
    study.load_plan(plan, plan_sha)
    if stage == 'test-a':
        if freeze is None or freeze_sha is None:
            raise ValueError('Test-A requires an explicit frozen protocol')
        study.load_freeze(freeze, freeze_sha, plan_sha)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    job = dict(schema_version=1, status='incomplete', stage=stage, plan_sha256=plan_sha,
               completed_commands=0, commands=[])
    write_json(output/'workflow.json', job)
    common = ['--plan', str(Path(plan).resolve()), '--plan-sha256', plan_sha,
              '--assets', str(Path(assets).resolve()), '--checkpoint', str(Path(checkpoint).resolve()),
              '--access', str(Path(access).resolve()), '--partitions', str(Path(partitions).resolve()),
              '--raw-dir', str(Path(raw_dir).resolve()), '--device', device]
    def run(command, label):
        job['commands'].append(command)
        write_json(output/'workflow.json', job)
        # Logs stay in the new run directory. Provider/source details are suppressed by workers.
        with (output/(label+'.log')).open('x', encoding='utf-8') as log:
            launch(command, check=True, stdout=log, stderr=subprocess.STDOUT)
        job['completed_commands'] += 1
        write_json(output/'workflow.json', job)
    try:
        if stage == 'validate':
            target = output/'fp32'
            run([sys.executable, '-m', 'precision_benchmark.benchmark', 'run', *common,
                 '--role', 'eligible_validation', '--precision', 'fp32', '--run-id', 'part1-validation-fp32',
                 '--output', str(target.resolve())], 'validation')
            result = threshold.from_run(target/'run.json', file_hash(target/'run.json'))
            write_json(output/'threshold.json', result)
            job['outputs'] = dict(validation_run=study.file_reference(target/'run.json', output),
                                  threshold=study.file_reference(output/'threshold.json', output))
        elif stage == 'profile':
            paths = []
            for index in range(study.PROFILE['repetitions']):
                for precision in profiling.order(index):
                    target = output/f'trial-{index}-{precision}'
                    run([sys.executable, '-m', 'precision_benchmark.profiling', 'trial', *common,
                         '--precision', precision, '--trial', str(index), '--output', str(target.resolve())], target.name)
                    paths.append(target/'trial.json')
            result = profiling.aggregate(paths)
            write_csv(output/'resource.csv', tuple(result['summary'][0]), result['summary'])
            write_json(output/'resource.json', result)
            job['outputs'] = dict(resource=study.file_reference(output/'resource.json', output),
                                  trials=[study.file_reference(path, output) for path in paths])
        else:
            paths = []
            for precision in benchmark.artifacts.PRECISIONS:
                target = output/precision
                run([sys.executable, '-m', 'precision_benchmark.benchmark', 'run', *common,
                     '--role', 'test_a', '--precision', precision, '--run-id', 'part1-test-a-'+precision,
                     '--freeze', str(Path(freeze).resolve()), '--freeze-sha256', freeze_sha,
                     '--output', str(target.resolve())], precision)
                paths.append(target/'run.json')
            report_path = benchmark.assemble(paths, output/'comparison')
            job['outputs'] = dict(comparison=study.file_reference(output/'comparison/comparison.json', output),
                                  report=study.file_reference(report_path, output))
        job['status'] = 'complete'
        write_json(output/'workflow.json', job)
        return job
    except Exception as error:
        job.update(error_type=type(error).__name__, error_details_suppressed=True)
        write_json(output/'workflow.json', job)
        raise ValueError('Study stage incomplete; preserve worker logs and outputs') from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', choices=('validate', 'profile', 'test-a'), required=True)
    for key in ('output', 'plan', 'assets', 'checkpoint', 'access', 'partitions', 'raw-dir'):
        parser.add_argument('--'+key, type=Path, required=True)
    parser.add_argument('--plan-sha256', required=True)
    parser.add_argument('--freeze', type=Path)
    parser.add_argument('--freeze-sha256')
    parser.add_argument('--device', default='cuda:0')
    args = parser.parse_args(argv)
    try:
        execute(args.stage, args.output, args.plan, args.plan_sha256, args.assets, args.checkpoint,
                args.access, args.partitions, args.raw_dir, args.freeze, args.freeze_sha256, args.device)
    except Exception:
        print('Study stage failed; source/provider errors suppressed. Check workflow.json and logs.', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
