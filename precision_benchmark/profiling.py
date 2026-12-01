"""Repeated batch-one profiling workers and strict matched-trial aggregation.

Each worker loads a fresh model and measures one trial. The orchestration command
rotates treatment order. No file writes occur inside the measured request window.
"""
import argparse
from datetime import datetime, timezone
import math
from pathlib import Path
import statistics
import sys
import time

from . import artifacts, benchmark, input_data, native_evidence, preprocessing, study, study_source, tokenizer_audit
from .pilot_inference import TorchRunner, canonical, digest, file_hash, verify_checkpoint, write_json
from .report import write_csv

FORWARD = 'Pretokenized device-resident inputs to raw logits; synchronized; excludes transfers/tokenization/score conversion'
END_TO_END = 'Original prompt through capped tokenization, GPU transfer, forward, score conversion and host-visible logits/score; loading and file I/O excluded'
MEMORY = 'Post-warmup PyTorch peak allocated/reserved during measured end-to-end requests; not total device/context or host RSS'


def order(trial):
    artifacts.require(type(trial) is int and 0 <= trial < study.PROFILE['repetitions'], 'Invalid trial index')
    p = artifacts.PRECISIONS
    offset = trial % len(p)
    return p[offset:] + p[:offset]


def select_population(population):
    n = study.PROFILE['examples']
    artifacts.require(len(population.records) >= n, 'Insufficient validation profiling support')
    ranks = sorted(population.records, key=lambda r: (digest(f"profile:{study.PROFILE['subset_seed']}:{r.example_id}".encode()), r.example_id))
    selected = {r.example_id for r in ranks[:n]}
    records = tuple(r for r in population.records if r.example_id in selected)
    references = tuple(r for r in population.references if r['example_id'] in selected)
    return input_data.LoadedDevelopment(records, references, population.evidence)


def measure(runner, tokenizer, records, prepared, warmup_passes, clock=time.perf_counter, progress=None):
    artifacts.require(len(records) == len(prepared) > 0 and type(warmup_passes) is int and warmup_passes > 0,
                      'Invalid profiling input/warmup coverage')
    progress = progress if progress is not None else {}
    progress.update(stage='warmup', completed_warmup_requests=0, completed_rows=0, samples=[])
    def request(record):
        ids, masks = tokenizer_audit.encode(tokenizer, [record.prompt], cap=preprocessing.CAP)
        result = runner.forward(ids[0], masks[0])
        return result, ids[0], masks[0]
    # Every measured input shape receives warm-up in every fresh process.
    for _ in range(warmup_passes):
        for record, (key, ids, mask) in zip(records, prepared):
            progress['current_example_id'] = key
            artifacts.require(record.example_id == key, 'Profiling input order mismatch')
            result, actual, actual_mask = request(record)
            benchmark.check_result(result)
            artifacts.require(actual == ids and actual_mask == mask, 'Warmup token schedule differs')
            progress['completed_warmup_requests'] += 1
            del result
    runner.synchronize()
    baseline = runner.start_measurement()
    samples = progress['samples']
    progress['stage'] = 'measurement'
    wall_start = clock()
    for record, (key, ids, mask) in zip(records, prepared):
        progress['current_example_id'] = key
        runner.synchronize()
        start = clock()
        result, actual, actual_mask = request(record)
        runner.synchronize()
        elapsed = clock() - start
        benchmark.check_result(result)
        artifacts.require(actual == ids and actual_mask == mask, 'Measured token schedule differs')
        artifacts.require(math.isfinite(elapsed) and elapsed > 0 and elapsed >= result['forward_seconds'],
                          'Invalid end-to-end timing')
        samples.append(dict(example_id=key, effective_tokens=len(ids), batch_size=1,
                            forward_seconds=result['forward_seconds'], end_to_end_seconds=elapsed))
        progress['completed_rows'] += 1
        del result
    runner.synchronize()
    wall_seconds = clock() - wall_start
    artifacts.require(math.isfinite(wall_seconds) and wall_seconds >= sum(s['end_to_end_seconds'] for s in samples),
                      'Invalid sustained request window')
    progress.pop('current_example_id', None)
    return dict(samples=samples, wall_seconds=wall_seconds, throughput_examples_per_second=len(samples)/wall_seconds,
                memory_baseline_after_warmup=baseline, memory=runner.memory(),
                warmup=dict(passes=warmup_passes, requests=warmup_passes*len(prepared),
                            effective_shapes=sorted({len(ids) for _, ids, _ in prepared})))


