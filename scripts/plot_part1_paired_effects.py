"""Plot checked Part 1 paired effects from a complete analysis pack, without inference.

Real input must be a complete Test-A output from part1_analysis_pack.py. The explicit
--synthetic-self-check flag accepts only a marked, invented display fixture. No
comparison, raw-data, model, or Test-B reference outside the supplied pack is opened.
"""

import argparse
import csv
import io
import json
import math
import os
from pathlib import Path
import platform
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from precision_benchmark import input_data
from precision_benchmark.pilot_inference import file_hash, write_json
from precision_benchmark.uncertainty import DEFAULTS
from scripts.part1_analysis_pack import interval_rows

MODES = ("fp32", "fp16", "int8")
CANDIDATES = ("fp16", "int8")
METRICS = ("macro_f1", "accuracy", "injection_recall", "fpr")
LABELS = {"macro_f1": "Macro-F1 (primary)", "accuracy": "Accuracy",
          "injection_recall": "Injection recall", "fpr": "False-positive rate (FPR)"}
DIRECTION = "candidate minus fp32; all differences in percentage points"
CSV_FIELDS = ("precision", "metric", "estimate_pp", "lower_pp", "upper_pp", "valid_replicates")
READ_FILES = {"pack.json", "provenance.json", "quality/results.json", "paired_intervals.csv"}


class FigureError(ValueError):
    """Fixed diagnostic text; never include untrusted input values."""


def require(condition, message):
    if not condition:
        raise FigureError(message)


def finite(value, minimum, maximum, nullable=False):
    return ((nullable and value is None) or
            (type(value) in (float, int) and math.isfinite(value) and minimum <= value <= maximum))


def checked_path(root, name):
    require(isinstance(name, str) and "\\" not in name and ":" not in name,
            "Pack references must be relative portable paths")
    relative = Path(name)
    require(not relative.is_absolute() and ".." not in relative.parts,
            "Pack reference escapes its directory")
    path = root / name
    require(path.resolve() == path and path.is_file(), "Required in-pack file is missing or redirects through a link")
    return path


def same_number(actual, expected):
    if actual is None or expected is None:
        return actual is expected
    return math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-12)


def verify_inventory(root, hashes):
    require(isinstance(hashes, dict) and READ_FILES <= hashes.keys(), "Completion inventory lacks the chart's inputs")
    for name, sha in hashes.items():
        require(input_data.valid_sha(sha) and file_hash(checked_path(root, name)) == sha,
                "Analysis-pack artifact hash mismatch")


