"""Hash-bound Part 1 plan, threshold freeze and guarded population loading.

No Test-B execution path. A freeze is an auditable release record, not a substitute
for the named scientific approval/review or for access controls outside this tool.
"""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from . import artifacts, input_data, preprocessing, study_source, threshold, tokenizer_audit, uncertainty
from .pilot_inference import canonical, digest, file_hash, write_json

ACCESS_SHA = '83dde0502e9aca5cfd000c5f6ec9631602db9f03a334a2f1a42d9ac3adc3e79b'
SUMMARY_SHA = '04dc68392ee32bf2066228f88fefada797e37132ba96406449e9dd130c9918bb'
ROLES = ('eligible_validation', 'test_a')
EXECUTION_DESIGN = {
    'decision': 'D-014', 'gpu_family': 'NVIDIA A100', 'gpus_per_stage': 1,
    'stage_ceiling_minutes': {'validate': 30, 'profile': 60, 'test-a': 120},
    'total_gpu_hour_ceiling': 3.5, 'test_a_requires_reviewed_freeze': True,
    'required_reviewers': ['Yash Chavan', 'Shreyas Shukla'],
}
PROFILE = dict(examples=128, repetitions=6, warmup_passes=2,
               order='cyclic_fp32_fp16_int8', batch_size=1, subset_seed=20261128)


def sources():
    return study_source.sources()


def load_plan(path, expected_sha):
    plan = input_data.parsed(input_data.checked_bytes(path, expected_sha))
    return validate_plan(plan)


def validate_plan(plan):
    artifacts.require(type(plan.get('schema_version')) is int and plan['schema_version'] == 1 and plan.get('purpose') == 'part1_benchmark'
                      and plan.get('status') == 'prepared', 'Invalid Part 1 plan')
    actual_reference(plan.get('approval_reference'), 'scientific approval reference')
    artifacts.require(plan.get('dataset_revision') == input_data.REVISION
                      and plan.get('model_revision') == tokenizer_audit.REVISION
                      and plan.get('population_summary_sha256') == SUMMARY_SHA
                      and plan.get('development_access_sha256') == ACCESS_SHA, 'Unapproved asset/population identities')
    artifacts.require(plan.get('preprocessing') == preprocessing.PREPROCESSING_OPTIONS
                      and plan.get('threshold_rule') == threshold.RULE
                      and plan.get('uncertainty') == uncertainty.DEFAULTS
                      and plan.get('profiling') == PROFILE, 'Plan settings differ from implemented candidate')
    artifacts.require(plan.get('source_hash_scheme') == study_source.SCHEME
                      and plan.get('source_sha256') == sources(), 'Study code changed after plan creation; create a new plan')
    artifacts.require(plan.get('execution_design') == EXECUTION_DESIGN, 'Study execution design differs from D-014')
    artifacts.require(plan.get('primary_endpoint') == 'macro_f1' and plan.get('test_b_released') is False,
                      'Invalid endpoint or Test-B release')
    return plan


def prepare_plan(output, approval_reference):
    actual_reference(approval_reference, 'scientific approval reference')
    plan = dict(schema_version=1, purpose='part1_benchmark', status='prepared',
                created_at_utc=datetime.now(timezone.utc).isoformat(), approval_reference=approval_reference,
                dataset_revision=input_data.REVISION, model_revision=tokenizer_audit.REVISION,
                population_summary_sha256=SUMMARY_SHA, development_access_sha256=ACCESS_SHA,
                preprocessing=preprocessing.PREPROCESSING_OPTIONS, threshold_rule=threshold.RULE,
                primary_endpoint='macro_f1', uncertainty=uncertainty.DEFAULTS, profiling=PROFILE,
                source_hash_scheme=study_source.SCHEME, source_sha256=sources(),
                execution_design=EXECUTION_DESIGN, test_b_released=False)
    plan = input_data.parsed(canonical(plan))
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / 'plan.json', plan)
    return plan


