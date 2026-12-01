"""Full validation / frozen Test-A execution using the verified batch-one runner."""
import argparse
from datetime import datetime, timezone
import hashlib
import math
from pathlib import Path
import re
import sys

from . import artifacts, input_data, native_evidence, preprocessing, study, study_source, threshold, tokenizer_audit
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
    native_evidence.check_score(result.get('score'), result.get('logits'))
    elapsed = result.get('forward_seconds')
    native_evidence.require(native_evidence.positive(elapsed), 'Invalid forward duration')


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
    executed_sources = study_source.raw_sources()
    output.mkdir(parents=True, exist_ok=False)
    job = dict(status='incomplete', run_id=run_id, data_role=role, precision=precision,
               expected_rows=len(population.records), completed_rows=0, stage='tokenization',
               started_at_utc=datetime.now(timezone.utc).isoformat())
    write_json(output / 'execution.json', job)
    try:
        write_json(output / 'plan.json', plan)
        # Preserve the exact plan bytes, since its SHA is the predeclared identity.
        (output / 'plan.json').write_bytes(input_data.checked_bytes(plan_path, plan_sha))
        summary_raw = input_data.checked_bytes(input_data.fixed_path(partitions, 'summary.json'), study.SUMMARY_SHA)
        (output/'population-summary.json').write_bytes(summary_raw)
        summary = input_data.parsed(summary_raw)
        population_file = summary['populations'][role]['file']
        (output/'population.jsonl').write_bytes(input_data.checked_bytes(
            input_data.fixed_path(partitions, population_file), summary['output_files'][population_file]))
        tokenizer, runtime = tokenizer_audit.load_native(assets, docs['config.json'])
        native_evidence.check_tokenizer(runtime)
        prepared, examples, token_hash = prepare(tokenizer, population)
        (output / 'examples.jsonl').write_bytes(b''.join(canonical(e) + b'\n' for e in examples))
        job['stage'] = 'model_loading'
        write_json(output / 'execution.json', job)
        runner = runner_factory(precision, Path(checkpoint).parent, device)
        environment, environment_id = runner.environment()
        native_evidence.check_environment(environment, environment_id)
        study.check_execution_environment(environment, plan)
        if frozen:
            native_evidence.require(study.execution_characteristics(environment) == frozen['execution_characteristics'],
                                    'Test-A execution characteristics differ from frozen validation/profiling')
        write_json(output / 'environment.json', environment)
        synthetic = runner.synthetic_checks(tokenizer)
        write_json(output / 'synthetic-checks.json', synthetic)
        native_evidence.check_native(precision, environment, environment_id, runner.precision_evidence(),
                                     synthetic, checkpoint_evidence, runtime)
        value = frozen['threshold'] if frozen else .5
        threshold_source = 'freeze:sha256:' + freeze_sha if frozen else 'validation-score-collection-only'
        job['stage'] = 'inference'
        write_json(output / 'execution.json', job)
        with (output / 'predictions.jsonl').open('x', encoding='utf-8') as stream:
            for example_id, ids, mask in prepared:
                job['current_example_id'] = example_id
                result = runner.forward(ids, mask)
                check_result(result)
                stream.write(canonical(dict(example_id=example_id, run_id=run_id, score=result['score'],
                                           prediction=int(result['score'] >= value), logits=result['logits'])).decode() + '\n')
                stream.flush()
                job['completed_rows'] += 1
                if job['completed_rows'] % 32 == 0:
                    write_json(output / 'execution.json', job)
                del result  # Do not retain a GPU output tensor across requests.
        artifacts.require(runner.environment()[1] == environment_id, 'Environment changed during inference')
        artifacts.require(study.sources() == plan['source_sha256'] and study_source.raw_sources() == executed_sources,
                          'Study source changed during inference')
        artifacts.require(tokenizer_audit.verify_assets(assets)[1] == asset_hashes, 'Tokenizer assets changed')
        artifacts.require((Path(checkpoint).stat().st_size, Path(checkpoint).stat().st_mtime_ns) == checkpoint_stat, 'Checkpoint changed')
        evidence = runner.precision_evidence()
        native_evidence.check_native(precision, environment, environment_id, evidence, synthetic, checkpoint_evidence, runtime)
        write_json(output / 'precision-evidence.json', evidence)
        n = len(examples)
        manifest = dict(schema_version=1, purpose='part1_benchmark', status='complete', run_id=run_id,
                        precision=precision, data_role=role, population_id='sha256:' + population.evidence['membership_sha256'],
                        expected_rows=n, observed_rows=job['completed_rows'], threshold=value, threshold_source=threshold_source,
                        threshold_rule=threshold.RULE, model_revision=tokenizer_audit.REVISION, tokenizer_revision=tokenizer_audit.REVISION,
                        dataset_revision=input_data.REVISION, preprocessing_id='sha256:' + digest(canonical(plan['preprocessing'])),
                        input_schedule_id='sha256:' + token_hash, token_schedule_sha256=token_hash,
                        environment_id=environment_id, score_semantics='p_injection',
                        code_revision='sha256:' + digest(canonical(plan['source_sha256'])), source_sha256=plan['source_sha256'],
                         executed_source_sha256=executed_sources,
                        precision_evidence='precision-evidence.json#sha256=' + file_hash(output/'precision-evidence.json'),
                        checkpoint=checkpoint_evidence, tokenizer_runtime=runtime, input_evidence=population.evidence,
                        plan_sha256=plan_sha, plan={'path': 'plan.json', 'sha256': plan_sha},
                        examples={'path': 'examples.jsonl', 'sha256': file_hash(output/'examples.jsonl')},
                        predictions={'path': 'predictions.jsonl', 'sha256': file_hash(output/'predictions.jsonl')},
                        artifact_sha256={name: file_hash(output/name) for name in ('environment.json', 'synthetic-checks.json', 'precision-evidence.json')})
        if frozen:
            manifest['freeze'] = study.file_reference(freeze_path, output, freeze_sha)
        job.pop('current_example_id', None)
        job.update(status='complete', stage='complete', completed_at_utc=datetime.now(timezone.utc).isoformat())
        write_json(output/'execution.json', job)
        write_json(output/'run.json', manifest)
        return manifest
    except BaseException as error:
        job.update(status='incomplete', **native_evidence.failure(error))
        write_json(output/'execution.json', job)
        if isinstance(error, (KeyboardInterrupt, SystemExit)):
            raise
        raise ValueError('Benchmark incomplete; inspect sanitized execution.json') from None