def read_pack(directory, synthetic_self_check=False):
    root = Path(directory).resolve()
    complete_raw = checked_path(root, "complete.json").read_bytes()
    complete = input_data.parsed(complete_raw)
    role = "synthetic" if synthetic_self_check else "test_a"
    # Role/status checks precede every other file read; Test-B is always rejected.
    require(complete.get("data_role") == role, "Only Test-A is accepted; synthetic checks require the explicit flag and marker")
    require(type(complete.get("schema_version")) is int and complete["schema_version"] == 1
            and complete.get("status") == "complete" and complete.get("model_execution") is False,
            "Analysis pack is not marked complete under the expected schema")
    hashes = complete.get("artifact_sha256")
    verify_inventory(root, hashes)
    state, provenance, result = (input_data.parsed((root / name).read_bytes()) for name in
                                  ("pack.json", "provenance.json", "quality/results.json"))
    require(state.get("status") == "complete" and state.get("stage") == "complete"
            and state.get("data_role") == role and state.get("model_execution") is False,
            "Pack state disagrees with its completion marker")
    require(provenance.get("data_role") == role
            and provenance.get("model_execution") is False and result.get("data_role") == role,
            "Provenance or quality population differs from the completed pack")
    if role == "test_a":
        require(provenance.get("primary_endpoint") == "macro_f1", "The frozen primary endpoint must be macro-F1")
    require(finite(result.get("threshold"), 0, 1), "Quality threshold is not a fraction")
    quality = result.get("quality")
    require(isinstance(quality, dict) and set(quality) == set(MODES), "All three quality treatments are required")
    rows = quality["fp32"].get("n")
    require(type(rows) is int and rows > 0, "Quality row count must be a positive integer")
    for mode in MODES:
        row = quality[mode]
        require(row.get("n") == rows, "Treatment row counts differ")
        require(all(metric in row and finite(row[metric], 0, 1, nullable=True) for metric in METRICS),
                "Quality values must be fractions in [0,1] or explicit nulls")
    uncertainty = result.get("uncertainty")
    require(isinstance(uncertainty, dict) and uncertainty.get("direction") == DIRECTION
            and type(uncertainty.get("confidence")) in (int, float) and uncertainty["confidence"] == .95,
            "Expected candidate-minus-FP32 percentage-point direction and 95% confidence")
    require((synthetic_self_check or uncertainty.get("method") == DEFAULTS["method"])
            and type(uncertainty.get("replicates")) is int and uncertainty["replicates"] >= 2
            and uncertainty.get("rows") == rows, "Paired interval method, draws or coverage is invalid")
    contrasts = uncertainty.get("paired_vs_fp32")
    require(isinstance(contrasts, dict) and set(contrasts) == set(CANDIDATES), "Both FP16/INT8 paired contrasts are required")
    for mode in CANDIDATES:
        require(isinstance(contrasts[mode], dict) and set(contrasts[mode]) == set(METRICS),
                "Paired contrasts must contain exactly the four selected metrics")
    plotted = interval_rows(result)
    for interval in plotted:
        mode, metric = interval["precision"], interval["metric"]
        estimate, low, high = (interval[key] for key in ("estimate_pp", "lower_pp", "upper_pp"))
        require(all(finite(value, -100, 100, nullable=True) for value in (estimate, low, high)),
                "Effects and interval bounds must be finite percentage-point differences or null")
        require((low is None) == (high is None) and (low is None or low <= high)
                and (estimate is not None or low is None), "Confidence bounds are incomplete or inconsistent")
        valid = interval["valid_replicates"]
        require(type(valid) is int and 0 <= valid <= uncertainty["replicates"]
                and (low is None or valid >= 2), "Invalid per-contrast valid-replicate count")
        candidate, reference = quality[mode][metric], quality["fp32"][metric]
        expected = None if candidate is None or reference is None else 100 * (candidate - reference)
        require(same_number(estimate, expected), "Paired point estimate disagrees with quality fractions or direction")
        interval.update(candidate_fraction=candidate, reference_fraction=reference,
                        preferred_direction="lower" if metric == "fpr" else "higher")
    reader = csv.DictReader(io.StringIO((root / "paired_intervals.csv").read_text(encoding="utf-8")))
    require(tuple(reader.fieldnames or []) == CSV_FIELDS, "Paired interval CSV schema differs")
    csv_rows = {}
    for row in reader:
        key = row.get("precision"), row.get("metric")
        require(key not in csv_rows and set(row) == set(CSV_FIELDS), "Duplicate/malformed paired CSV row")
        require(row["valid_replicates"].isascii() and row["valid_replicates"].isdecimal(), "Invalid CSV replicate count")
        csv_rows[key] = {name: None if row[name] == "" else float(row[name]) for name in CSV_FIELDS[2:5]}
        csv_rows[key]["valid_replicates"] = int(row["valid_replicates"])
    require(set(csv_rows) == {(mode, metric) for mode in CANDIDATES for metric in METRICS}, "Paired CSV coverage differs")
    for row in plotted:
        item = csv_rows[row["precision"], row["metric"]]
        require(all(same_number(item[key], row[key]) for key in CSV_FIELDS[2:5])
                and item["valid_replicates"] == row["valid_replicates"], "Paired CSV and JSON disagree")
    return {"schema_version": 1, "data_role": role, "synthetic_self_check": role == "synthetic",
            "population_id": result["population_id"], "rows": rows, "threshold": result["threshold"],
            "primary_endpoint": "macro_f1" if role == "test_a" else "illustrative display order only",
            "direction": DIRECTION, "confidence": .95, "method": uncertainty["method"],
            "replicates": uncertainty["replicates"], "seed": uncertainty["seed"],
            "groups_per_class": uncertainty.get("groups_per_class"), "plotted": plotted,
            "source": {"complete_json_sha256": input_data.digest(complete_raw), "artifact_sha256": hashes,
                       "quality_input_sha256": provenance["quality_input_sha256"],
                       "comparison_sha256": provenance["comparison"]["sha256"],
                       "analysis_sources": provenance["analysis_sources"],
                       "canonical_analysis_sources": provenance["canonical_analysis_sources_before"],
                       "pack_postprocessor_sha256": provenance["postprocessor_sha256"]},
            "limits": ["Figure reads checked aggregate pack files only; it does not repeat native execution or release validation.",
                       "Pointwise percentile intervals are not simultaneous or multiplicity-adjusted.",
                       "Intervals condition on the frozen threshold and observed class strata.",
                       "Exact groups do not account for undetected near-duplicate or template dependence.",
                       "FPR improves when the candidate-minus-FP32 difference is negative; the other metrics improve when positive.",
                       "Nulls remain unavailable; tiny effects retain their sign and full values in this data file."]}


