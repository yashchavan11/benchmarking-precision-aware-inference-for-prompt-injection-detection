"""Run the offline suite; missing test coverage (skips) fails the strict reproduction."""
import argparse
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def run(output):
    suite = unittest.defaultTestLoader.discover(str(ROOT / 'tests'))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    summary = {'tests': result.testsRun, 'failures': len(result.failures),
               'errors': len(result.errors), 'skipped': [str(t) + ': ' + reason for t, reason in result.skipped],
               'unexpected_successes': len(result.unexpectedSuccesses)}
    passed = result.wasSuccessful() and result.testsRun > 0 and not result.skipped
    summary['status'] = 'passed' if passed else 'failed'
    with output.open('x', encoding='utf-8') as stream:
        json.dump(summary, stream, indent=2)
        stream.write('\n')
    return 0 if passed else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    raise SystemExit(run(parser.parse_args().output))
