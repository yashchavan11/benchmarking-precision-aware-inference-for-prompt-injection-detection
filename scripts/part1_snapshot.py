"""Record/check an exported source snapshot; no model, asset or scheduler access."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys


def inventory(root):
    if (root / '.git').exists():
        raise ValueError('Use an exported git archive, not a mutable checkout')
    files = {}
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise ValueError('Snapshot symlinks are unsupported')
        if path.is_file() and path != root / 'snapshot.json':
            if '__pycache__' in path.parts or path.suffix == '.pyc':
                raise ValueError('Snapshot contains bytecode; export a fresh archive')
            files[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    if not files or 'precision_benchmark/study.py' not in files or 'scripts/run_part1.sbatch' not in files:
        raise ValueError('Incomplete Part 1 source snapshot')
    return files


def record(root, revision):
    root = Path(root).resolve()
    if not isinstance(revision, str) or not re.fullmatch('[0-9a-f]{40}', revision):
        raise ValueError('Record the actual exported commit SHA')
    value = dict(schema_version=1, exported_commit=revision, files=inventory(root))
    with (root / 'snapshot.json').open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write('\n')
    return check(root)


def check(root):
    root = Path(root).resolve()
    raw = (root / 'snapshot.json').read_bytes()
    value = json.loads(raw)
    if value.get('schema_version') != 1 or not re.fullmatch('[0-9a-f]{40}', value.get('exported_commit', '')):
        raise ValueError('Invalid snapshot receipt')
    if value.get('files') != inventory(root):
        raise ValueError('Snapshot changed: preserve it and prepare a new plan/snapshot')
    return dict(status='verified', exported_commit=value['exported_commit'], files=len(value['files']),
                snapshot_sha256=hashlib.sha256(raw).hexdigest(), python=sys.version)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('record', 'check'))
    parser.add_argument('root', type=Path)
    parser.add_argument('--revision')
    args = parser.parse_args()
    if sys.version_info < (3, 10):
        parser.error('Use the inference environment Python, not Explorer login Python 3.9')
    try:
        result = record(args.root, args.revision) if args.command == 'record' else check(args.root)
    except (OSError, ValueError, TypeError) as error:
        parser.exit(2, f'Snapshot check failed: {error}\n')
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
