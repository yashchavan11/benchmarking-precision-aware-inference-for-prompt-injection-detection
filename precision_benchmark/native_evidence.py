"""Offline checks for the recorded Sentinel native contract; no model imports or execution.

Hashes establish artifact consistency, not independent proof that a model was executed.
Token vectors are not exported, so offline checks bind their recorded digest and order.
"""
import math
import re
from . import input_data, tokenizer_audit
from .pilot_inference import canonical, digest, WEIGHT_BYTES, WEIGHT_SHA256


class NativeEvidenceError(ValueError):
    """Only fixed, safe diagnostics are emitted by this module."""


def require(condition, message):
    if not condition:
        raise NativeEvidenceError(message)


FLAGS = {"attention": "eager", "autocast_enabled_outside_forward": False,
         "bf16_reduced_precision_reduction": False, "cudnn_benchmark": False,
         "deterministic_algorithms": False, "float32_matmul_precision": "highest",
         "fp16_reduced_precision_reduction": False, "tf32_cudnn": False, "tf32_matmul": False}
CHECKPOINT = {"bytes": WEIGHT_BYTES, "filename": "model.safetensors",
              "full_payload_hash_verified": True, "sha256": WEIGHT_SHA256}
SOFTMAX_ABSOLUTE_TOLERANCE = 2e-7  # Covers FP32 softmax rounding; never changes threshold labels.


def check_precision(precision, loaded):
    """Validate the recorded storage used by the table; this does not rerun the model."""
    evidence, environment = loaded["precision_evidence"], loaded["environment"]
    dtype = "torch.float32" if precision == "fp32" else "torch.float16"
    require(evidence.get("precision") == precision and evidence.get("flags") == environment["flags"]
            and evidence.get("head_shape") == [2, 1024] and evidence.get("head_dtype") == dtype
            and evidence.get("observed_logits_dtype") == dtype and evidence.get("head_quantized") is False
            and evidence.get("all_parameters_frozen") is True and evidence.get("all_modules_eval") is True,
            "Precision/head/execution evidence differs")
    parameters = evidence.get("parameters")
    require(isinstance(parameters, list) and len(parameters) == 311, "Incomplete parameter storage evidence")
    names = {p.get("name") for p in parameters}
    require(len(names) == len(parameters) and all(isinstance(n, str) and n for n in names), "Duplicate/missing parameter names")
    quantized = evidence.get("quantized_linear_modules")
    expected = {f"model.layers.{i}.{layer}" for i in range(28) for layer in
                ("self_attn.q_proj", "self_attn.k_proj", "self_attn.v_proj", "self_attn.o_proj",
                 "mlp.gate_proj", "mlp.up_proj", "mlp.down_proj")} if precision == "int8" else set()
    require(isinstance(quantized, list) and len(quantized) == len(expected)
            and {q.get("name") for q in quantized} == expected, "Quantized projection evidence differs")
    by_name = {p["name"]: p for p in parameters}
    for parameter in parameters:
        wanted = "torch.int8" if parameter["name"].removesuffix(".weight") in expected else dtype
        check_tensor(parameter, wanted, environment["device"])
    require(sum(p["elements"] for p in parameters) == 596051968, "Parameter element coverage differs")
    require(by_name.get("score.weight", {}).get("shape") == [2, 1024], "Classifier parameter evidence differs")
    for module in quantized:
        require(module.get("threshold") == 6.0 and module.get("has_fp16_weights") is False
                and module.get("weight_dtype") == "torch.int8", "INT8 treatment settings differ")
        states = module.get("state_tensors", [])
        require(len(states) == 2 and {s.get("name") for s in states} == {"state.CB", "state.SCB"},
                "Missing INT8 state storage evidence")
        weight = by_name.get(module["name"] + ".weight", {})
        for state in states:
            check_tensor(state, "torch.int8" if state["name"] == "state.CB" else "torch.float32", environment["device"])
            require(state["shape"] == (weight.get("shape") if state["name"] == "state.CB" else weight.get("shape", [])[:1]),
                    "INT8 state shape differs from weight")


def check_tensor(tensor, dtype, device):
    shape = tensor.get("shape")
    require(isinstance(shape, list) and shape and all(type(n) is int and n > 0 for n in shape), "Invalid tensor shape")
    elements = math.prod(shape)
    require(tensor.get("dtype") == dtype and tensor.get("device") == device and tensor.get("requires_grad") is False
            and type(tensor.get("elements")) is int and tensor["elements"] == elements
            and type(tensor.get("storage_bytes")) is int
            and tensor["storage_bytes"] == elements * {"torch.int8": 1, "torch.float16": 2, "torch.float32": 4}[dtype],
            "Invalid tensor storage/dtype/device evidence")


