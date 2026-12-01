"""Realistic recorded metadata for fake-runner tests; no native execution is implied."""
import copy
import json
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'docs/evidence/p1b-pilot-20261117/runs'


@lru_cache(None)
def _read(precision, name):
    return json.loads((ROOT / precision / name).read_bytes())


def evidence(precision, name):
    return copy.deepcopy(_read(precision, name))


def environment():
    value = evidence('fp32', 'environment.json')
    value.update(gpu_uuid='synthetic-device', allocation_id='synthetic-allocation',
                 gpu_name='NVIDIA A100-SXM4-40GB', gpu_total_memory=40 * 2**30, gpu_compute_capability=[8, 0])
    return value


def runtime():
    return evidence('fp32', 'run.json')['tokenizer_runtime']


def checkpoint():
    return evidence('fp32', 'run.json')['checkpoint']
