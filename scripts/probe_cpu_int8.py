"""Exploratory probe: is there a setting where INT8 is genuinely faster than floating point?

On a CPU, PyTorch dynamic quantization runs the 196 transformer projections with real
integer matrix kernels. This probe measures, for the same frozen checkpoint on one CPU
node, the batch-one latency of FP32 and of two dynamic INT8 variants, and how far the
INT8 scores move from FP32.

It is a feasibility probe for a scope decision, not a study treatment. The optional
quality check scores a small hash-selected subset of eligible TRAINING rows only; the
guarded loader refuses every held-out role.
"""
import argparse
import copy
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.diagnose_latency import PASSAGE, PROJECTION, summary, window, write_json  # noqa: E402

LENGTHS = (16, 64, 128, 256, 512)
SUBSET_SEED = "cpu-probe:20261203"


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def cpu_facts():
    model, flags = None, set()
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("model name") and model is None:
                model = line.split(":", 1)[1].strip()
            if line.startswith("flags") and not flags:
                flags = set(line.split(":", 1)[1].split())
    except OSError:
        pass
    wanted = ("avx2", "avx512f", "avx512bw", "avx512_vnni", "avx_vnni", "amx_int8", "amx_tile", "avx512_fp16")
    return dict(model=model, isa={name: name in flags for name in wanted},
                affinity=len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None)


def forward(torch, model, ids):
    with torch.inference_mode():
        tensor = torch.tensor([ids], dtype=torch.long)
        return model(input_ids=tensor, attention_mask=torch.ones_like(tensor), use_cache=False, return_dict=True).logits


def timed(torch, model, ids, reps):
    samples = []
    for _ in range(reps):
        start = time.perf_counter()
        out = forward(torch, model, ids)
        samples.append(time.perf_counter() - start)
        del out
    return samples


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--threads", type=int, required=True)
    parser.add_argument("--quality-rows", type=int, default=512)
    parser.add_argument("--smoke", action="store_true")
    for name in ("access", "partitions", "raw-dir"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args(argv)
    if args.output.exists():
        raise SystemExit("Output already exists; choose a new file")
    from precision_benchmark import tokenizer_audit
    from precision_benchmark.pilot_inference import verify_checkpoint
    docs, _ = tokenizer_audit.verify_assets(args.assets)
    checkpoint = verify_checkpoint(args.checkpoint, args.assets)
    import torch
    from transformers import AutoModelForSequenceClassification
    torch.set_num_threads(args.threads)
    torch.manual_seed(0)
    result = dict(schema_version=1, purpose="exploratory_cpu_int8_probe", status="incomplete", started_at_utc=utc_now(),
                  scope="Feasibility probe for a scope decision; not a study treatment or a held-out result.",
                  checkpoint=checkpoint, threads=args.threads, cpu=cpu_facts(), hostname=platform.node(),
                  slurm={k: os.environ.get(k) for k in ("SLURM_JOB_ID", "SLURM_JOB_PARTITION", "SLURM_JOB_NODELIST", "SLURM_CPUS_PER_TASK")},
                  versions={n: importlib.metadata.version(n) for n in ("torch", "transformers", "tokenizers")},
                  quantized_engine=torch.backends.quantized.engine,
                  quantized_engines_supported=list(torch.backends.quantized.supported_engines),
                  script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    write_json(args.output, result)
    tokenizer, _ = tokenizer_audit.load_native(args.assets, docs["config.json"])
    base = tokenizer_audit.encode(tokenizer, [PASSAGE])[0][0]
    stream = (base * (8192 // len(base) + 1))[:8192]

    start = time.perf_counter()
    fp32 = AutoModelForSequenceClassification.from_pretrained(
        str(args.checkpoint.parent), local_files_only=True, trust_remote_code=False, use_safetensors=True,
        torch_dtype=torch.float32, attn_implementation="eager", low_cpu_mem_usage=True)
    fp32.eval()
    for parameter in fp32.parameters():
        parameter.requires_grad_(False)
    load_seconds = time.perf_counter() - start
    names = {name for name, _ in fp32.named_modules() if PROJECTION.fullmatch(name)}
    if len(names) != 196:
        raise SystemExit("Expected 196 transformer projections")
    import torch.ao.quantization as tq
    models, builds = {"fp32_cpu": fp32}, {"fp32_cpu": dict(load_seconds=load_seconds)}
    for label, qconfig in (("int8_dynamic_per_tensor", tq.default_dynamic_qconfig),
                           ("int8_dynamic_per_channel", tq.per_channel_dynamic_qconfig)):
        start = time.perf_counter()
        quantized = tq.quantize_dynamic(copy.deepcopy(fp32), qconfig_spec={name: qconfig for name in names}, dtype=torch.qint8)
        classes = {}
        for name, module in quantized.named_modules():
            if PROJECTION.fullmatch(name):
                key = type(module).__module__ + "." + type(module).__name__
                classes[key] = classes.get(key, 0) + 1
        models[label] = quantized
        builds[label] = dict(convert_seconds=time.perf_counter() - start, projection_classes=classes,
                             head_class=type(quantized.score).__module__ + "." + type(quantized.score).__name__)
    result["builds"] = builds
    write_json(args.output, result)

    lengths = (16, 64) if args.smoke else LENGTHS
    timing = {}
    for label, model in models.items():
        timing[label] = {}
        for length in lengths:
            ids = window(stream, 0, length)
            timed(torch, model, ids, 1 if args.smoke else 2)
            timing[label][str(length)] = summary(timed(torch, model, ids, 2 if args.smoke else 7))
    result["batch_one_seconds"] = timing
    margins = {}
    for label, model in models.items():
        values = []
        for row in range(8):
            logits = forward(torch, model, window(stream, row, 64)).float()[0]
            values.append(float(logits[1] - logits[0]))
        margins[label] = values
    result["synthetic_margins"] = margins
    write_json(args.output, result)

    if args.access and args.partitions and args.raw_dir:
        from precision_benchmark import benchmark, input_data, study
        population = input_data.load_development("eligible_training", args.access, study.ACCESS_SHA,
                                                 args.partitions, args.raw_dir)
        count = 8 if args.smoke else args.quality_rows
        ranked = sorted(population.records, key=lambda r: (hashlib.sha256(f"{SUBSET_SEED}:{r.example_id}".encode()).hexdigest(), r.example_id))
        chosen = {r.example_id for r in ranked[:count]}
        records = tuple(r for r in population.records if r.example_id in chosen)
        references = tuple(r for r in population.references if r["example_id"] in chosen)
        subset = input_data.LoadedDevelopment(records, references, population.evidence)
        prepared, examples, _ = benchmark.prepare(tokenizer, subset)
        rows = []
        for (example_id, ids, _), example in zip(prepared, examples):
            row = dict(example_id=example_id, label=example["label"], effective_tokens=len(ids), logits={}, seconds={})
            for label, model in models.items():
                start = time.perf_counter()
                logits = forward(torch, model, ids).float()[0]
                row["seconds"][label] = time.perf_counter() - start
                row["logits"][label] = [float(logits[0]), float(logits[1])]
            rows.append(row)
        result["training_subset"] = dict(data_role="eligible_training", subset_seed=SUBSET_SEED, rows=len(rows), samples=rows)
    result.update(status="complete", completed_at_utc=utc_now())
    write_json(args.output, result)
    print(json.dumps({"status": "complete", "cpu": result["cpu"]["model"], "threads": args.threads}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