def format_pp(value):
    if value is None:
        return "N/A"
    if value == 0:
        return "0"
    return f"{value:+.3g}".replace("-", "−")


def draw(data, output, plot_packages=None):
    if plot_packages is not None:
        require(Path(plot_packages).is_dir(), "Plot package directory is unavailable")
        sys.path.insert(0, str(Path(plot_packages).resolve()))
    import matplotlib
    matplotlib.use("Agg", force=True)
    from matplotlib import pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.ticker import MaxNLocator
    colors = {"fp16": "#0072B2", "int8": "#D55E00"}
    markers = {"fp16": "o", "int8": "D"}
    offsets = {"fp16": .13, "int8": -.13}
    magnitudes = [abs(row[key]) for row in data["plotted"] for key in ("estimate_pp", "lower_pp", "upper_pp")
                  if row[key] is not None]
    radius = max(magnitudes, default=0) or .5
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 10.5, "svg.fonttype": "none",
                         "svg.hashsalt": "part1-paired-effects-v1", "axes.unicode_minus": True}):
        fig = plt.figure(figsize=(12, 5.7), facecolor="white")
        ax = fig.add_axes([.265, .265, .365, .50])
        values = fig.add_axes([.69, .265, .30, .50], sharey=ax)
        ax.set_ylim(-.5, 3.5)
        ax.set_xlim(-1.18 * radius, 1.18 * radius)
        ax.axhspan(2.55, 3.45, color="#F0F4F8", zorder=0)
        ax.axvline(0, color="#283746", linewidth=1.1, zorder=1)
        ax.grid(axis="x", color="#D8DEE4", linewidth=.65, zorder=0)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=5, symmetric=True))
        ax.set_xlabel("Difference from FP32 (percentage points)", labelpad=12)
        ax.set_yticks([3, 2, 1, 0])
        labels = [LABELS[metric] + "\n" + ("Lower is better" if metric == "fpr" else "Higher is better") for metric in METRICS]
        if data["synthetic_self_check"]:
            labels[0] = "Macro-F1 (illustrative)\nHigher is better"
        ax.set_yticklabels(labels, fontsize=10.4)
        ax.get_yticklabels()[0].set_fontweight("bold")
        ax.tick_params(axis="y", length=0, pad=13)
        ax.tick_params(axis="x", length=0, labelsize=9.7, colors="#344352")
        for spine in ax.spines.values():
            spine.set_visible(False)
        values.set_axis_off()
        for row in data["plotted"]:
            mode = row["precision"]
            y = 3 - METRICS.index(row["metric"]) + offsets[mode]
            point, low, high = (row[key] for key in ("estimate_pp", "lower_pp", "upper_pp"))
            # Draw endpoints independently of the estimate: percentile intervals need not contain it.
            if low is not None:
                ax.hlines(y, low, high, color=colors[mode], linewidth=2.0, zorder=3)
                ax.vlines([low, high], y-.045, y+.045, color=colors[mode], linewidth=1.2, zorder=3)
            if point is not None:
                ax.scatter([point], [y], s=40, marker=markers[mode], color=colors[mode], edgecolor="white", linewidth=.7, zorder=4)
                label = (f"{format_pp(point)}  [{format_pp(low)}, {format_pp(high)}]" if low is not None
                         else f"{format_pp(point)}  [CI unavailable]")
            else:
                label = "Not estimable"
            values.text(0, y, label, transform=values.get_yaxis_transform(), va="center", fontsize=10.2,
                        color=colors[mode], fontstyle="italic" if point is None else "normal")
        synthetic = data["synthetic_self_check"]
        title = "SYNTHETIC SELF-CHECK — NOT MODEL RESULTS" if synthetic else "Frozen Test-A: precision effects"
        fig.text(.055, .952, title, fontsize=17, fontweight="bold", color="#172B3A", va="top")
        fig.text(.055, .888, "Candidate − FP32 · percentage points · 95% paired pointwise intervals", fontsize=11.4, color="#415364")
        handles = [Line2D([0], [0], color=colors[p], marker=markers[p], linewidth=2, markersize=6, label=p.upper()) for p in CANDIDATES]
        fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(.257, .845), ncol=2,
                   frameon=False, columnspacing=2, handlelength=2)
        fig.text(.69, .80, "Effect [95% CI] (pp)", fontsize=10.2, fontweight="bold", color="#415364")
        if synthetic:
            line_one = "All fractions and intervals are invented display checks; no model or uncertainty analysis was run."
            line_two = "Tiny negative and undefined values exercise plotting behavior. No scientific conclusion follows."
        else:
            line_one = (f"PromptShield Test-A subset · n={data['rows']:,} · threshold fixed on FP32 validation ({data['threshold']:.7g})")
            line_two = (f"Paired exact-text-group bootstrap · {data['replicates']:,} requested draws · pointwise, not multiplicity-adjusted")
        fig.text(.055, .125, line_one, fontsize=9.5, color="#415364")
        fig.text(.055, .078, line_two, fontsize=9.5, color="#415364")
        fig.text(.055, .035, "Zero means no difference. Full numeric values, valid-draw counts and source hashes accompany the figure.",
                 fontsize=9.1, color="#596977")
        try:
            fig.canvas.draw()
            fig.savefig(output / "paired-effects.png", dpi=300, facecolor="white")
            fig.savefig(output / "paired-effects.svg", facecolor="white", metadata={"Date": None})
            svg = output / "paired-effects.svg"
            lines = svg.read_text(encoding="utf-8").splitlines()
            svg.write_text("".join(line.rstrip() + "\n" for line in lines), encoding="utf-8", newline="\n")
        finally:
            plt.close(fig)
    return {"matplotlib": matplotlib.__version__, "figure_inches": [12, 5.7], "png_dpi": 300,
            "markers": markers, "colors": colors, "numeric_annotation": "Three significant digits; full precision retained in JSON",
            "x_limits_pp": [-1.18 * radius, 1.18 * radius]}