def run_trial(output, plan_path, plan_sha, assets, checkpoint, access, partitions, raw_dir,
              precision, trial, device='cuda:0', runner_factory=TorchRunner):
    artifacts.require(precision in order(trial), 'Unsupported treatment')
    output = Path(output)
    artifacts.require(not output.exists(), 'Profile output must be new')
    plan, _, population = study.load_population('eligible_validation', plan_path, plan_sha, access, partitions, raw_dir)
    selected = select_population(population)
    docs, asset_hashes = tokenizer_audit.verify_assets(assets)
    checkpoint_evidence = verify_checkpoint(checkpoint, assets)
    checkpoint_stat = (Path(checkpoint).stat().st_size, Path(checkpoint).stat().st_mtime_ns)
    executed_sources = study_source.raw_sources()
    output.mkdir(parents=True, exist_ok=False)
    job = dict(status='incomplete', precision=precision, trial=trial, stage='tokenization',
               started_at_utc=datetime.now(timezone.utc).isoformat())
    write_json(output/'execution.json', job)
    progress = {}
    try:
        tokenizer, runtime = tokenizer_audit.load_native(assets, docs['config.json'])
        native_evidence.check_tokenizer(runtime)
        prepared, examples, token_hash = benchmark.prepare(tokenizer, selected)
        runner = runner_factory(precision, Path(checkpoint).parent, device)
        environment, environment_id = runner.environment()
        native_evidence.check_environment(environment, environment_id)
        study.check_execution_environment(environment, plan)
        synthetic = runner.synthetic_checks(tokenizer)
        native_evidence.check_native(precision, environment, environment_id, runner.precision_evidence(), synthetic,
                                     checkpoint_evidence, runtime)
        job['stage'] = 'warmup_and_measurement'
        write_json(output/'execution.json', job)
        measurements = measure(runner, tokenizer, selected.records, prepared, plan['profiling']['warmup_passes'], progress=progress)
        native_evidence.check_memory(measurements, environment)
        artifacts.require(runner.environment()[1] == environment_id and study.sources() == plan['source_sha256']
                          and study_source.raw_sources() == executed_sources, 'Runtime/code changed')
        artifacts.require(tokenizer_audit.verify_assets(assets)[1] == asset_hashes, 'Tokenizer assets changed')
        artifacts.require((Path(checkpoint).stat().st_size, Path(checkpoint).stat().st_mtime_ns) == checkpoint_stat, 'Checkpoint changed')
        evidence = runner.precision_evidence()
        native_evidence.check_native(precision, environment, environment_id, evidence, synthetic, checkpoint_evidence, runtime)
        for name, value in [('environment.json', environment), ('precision-evidence.json', evidence),
                            ('synthetic-checks.json', synthetic), ('measurements.json', measurements)]:
            write_json(output/name, value)
        summary_raw = input_data.checked_bytes(input_data.fixed_path(partitions, 'summary.json'), study.SUMMARY_SHA)
        (output/'population-summary.json').write_bytes(summary_raw)
        summary = input_data.parsed(summary_raw)
        population_file = summary['populations']['eligible_validation']['file']
        (output/'population.jsonl').write_bytes(input_data.checked_bytes(
            input_data.fixed_path(partitions, population_file), summary['output_files'][population_file]))
        (output/'plan.json').write_bytes(input_data.checked_bytes(plan_path, plan_sha))
        result = dict(schema_version=1, status='complete', precision=precision, trial=trial,
                      treatment_order=list(order(trial)), data_role='eligible_validation',
                      plan_sha256=plan_sha, code_sha256=plan['source_sha256'], environment_id=environment_id,
                      executed_source_sha256=executed_sources, input_schedule_id='sha256:' + token_hash,
                      token_schedule_sha256=token_hash, ordered_id_sha256=input_data.id_hash([r.example_id for r in selected.records]),
                      examples=examples, population_evidence=population.evidence, tokenizer_runtime=runtime,
                      checkpoint=checkpoint_evidence, loading_seconds=runner.loading_seconds,
                      boundaries=dict(forward=FORWARD, end_to_end=END_TO_END, memory=MEMORY,
                                      throughput='Completed requests / measured continuous wall window; includes loop and validation overhead'),
                      started_at_utc=job['started_at_utc'], completed_at_utc=datetime.now(timezone.utc).isoformat(),
                      artifact_sha256={name: file_hash(output/name) for name in
                          ('environment.json', 'precision-evidence.json', 'synthetic-checks.json', 'measurements.json')})
        job.update(status='complete', stage='complete', completed_rows=len(measurements['samples']))
        write_json(output/'execution.json', job)
        write_json(output/'trial.json', result)
        return result
    except BaseException as error:
        job.update({k: v for k, v in progress.items() if k != 'samples'})
        job.update(status='incomplete', **native_evidence.failure(error))
        if progress.get('samples'):
            write_json(output/'partial-measurements.json', {'status': 'incomplete', 'samples': progress['samples']})
        write_json(output/'execution.json', job)
        if isinstance(error, (KeyboardInterrupt, SystemExit)):
            raise
        raise ValueError('Profiling incomplete; inspect sanitized execution.json') from None


