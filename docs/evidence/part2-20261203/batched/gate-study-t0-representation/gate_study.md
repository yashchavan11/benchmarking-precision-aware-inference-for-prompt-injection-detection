# Gate study on batched development scores

Eligible training (out of fold) and eligible validation; fixed settings, nothing tuned; no held-out data.

Low model: t0-pad1024-s0 at operating threshold 0.021348 (validation positives matched to FP32, label-free). High model: fp32/tnone-pad1024-s0 at the frozen threshold.

Representation features: 16 principal components of the low model's 1024-dimensional final hidden state at the last position.

## training out of fold (18909 rows)

Without escalation 232 decisions differ from FP32 (FP32 right on 152, the low model on 80). Accuracy: low model 0.8591, FP32 0.8629.

Decisions still differing from FP32, and accuracy, by route rate:

| Route rate | Random (expected) | Confidence band | Learned, agreement target | Learned, benefit target | Learned, agreement target with representation | Oracle on agreement |
|---:|---:|---:|---:|---:|---:|---:|
| 1% | 230 | 156 (0.8600) | 163 (0.8601) | 158 (0.8595) | 173 (0.8605) | 43 (0.8626) |
| 2% | 227 | 94 (0.8610) | 104 (0.8610) | 112 (0.8610) | 123 (0.8613) | 0 (0.8629) |
| 4% | 223 | 35 (0.8624) | 36 (0.8622) | 42 (0.8622) | 50 (0.8624) | 0 (0.8629) |
| 6% | 218 | 14 (0.8627) | 14 (0.8627) | 17 (0.8625) | 14 (0.8629) | 0 (0.8629) |
| 8% | 213 | 10 (0.8628) | 9 (0.8628) | 8 (0.8628) | 3 (0.8629) | 0 (0.8629) |
| 10% | 209 | 4 (0.8630) | 5 (0.8629) | 7 (0.8628) | 2 (0.8630) | 0 (0.8629) |
| 13% | 202 | 1 (0.8628) | 0 (0.8629) | 2 (0.8629) | 0 (0.8629) | 0 (0.8629) |
| 15% | 197 | 0 (0.8629) | 0 (0.8629) | 1 (0.8628) | 0 (0.8629) | 0 (0.8629) |
| 18% | 190 | 0 (0.8629) | 0 (0.8629) | 1 (0.8628) | 0 (0.8629) | 0 (0.8629) |
| 20% | 186 | 0 (0.8629) | 0 (0.8629) | 1 (0.8628) | 0 (0.8629) | 0 (0.8629) |
| 25% | 174 | 0 (0.8629) | 0 (0.8629) | 1 (0.8628) | 0 (0.8629) | 0 (0.8629) |
| 30% | 162 | 0 (0.8629) | 0 (0.8629) | 1 (0.8628) | 0 (0.8629) | 0 (0.8629) |

Route rate needed to leave at most this many decisions different from FP32:

| At most | Confidence band | Learned, agreement target | Learned, benefit target | Learned, agreement target with representation | Oracle on agreement |
|---:|---:|---:|---:|---:|---:|
| 0 | 13.1% | 12.3% | 100.0% | 12.2% | 1.2% |
| 1 | 12.6% | 12.3% | 13.0% | 12.2% | 1.2% |
| 3 | 10.0% | 11.0% | 11.9% | 8.0% | 1.2% |
| 10 | 7.3% | 7.7% | 7.3% | 6.3% | 1.2% |
| 30 | 4.4% | 4.6% | 4.6% | 4.8% | 1.1% |

## validation (1000 rows)

Without escalation 12 decisions differ from FP32 (FP32 right on 10, the low model on 2). Accuracy: low model 0.8620, FP32 0.8700.

Decisions still differing from FP32, and accuracy, by route rate:

| Route rate | Random (expected) | Confidence band | Learned, agreement target | Learned, benefit target | Learned, agreement target with representation | Oracle on agreement |
|---:|---:|---:|---:|---:|---:|---:|
| 1% | 12 | 8 (0.8640) | 8 (0.8640) | 8 (0.8640) | 9 (0.8650) | 2 (0.8680) |
| 2% | 12 | 6 (0.8660) | 6 (0.8660) | 5 (0.8670) | 5 (0.8690) | 0 (0.8700) |
| 4% | 12 | 4 (0.8680) | 4 (0.8680) | 4 (0.8680) | 2 (0.8680) | 0 (0.8700) |
| 6% | 11 | 2 (0.8680) | 1 (0.8690) | 1 (0.8690) | 0 (0.8700) | 0 (0.8700) |
| 8% | 11 | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) |
| 10% | 11 | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) |
| 13% | 10 | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) |
| 15% | 10 | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) |
| 18% | 10 | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) |
| 20% | 10 | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) |
| 25% | 9 | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) |
| 30% | 8 | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) | 0 (0.8700) |

Route rate needed to leave at most this many decisions different from FP32:

| At most | Confidence band | Learned, agreement target | Learned, benefit target | Learned, agreement target with representation | Oracle on agreement |
|---:|---:|---:|---:|---:|---:|
| 0 | 7.1% | 6.5% | 6.6% | 5.2% | 1.2% |
| 1 | 6.1% | 5.9% | 6.0% | 4.9% | 1.1% |
| 3 | 4.4% | 4.5% | 4.9% | 2.8% | 0.9% |
| 10 | 0.3% | 0.5% | 0.6% | 0.7% | 0.2% |
| 30 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

## Learned gates against the confidence band, out of fold

Paired bootstrap within class, 1000 draws. Negative route-rate differences favor the learned gate.

| Gate | ROC-AUC | Band ROC-AUC | Difference [95% interval] | Needed route rate for 0 / 3 / 10 differing, gate minus band, points [95% interval] |
|---|---:|---:|---:|---|
| learned_agreement | 0.9824 | 0.9833 | -0.0010 [-0.0015, -0.0005] | -0.72 [-1.33, +0.99]; +0.45 [-0.85, +1.20]; +0.15 [-0.37, +0.86] |
| learned_agreement_representation | 0.9803 | 0.9833 | -0.0030 [-0.0053, -0.0007] | -0.88 [-5.09, +0.81]; -1.91 [-5.28, +0.81]; -0.91 [-2.49, +0.67] |