def file_reference(path, base, expected_sha=None):
    """Keep one evidence tree; references survive relocation of the complete tree."""
    path = Path(path).resolve()
    return dict(path=Path(os.path.relpath(path, Path(base).resolve())).as_posix(),
                sha256=expected_sha if expected_sha is not None else file_hash(path))


def checked_reference(base, entry):
    artifacts.require(isinstance(entry, dict) and set(entry) == {'path', 'sha256'},
                      'Expected a hash-bound evidence reference')
    relative = entry['path']
    artifacts.require(isinstance(relative, str) and bool(relative) and '\\' not in relative
                      and ':' not in relative and not PurePosixPath(relative).is_absolute()
                      and str(PurePosixPath(relative)) == relative,
                      'Evidence references must be normalized relative POSIX paths')
    path = Path(base).joinpath(*PurePosixPath(relative).parts)
    artifacts.require(not path.is_symlink(), 'Redirected evidence member')
    return path, input_data.checked_bytes(path, entry['sha256'])


def execution_characteristics(environment):
    """Scientific execution settings; different allocation IDs/UUIDs are permitted."""
    fields = ('python', 'platform', 'versions', 'gpu_name', 'gpu_total_memory',
              'gpu_compute_capability', 'cuda_runtime', 'cudnn_version', 'flags')
    artifacts.require(isinstance(environment, dict) and all(key in environment for key in fields),
                      'Scientific execution characteristics are incomplete')
    return {key: environment[key] for key in fields}


def check_execution_environment(environment, plan):
    execution = execution_characteristics(environment)
    design = plan.get('execution_design', {})
    artifacts.require(design.get('gpu_family') == EXECUTION_DESIGN['gpu_family'],
                      'Approved A100 execution design is missing')
    name = execution['gpu_name']
    artifacts.require(isinstance(name, str) and any(part == 'A100' or part.startswith('A100-') for part in name.split()),
                      'Observed GPU is outside the approved A100 family')
    return execution


def actual_reference(value, name):
    artifacts.text(value, name)
    artifacts.require('replace' not in value.lower() and 'placeholder' not in value.lower(),
                      name + ' must identify an actual record, not a placeholder')
    return value


def completed_workflow(path, expected_sha, stage, plan_sha, commands):
    value = input_data.parsed(input_data.checked_bytes(path, expected_sha))
    artifacts.require(type(value.get('schema_version')) is int and value['schema_version'] == 1
                      and value.get('status') == 'complete' and value.get('stage') == stage
                      and value.get('plan_sha256') == plan_sha
                      and type(value.get('completed_commands')) is int and value['completed_commands'] == commands
                      and isinstance(value.get('commands'), list) and len(value['commands']) == commands
                      and isinstance(value.get('outputs'), dict),
                      'Required completed workflow evidence is missing or incompatible')
    return value


