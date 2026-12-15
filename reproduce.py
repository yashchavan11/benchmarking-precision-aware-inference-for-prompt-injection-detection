"""Unattended CPU reproduction from retained evidence; never runs a new GPU release."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parent
LOCK = ROOT / 'requirements-reproduce.txt'
CHECKS = ROOT / 'docs/evidence/final-check-20261205'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def protected_files():
    """The original source and evidence must survive even a failed reproduction."""
    paths = [ROOT / 'scripts/release_pin.json']
    for directory in ('precision_benchmark', 'docs/evidence', 'scripts'):
        paths.extend(p for p in (ROOT / directory).rglob('*')
                     if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc')
    return {p.relative_to(ROOT).as_posix(): digest(p) for p in sorted(set(paths))}


def run_stage(name, command, output, receipt, env):
    log = output / (name + '.log')
    stage = {'name': name, 'command': list(map(str, command)), 'log': log.name}
    receipt['stages'].append(stage)
    print(f'[{name}] Running; log: {log}', flush=True)
    with log.open('w', encoding='utf-8') as stream:
        result = subprocess.run(stage['command'], cwd=ROOT, env=env,
                                stdout=stream, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    stage['returncode'] = result.returncode
    stage['log_sha256'] = digest(log)
    if result.returncode:
        raise RuntimeError(f'{name} failed (exit {result.returncode}); see {log}')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='New directory inside this checkout’s outputs/ tree')
    parser.add_argument('--smoke', action='store_true', help='Run all unit tests and synthetic reporting only; omit real evidence replay')
    args = parser.parse_args(argv)
    if not (3, 12) <= sys.version_info[:2] <= (3, 13):
        parser.error('Reproduction requires Python 3.12–3.13; the historical GPU runtime is separate.')
    output = (args.output or ROOT / 'outputs' / datetime.now(timezone.utc).strftime('reproduce-%Y%m%dT%H%M%S-%fZ')).resolve()
    if not output.is_relative_to(ROOT / 'outputs') or output == ROOT / 'outputs':
        parser.error('--output must be a new subdirectory of this checkout’s outputs/ tree')
    try:
        output.mkdir(parents=True, exist_ok=False)
    except OSError as error:
        print(f'Cannot create fresh output directory: {error}', file=sys.stderr)
        return 1

    receipt = {'status': 'running', 'mode': 'smoke' if args.smoke else 'full',
               'started_utc': datetime.now(timezone.utc).isoformat(),
               'python': sys.version, 'platform': platform.platform(),
               'model_execution': False, 'stages': []}
    before = None
    env = dict(os.environ)
    for key in ('PYTHONPATH', 'PYTHONHOME', 'VIRTUAL_ENV'):
        env.pop(key, None)
    env.update(PYTHONNOUSERSITE='1', PYTHONUTF8='1', MPLBACKEND='Agg',
               MPLCONFIGDIR=str(output / 'plot-cache'))
    try:
        before = protected_files()
        (output / 'protected-inputs.json').write_text(json.dumps(before, indent=2) + '\n', encoding='utf-8')
        receipt['requirements_sha256'] = digest(LOCK)
        receipt['runner_sha256'] = digest(Path(__file__))
        print('[environment] Creating isolated virtual environment', flush=True)
        environment = output / '.venv'
        venv.EnvBuilder(with_pip=True).create(environment)
        python = environment / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
        run_stage('install', [python, '-m', 'pip', '--isolated', '--disable-pip-version-check',
                             'install', '--no-input', '--only-binary=:all:', '-r', LOCK], output, receipt, env)
        run_stage('dependencies', [python, '-m', 'pip', 'check'], output, receipt, env)
        run_stage('environment', [python, '-m', 'pip', 'freeze', '--all'], output, receipt, env)
        run_stage('unit-tests', [python, ROOT / 'scripts/run_tests.py', '--output', output / 'tests.json'], output, receipt, env)
        run_stage('freeze-integrity', [python, '-c',
            "from pathlib import Path; from scripts import heldout; "
            "heldout.read_freeze(Path('docs/evidence/part2-freeze-20261204/freeze-02.json'), "
            "heldout.read_pin()['freeze_sha256']); print('Frozen package, scripts, gate and configuration verified')"], output, receipt, env)
        run_stage('synthetic-smoke', [python, ROOT / 'scripts/part1_analysis_pack.py',
            '--comparison', ROOT / 'tests/fixtures/synthetic/comparison.json', '--output', output / 'synthetic'], output, receipt, env)
        complete = json.loads((output / 'synthetic/complete.json').read_text(encoding='utf-8'))
        if complete.get('model_execution') is not False or complete.get('data_role') != 'synthetic':
            raise RuntimeError('Smoke result is not explicitly marked synthetic without model execution')
        for name in ('quality/results.json', 'quality/quality.csv', 'reliability.png', 'reliability.svg'):
            if not (output / 'synthetic' / name).is_file():
                raise RuntimeError(f'Missing smoke artifact: {name}')
        if not args.smoke:
            run_stage('evidence-replay', [python, CHECKS / 'verify_all.py', output / 'replay'], output, receipt, env)
            run_stage('claims', [python, '-I', CHECKS / 'claims_check.py', ROOT,
                CHECKS / 'deliverables', CHECKS / 'deliverables/report-text.txt'], output, receipt, env)
        receipt['status'] = 'complete'
    except (Exception, KeyboardInterrupt) as error:
        receipt['status'] = 'failed'
        receipt['error'] = str(error) or type(error).__name__
        print(receipt['error'], file=sys.stderr)
    finally:
        try:
            receipt['protected_inputs_unchanged'] = before is not None and before == protected_files()
            if not receipt['protected_inputs_unchanged']:
                receipt['status'] = 'failed'
                receipt['integrity_error'] = 'Protected inputs changed or could not be verified'
        except OSError as error:
            receipt.update(status='failed', integrity_error=str(error))
        receipt['finished_utc'] = datetime.now(timezone.utc).isoformat()
        (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    print(f"{receipt['status']}: {output / 'receipt.json'}", flush=True)
    return 0 if receipt['status'] == 'complete' else 1


if __name__ == '__main__':
    raise SystemExit(main())
