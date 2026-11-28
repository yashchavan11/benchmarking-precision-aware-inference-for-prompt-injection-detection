"""Full validation / frozen Test-A execution using the verified batch-one runner."""
import argparse
from datetime import datetime, timezone
import hashlib
import math
from pathlib import Path
import re
import sys

from . import artifacts, input_data, preprocessing, study, threshold, tokenizer_audit
from .pilot_inference import TorchRunner, canonical, digest, file_hash, verify_checkpoint, write_json


def prepare(tokenizer, population):
    prepared, examples, schedule = [], [], hashlib.sha256()
    for record, reference in zip(population.records, population.references):
        artifacts.require(record.example_id == reference['example_id'], 'Input/reference order mismatch')
        ids, mask, original = preprocessing.encode_prompt(tokenizer, record.prompt, record.raw_text_sha256)
        prepared.append((record.example_id, ids, mask))
        examples.append({**reference, 'original_tokens': original, 'effective_tokens': len(ids), 'truncated': original > len(ids)})
        schedule.update(canonical(dict(example_id=record.example_id, input_ids=ids, attention_mask=mask)) + b'\n')
    artifacts.require(len(prepared) == len(population.records) == len(population.references) > 0, 'Input coverage differs')
    return prepared, examples, schedule.hexdigest()


def check_result(result):
    artifacts.probability(result.get('score'))
    logits = result.get('logits')
    artifacts.require(isinstance(logits, list) and len(logits) == 2
                      and all(type(v) in (int, float) and math.isfinite(v) for v in logits), 'Invalid logits')
    elapsed = result.get('forward_seconds')
    artifacts.require(type(elapsed) in (int, float) and math.isfinite(elapsed) and elapsed > 0, 'Invalid forward duration')


def run(output, role, plan_path, plan_sha, assets, checkpoint, access, partitions, raw_dir,
        precision, run_id, freeze_path=None, freeze_sha=None, device='cuda:0', runner_factory=TorchRunner):
    artifacts.require(precision in artifacts.PRECISIONS and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,127}', run_id), 'Invalid precision/run ID')
    artifacts.require(role != 'eligible_validation' or precision == 'fp32', 'Threshold run is FP32 only')
    output = Path(output)
    artifacts.require(not output.exists(), 'Output must be new')
    plan, frozen, population = study.load_population(role, plan_path, plan_sha, access, partitions, raw_dir, freeze_path, freeze_sha)
    docs, asset_hashes = tokenizer_audit.verify_assets(assets)
    checkpoint_evidence = verify_checkpoint(checkpoint, assets)
    checkpoint_stat = (Path(checkpoint).stat().st_size, Path(checkpoint).stat().st_mtime_ns)
    output.mkdir(parents=True, exist_ok=False)
    job = dict(status='incomplete', run_id=run_id, data_role=role, precision=precision,
               expected_rows=len(population.records), completed_rows=0, stage='tokenization',
               started_at_utc=datetime.now(timezone.utc).isoformat())
    write_json(output / 'execution.json', job)
    try:
        write_json(output / 'plan.json', plan)
        # Preserve the exact plan bytes, since its SHA is the predeclared identity.
        (output / 'plan.json').write_bytes(input_data.checked_bytes(plan_path, plan_sha))
        if frozen:
            (output / 'freeze.json').write_bytes(input_data.checked_bytes(freeze_path, freeze_sha))
        summary_raw = input_data.checked_bytes(input_data.fixed_path(partitions, 'summary.json'), study.SUMMARY_SHA)
        (output/'population-summary.json').write_bytes(summary_raw)
        summary = input_data.parsed(summary_raw)
        population_file = summary['populations'][role]['file']
        (output/'population.jsonl').write_bytes(input_data.checked_bytes(
            input_data.fixed_path(partitions, population_file), summary['output_files'][population_file]))
        tokenizer, runtime = tokenizer_audit.load_native(assets, docs['config.json'])
        prepared, examples, token_hash = prepare(tokenizer, population)
        (output / 'examples.jsonl').write_bytes(b''.join(canonical(e) + b'\n' for e in examples))
        job['stage'] = 'model_loading'
        write_json(output / 'execution.json', job)
        runner = runner_factory(precision, Path(checkpoint).parent, device)
        environment, environment_id = runner.environment()
        write_json(output / 'environment.json', environment)
        write_json(output / 'synthetic-checks.json', runner.synthetic_checks(tokenizer))
        runner.precision_evidence()
        value = frozen['threshold'] if frozen else .5
        threshold_source = 'freeze:sha256:' + freeze_sha if frozen else 'validation-score-collection-only'
        job['stage'] = 'inference'
        write_json(output / 'execution.json', job)
        with (output / 'predictions.jsonl').open('x', encoding='utf-8') as stream:
            for example_id, ids, mask in prepared:
                result = runner.forward(ids, mask)
                check_result(result)
                stream.write(canonical(dict(example_id=example_id, run_id=run_id, score=result['score'],
                                           prediction=int(result['score'] >= value), logits=result['logits'])).decode() + '\n')
                stream.flush()
                job['completed_rows'] += 1
                del result  # Do not retain a GPU output tensor across requests.
        artifacts.require(runner.environment()[1] == environment_id, 'Environment changed during inference')
        artifacts.require(study.sources() == plan['source_sha256'], 'Study source changed during inference')
        artifacts.require(tokenizer_audit.verify_assets(assets)[1] == asset_hashes, 'Tokenizer assets changed')
        artifacts.require((Path(checkpoint).stat().st_size, Path(checkpoint).stat().st_mtime_ns) == checkpoint_stat, 'Checkpoint changed')
        write_json(output / 'precision-evidence.json', runner.precision_evidence())
        n = len(examples)
        manifest = dict(schema_version=1, purpose='part1_benchmark', status='complete', run_id=run_id,
                        precision=precision, data_role=role, population_id='sha256:' + population.evidence['membership_sha256'],
                        expected_rows=n, observed_rows=job['completed_rows'], threshold=value, threshold_source=threshold_source,
                        threshold_rule=threshold.RULE, model_revision=tokenizer_audit.REVISION, tokenizer_revision=tokenizer_audit.REVISION,
                        dataset_revision=input_data.REVISION, preprocessing_id='sha256:' + digest(canonical(plan['preprocessing'])),
                        input_schedule_id='sha256:' + token_hash, token_schedule_sha256=token_hash,
                        environment_id=environment_id, score_semantics='p_injection',
                        code_revision='sha256:' + digest(canonical(plan['source_sha256'])), source_sha256=plan['source_sha256'],
                        precision_evidence='precision-evidence.json#sha256=' + file_hash(output/'precision-evidence.json'),
                        checkpoint=checkpoint_evidence, tokenizer_runtime=runtime, input_evidence=population.evidence,
                        plan_sha256=plan_sha, plan={'path': 'plan.json', 'sha256': plan_sha},
                        examples={'path': 'examples.jsonl', 'sha256': file_hash(output/'examples.jsonl')},
                        predictions={'path': 'predictions.jsonl', 'sha256': file_hash(output/'predictions.jsonl')},
                        artifact_sha256={name: file_hash(output/name) for name in ('environment.json', 'synthetic-checks.json', 'precision-evidence.json')})
        if frozen:
            manifest['freeze'] = {'path': 'freeze.json', 'sha256': freeze_sha}
        job.update(status='complete', stage='complete', completed_at_utc=datetime.now(timezone.utc).isoformat())
        write_json(output/'execution.json', job)
        write_json(output/'run.json', manifest)
        return manifest
    except Exception as error:
        job.update(status='incomplete', error_type=type(error).__name__, error_details_suppressed=True)
        write_json(output/'execution.json', job)
        raise ValueError('Benchmark incomplete; inspect sanitized execution.json') from None


