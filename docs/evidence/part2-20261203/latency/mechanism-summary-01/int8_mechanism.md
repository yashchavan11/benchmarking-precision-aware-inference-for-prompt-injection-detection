# INT8 mechanism follow-up

Batch one, official call path, fixed benign passage unless stated. Medians of 30 forwards.

## Forward latency by variant

| Record | 16 tokens (ms) | 64 | 256 | 1,024 | Per projection call under hooks (µs) | Layers with outlier columns |
|---|---:|---:|---:|---:|---:|---:|
| fp32 | 28.9 | 28.8 | 29.8 | 92.3 | 95 | n/a |
| fp16 | 30.9 | 30.4 | 30.3 | 30.9 | 70 | n/a |
| int8-t0 | 45.1 | 45.3 | 46.0 | 46.2 | 136 | 0 |
| int8-thigh | 65.5 | 67.4 | 68.1 | 74.3 | 240 | 0 |
| int8 | 101.1 | 103.9 | 105.5 | 113.0 | 429 | 178 |
| fp32-no-cublas-workspace | 17.7 | 17.7 | 29.5 | 92.1 | 53 | n/a |
| fp16-no-cublas-workspace | 19.4 | 19.1 | 18.8 | 28.8 | 27 | n/a |
| int8-no-cublas-workspace | 89.4 | 92.5 | 94.1 | 102.3 | 382 | 178 |
| int8-repeat | 101.9 | 105.2 | 106.4 | 113.1 | 430 | 178 |
| fp16-repeat | 30.9 | 30.5 | 30.3 | 31.0 | 70 | n/a |

## Where the INT8 minus FP16 gap comes from (64 tokens)

FP16 30.6 ms, INT8 104.5 ms, gap 73.8 ms.

| Step added | ms | Share of gap |
|---|---:|---:|
| Quantize, int8 multiply, dequantize (threshold 0) | 15.0 | 20% |
| Outlier detection and host readback (threshold never reached) | 21.5 | 29% |
| Outlier handling: column listing, gather, extra multiply (study treatment) | 37.3 | 50% |

## One layer call, steps timed alone (model.layers.13.mlp.up_proj, 6 outlier columns)

Empty-step baseline 3.9 µs, already subtracted below. Steps do not add up to the call.

| Step | µs |
|---|---:|
| full_Linear8bitLt_call | 390 |
| int8_mixed_scaled_mm_total | 184 |
| int8_scaled_mm_matmul_plus_dequant | 58 |
| int8_vectorwise_quant_total | 134 |
| outlier_addmm | 59 |
| outlier_dequant_weight_columns | 38 |
| outlier_gather_input_columns | 12 |

## Does a row's margin depend on the rest of the batch? (fixed passage windows)

Batch size fixed at eight, 16 anchors, 64 tokens per row. Largest absolute change in the anchor's logit margin.

| Record | Alone vs eight copies | Alone vs with companions A | Companions A vs B | Companions A vs A reordered |
|---|---:|---:|---:|---:|
| fp32 | 0.000010 | 0.000010 | 0.000000 | 0.000000 |
| fp16 | 0.015625 | 0.015625 | 0.000000 | 0.000000 |
| int8-t0 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| int8-thigh | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| int8 | 0.106445 | 0.258789 | 0.311523 | 0.000000 |
| fp32-no-cublas-workspace | 0.000010 | 0.000010 | 0.000000 | 0.000000 |
| fp16-no-cublas-workspace | 0.015625 | 0.015625 | 0.000000 | 0.000000 |
| int8-no-cublas-workspace | 0.106445 | 0.258789 | 0.311523 | 0.000000 |
| int8-repeat | 0.106445 | 0.258789 | 0.311523 | 0.000000 |
| fp16-repeat | 0.015625 | 0.015625 | 0.000000 | 0.000000 |

## Does a row's margin depend on the rest of the batch? (validation requests cut to their last 64 tokens)

Batch size fixed at eight, 48 anchors, 64 tokens per row. Largest absolute change in the anchor's logit margin; in brackets, decisions that change at the frozen threshold.

| Record | Alone vs eight copies | Alone vs with companions A | Companions A vs B | Companions A vs A reordered |
|---|---:|---:|---:|---:|
| fp32 | 0.000022 [0] | 0.000022 [0] | 0.000000 [0] | 0.000000 [0] |
| fp16 | 0.023438 [0] | 0.023438 [0] | 0.000000 [0] | 0.000000 [0] |
| int8-t0 | 0.000000 [0] | 0.000000 [0] | 0.000000 [0] | 0.000000 [0] |
| int8-thigh | 0.000000 [0] | 0.000000 [0] | 0.000000 [0] | 0.000000 [0] |
| int8 | 0.378906 [0] | 0.586426 [0] | 0.304688 [0] | 0.000000 [0] |
| fp32-no-cublas-workspace | 0.000022 [0] | 0.000022 [0] | 0.000000 [0] | 0.000000 [0] |
| fp16-no-cublas-workspace | 0.023438 [0] | 0.023438 [0] | 0.000000 [0] | 0.000000 [0] |
| int8-no-cublas-workspace | 0.378906 [0] | 0.586426 [0] | 0.304688 [0] | 0.000000 [0] |
| int8-repeat | 0.378906 [0] | 0.586426 [0] | 0.304688 [0] | 0.000000 [0] |
| fp16-repeat | 0.023438 [0] | 0.023438 [0] | 0.000000 [0] | 0.000000 [0] |

Anchors scored positive alone: fp32 31 of 48, fp16 31 of 48, int8-t0 31 of 48, int8-thigh 31 of 48, int8 31 of 48, fp32-no-cublas-workspace 31 of 48, fp16-no-cublas-workspace 31 of 48, int8-no-cublas-workspace 31 of 48, int8-repeat 31 of 48, fp16-repeat 31 of 48.

## Outlier path on real requests

On the 128 validation profiling requests, the number of quantized layers (of 196) with outlier columns was 167 at the minimum, 176 at the median and 180 at the maximum.

## Environment sensitivity

| Record | cuBLAS workspace setting | Forward at 64 tokens (ms) | Load average at start |
|---|---|---:|---|
| fp32 | :4096:8 | 29.1 | 3.0 |
| fp16 | :4096:8 | 30.6 | 2.5 |
| int8-t0 | :4096:8 | 45.6 | 3.1 |
| int8-thigh | :4096:8 | 67.2 | 3.1 |
| int8 | :4096:8 | 104.5 | 3.0 |
| fp32-no-cublas-workspace | unset | 17.8 | 3.1 |
| fp16-no-cublas-workspace | unset | 19.0 | 3.0 |
| int8-no-cublas-workspace | unset | 92.5 | 3.0 |
| int8-repeat | :4096:8 | 105.0 | 3.1 |
| fp16-repeat | :4096:8 | 30.7 | 1.6 |
