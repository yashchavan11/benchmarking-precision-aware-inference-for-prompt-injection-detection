"""Hash-bound Part 1 plan, threshold freeze and guarded population loading.

No Test-B execution path. A freeze is an auditable release record, not a substitute
for the named scientific approval/review or for access controls outside this tool.
"""
import argparse
import json
from fractions import Fraction
from datetime import datetime, timezone
from pathlib import Path

from . import artifacts, input_data, preprocessing, threshold, tokenizer_audit, uncertainty
from .pilot_inference import canonical, digest, file_hash, write_json

ACCESS_SHA = '83dde0502e9aca5cfd000c5f6ec9631602db9f03a334a2f1a42d9ac3adc3e79b'
SUMMARY_SHA = '04dc68392ee32bf2066228f88fefada797e37132ba96406449e9dd130c9918bb'
ROLES = ('eligible_validation', 'test_a')
PROFILE = dict(examples=128, repetitions=6, warmup_passes=2,
               order='cyclic_fp32_fp16_int8', batch_size=1, subset_seed=20261128)


def sources():
    return {p.name: file_hash(p) for p in sorted(Path(__file__).parent.glob('*.py'))}


def load_plan(path, expected_sha):
    plan = input_data.parsed(input_data.checked_bytes(path, expected_sha))
    artifacts.require(plan.get('schema_version') == 1 and plan.get('purpose') == 'part1_benchmark'
                      and plan.get('status') == 'prepared', 'Invalid Part 1 plan')
    artifacts.require(plan.get('dataset_revision') == input_data.REVISION
                      and plan.get('model_revision') == tokenizer_audit.REVISION
                      and plan.get('population_summary_sha256') == SUMMARY_SHA
                      and plan.get('development_access_sha256') == ACCESS_SHA, 'Unapproved asset/population identities')
    artifacts.require(plan.get('preprocessing') == preprocessing.PREPROCESSING_OPTIONS
                      and plan.get('threshold_rule') == threshold.RULE
                      and plan.get('uncertainty') == uncertainty.DEFAULTS
                      and plan.get('profiling') == PROFILE, 'Plan settings differ from implemented candidate')
    artifacts.require(plan.get('source_sha256') == sources(), 'Study code changed after plan creation; create a new plan')
    artifacts.require(plan.get('primary_endpoint') == 'macro_f1' and plan.get('test_b_released') is False,
                      'Invalid endpoint or Test-B release')
    return plan


def prepare_plan(output, approval_reference):
    artifacts.text(approval_reference, 'scientific approval reference')
    plan = dict(schema_version=1, purpose='part1_benchmark', status='prepared',
                created_at_utc=datetime.now(timezone.utc).isoformat(), approval_reference=approval_reference,
                dataset_revision=input_data.REVISION, model_revision=tokenizer_audit.REVISION,
                population_summary_sha256=SUMMARY_SHA, development_access_sha256=ACCESS_SHA,
                preprocessing=preprocessing.PREPROCESSING_OPTIONS, threshold_rule=threshold.RULE,
                primary_endpoint='macro_f1', uncertainty=uncertainty.DEFAULTS, profiling=PROFILE,
                source_sha256=sources(), test_b_released=False)
    plan = input_data.parsed(canonical(plan))
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / 'plan.json', plan)
    return plan


def freeze(plan_path, plan_sha, run_path, run_sha, output, review_reference):
    plan = load_plan(plan_path, plan_sha)
    artifacts.text(review_reference, 'independent review reference')
    selection = threshold.from_run(run_path, run_sha)
    artifacts.require(selection['plan_sha256'] == plan_sha, 'Validation run used another plan')
    run = artifacts.read_json(run_path)
    artifacts.require(run.get('source_sha256') == plan['source_sha256'], 'Validation code differs from plan')
    # Freeze embeds recomputed selection, so a hand-edited threshold file cannot release Test-A.
    result = dict(schema_version=1, status='frozen', phase='P1-C', plan_sha256=plan_sha,
                  plan=plan, threshold=selection['threshold'], selection=selection,
                  validation_run_sha256=run_sha, review_reference=review_reference,
                  frozen_at_utc=datetime.now(timezone.utc).isoformat(), released_role='test_a', test_b_released=False)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / 'freeze.json', result)
    return result


def load_freeze(path, expected_sha, plan_sha):
    value = input_data.parsed(input_data.checked_bytes(path, expected_sha))
    artifacts.require(value.get('status') == 'frozen' and value.get('phase') == 'P1-C'
                      and value.get('schema_version') == 1 and value.get('released_role') == 'test_a'
                      and value.get('test_b_released') is False and value.get('plan_sha256') == plan_sha,
                      'Test-A needs a matching P1-C freeze; Test-B stays protected')
    artifacts.text(value.get('review_reference'), 'independent review reference')
    artifacts.require(value.get('plan', {}).get('source_sha256') == sources(), 'Frozen code differs')
    embedded = (json.dumps(value['plan'], indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    artifacts.require(digest(embedded) == plan_sha, 'Embedded frozen plan differs')
    selection = value.get('selection', {})
    artifacts.require(selection.get('rule') == threshold.RULE and selection.get('data_role') == 'eligible_validation'
                      and selection.get('precision') == 'fp32' and selection.get('plan_sha256') == plan_sha
                      and selection.get('run_sha256') == value.get('validation_run_sha256')
                      and selection.get('threshold') == value.get('threshold'), 'Frozen threshold evidence differs')
    threshold.probability(value.get('threshold'))
    candidates = selection.get('candidates', [])
    artifacts.require(bool(candidates), 'Frozen candidates missing')
    ranked = []
    for row in candidates:
        threshold.probability(row['threshold'])
        counts = [row[k] for k in ('tp', 'fp', 'tn', 'fn')]
        artifacts.require(all(type(n) is int and n >= 0 for n in counts), 'Invalid frozen counts')
        tp, fp, tn, fn = counts
        artifacts.require(tp + fn > 0 and tn + fp > 0 and sum(counts) == selection['n']
                          and selection['class_counts'] == {'0': tn + fp, '1': tp + fn}, 'Frozen class counts differ')
        f1 = (Fraction(2*tp, 2*tp+fp+fn) + Fraction(2*tn, 2*tn+fp+fn))/2
        fpr = Fraction(fp, tn+fp)
        artifacts.require(row['macro_f1'] == float(f1) and row['fpr'] == float(fpr), 'Frozen candidate metrics differ')
        ranked.append(((f1, -fpr, row['threshold']), row))
    best = max(ranked, key=lambda item: item[0])[1]
    artifacts.require(selection.get('selected') == best and best['threshold'] == value['threshold'],
                      'Frozen selected candidate differs')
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
    for key in ('plan', 'run', 'output'):
        locked.add_argument('--' + key, type=Path, required=True)
    for key in ('plan-sha256', 'run-sha256', 'review-reference'):
        locked.add_argument('--' + key, required=True)
    args = parser.parse_args(argv)
    if args.command == 'plan':
        prepare_plan(args.output, args.approval_reference)
    else:
        freeze(args.plan, args.plan_sha256, args.run, args.run_sha256, args.output, args.review_reference)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
