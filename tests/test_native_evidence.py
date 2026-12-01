import copy
import json
import unittest

from precision_benchmark import native_evidence as target
from precision_benchmark.pilot_inference import canonical, digest
from tests import native_fixture


class NativeEvidenceTests(unittest.TestCase):
    def check(self, precision='fp32', mutate=None):
        run = native_fixture.evidence(precision, 'run.json')
        values = {'environment': native_fixture.evidence(precision, 'environment.json'),
                  'evidence': native_fixture.evidence(precision, 'precision-evidence.json'),
                  'synthetic': native_fixture.evidence(precision, 'synthetic-checks.json'),
                  'checkpoint': run['checkpoint'], 'tokenizer': run['tokenizer_runtime']}
        if mutate:
            mutate(values)
        target.check_native(precision, values['environment'], 'sha256:' + digest(canonical(values['environment'])),
                            values['evidence'], values['synthetic'], values['checkpoint'], values['tokenizer'])

    def test_all_genuine_pilot_evidence_and_scores_pass(self):
        for precision in ('fp32', 'fp16', 'int8'):
            with self.subTest(precision=precision):
                self.check(precision)
                path = native_fixture.ROOT / precision / 'predictions.jsonl'
                for line in path.read_text().splitlines():
                    row = json.loads(line)
                    target.check_score(row['score'], row['logits'])

    def test_contradictory_rehashed_evidence_is_rejected(self):
        mutations = [lambda v: v['synthetic'].update(status='failed'),
                     lambda v: v['synthetic']['cases'][2].update(selected_pool_index=0),
                     lambda v: v['evidence'].update(head_dtype='torch.float64', head_quantized=True),
                     lambda v: v['evidence'].update(parameters=[]),
                     lambda v: v['evidence']['modules'][0].update(training=True),
                     lambda v: v['evidence']['synthetic_module_io']['score'].update(output_dtypes=['torch.float64']),
                     lambda v: v['environment']['flags'].update(tf32_matmul=True),
                     lambda v: v['environment'].update(gpu_uuid=''),
                     lambda v: v['checkpoint'].update(sha256='0' * 64),
                     lambda v: v['tokenizer']['resolved_config'].update(id2label={'0': 'jailbreak', '1': 'benign'}),
                     lambda v: v['tokenizer']['library_source_sha256'].update({'transformers.configuration_utils': '0' * 64})]
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.check(mutate=mutate)

    def test_int8_projection_scale_and_device_failures(self):
        for mutate in (lambda v: v['evidence']['quantized_linear_modules'].pop(),
                       lambda v: v['evidence']['quantized_linear_modules'][0].update(threshold=8),
                       lambda v: v['evidence']['quantized_linear_modules'][0]['state_tensors'][1].update(storage_bytes=1),
                       lambda v: v['evidence']['parameters'][0].update(device='cpu')):
            with self.subTest(mutation=mutate), self.assertRaises(ValueError):
                self.check('int8', mutate)

    def test_softmax_orientation_finiteness_and_roundoff(self):
        target.check_score(.5, [0., 0.])
        target.check_score(.5 + 1e-7, [0., 0.])
        target.check_score(1., [-1000., 1000.])
        for score, logits in ((.9, [1., 0.]), (.6, [0., 0.]), (.5, [0., float('nan')]), (True, [0., 0.])):
            with self.subTest(score=score, logits=logits), self.assertRaises(ValueError):
                target.check_score(score, logits)

    def test_memory_baselines_peaks_and_capacity(self):
        environment = {'gpu_total_memory': 2000}
        original = {'memory_baseline_after_warmup': {'allocated_bytes': 100, 'reserved_bytes': 200},
                    'memory': {'peak_allocated_bytes': 1000, 'peak_reserved_bytes': 2000}}
        target.check_memory(original, environment)
        for field, key, value in (('memory', 'peak_reserved_bytes', 1), ('memory', 'peak_reserved_bytes', 2001),
                                  ('memory_baseline_after_warmup', 'allocated_bytes', -1),
                                  ('memory', 'peak_allocated_bytes', True), ('memory', 'peak_allocated_bytes', float('inf'))):
            with self.subTest(field=field, key=key, value=value), self.assertRaises(ValueError):
                changed = copy.deepcopy(original)
                changed[field][key] = value
                target.check_memory(changed, environment)
