"""Reproduce the published November 30 development packet before human release review."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from precision_benchmark import profiling, study, threshold
from precision_benchmark.pilot_inference import file_hash


def verify(study_root, packet):
    """Use the checked-in receipts as trust anchors for the extracted development files."""
    def read(path):
        return json.loads(path.read_bytes())

    validation = read(packet / 'validation.json')
    profile = read(packet / 'profiling.json')
    for receipt in (validation, profile):
        archive = receipt['archive']
        path = packet / archive['path']
        if path.stat().st_size != archive['bytes'] or file_hash(path) != archive['sha256']:
            raise ValueError('Published development archive differs from its receipt')
    plan_hash = validation['plan_sha256']
    validation_hash = validation['validation_workflow_sha256']
    profile_hash = profile['profile_workflow_sha256']
    if (profile['plan_sha256'], profile['validation_workflow_sha256']) != (plan_hash, validation_hash):
        raise ValueError('Published receipts identify different development runs')

    plan = study.load_plan(study_root / 'plan/plan.json', plan_hash)
    val_dir, prof_dir = study_root / 'validation', study_root / 'profile'
    val_work = study.completed_workflow(val_dir / 'workflow.json', validation_hash, 'validate', plan_hash, 1)
    trials_expected = 3 * plan['profiling']['repetitions']
    prof_work = study.completed_workflow(prof_dir / 'workflow.json', profile_hash, 'profile', plan_hash, trials_expected)
    run_ref = val_work['outputs']['validation_run']
    run_path, _ = study.checked_reference(val_dir, run_ref)
    selected = threshold.from_run(run_path, run_ref['sha256'])
    _, saved = study.checked_reference(val_dir, val_work['outputs']['threshold'])
    if selected != json.loads(saved) or selected['selected'] != validation['selected']:
        raise ValueError('Published threshold selection differs from recomputation')

    trials = [study.checked_reference(prof_dir, ref)[0] for ref in prof_work['outputs']['trials']]
    measured = profiling.aggregate(trials)
    _, saved = study.checked_reference(prof_dir, prof_work['outputs']['resource'])
    if measured != json.loads(saved) or measured['summary'] != profile['resource_summary']:
        raise ValueError('Published resource measurements differ from recomputation')
    val_env = study.check_execution_environment(read(run_path.parent / 'environment.json'), plan)
    for trial in trials:
        env = study.check_execution_environment(read(trial.parent / 'environment.json'), plan)
        if env != val_env:
            raise ValueError('Validation and profiling conditions differ')

    return {'verification': 'completed development evidence', 'data_role': selected['data_role'],
            'plan_sha256': plan_hash, 'validation_workflow_sha256': validation_hash,
            'profile_workflow_sha256': profile_hash, 'validation_rows': selected['n'],
            'selection': selected['selected'], 'profiling_trials': len(trials),
            'profile': measured['summary'], 'hardware': val_env['gpu_name']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--study-root', type=Path, required=True,
                        help='Extract both published archives into one directory and pass its study subdirectory.')
    args = parser.parse_args()
    try:
        result = verify(args.study_root, ROOT / 'docs/evidence/part1-20261130')
    except (KeyError, TypeError, OSError, ValueError) as exc:
        parser.exit(1, f'Development packet verification failed ({type(exc).__name__}).\n')
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