def validate_run(path, expected_sha):
    path = Path(path)
    run = input_data.parsed(input_data.checked_bytes(path, expected_sha))
    artifacts.require(type(run.get('schema_version')) is int and run['schema_version'] == 1
                      and run.get('purpose') == 'part1_benchmark' and run.get('status') == 'complete'
                      and run.get('data_role') in study.ROLES, 'Incomplete or unsupported benchmark run')
    artifacts.require(isinstance(run.get('run_id'), str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,127}', run['run_id']),
                      'Invalid run identity')
    provenance = {}
    plan_path = artifacts.checked_file(path.parent, run.get('plan'), provenance)
    plan = study.load_plan(plan_path, run.get('plan_sha256'))
    frozen = None
    if run['data_role'] == 'test_a':
        freeze_path = artifacts.checked_file(path.parent, run.get('freeze'), provenance)
        frozen = study.load_freeze(freeze_path, run['freeze']['sha256'], run['plan_sha256'])
    artifacts.require(run.get('source_sha256') == plan['source_sha256']
                      and run.get('code_revision') == 'sha256:' + digest(canonical(plan['source_sha256']))
                      and run.get('preprocessing_id') == 'sha256:' + digest(canonical(plan['preprocessing']))
                      and run.get('threshold_rule') == threshold.RULE, 'Run code/preprocessing/rule differs from plan')
    artifacts.require(run.get('model_revision') == run.get('tokenizer_revision') == tokenizer_audit.REVISION
                      and run.get('dataset_revision') == input_data.REVISION
                      and run.get('score_semantics') == 'p_injection', 'Run asset/score identity differs')
    raw_sources = run.get('executed_source_sha256', {})
    study_source.check_raw_sources(raw_sources)
    native_evidence.check_token_schedule(run)
    for name in ('environment.json', 'synthetic-checks.json', 'precision-evidence.json'):
        artifacts.checked_file(path.parent, {'path': name, 'sha256': run['artifact_sha256'][name]}, provenance)
    artifacts.require(run.get('precision') in artifacts.PRECISIONS, 'Unsupported precision')
    artifacts.require(run.get('precision_evidence') == 'precision-evidence.json#sha256=' + run['artifact_sha256']['precision-evidence.json'],
                      'Precision evidence reference differs')
    environment = artifacts.read_json(path.parent/'environment.json')
    native_evidence.check_native(run['precision'], environment, run.get('environment_id'),
        artifacts.read_json(path.parent/'precision-evidence.json'), artifacts.read_json(path.parent/'synthetic-checks.json'),
        run.get('checkpoint'), run.get('tokenizer_runtime'))
    study.check_execution_environment(environment, plan)
    if frozen:
        native_evidence.require(study.execution_characteristics(environment) == frozen['execution_characteristics'],
                                'Test-A execution characteristics differ from frozen validation/profiling')
    examples = artifacts.read_rows(artifacts.checked_file(path.parent, run['examples'], provenance))
    predictions = artifacts.read_rows(artifacts.checked_file(path.parent, run['predictions'], provenance))
    artifacts.require(list(examples) == list(predictions) and type(run.get('expected_rows')) is int
                      and type(run.get('observed_rows')) is int
                      and len(examples) == run['expected_rows'] == run['observed_rows'], 'Incomplete benchmark coverage/order')
    summary = input_data.parsed(input_data.checked_bytes(path.parent/'population-summary.json', study.SUMMARY_SHA))
    role = run['data_role']
    pop = summary['populations'][role]
    membership = input_data.membership_rows(input_data.checked_bytes(path.parent/'population.jsonl',
                 summary['output_files'][pop['file']]), role, pop, source_split='test' if role == 'test_a' else None)
    artifacts.require(list(examples) == [row['example_id'] for row in membership], 'Expected population coverage/order differs')
    for row in membership:
        artifacts.require(all(examples[row['example_id']].get(k) == v for k, v in row.items()), 'Registered example identity differs')
    expected_population = 'sha256:' + input_data.id_hash(sorted(examples))
    artifacts.require(run.get('population_id') == expected_population, 'Population identity mismatch')
    inputs = run.get('input_evidence', {})
    artifacts.require(inputs.get('data_role') == role and inputs.get('expected_rows') == inputs.get('validated_rows') == len(examples)
                      and inputs.get('membership_sha256') == pop['membership_sha256']
                      and inputs.get('ordered_id_sha256') == pop['ordered_id_sha256'], 'Input population evidence differs')
    role = run['data_role']
    for key, row in examples.items():
        artifacts.binary(row.get('label'))
        native_evidence.check_lengths(row)
        artifacts.require(row.get('data_role') == role and input_data.valid_sha(row.get('raw_text_sha256')), 'Example role/group mismatch')
        split = 'validation' if role == 'eligible_validation' else 'test'
        artifacts.require(row.get('source_split') == split and type(row.get('source_row')) is int
                          and key == f'{input_data.REVISION}:{split}:{row["source_row"]}', 'Example source lineage differs')
        score = artifacts.probability(predictions[key].get('score'))
        native_evidence.check_score(score, predictions[key].get('logits'))
        artifacts.require(predictions[key].get('run_id') == run.get('run_id')
                          and artifacts.binary(predictions[key].get('prediction')) == int(score >= run['threshold']), 'Prediction identity/threshold differs')
    artifacts.probability(run.get('threshold'))
    if frozen:
        artifacts.require(run['threshold'] == frozen['threshold'] and run['threshold_source'] == 'freeze:sha256:' + run['freeze']['sha256'], 'Frozen threshold differs')
    else:
        artifacts.require(run['precision'] == 'fp32' and run['threshold'] == .5
                          and run.get('threshold_source') == 'validation-score-collection-only', 'Invalid FP32 score-collection contract')
    return run, examples


def assemble(run_paths, output):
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
    original_freeze = checked[0][0].parent / first['freeze']['path']
    manifest = {k: first[k] for k in ('data_role', 'population_id', 'threshold', 'threshold_source', 'plan_sha256')}
    manifest.update(schema_version=1, examples={'path': 'examples.jsonl', 'sha256': file_hash(output/'examples.jsonl')},
                    freeze=study.file_reference(original_freeze, output, first['freeze']['sha256']),
                    runs=[study.file_reference(p, output) for p, _, _ in checked])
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
