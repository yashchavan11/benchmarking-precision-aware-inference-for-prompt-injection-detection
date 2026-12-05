# Sources and verification register

Use primary sources to ground asset identities and methodological choices. These source descriptions were checked on **2026-10-27**. Moving documentation does not replace immutable model/data revisions or a recorded execution environment. Recheck the relevant source when implementation depends on an API or compatibility claim.

## Selected assets and methods

| Source | What it supports | What the project must still establish |
|---|---|---|
| [Sentinel v2 model card](https://huggingface.co/rogue-security/prompt-injection-jailbreak-sentinel-v2) | Selected classifier identity, Qwen3-0.6B basis, sequence-classification interface, `jailbreak` output example, gated access and publisher's Elastic-license statement. | Exact pinned labels/head, tokenizer behavior, released/effective dtypes, applicable access terms, treatment compatibility and measured performance. |
| [Sentinel paper](https://arxiv.org/abs/2506.05446) | Context for the original ModernBERT-based Sentinel approach. | This paper is not an exact architecture specification for Qwen3-based Sentinel v2. The v2 checkpoint's full training provenance and overlap with PromptShield remain uncertain. |
| [PromptShield dataset card](https://huggingface.co/datasets/hendzh/PromptShield) | Prompt/label task, benign/injection encoding, official splits and Apache-2.0 listing. The displayed dataset size is approximately 43,000 examples. | Actual pinned counts/schema, label support, duplicates, lengths, eligibility rules and A/B manifests. One illustrative JSON row uses an inconsistent `flag` key; inspect actual data rather than copying that example. |
| [PromptShield paper, arXiv:2501.15145v2](https://arxiv.org/abs/2501.15145v2) | Benchmark motivation and the importance of false-positive behavior in prompt-injection detection. | The project's sequential A/B evaluation and validation discipline must be described explicitly; they are project design choices, not automatically the paper's protocol. |
| [Transformers bitsandbytes documentation](https://huggingface.co/docs/transformers/quantization/bitsandbytes) | LLM.int8() loading, retained floating-point operations, configuration and offload/backend guidance. | Actual installed backend behavior, converted layers, retained head precision, speed and memory for this classifier. |
| [LLM.int8() paper, arXiv:2208.07339v2](https://arxiv.org/abs/2208.07339v2) | Mixed-precision handling of outlier features and quantization-method background. | Findings for other models do not establish benefits for Sentinel v2 or for the learned gate. |
| [Hugging Face Hub download guide](https://huggingface.co/docs/huggingface_hub/guides/download) | Revision-specific asset identification and cache behavior. | Exact model/tokenizer/dataset versions and hashes retained by the project. |

## Pinned administrative evidence checked November 17, 2026

The initial source table above is historical background. The following source retrievals
support ASSET-001/002 and V-008/V-009; exact URLs/bytes/hashes are retained in their evidence.

- **PromptShield:** [pinned source card](https://huggingface.co/datasets/hendzh/PromptShield/blob/a5234cb1f5cdb256600cab64b8c961195b5e8404/README.md) and revision-specific `train.json`, `validation.json`, `test.json` plus Hub metadata. Card declares benign/injection 0/1 semantics and Apache-2.0 metadata. Actual counts/schema/duplicate facts come from the project's full-file audit, not the page's approximate size or illustrative row. Access was public and ungated.
- **Sentinel v2:** [pinned model card](https://huggingface.co/rogue-security/prompt-injection-jailbreak-sentinel-v2/blob/05ff9bfd1f28c5228e53121d5ee4427bb5205212/README.md), [pinned license](https://huggingface.co/rogue-security/prompt-injection-jailbreak-sentinel-v2/blob/05ff9bfd1f28c5228e53121d5ee4427bb5205212/LICENSE.md), and pinned Hub model API metadata. Provider metadata declares Qwen3 sequence classification and F16 parameter storage; retained source license is Elastic License 2.0. Gated configuration/tokenizer retrievals returned 401, leaving actual output index/head semantics unverified.
- The HTML dataset page incidentally returned training-viewer snippets; EXP-002 records exposure and its exact-overlap check. Future administrative inspection should use pinned API/raw files through aggregate-only scripts. Neither source card establishes the project's test allocation, scientific phase completion or actual precision/runtime behavior.

## Citation records

Cite the exact model and dataset cards as well as relevant papers. Add versions of software actually used when preparing the final report; do not cite a dependency merely because it was considered.

- Dror Ivry and Oran Nahum. *Sentinel: SOTA model to protect against prompt injections*. 2025. arXiv:2506.05446. [Paper](https://arxiv.org/abs/2506.05446).
- Dennis Jacob, Hend Alzahrani, Zhanhao Hu, Basel Alomair, and David Wagner. *PromptShield: Deployable Detection for Prompt Injection Attacks*. 2025. arXiv:2501.15145v2; ACM CODASPY 2025. [Paper](https://arxiv.org/abs/2501.15145v2).
- Tim Dettmers, Mike Lewis, Younes Belkada, and Luke Zettlemoyer. *LLM.int8(): 8-bit Matrix Multiplication for Transformers at Scale*. NeurIPS 2022. arXiv:2208.07339v2. [Paper](https://arxiv.org/abs/2208.07339v2).

The quantization method's publication date is separate from the recency of the classifier and benchmark. Changes to the selected method or assets follow the scope rules in the [README](../README.md).

## Literature work during Part 2

Before finalizing the learned-gate formulation, conduct a bounded literature review of selective prediction, classifier cascades, budgeted inference, confidence calibration and cost-sensitive routing. Look for closely related mixed-precision routing studies as well. Use primary papers and official implementations where available. The goal is to understand prior art, identify meaningful baselines and state the project's actual contribution—not to claim novelty from an incomplete search.

For each relevant source, add an entry with title/authors/year, stable link, problem setting, routing signal/target, cost definition, evaluation design, relationship to this project and any adaptation proposed. Separate directly reproduced methods from inspiration. Record unresolved novelty questions in [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) and resulting design decisions in [DECISIONS.md](DECISIONS.md).

Do not delay all development for an unlimited survey. Revisit the literature when evidence changes the formulation or when a new claim of novelty is proposed. A useful empirical result can be valuable without inventing a claim that the general concept of learned routing is new.

## Runtime and cascade sources checked December 3, 2026

These entries support the P2-A diagnosis of INT8 latency and the first bounded look at
cascade prior art. "Verbatim" means the quoted words were read on the page itself.
Entries marked as leads were found by search and have not been read in full; do not cite
them for a claim until they are.

| Source | What was read | What it supports here |
|---|---|---|
| Dettmers et al., LLM.int8() paper, [arXiv:2208.07339](https://arxiv.org/abs/2208.07339), Section 3.4 (ar5iv HTML) | Verbatim: "The quantization overhead can slow inference for models with less than 6.7B parameters, as compared to a FP16 baseline." | LLM.int8 is presented as a memory method. A slowdown is expected for a 0.6B model. The appendix speed table is recorded in the next block. |
| Hugging Face blog, [A Gentle Introduction to 8-bit Matrix Multiplication for transformers at scale](https://huggingface.co/blog/hf-bitsandbytes-integration), August 17, 2022, section "Is it faster than native models?" | Verbatim: "We find that BLOOM-176B with LLM.int8() is about 15% to 23% slower than the fp16 version" and "We found larger slowdowns for smaller models, like T5-3B and T5-11B." Its table lists, per token at batch one, T5-11B fp16 11.7 ms against int8 43.5 ms, and T5-3B fp32 45 ms against int8 312 ms. | The size of our slowdown (about 3.5x) is in line with the integration's own small-model figures. Those figures are for other models, other hardware (T4) and a 2022 library version. |
| Xiao et al., SmoothQuant, [arXiv:2211.10438](https://arxiv.org/abs/2211.10438), Section 5.3 (ar5iv HTML) | Verbatim: "LLM.int8() is almost always slower than the FP16 baseline" and "which is due to the large overhead of the mixed-precision activation representation." | Independent report of the same direction and the same named cause on an A100. It does not state which LLM.int8 implementation version was timed. |
| Fernandez et al., The Framework Tax, EMNLP 2023, [arXiv:2302.06117](https://arxiv.org/abs/2302.06117) (arXiv HTML v2) | Verbatim: "At small batch sizes and sequence lengths, we show that fixed framework overhead dominates inference time"; "the model's execution becomes framework-bound. In this setting, latency is constant regardless of batch size or number of MACs computed."; "we observe that framework overhead results in latency bottlenecks regardless of the precision during inference." | Names the regime our batch-one profile sits in, where FP16 gives no speedup over FP32. Their experiments use BERT-Base and ResNet-50 on an RTX-8000, not this model. |
| Jitkrittum et al., When Does Confidence-Based Cascade Deferral Suffice?, NeurIPS 2023, [arXiv:2307.02764](https://arxiv.org/abs/2307.02764) | Abstract level only: confidence-based deferral is competitive in many settings; learned post hoc deferral can help when the later model is a specialist, when labels are noisy, and under distribution shift. | Motivates confidence routing as the baseline a learned gate must beat (P2-B/P2-C). The full paper has not been read; do not cite details. |
| Agreement-Based Cascading for Efficient Inference, [arXiv:2407.02348](https://arxiv.org/abs/2407.02348) | Lead only; not read. | Possible related baseline. |

**LLM.int8 speed by model size, read later on December 3** (ar5iv HTML of
arXiv:2208.07339; values mapped to columns by position, PDF layout not viewed; read by
an automated reviewer, not by a person).

- Section 3.4, verbatim: "Although our primary focus is on saving memory, we also measured
  the run time of LLM.int8(). The quantization overhead can slow inference for models
  with less than 6.7B parameters, as compared to a FP16 baseline. However, models of 6.7B
  parameters or less fit on most GPUs and quantization is less needed in practice.
  LLM.int8() run times is about two times faster for large matrix multiplications
  equivalent to those in 175B models."
- Appendix D.1, Table 5, caption verbatim: "Inference speedups compared to 16-bit matrix
  multiplication for the first hidden layer in the feed-forward of differently sized
  GPT-3 transformers. The hidden dimension is 4x the model dimension. The 8-bit without
  overhead speedups assumes that no quantization or dequantization is performed. Numbers
  small than 1.0x represent slowdowns. Int8 matrix multiplication speeds up inference
  only for models with large model and hidden dimensions."

  | Model dimension | 768 | 1024 | 1536 | 2048 | 2560 | 4096 | 5140 | 12288 |
  |---|---:|---:|---:|---:|---:|---:|---:|---:|
  | GPT-3 size label | Small | Medium | Large | XL | 2.7B | 6.7B | 13B | 175B |
  | Int8 without overhead | 0.99x | 1.08x | 1.43x | 1.61x | 1.63x | 1.67x | 2.13x | 2.29x |
  | Vector-wise | 0.43x | 0.49x | 0.74x | 0.91x | 0.94x | 1.18x | 1.59x | 2.00x |
  | LLM.int8() (vector-wise+decomp) | 0.14x | 0.20x | 0.36x | 0.51x | 0.64x | 0.86x | 1.22x | 1.81x |

  This is one layer's matrix multiply, not end-to-end inference. The appendix does not
  state the GPU, batch size or sequence length for this table.
- Appendix D.1, verbatim: "We find that the quantization and decomposition overhead is
  significant, and Int8 matrix multiplication itself only yields an advantage if the
  entire GPU is well saturated, which is only true for large matrix multiplication." And:
  "Adding mixed precision decomposition slows inference further so that only the 13B and
  175B models have speedups."
- Appendix D.2 and Table 6, end to end for BLOOM-176B, per-token generation time in ms at
  batch sizes 1 / 8 / 32: bfloat16 baseline on 8 A100 80GB 239 / 32 / 9.94; LLM.int8() on
  the same 8 GPUs 253 / 34 / 10.44. Verbatim: "Overall Int8 inference is slightly slower
  but close to the millisecond latency per token compared to 16-bit inference."
- SmoothQuant Table 11 (end to end, batch 4, one A100 80GB, ms): OPT-13B at sequence
  lengths 256 / 512, FP16 152.6 / 296.3 against LLM.int8() 237.1 / 371.5; OPT-30B, FP16
  343.0 / 659.9 against LLM.int8() 387.9 / 654.9.

What these establish for this project: the study checkpoint has model dimension 1,024,
the column where the paper reports 0.20x for the full method, which is the same order as
the per-layer slowdown measured in RES-010. The paper's single-layer table shows the full
method ahead of FP16 only from dimension 5,140. No source read here shows LLM.int8
faster than FP16 end to end on matched hardware, except one marginal cell for OPT-30B
(654.9 against 659.9 ms). So "INT8 becomes
faster for larger models" is supported for one layer's multiply in the paper's own
benchmark and is not supported end to end. Not checked: whether later bitsandbytes
releases changed this.

Not found in this bounded search: prior work that cascades a low-precision and a
high-precision copy of the same classifier with a learned gate. That is an absence of
evidence from a short search, not a novelty claim. The planned literature review below
remains open.

## Evidence and attribution rules

1. Distinguish source facts, project design choices, measured results and interpretations. An asserted fact needs an appropriate source or direct project evidence.
2. Publisher benchmark values are not this project's reproduced results or acceptance targets.
3. A model family's paper does not establish an exact checkpoint's labels, precision, preprocessing or training contamination status. Source findings motivate hypotheses; the project's own evidence supports its empirical claims.
4. Track the source/version used when a relevant method or API decision changes. Link the decision to the affected phase and experiments.
5. Attribute the Test-A/Test-B design to this project's [research protocol](RESEARCH_PROTOCOL.md), not to PromptShield's original benchmark.
6. Citation does not grant redistribution rights. Access, credentials and publication follow [AGENTS.md](../AGENTS.md); asset-specific terms and their verification belong in [DATA_REGISTRY.md](DATA_REGISTRY.md).

## Authenticated pinned configuration follow-up — November 17

V-012 retains [the pinned model config](https://huggingface.co/rogue-security/prompt-injection-jailbreak-sentinel-v2/blob/05ff9bfd1f28c5228e53121d5ee4427bb5205212/config.json)
retrieved through the approved browser. Its declarations establish configured label names
and task type; they do not establish actual tensor shape or runtime precision/pooling.
ASSET-002 owns the source identity and limitations. For V-013's optional local credential
lookup, the official [Hub environment-variable guide](https://huggingface.co/docs/huggingface_hub/package_reference/environment_variables)
and [token guide](https://huggingface.co/docs/hub/security-tokens) were checked on November 17.
The implementation uses existing credentials only; it creates no account, token or grant.

## Pinned implementation and authenticated artifact follow-up — November 17

Transformers 4.57.1 resolves to commit `8cb5963cc22174954e7dca2c0a3320b7dc2f4edc`;
[source receipts](evidence/p1a-library-sources-20261117.json) identify all 12 inspected files.
The [shared classifier implementation](https://github.com/huggingface/transformers/blob/8cb5963cc22174954e7dca2c0a3320b7dc2f4edc/src/transformers/modeling_layers.py)
establishes the inspected pooling/head behavior, and the pinned tokenizer/pipeline files
establish wrapper handling and score selection. V-016 distinguishes source interpretation
from execution and from the checkpoint's recorded development-version provenance.

V-022 retrieved the exact selected repository's full tokenizer files and actual checkpoint
header through authenticated access. The provider content identities and project-computed
hashes are retained separately; no full weight checksum or runtime outcome is inferred.
ASSET-002 owns the values. Original Elastic License 2.0 terms are copied unchanged in
`third_party/SENTINEL_LICENSE.md` alongside reproduced configuration metadata; source
assets and tensor payloads remain excluded from the repository publication candidate.

## Windows runtime diagnostic reference - November 17 follow-up

Microsoft's [App Control event-ID reference](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/operations/event-id-explanations)
identifies 3077 as an enforced-policy block. The [troubleshooting guide](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/operations/appcontrol-debugging-and-troubleshooting)
explains using Code Integrity events for diagnosis. V-025 uses these only to interpret
project-related read-only evidence; no policy/security changes were performed or assumed
authorized by ordinary implementation instructions.

## Native environment and next GPU feasibility source

The successful Explorer tokenizer jobs and source-hash checks are V-034 through V-038;
the actual package lock is retained with their setup evidence. Northeastern's
[batch-job guidance](https://rc-docs.northeastern.edu/en/latest/runningjobs/interactiveandbatch.html)
supports compute-node execution, and the [Slurm sbatch reference](https://slurm.schedmd.com/sbatch.html)
distinguishes test-only validation and submission from completed execution. Neither source
establishes this project's model performance.

For the next pilot, the official [bitsandbytes installation guide](https://huggingface.co/docs/bitsandbytes/main/en/installation)
was checked on November 17: its NVIDIA LLM.int8 support requirement is compute capability 7.5+
(Turing or newer), distinct from the lower requirement for some other 8-bit/4-bit features.
Select/check a compatible allocated GPU and exact package build before loading treatments;
the CPU audit does not establish compatibility or authorize an unsupported fallback.

### P1-B runtime source checks - November 17

Official [Transformers 4.57.1 bitsandbytes documentation](https://huggingface.co/docs/transformers/v4.57.1/en/quantization/bitsandbytes)
and [bitsandbytes 0.48.2 installation table](https://huggingface.co/docs/bitsandbytes/v0.48.2/en/installation)
identify LLM.int8 NVIDIA support at compute capability 7.5+ and describe retained floating
modules/skipped conversion. [PyTorch previous-version installation instructions](https://pytorch.org/get-started/previous-versions/)
list torch 2.9.1 with official CUDA 12.6 wheels. These support the bounded runtime candidate,
not proof that the actual allocated device/installed native kernels work; executed checks
and package reports must establish that. No latest-version or performance assertion follows.