def reviewed_evidence(plan, plan_sha, validation_path, validation_sha, profile_path, profile_sha,
                      review_path, review_sha):
    """Recompute from referenced evidence, never from editable frozen candidate counts."""
    from . import profiling
    review = input_data.parsed(input_data.checked_bytes(review_path, review_sha))
    artifacts.require(type(review.get('schema_version')) is int and review['schema_version'] == 1
                      and review.get('purpose') == 'part1_release_review' and review.get('status') == 'approved'
                      and review.get('review_type') == 'human'
                      and review.get('plan_sha256') == plan_sha
                      and review.get('validation_workflow_sha256') == validation_sha
                      and review.get('profile_workflow_sha256') == profile_sha,
                      'Human release review does not bind the completed workflows and plan')
    actual_reference(review.get('review_reference'), 'human review reference')
    reviewers = review.get('reviewers')
    required_reviewers = plan['execution_design'].get('required_reviewers')
    artifacts.require(isinstance(reviewers, list) and all(isinstance(name, str) for name in reviewers)
                      and len(set(reviewers)) == len(reviewers)
                      and isinstance(required_reviewers, list) and bool(required_reviewers)
                      and set(required_reviewers).issubset(reviewers),
                      'Release review must include every approved joint reviewer')
    for name in reviewers:
        actual_reference(name, 'human reviewer')
    validation = completed_workflow(validation_path, validation_sha, 'validate', plan_sha, 1)
    run_path, run_raw = checked_reference(Path(validation_path).parent, validation['outputs'].get('validation_run'))
    run_sha = digest(run_raw)
    selection = threshold.from_run(run_path, run_sha)
    _, selected_raw = checked_reference(Path(validation_path).parent, validation['outputs'].get('threshold'))
    artifacts.require(input_data.parsed(selected_raw) == selection,
                      'Validation selection differs from the rederived predictions')
    run = input_data.parsed(run_raw)
    artifacts.require(selection['plan_sha256'] == plan_sha and run.get('source_sha256') == plan['source_sha256'],
                      'Reviewed validation run used another plan or source')
    environment = input_data.parsed(input_data.checked_bytes(run_path.parent/'environment.json',
                                   run['artifact_sha256']['environment.json']))
    execution = check_execution_environment(environment, plan)
    n_trials = plan['profiling']['repetitions'] * len(artifacts.PRECISIONS)
    profile = completed_workflow(profile_path, profile_sha, 'profile', plan_sha, n_trials)
    trial_refs = profile['outputs'].get('trials')
    artifacts.require(isinstance(trial_refs, list) and len(trial_refs) == n_trials,
                      'Reviewed profiling workflow must bind every treatment trial')
    trial_paths, identities = [], []
    for entry in trial_refs:
        path, raw = checked_reference(Path(profile_path).parent, entry)
        trial = input_data.parsed(raw)
        trial_paths.append(path)
        identities.append((trial.get('trial'), trial.get('precision')))
        env = input_data.parsed(input_data.checked_bytes(path.parent/'environment.json',
                               trial['artifact_sha256']['environment.json']))
        artifacts.require(check_execution_environment(env, plan) == execution,
                          'Validation and profiling scientific execution characteristics differ')
    expected_order = [(i, p) for i in range(plan['profiling']['repetitions']) for p in profiling.order(i)]
    artifacts.require(identities == expected_order, 'Reviewed profiling trial order/coverage differs')
    resource = profiling.aggregate(trial_paths)
    _, recorded_resource = checked_reference(Path(profile_path).parent, profile['outputs'].get('resource'))
    artifacts.require(input_data.parsed(recorded_resource) == resource and resource['plan_sha256'] == plan_sha,
                      'Reviewed profiling summary differs from all revalidated trials')
    return selection, run_sha, execution, review


def freeze(plan_path, plan_sha, validation_workflow_path, validation_workflow_sha,
           profile_workflow_path, profile_workflow_sha, review_path, review_sha, output):
    plan = load_plan(plan_path, plan_sha)
    selection, run_sha, execution, review = reviewed_evidence(
        plan, plan_sha, validation_workflow_path, validation_workflow_sha,
        profile_workflow_path, profile_workflow_sha, review_path, review_sha)
    output = Path(output)
    result = dict(schema_version=2, status='frozen', phase='P1-C', plan_sha256=plan_sha,
                  plan=plan, threshold=selection['threshold'], selection=selection,
                  validation_run_sha256=run_sha, execution_characteristics=execution,
                  validation_workflow=file_reference(validation_workflow_path, output, validation_workflow_sha),
                  profile_workflow=file_reference(profile_workflow_path, output, profile_workflow_sha),
                  review=file_reference(review_path, output, review_sha), review_reference=review['review_reference'],
                  frozen_at_utc=datetime.now(timezone.utc).isoformat(), released_role='test_a', test_b_released=False)
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / 'freeze.json', result)
    return result