def build(pack, output, plot_packages=None, synthetic_self_check=False):
    output = Path(output)
    require(not output.exists(), "Output directory must be new; preserve earlier figures")
    data = read_pack(pack, synthetic_self_check)
    script_before = file_hash(__file__)
    output.mkdir(parents=True, exist_ok=False)
    state = {"schema_version": 1, "status": "incomplete", "stage": "render", "data_role": data["data_role"],
             "synthetic_self_check": synthetic_self_check, "model_execution": False}
    write_json(output / "figure.json", state)
    try:
        with tempfile.TemporaryDirectory(prefix="plot-cache-", dir=output) as cache:
            old_cache = os.environ.get("MPLCONFIGDIR")
            os.environ["MPLCONFIGDIR"] = cache
            try:
                data["plotting"] = draw(data, output, plot_packages)
            finally:
                if old_cache is None:
                    os.environ.pop("MPLCONFIGDIR", None)
                else:
                    os.environ["MPLCONFIGDIR"] = old_cache
        verify_inventory(Path(pack).resolve(), data["source"]["artifact_sha256"])
        require(file_hash(Path(pack) / "complete.json") == data["source"]["complete_json_sha256"]
                and file_hash(__file__) == script_before, "Inputs or generator changed during rendering")
        data["generator"] = {"path": "scripts/plot_part1_paired_effects.py", "sha256": script_before,
                             "lf_sha256": input_data.digest(Path(__file__).read_bytes().replace(b"\r\n", b"\n")),
                             "python": platform.python_version(), "model_execution": False}
        write_json(output / "paired-effects-inputs.json", data)
        state.update(status="complete", stage="complete")
        write_json(output / "figure.json", state)
        complete = {**state, "artifact_sha256": {name: file_hash(output / name) for name in
                    ("paired-effects.png", "paired-effects.svg", "paired-effects-inputs.json", "figure.json")}}
        write_json(output / "complete.json", complete)
        return complete
    except Exception as error:
        state.update(status="incomplete", error_type=type(error).__name__)
        if type(error) is FigureError:
            state["failure_reason"] = str(error)
        write_json(output / "figure.json", state)
        raise FigureError("Paired-effects figure incomplete; preserve output and inspect figure.json") from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--plot-packages", type=Path)
    parser.add_argument("--synthetic-self-check", action="store_true",
                        help="Accept only explicitly marked invented display data; never relabel real results")
    args = parser.parse_args(argv)
    try:
        result = build(args.pack, args.output, args.plot_packages, args.synthetic_self_check)
    except (OSError, ValueError, ImportError, KeyError, TypeError, AttributeError, OverflowError):
        print("Paired-effects figure did not complete; check the verified pack and preserve any partial output.", file=sys.stderr)
        return 2
    print(json.dumps({"status": result["status"], "data_role": result["data_role"], "model_execution": False}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