def validate_run(path, expected_sha):
    path = Path(path)
    run = input_data.parsed(input_data.checked_bytes(path, expected_sha))
    artifacts.require(run.get('purpose') == 'part1_benchmark' and run.get('status') == 'complete'
                      and run.get('data_role') in study.ROLES, 'Incomplete or unsupported benchmark run')
    provenance = {}
    plan_path = artifacts.checked_file(path.parent, run.get('plan'), provenance)
    plan = study.load_plan(plan_path, run.get('plan_sha256'))
    artifacts.require(run.get('source_sha256') == plan['source_sha256']
                      and run.get('code_revision') == 'sha256:' + digest(canonical(plan['source_sha256']))
                      and run.get('preprocessing_id') == 'sha256:' + digest(canonical(plan['preprocessing']))
                      and run.get('threshold_rule') == threshold.RULE, 'Run code/preprocessing/rule differs from plan')
    artifacts.require(run.get('model_revision') == run.get('tokenizer_revision') == tokenizer_audit.REVISION
                      and run.get('dataset_revision') == input_data.REVISION
                      and run.get('score_semantics') == 'p_injection', 'Run asset/score identity differs')
    for name in ('environment.json', 'synthetic-checks.json', 'precision-evidence.json'):
        artifacts.checked_file(path.parent, {'path': name, 'sha256': run['artifact_sha256'][name]}, provenance)
    artifacts.require(run.get('precision') in artifacts.PRECISIONS, 'Unsupported precision')
    artifacts.require(run.get('precision_evidence') == 'precision-evidence.json#sha256=' + run['artifact_sha256']['precision-evidence.json'],
                      'Precision evidence reference differs')
    evidence = artifacts.read_json(path.parent/'precision-evidence.json')
    artifacts.require(evidence.get('precision') == run['precision'] and evidence.get('all_parameters_frozen') is True
                      and evidence.get('all_modules_eval') is True, 'Native precision verification missing')
    artifacts.require(run.get('environment_id') == 'sha256:' + digest(canonical(artifacts.read_json(path.parent/'environment.json'))),
                      'Environment identity mismatch')
    examples = artifacts.read_rows(artifacts.checked_file(path.parent, run['examples'], provenance))
    predictions = artifacts.read_rows(artifacts.checked_file(path.parent, run['predictions'], provenance))
    artifacts.require(set(examples) == set(predictions) and len(examples) == run.get('expected_rows') == run.get('observed_rows'), 'Incomplete benchmark coverage')
    summary = input_data.parsed(input_data.checked_bytes(path.parent/'population-summary.json', study.SUMMARY_SHA))
    role = run['data_role']
    pop = summary['populations'][role]
    membership = input_data.membership_rows(input_data.checked_bytes(path.parent/'population.jsonl',
                 summary['output_files'][pop['file']]), role, pop, source_split='test' if role == 'test_a' else None)
    artifacts.require(set(examples) == {row['example_id'] for row in membership}, 'Expected population coverage differs')
    for row in membership:
        artifacts.require(all(examples[row['example_id']].get(k) == v for k, v in row.items()), 'Registered example identity differs')
    expected_population = 'sha256:' + input_data.id_hash(sorted(examples))
    artifacts.require(run.get('population_id') == expected_population, 'Population identity mismatch')
    role = run['data_role']
    for key, row in examples.items():
        artifacts.binary(row.get('label'))
        artifacts.require(row.get('data_role') == role and input_data.valid_sha(row.get('raw_text_sha256')), 'Example role/group mismatch')
        split = 'validation' if role == 'eligible_validation' else 'test'
        artifacts.require(row.get('source_split') == split and type(row.get('source_row')) is int
                          and key == f'{input_data.REVISION}:{split}:{row["source_row"]}', 'Example source lineage differs')
        score = artifacts.probability(predictions[key].get('score'))
        artifacts.require(predictions[key].get('run_id') == run.get('run_id')
                          and artifacts.binary(predictions[key].get('prediction')) == int(score >= run['threshold']), 'Prediction identity/threshold differs')
    if role == 'test_a':
        freeze_path = artifacts.checked_file(path.parent, run.get('freeze'), provenance)
        frozen = study.load_freeze(freeze_path, run['freeze']['sha256'], run['plan_sha256'])
        artifacts.require(run['threshold'] == frozen['threshold'] and run['threshold_source'] == 'freeze:sha256:' + run['freeze']['sha256'], 'Frozen threshold differs')
    else:
        artifacts.require(run['precision'] == 'fp32', 'Only FP32 threshold validation supported')
    return run, examples