def positive(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def check_score(score, logits):
    require(type(score) in (int, float) and math.isfinite(score) and 0 <= score <= 1, "Invalid injection score")
    require(isinstance(logits, list) and len(logits) == 2
            and all(type(x) in (int, float) and math.isfinite(x) for x in logits), "Invalid two-class logits")
    high = max(logits)
    terms = [math.exp(x - high) for x in logits]
    expected = terms[1] / sum(terms)
    require(abs(score - expected) <= SOFTMAX_ABSOLUTE_TOLERANCE,
            "Injection score disagrees with index-one softmax logits")


def check_environment(environment, identity):
    require(isinstance(environment, dict) and identity == 'sha256:' + digest(canonical(environment)),
            "Environment identity mismatch")
    for field in ('gpu_uuid', 'allocation_id', 'gpu_name', 'device', 'python', 'platform', 'cuda_runtime'):
        value = environment.get(field)
        require(isinstance(value, str) and value.strip() and value not in ('unavailable', 'local'),
                "Missing device/runtime identity")
    require(re.fullmatch(r'cuda:[0-9]+', environment['device']) is not None, "Native evidence must use one CUDA device")
    require(type(environment.get('gpu_total_memory')) is int and environment['gpu_total_memory'] > 0,
            "Missing device memory capacity")
    require(canonical(environment.get('flags')) == canonical(FLAGS), "Execution precision flags differ")
    versions = environment.get('versions', {})
    expected = {'transformers': '4.57.1', 'tokenizers': '0.22.2', 'bitsandbytes': '0.48.2', 'accelerate': '1.11.0'}
    require(all(versions.get(k) == v for k, v in expected.items())
            and isinstance(versions.get('torch'), str) and versions['torch'].split('+')[0] == '2.9.1'
            and environment['cuda_runtime'] == '12.6' and isinstance(versions.get('safetensors'), str)
            and bool(versions['safetensors']), "Native dependency versions differ")


def check_tokenizer(runtime):
    expected = {'model_type': 'qwen3', 'num_labels': 2, 'hidden_size': 1024, 'vocab_size': 151936,
                'max_position_embeddings': 40960, 'pad_token_id': None, 'eos_token_id': 151645,
                'id2label': {'0': 'benign', '1': 'jailbreak'}, 'label2id': None}
    # These are the audited installed Transformers 4.57.1 source bytes, not current project code.
    sources = {
        'transformers.configuration_utils': '08a3889c1b8a73d340a37c93f72346ee0e385e339b7a72a03b5c026d4943baf7',
        'transformers.models.qwen2.tokenization_qwen2_fast': '1025a3b86526283bd86a447f0fe2d991d09775b32d3fdcc233c9e447b0611049',
        'transformers.models.qwen3.configuration_qwen3': '27863e9718fdbc899f2d0e567621e4d3d36d8dc500c1d54b49dba4242d08d2bd',
        'transformers.tokenization_utils_base': 'e71871474be2b1aa32f3a147dc31fe0a195fd402a27c37d30d666035fcccd891',
        'transformers.tokenization_utils_fast': '558e454ee6850e90e8bc5d1782e35878dfda1da9bfdf997ae113fa7ff771a0f3'}
    require(isinstance(runtime, dict) and runtime.get('versions') == {'transformers': '4.57.1', 'tokenizers': '0.22.2'}
            and runtime.get('tokenizer_class') == 'Qwen2TokenizerFast'
            and runtime.get('tokenizer_module') == 'transformers.models.qwen2.tokenization_qwen2_fast'
            and canonical(runtime.get('resolved_config')) == canonical(expected)
            and runtime.get('library_source_sha256') == sources, "Tokenizer/configuration/source evidence differs")


def check_synthetic(evidence):
    require(evidence.get('status') == 'passed' and evidence.get('invalid_input_guards_passed') == 4
            and evidence.get('empty_model_call_performed') is False and evidence.get('model_pad_token_id') is None
            and evidence.get('padded_batch_two_rejected_as_expected') is True
            and evidence.get('padded_batch_equivalence_tested') is False, "Synthetic pooling/input checks did not pass")
    cases = evidence.get('cases')
    require(isinstance(cases, list) and len(cases) == 4, "Incomplete synthetic pooling cases")
    for case in cases:
        ids, mask = case.get('input_ids'), case.get('attention_mask')
        require(isinstance(ids, list) and ids and all(type(v) is int and 0 <= v < tokenizer_audit.VOCAB_LIMIT for v in ids)
                and isinstance(mask, list) and len(mask) == len(ids) and all(type(v) is int and v == 1 for v in mask),
                "Invalid synthetic input vectors")
        require(type(case.get('selected_pool_index')) is int and case['selected_pool_index'] == len(ids) - 1
                and case.get('final_token_head_exactly_matches_returned_logits') is True
                and case.get('last_token_is_eos') is (ids[-1] == tokenizer_audit.EOS), "Synthetic pooling evidence differs")
        logits = case.get('logits')
        require(isinstance(logits, list) and len(logits) == 2
                and all(type(v) in (int, float) and math.isfinite(v) for v in logits), "Invalid synthetic logits")
    require(cases[2]['last_token_is_eos'] and cases[3]['input_ids'] == [tokenizer_audit.EOS],
            "Terminal/EOS-only pooling cases missing")


def check_native(precision, environment, environment_id, evidence, synthetic, checkpoint, tokenizer):
    require(precision in ('fp32', 'fp16', 'int8'), "Unsupported precision")
    check_environment(environment, environment_id)
    require(canonical(checkpoint) == canonical(CHECKPOINT), "Checkpoint evidence differs from pinned payload")
    check_tokenizer(tokenizer)
    check_synthetic(synthetic)
    check_precision(precision, {'precision_evidence': evidence, 'environment': environment})
    require(evidence.get('score_conversion') == 'torch.softmax(logits.float(), dim=-1)[0,1]', "Score conversion policy differs")
    require(evidence.get('loading_info') == {k: [] for k in ('missing_keys', 'unexpected_keys', 'mismatched_keys', 'error_msgs')},
            "Checkpoint loading reported missing or mismatched tensors")
    modules = evidence.get('modules')
    require(isinstance(modules, list) and len(modules) == 427 and len({m.get('name') for m in modules}) == 427
            and all(m.get('training') is False for m in modules), "Incomplete or training-mode module evidence")
    module_map = {m['name']: m for m in modules}
    require(module_map.get('score', {}).get('class') == 'torch.nn.modules.linear.Linear', "Classifier head was replaced")
    buffers = evidence.get('buffers')
    require(isinstance(buffers, list) and len(buffers) == 1 and buffers[0].get('name') == 'model.rotary_emb.inv_freq'
            and buffers[0].get('shape') == [64], "Rotary buffer evidence differs")
    check_tensor(buffers[0], 'torch.float32', environment['device'])
    io = evidence.get('synthetic_module_io', {})
    expected_names = {p['name'].removesuffix('.weight') for p in evidence['parameters']}
    require(set(io) == expected_names, "Incomplete executed module coverage")
    dtype = 'torch.float32' if precision == 'fp32' else 'torch.float16'
    for name, observation in io.items():
        require(observation.get('calls') == 4 and observation.get('output_dtypes') == [dtype]
                and observation.get('input_dtypes') == (['torch.int64'] if name == 'model.embed_tokens' else [dtype]),
                "Executed module dtype/call evidence differs")


def check_lengths(example):
    original, effective = example.get('original_tokens'), example.get('effective_tokens')
    require(type(original) is int and original > 0 and type(effective) is int
            and effective == min(original, 1024) and type(example.get('truncated')) is bool
            and example['truncated'] == (original > 1024), "Invalid original/effective token lengths")


def check_token_schedule(record):
    value = record.get('token_schedule_sha256')
    require(input_data.valid_sha(value), "Missing executed-token schedule digest")
    if 'input_schedule_id' in record:
        require(record['input_schedule_id'] == 'sha256:' + value, "Executed-token schedule identity differs")


def check_memory(measurements, environment):
    baseline, memory = measurements.get('memory_baseline_after_warmup', {}), measurements.get('memory', {})
    for values, names in ((baseline, ('allocated_bytes', 'reserved_bytes')),
                          (memory, ('peak_allocated_bytes', 'peak_reserved_bytes'))):
        require(all(type(values.get(k)) is int and values[k] >= 0 for k in names), "Invalid memory bytes")
    require(memory['peak_reserved_bytes'] >= memory['peak_allocated_bytes'] >= baseline['allocated_bytes']
            and memory['peak_reserved_bytes'] >= baseline['reserved_bytes'] >= baseline['allocated_bytes']
            and 0 < memory['peak_reserved_bytes'] <= environment['gpu_total_memory'], "Inconsistent memory baseline/peak/capacity")


def failure(error):
    return {'error_type': type(error).__name__, 'error_details_suppressed': True,
            'safe_reason': str(error) if isinstance(error, NativeEvidenceError) else
            ('interrupted' if isinstance(error, (KeyboardInterrupt, SystemExit)) else 'stage_failed; inspect stage and completed count')}