def positive(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def aggregate(paths):
    trials, reference = {}, None
    for path in map(Path, paths):
        trial = artifacts.read_json(path)
        artifacts.require(type(trial.get('schema_version')) is int and trial['schema_version'] == 1
                          and trial.get('status') == 'complete' and trial.get('data_role') == 'eligible_validation', 'Incomplete/invalid trial')
        p, index = trial.get('precision'), trial.get('trial')
        artifacts.require(p in order(index) and (index, p) not in trials, 'Duplicate/invalid trial')
        plan = study.load_plan(path.parent/'plan.json', trial.get('plan_sha256'))
        artifacts.require(trial.get('code_sha256') == plan['source_sha256'] and trial.get('treatment_order') == list(order(index)), 'Trial plan/order differs')
        raw_sources = trial.get('executed_source_sha256', {})
        study_source.check_raw_sources(raw_sources)
        native_evidence.check_token_schedule(trial)
        native_evidence.require(trial.get('input_schedule_id') == 'sha256:' + trial['token_schedule_sha256'], 'Missing token schedule identity')
        native_evidence.require(positive(trial.get('loading_seconds')), 'Invalid loading duration')
        loaded = {name: input_data.parsed(input_data.checked_bytes(path.parent/name, sha))
                  for name, sha in trial['artifact_sha256'].items() if name in
                  ('environment.json', 'precision-evidence.json', 'synthetic-checks.json', 'measurements.json')}
        artifacts.require(len(loaded) == 4, 'Incomplete measurement evidence')
        env, evidence, measurements = loaded['environment.json'], loaded['precision-evidence.json'], loaded['measurements.json']
        native_evidence.check_native(p, env, trial.get('environment_id'), evidence, loaded['synthetic-checks.json'],
                                     trial.get('checkpoint'), trial.get('tokenizer_runtime'))
        study.check_execution_environment(env, plan)
        boundary = dict(forward=FORWARD, end_to_end=END_TO_END, memory=MEMORY,
                        throughput='Completed requests / measured continuous wall window; includes loop and validation overhead')
        artifacts.require(trial.get('boundaries') == boundary, 'Measurement boundaries differ')
        summary = input_data.parsed(input_data.checked_bytes(path.parent/'population-summary.json', study.SUMMARY_SHA))
        pop = summary['populations']['eligible_validation']
        membership = input_data.membership_rows(input_data.checked_bytes(path.parent/'population.jsonl',
                     summary['output_files'][pop['file']]), 'eligible_validation', pop)
        ranked = sorted(membership, key=lambda r: (digest(f"profile:{study.PROFILE['subset_seed']}:{r['example_id']}".encode()), r['example_id']))
        chosen = {r['example_id'] for r in ranked[:plan['profiling']['examples']]}
        expected = [r for r in membership if r['example_id'] in chosen]
        artifacts.require(len(expected) == len(trial['examples']) and all(
            all(example.get(k) == v for k, v in row.items())
            for example, row in zip(trial['examples'], expected)), 'Registered profiling subset differs')
        for example in trial['examples']:
            native_evidence.check_lengths(example)
        inputs = trial.get('population_evidence', {})
        artifacts.require(inputs.get('data_role') == 'eligible_validation'
                          and inputs.get('expected_rows') == inputs.get('validated_rows') == pop['rows']
                          and inputs.get('membership_sha256') == pop['membership_sha256']
                          and inputs.get('ordered_id_sha256') == pop['ordered_id_sha256'], 'Profiling input population evidence differs')
        comparable = {k: trial[k] for k in ('plan_sha256', 'token_schedule_sha256', 'ordered_id_sha256', 'examples',
                                           'environment_id', 'boundaries', 'checkpoint')}
        if reference is None:
            reference = comparable
        artifacts.require(comparable == reference, 'Unmatched profiling workload/environment')
        samples = measurements['samples']
        artifacts.require(len(samples) == plan['profiling']['examples'], 'Incomplete measurement samples')
        ids = [s['example_id'] for s in samples]
        artifacts.require(len(set(ids)) == len(ids) and ids == [e['example_id'] for e in trial['examples']]
                          and input_data.id_hash(ids) == trial['ordered_id_sha256'], 'Sample coverage/order differs')
        for sample, example in zip(samples, trial['examples']):
            artifacts.require(type(sample['batch_size']) is int and sample['batch_size'] == 1 and type(sample['effective_tokens']) is int
                              and sample['effective_tokens'] == example['effective_tokens']
                              and 1 <= sample['effective_tokens'] <= preprocessing.CAP
                              and positive(sample['forward_seconds']) and positive(sample['end_to_end_seconds'])
                              and sample['end_to_end_seconds'] >= sample['forward_seconds'], 'Invalid timing or input shape')
        warm = measurements['warmup']
        artifacts.require(canonical(warm) == canonical(dict(passes=plan['profiling']['warmup_passes'],
                          requests=plan['profiling']['warmup_passes']*len(samples),
                          effective_shapes=sorted({s['effective_tokens'] for s in samples}))), 'Warmup shape coverage differs')
        wall = measurements['wall_seconds']
        artifacts.require(positive(wall) and wall >= sum(s['end_to_end_seconds'] for s in samples)
                          and math.isclose(measurements['throughput_examples_per_second'], len(samples)/wall, rel_tol=1e-12), 'Throughput window differs')
        native_evidence.check_memory(measurements, env)
        start, end = (datetime.fromisoformat(trial[k]) for k in ('started_at_utc', 'completed_at_utc'))
        artifacts.require(start.tzinfo is not None and end.tzinfo is not None and start < end, 'Invalid trial timestamps')
        trials[index, p] = (trial, measurements, start, end, path)
    expected = [(i, p) for i in range(study.PROFILE['repetitions']) for p in order(i)]
    artifacts.require(set(trials) == set(expected), 'Missing repeated treatment trials')
    for previous, current in zip(expected, expected[1:]):
        artifacts.require(trials[previous][3] <= trials[current][2], 'Trials overlap or actual rotation order differs')
    rows = []
    for p in artifacts.PRECISIONS:
        measured = [trials[i, p][1] for i in range(study.PROFILE['repetitions'])]
        samples = [s for m in measured for s in m['samples']]
        row = dict(precision=p, trials=len(measured), requests=len(samples), batch_size=1,
                   end_to_end_examples_per_second=len(samples)/sum(m['wall_seconds'] for m in measured),
                   peak_allocated_mib=max(m['memory']['peak_allocated_bytes'] for m in measured)/2**20,
                   peak_reserved_mib=max(m['memory']['peak_reserved_bytes'] for m in measured)/2**20)
        for boundary in ('forward', 'end_to_end'):
            values = sorted(s[boundary+'_seconds']*1000 for s in samples)
            row[boundary+'_median_ms'] = statistics.median(values)
            row[boundary+'_p95_ms'] = values[math.ceil(.95*len(values))-1]
        rows.append(row)
    return dict(schema_version=1, plan_sha256=reference['plan_sha256'], boundaries=reference['boundaries'],
                summary=rows, trials=[dict(trial=i, precision=p, measurements=trials[i,p][1]) for i,p in expected],
                source_sha256={f'trial-{i}-{p}/trial.json': file_hash(trials[i,p][4]) for i,p in expected},
                limitations=['Batch one, serial request processing on the recorded allocation only.',
                             'Loading excluded; no cold-cache loading, host RSS or serialized INT8-size claim.',
                             'Repeated requests are not independent data examples or independently trained models.'])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    worker = sub.add_parser('trial')
    for key in ('output', 'plan', 'assets', 'checkpoint', 'access', 'partitions', 'raw-dir'):
        worker.add_argument('--'+key, type=Path, required=True)
    worker.add_argument('--plan-sha256', required=True)
    worker.add_argument('--precision', choices=artifacts.PRECISIONS, required=True)
    worker.add_argument('--trial', type=int, required=True)
    worker.add_argument('--device', default='cuda:0')
    summary = sub.add_parser('summarize')
    summary.add_argument('--trials', type=Path, nargs='+', required=True)
    summary.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'trial':
            run_trial(args.output, args.plan, args.plan_sha256, args.assets, args.checkpoint, args.access,
                      args.partitions, args.raw_dir, args.precision, args.trial, args.device)
        else:
            result = aggregate(args.trials)
            args.output.mkdir(parents=True, exist_ok=False)
            write_csv(args.output/'resource.csv', tuple(result['summary'][0]), result['summary'])
            write_json(args.output/'resource.json', result)
    except Exception:
        print('Profiling failed; provider/source details suppressed. Preserve incomplete outputs.', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
