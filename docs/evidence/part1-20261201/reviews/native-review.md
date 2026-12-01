# Released Test-A native and provenance review

The actual bundle passed `native-verify.py`: **146,050 checks**. Detailed evidence is
`native-verification.json`. No raw prompts, Test-B records, model execution or new jobs
were used by this review.

All three treatments contain the approved **11,758 IDs** in identical order: 8,515 benign
and 3,243 injection examples, with 11,657 exact-text groups and 35 duplicate groups.
All have 144 truncated rows and the same executed token digest
`7e8d6a4995bdb668bbca60eed7313569faa4e9e3e170df4971b8509ef4d2b4b9`.
The full checkpoint, exact source archive, canonical plan, tokenizer, native head/pooling,
parameter/module dtypes and frozen/eval states agree with the approved contract. The
classification threshold remains **0.011848179623484612** from the received freeze.
The largest independent scalar-softmax difference across 35,274 predictions was
8.485e-8, below the predeclared 2e-7 rounding tolerance; every saved binary prediction
agrees with score >= threshold.

The Test-A allocation is 12287348 on NVIDIA A100 80GB PCIe, GPU UUID
`db3a87ff-6296-eb1d-24e5-8a104befaec6`. Its scientific execution characteristics match
the reviewed validation/profile evidence. The three process lifetimes are retained
only as execution provenance; they include initialization, checking and file I/O and
must not be reported as request latency.

The supplied archive SHA-256
`1c423f5fed3efc4eb0c0cc3c80d7170cac32974f2e62d181a311b1d770748bbc` matches. All 46
archived study members were byte-compared with the relocated files; required Test-A
members are present. Original freeze/review and development prerequisites resolve in
the combined retained tree. The frozen/evaluator source is the exact registered source
archive, not an unreviewed replacement.

Replaying the pinned evaluator reproduced all scientific fields, discrete outcomes and
paired intervals. Eleven floating-point values differed between original Python 3.13.5
and local Python 3.11.9, with maximum absolute difference **1.333e-15**. These are below
the declared 1e-12 replay tolerance. CSV and Markdown exports are byte-exact derivations
of the saved results. This replay verifies reproducibility; the separate independent
metric/uncertainty review remains the authority for formula correctness.

## Quality and resource interpretation

- FP16 matches FP32's aggregate confusion counts and macro-F1, but its predictions are
  **not identical**: 10 disagreements comprise five corrections and five introduced
  errors. The existing validation profiling measured close serial throughput and about
  53.2% of FP32's peak allocated memory. This supports a scoped observed tradeoff, not
  a universal equality or deployment-equivalence claim.
- INT8 has 238 disagreements, 106 corrections and 132 introduced errors relative to
  FP32. Accuracy changes by -0.221 percentage points and macro-F1 by +0.064 percentage
  points; both paired pointwise intervals include zero. Injection recall rises by about
  1.758 points while FPR rises by about 0.975 points. It is a sensitivity/false-alarm
  tradeoff, not an established overall quality improvement. Its validation profiling
  used about 37.6% of FP32's allocated peak and substantially lower serial throughput.
- Quality above is measured on **Test-A**. Latency, throughput and memory remain measured
  on **128 distinct validation inputs, six trials per treatment**. Do not call those
  Test-A timing measurements or combine the cohorts as if every quality row had an
  independently measured resource cost.
- FP32's Test-A macro-F1 is about 0.73266, below its validation-selected 0.86965. The
  native/identity checks found no implementation invalidation explaining that gap.
  Retain the first valid frozen result and investigate its errors as seen Test-A evidence;
  do not retune the threshold on it. Learned-gate development remains subsequent work,
  with final confirmation reserved for Test-B.

No blocking native, archive or reproducibility defect was found. This is an automated
evidence review, not a new human release decision.