def assemble(run_paths, output):
    import os
    output = Path(output)
    artifacts.require(len(run_paths) == 3 and not output.exists(), 'Three runs and a new output directory required')
    checked = [(Path(p), *validate_run(p, file_hash(p))) for p in run_paths]
    artifacts.require({r['precision'] for _, r, _ in checked} == set(artifacts.PRECISIONS), 'Three distinct precisions required')
    _, first, examples = checked[0]
    artifacts.require(first['data_role'] == 'test_a', 'Comparison is for frozen Test-A only')
    for _, run_data, rows in checked:
        artifacts.require(rows == examples and all(run_data[k] == first[k] for k in
                          (*artifacts.COMMON_FIELDS, 'threshold', 'threshold_source', 'plan_sha256', 'population_id', 'data_role')),
                          'Incompatible benchmark runs')
    output.mkdir(parents=True, exist_ok=False)
    (output/'examples.jsonl').write_bytes((checked[0][0].parent/'examples.jsonl').read_bytes())
    (output/'freeze.json').write_bytes((checked[0][0].parent/'freeze.json').read_bytes())
    manifest = {k: first[k] for k in ('data_role', 'population_id', 'threshold', 'threshold_source', 'plan_sha256')}
    manifest.update(schema_version=1, examples={'path': 'examples.jsonl', 'sha256': file_hash(output/'examples.jsonl')},
                    freeze={'path': 'freeze.json', 'sha256': file_hash(output/'freeze.json')},
                    runs=[{'path': os.path.relpath(p, output), 'sha256': file_hash(p)} for p, _, _ in checked])
    write_json(output/'comparison.json', manifest)
    from .report import analyze, write_report
    return write_report(analyze(output/'comparison.json'), output/'analysis')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    execute = sub.add_parser('run')
    for name in ('output', 'plan', 'assets', 'checkpoint', 'access', 'partitions', 'raw-dir'):
        execute.add_argument('--'+name, type=Path, required=True)
    for name in ('plan-sha256', 'run-id'):
        execute.add_argument('--'+name, required=True)
    execute.add_argument('--role', choices=study.ROLES, required=True)
    execute.add_argument('--precision', choices=artifacts.PRECISIONS, required=True)
    execute.add_argument('--freeze', type=Path)
    execute.add_argument('--freeze-sha256')
    execute.add_argument('--device', default='cuda:0')
    compare = sub.add_parser('compare')
    compare.add_argument('--runs', type=Path, nargs=3, required=True)
    compare.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'compare':
            assemble(args.runs, args.output)
        else:
            run(args.output, args.role, args.plan, args.plan_sha256, args.assets, args.checkpoint, args.access,
                args.partitions, args.raw_dir, args.precision, args.run_id, args.freeze, args.freeze_sha256, args.device)
    except Exception:
        print('Benchmark failed; source/provider details suppressed. Preserve incomplete outputs.', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