def load_freeze(path, expected_sha, plan_sha):
    value = input_data.parsed(input_data.checked_bytes(path, expected_sha))
    artifacts.require(value.get('status') == 'frozen' and value.get('phase') == 'P1-C'
                      and type(value.get('schema_version')) is int and value['schema_version'] == 2
                      and value.get('released_role') == 'test_a'
                      and value.get('test_b_released') is False and value.get('plan_sha256') == plan_sha,
                      'Test-A needs a matching P1-C freeze; Test-B stays protected')
    plan = validate_plan(value.get('plan', {}))
    embedded = (json.dumps(value['plan'], indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    artifacts.require(digest(embedded) == plan_sha, 'Embedded frozen plan differs')
    paths = {}
    for name in ('validation_workflow', 'profile_workflow', 'review'):
        paths[name], _ = checked_reference(Path(path).parent, value.get(name))
    selection, run_sha, execution, review = reviewed_evidence(
        plan, plan_sha, paths['validation_workflow'], value['validation_workflow']['sha256'],
        paths['profile_workflow'], value['profile_workflow']['sha256'], paths['review'], value['review']['sha256'])
    artifacts.require(value.get('selection') == selection and value.get('threshold') == selection['threshold']
                      and value.get('validation_run_sha256') == run_sha,
                      'Frozen threshold evidence differs from the rederived validation predictions')
    artifacts.require(value.get('execution_characteristics') == execution
                      and value.get('review_reference') == review['review_reference'],
                      'Frozen execution or review evidence differs')
    return value


def load_population(role, plan_path, plan_sha, access, partitions, raw_dir, freeze_path=None, freeze_sha=None):
    artifacts.require(role in ROLES, 'Only validation or frozen Test-A supported; no source opened')
    plan = load_plan(plan_path, plan_sha)
    frozen = None
    if role == 'test_a':
        artifacts.require(freeze_path is not None and freeze_sha is not None, 'Test-A freeze required before source access')
        frozen = load_freeze(freeze_path, freeze_sha, plan_sha)
    if role == 'eligible_validation':
        loaded = input_data.load_development(role, access, ACCESS_SHA, partitions, raw_dir)
    else:
        summary = input_data.parsed(input_data.checked_bytes(input_data.fixed_path(partitions, 'summary.json'), SUMMARY_SHA))
        artifacts.require(summary.get('dataset') == input_data.DATASET and summary.get('revision') == input_data.REVISION
                          and summary.get('construction_decision') == 'D-008', 'Test-A source construction differs')
        expected = summary['populations']['test_a']
        artifacts.require(expected['file'] == 'test-a.jsonl', 'Test-A filename differs')
        membership_sha = summary['output_files']['test-a.jsonl']
        rows = input_data.membership_rows(input_data.checked_bytes(input_data.fixed_path(partitions, 'test-a.jsonl'),
                                         membership_sha), role, expected, source_split='test')
        # Original JSON contains A and B. Parse it without displaying/exporting B or passing B to the model.
        source = input_data.parsed(input_data.checked_bytes(input_data.fixed_path(raw_dir, 'test.json'),
                                   summary['original_source_sha256']['test.json']), False)
        artifacts.require(isinstance(source, list) and len(source) == summary['original_splits']['test']['rows'],
                          'Official source count differs')
        records = input_data.source_records(rows, source)
        loaded = input_data.LoadedDevelopment(tuple(records), tuple(rows),
                    dict(data_role=role, expected_rows=len(rows), validated_rows=len(rows),
                         membership_sha256=expected['membership_sha256'], ordered_id_sha256=expected['ordered_id_sha256'],
                         population_sha256=membership_sha, source_sha256=summary['original_source_sha256']['test.json'],
                         test_b_model_access=False))
    return plan, frozen, loaded


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    prepare = sub.add_parser('plan')
    prepare.add_argument('--approval-reference', required=True)
    prepare.add_argument('--output', type=Path, required=True)
    locked = sub.add_parser('freeze')
    for key in ('plan', 'validation-workflow', 'profile-workflow', 'review', 'output'):
        locked.add_argument('--' + key, type=Path, required=True)
    for key in ('plan-sha256', 'validation-workflow-sha256', 'profile-workflow-sha256', 'review-sha256'):
        locked.add_argument('--' + key, required=True)
    args = parser.parse_args(argv)
    if args.command == 'plan':
        prepare_plan(args.output, args.approval_reference)
    else:
        freeze(args.plan, args.plan_sha256, args.validation_workflow, args.validation_workflow_sha256,
               args.profile_workflow, args.profile_workflow_sha256, args.review, args.review_sha256, args.output)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
