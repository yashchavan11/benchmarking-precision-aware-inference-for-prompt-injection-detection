"""Class-stratified paired cluster bootstrap over exact-text groups.

Draw each class's original number of groups with replacement, retaining all rows
inside every sampled group. Resample the same groups for every treatment. Rates
remain row-weighted; variable group sizes can change replicate row denominators.
"""
import math
import random

from .artifacts import require
from .evaluation import binary, probability, ratio

METRICS = ('accuracy', 'macro_f1', 'injection_recall', 'fpr')
DEFAULTS = dict(method='class_stratified_paired_exact_text_cluster_percentile',
                replicates=2000, seed=20261128, confidence=.95)


def percentile(values, p):
    ordered = sorted(values)
    position = (len(ordered) - 1) * p
    lo, hi = math.floor(position), math.ceil(position)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (position - lo)


def from_counts(counts):
    tn, fp, fn, tp = counts
    return dict(accuracy=(tn + tp) / sum(counts),
                macro_f1=(ratio(2 * tp, 2 * tp + fp + fn) + ratio(2 * tn, 2 * tn + fp + fn)) / 2,
                injection_recall=tp / (tp + fn), fpr=fp / (tn + fp))


def paired_intervals(examples, predictions, threshold, replicates=2000, seed=20261128, confidence=.95):
    require(type(replicates) is int and replicates >= 2, 'At least two bootstrap replicates required')
    require(type(seed) is int, 'Bootstrap seed must be an integer')
    require(type(confidence) in (int, float) and 0 < confidence < 1, 'Confidence must be between zero and one')
    probability(threshold)
    require(examples and set(predictions) == {'fp32', 'fp16', 'int8'}, 'Three treatments required')
    require(all(set(scores) == set(examples) for scores in predictions.values()), 'Paired ID coverage mismatch')
    groups = {}
    for key in sorted(examples):
        row = examples[key]
        label = binary(row['label'])
        group = row.get('raw_text_sha256')
        require(isinstance(group, str) and len(group) == 64 and all(c in '0123456789abcdef' for c in group),
                'Exact-text SHA-256 groups are required; do not assume row independence')
        if group not in groups:
            groups[group] = (label, {p: [0, 0, 0, 0] for p in predictions})
        require(groups[group][0] == label, 'Conflicting labels in exact-text group')
        for precision, scores in predictions.items():
            pred = int(probability(scores[key]) >= threshold)
            groups[group][1][precision][2 * label + pred] += 1
    strata = [[groups[g][1] for g in sorted(groups) if groups[g][0] == label] for label in (0, 1)]
    require(all(len(s) >= 2 for s in strata), 'Need at least two independent groups per class')
    rng = random.Random(seed)
    def aggregate(selected):
        return {p: from_counts([sum(g[p][i] for g in selected) for i in range(4)]) for p in predictions}
    point = aggregate([g[1] for g in groups.values()])
    draws = {p: {m: [] for m in METRICS} for p in ('fp16', 'int8')}
    for _ in range(replicates):
        selected = [rng.choice(stratum) for stratum in strata for _ in stratum]
        sampled = aggregate(selected)
        for p in draws:
            for metric in METRICS:
                draws[p][metric].append(100 * (sampled[p][metric] - sampled['fp32'][metric]))
    alpha = (1 - confidence) / 2
    result = {}
    for p in draws:
        result[p] = {m: dict(estimate_pp=100 * (point[p][m] - point['fp32'][m]),
                            lower_pp=percentile(values, alpha), upper_pp=percentile(values, 1 - alpha),
                            valid_replicates=len(values)) for m, values in draws[p].items()}
    return dict(method=DEFAULTS['method'], replicates=replicates, seed=seed, confidence=confidence,
                direction='candidate minus fp32; all differences in percentage points',
                groups_per_class=[len(s) for s in strata], rows=len(examples), paired_vs_fp32=result,
                limitations=['Exact groups do not account for undetected template or near-duplicate dependence.',
                             'Pointwise percentile intervals are not simultaneous or multiplicity-adjusted.',
                             'Intervals condition on the frozen threshold and observed class strata.'])
