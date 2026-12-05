"""Final check: regenerate every result table that has a documented offline command, from the
committed evidence in a fresh clone, and compare with the committed files.

Usage, from the repository root: python docs/evidence/final-check-20261205/verify_all.py <new empty work dir> [--skip-boot]
--skip-boot leaves out the independent bootstrap, which takes a few minutes.
Reads only committed, text-free evidence. Runs no model and opens no raw dataset file.
"""
import hashlib
import json
import subprocess
import sys
import tarfile
from pathlib import Path

REPO = Path.cwd()
WORK = Path(sys.argv[1]).resolve()
SKIP_BOOT = "--skip-boot" in sys.argv
PY = sys.executable
WORK.mkdir(parents=True, exist_ok=False)
results = []


def norm(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n")


def run(label, args, isolated=False):
    cmd = [PY] + (["-I"] if isolated else []) + [str(a) for a in args]
    proc = subprocess.run(cmd, cwd=REPO, capture_output=True)
    out = proc.stdout + proc.stderr
    if proc.returncode != 0:
        results.append((label, "COMMAND FAILED (exit %d)" % proc.returncode, out.decode("utf-8", "replace")[-600:]))
    return proc.returncode, proc.stdout, proc.stderr


def extract(archive, name):
    target = WORK / name
    target.mkdir()
    with tarfile.open(REPO / archive) as tf:
        tf.extractall(target, filter="data")
    return target


def compare_dir(label, new_dir, committed_dir, only=None):
    new_dir, committed_dir = Path(new_dir), REPO / committed_dir
    if not new_dir.is_dir():
        results.append((label, "NO OUTPUT DIRECTORY", str(new_dir)))
        return
    for path in sorted(p for p in new_dir.rglob("*") if p.is_file()):
        rel = path.relative_to(new_dir)
        if only and rel.name not in only:
            continue
        ref = committed_dir / (rel.name if only else rel)
        if not ref.is_file():
            results.append((f"{label}: {rel}", "no committed counterpart", ""))
            continue
        a, b = norm(path.read_bytes()), norm(ref.read_bytes())
        if a == b:
            results.append((f"{label}: {rel}", "IDENTICAL", ""))
        else:
            la, lb = a.splitlines(), b.splitlines()
            diff = next((i for i, (x, y) in enumerate(zip(la, lb)) if x != y), min(len(la), len(lb)))
            n = sum(1 for x, y in zip(la, lb) if x != y) + abs(len(la) - len(lb))
            detail = "first at line %d: new %r | committed %r" % (
                diff + 1, la[diff][:110] if diff < len(la) else b"", lb[diff][:110] if diff < len(lb) else b"")
            results.append((f"{label}: {rel}", "DIFFERS in %d of %d lines" % (n, max(len(la), len(lb))), detail))


def compare_stdout(label, stdout, committed):
    a = [l.rstrip() for l in norm(stdout).decode("utf-8", "replace").splitlines()]
    b = [l.rstrip() for l in norm((REPO / committed).read_bytes()).decode("utf-8", "replace").splitlines()]
    while a and not a[-1]:
        a.pop()
    while b and not b[-1]:
        b.pop()
    # A committed output may end with the "exit N" line that was appended when it was captured.
    if b and b[-1].startswith("exit ") and b[-1][5:].isdigit() and len(b) == len(a) + 1:
        b.pop()
    if a == b:
        results.append((label, "IDENTICAL to committed output", ""))
    else:
        bad = [(i + 1, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y]
        detail = "; ".join("line %d: new %r | committed %r" % (i, x[:90], y[:90]) for i, x, y in bad[:3])
        results.append((label, "DIFFERS in %d lines (new %d, committed %d lines)" % (len(bad) + abs(len(a) - len(b)), len(a), len(b)), detail))


# ---------------------------------------------------------------- A. Test-B release (RES-021)
REL = "docs/evidence/part2-freeze-20261204/release-01"
receipt = json.loads((REPO / REL / "receipt.json").read_bytes())
digest = hashlib.sha256((REPO / REL / "release-01.tgz").read_bytes()).hexdigest()
results.append(("A. Test-B archive SHA-256 against the receipt", "MATCH" if digest == receipt["archive"]["sha256"] else "MISMATCH", digest[:16]))
rel = extract(REL + "/release-01.tgz", "release") / "release-01"
listed = [l.split(None, 1) for l in (REPO / REL / "release-01.sha256").read_text(encoding="utf-8").splitlines() if l.strip()]
bad = 0
for sha, name in listed:
    name = name.strip().lstrip("*")
    cand = [rel / name, rel.parent / name, rel / name.split("/", 1)[-1]]
    f = next((c for c in cand if c.is_file()), None)
    if f is None or hashlib.sha256(f.read_bytes()).hexdigest() != sha:
        bad += 1
results.append(("A. archive members against the checksum list", "%d of %d match" % (len(listed) - bad, len(listed)), ""))
freeze = "docs/evidence/part2-freeze-20261204/freeze-02.json"
singles = [rel / n for n in ("single-fp16", "single-fp32-tf32", "single-int8", "single-fp32")]
run("A. frozen analysis", ["scripts/analyze_test_b.py", "--freeze", freeze, "--cascade", rel / "cascade-strict-fp32",
                           "--cascade-tf32", rel / "cascade-fp32-tf32", "--single", *singles, "--role", "test_b",
                           "--output", WORK / "regen-analysis"])
compare_dir("A. frozen analysis", WORK / "regen-analysis", REL + "/analysis")
run("A. cost summary", ["scripts/summarize_cascade_cost.py", "--cascade", rel / "cascade-strict-fp32", "--single", *singles,
                        "--output", WORK / "regen-cost"])
compare_dir("A. cost summary", WORK / "regen-cost", REL + "/cost")
run("A. cost summary (TF32 cascade)", ["scripts/summarize_cascade_cost.py", "--cascade", rel / "cascade-fp32-tf32", "--single", *singles,
                                       "--output", WORK / "regen-cost-tf32"])
compare_dir("A. cost summary (TF32 cascade)", WORK / "regen-cost-tf32", REL + "/cost-tf32")
rc = REL + "/recomputation/"
code, out, err = run("A. independent recomputation", [rc + "recompute_testb.py", rel, REPO, REPO / REL / "analysis", REPO / REL / "cost"], isolated=True)
compare_stdout("A. independent recomputation (recompute_testb.py)", out, rc + "recompute-output.txt")
code, out, err = run("A. written-table check", [rc + "md_check_testb.py", rel, REPO, REPO / REL / "analysis", REPO / REL / "cost"], isolated=True)
compare_stdout("A. written-table check (md_check_testb.py)", out, rc + "md-check-output.txt")
code, out, err = run("A. extras", [rc + "release_extras.py", rel, "test_b"], isolated=True)
compare_stdout("A. per-trial extras (release_extras.py)", out, rc + "extras-output.txt")
code, out, err = run("A. extra metrics", [rc + "extra_metrics.py", rel, REPO], isolated=True)
compare_stdout("A. confusion counts and precision (extra_metrics.py)", out, rc + "extra-metrics-output.txt")
if not SKIP_BOOT:
    code, out, err = run("A. bootstrap", [rc + "boot_all_testb.py", rel, REPO, REPO / REL / "analysis"], isolated=True)
    compare_stdout("A. independent bootstrap, all intervals (boot_all_testb.py)", out, rc + "boot-output.txt")

# ---------------------------------------------------------------- B. Part 2 development (RES-010 to RES-020)
E = "docs/evidence/part2-20261203/"
run("B. latency summary 01", ["scripts/summarize_latency_diagnostic.py", "--input", E + "latency/run-01", "--output", WORK / "lat1"])
compare_dir("B. RES-010/011 latency summary, run 01", WORK / "lat1", E + "latency/summary-01")
run("B. latency summary 02", ["scripts/summarize_latency_diagnostic.py", "--input", E + "latency/run-02", "--output", WORK / "lat2"])
compare_dir("B. latency summary, run 02", WORK / "lat2", E + "latency/summary-02")
run("B. mechanism", ["scripts/summarize_int8_mechanism.py", "--input", E + "latency/mechanism-01", "--output", WORK / "mech"])
compare_dir("B. RES-010/015 INT8 mechanism summary", WORK / "mech", E + "latency/mechanism-summary-01")
run("B. operating point", ["scripts/analyze_operating_point.py", "--output", WORK / "op"])
compare_dir("B. RES-012 operating point", WORK / "op", E + "operating-point")
run("B. cpu probe", ["scripts/summarize_cpu_probe.py", "--input", E + "cpu-probe/probe.json", "--output", WORK / "cpu"])
compare_dir("B. RES-014 CPU probe", WORK / "cpu", E + "cpu-probe")
dev = extract(E + "development/development-scores.tgz", "dev") / "full-01"
bat = extract(E + "batched/batched-scores-full-01.tgz", "bat") / "full-01"
run("B. headroom", ["scripts/analyze_development_headroom.py", "--input", dev, "--output", WORK / "head"])
compare_dir("B. RES-013 development headroom", WORK / "head", E + "development/headroom")
run("B. signal", ["scripts/analyze_benefit_signal.py", "--input", dev, "--output", WORK / "sig", "--low", "int8", "--high", "fp32"])
compare_dir("B. RES-013 benefit signal", WORK / "sig", E + "development/signal-int8-fp32")
run("B. batched", ["scripts/analyze_batched_scores.py", "--batched", bat, "--batch-one", dev, "--output", WORK / "batan"])
compare_dir("B. RES-018 batched scores", WORK / "batan", E + "batched/analysis")
run("B. gate", ["scripts/study_gate.py", "--batched", bat, "--low", "t0-pad1024-s0", "--output", WORK / "gate"])
compare_dir("B. RES-019 gate study and the fitted gate", WORK / "gate", E + "batched/gate-study-t0")
gate_new = WORK / "gate" / "gate.json"
if gate_new.is_file():
    fz = json.loads((REPO / freeze).read_bytes())
    want = json.dumps(fz)
    sha = hashlib.sha256(norm(gate_new.read_bytes())).hexdigest()
    results.append(("B. regenerated gate.json SHA-256 is the one the freeze names", "YES" if sha in want else "NO", sha[:16]))
c1 = extract(E + "cost/cascade-cost-01.tgz", "cost01")
c2 = extract(E + "cost/cascade-cost-02.tgz", "cost02")


def find(root, name):
    hits = [p for p in root.rglob(name) if p.is_dir()]
    return hits[0] if hits else root / name


run("B. dev cost", ["scripts/summarize_cascade_cost.py", "--cascade", find(c2, "cascade-gate-16384"), "--single",
                    find(c1, "fp16-16384"), find(c1, "fp32-tf32-16384"), find(c2, "int8-16384"), find(c2, "fp32-16384"),
                    "--output", WORK / "costdev"])
# The committed development summary was written by an earlier version of the script, which printed fewer
# columns and no own-process rows. Compare every cell the two tables share.


def md_tables(path):
    out, section, header = {}, None, None
    for line in Path(path).read_text(encoding="utf-8").replace(chr(13) + chr(10), chr(10)).splitlines():
        if line.startswith("## "):
            section, header = line[3:].strip(), None
        elif line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if header is None:
                header = cells
            elif not set(cells[0]) <= set("-: "):
                out[(section, cells[0])] = dict(zip(header, cells))
    return out


new_t = md_tables(WORK / "costdev" / "cascade_cost.md")
old_t = md_tables(REPO / (E + "cost/summary-learned-gate-strict-fp32/cascade_cost.md"))
alias = {"Always-strict FP32": "Always-strict FP32 (in the cascade process)", "Always-FP32 with TF32 enabled": "Always-FP32 with TF32 enabled (own process)",
         "Always-FP16": "Always-FP16 (own process)", "Always-INT8, outlier threshold 0": "Always-INT8, outlier threshold 0 (in the cascade process)"}
cells = differ = 0
for (sec, pol), row in old_t.items():
    got = new_t.get((sec, alias.get(pol, pol)), {})
    for col, val in row.items():
        if col != "Policy":
            cells += 1
            differ += got.get(col) != val
results.append(("B. RES-020 development cost summary: cells shared with the committed table", "IDENTICAL" if cells and not differ else "DIFFERS", "%d cells compared, %d differ; the current script adds columns and rows, so the files are not byte-identical" % (cells, differ)))

# ---------------------------------------------------------------- C. Part 1 (RES-007 to RES-009)
run("C. stage Part 1 evidence", ["scripts/stage_part1_evidence.py", "--bundle", "test-a", "--output", WORK / "part1"])
comparison = WORK / "part1" / "evidence" / "study" / "test-a" / "comparison" / "comparison.json"
run("C. Part 1 analysis pack", ["scripts/part1_analysis_pack.py", "--comparison", comparison, "--output", WORK / "part1" / "report", "--no-plots"])
compare_dir("C. RES-009 Test-A analysis pack", WORK / "part1" / "report", "docs/evidence/part1-20261201",
            only={"quality.csv", "paired.csv", "paired_intervals.csv", "reliability_bins.csv", "truncation_groups.csv", "validation_resources.csv"})
code, out, err = run("C. verify Part 1 development packet", ["scripts/verify_part1_development.py", "--study-root", WORK / "part1" / "evidence" / "study"])
results.append(("C. RES-007/008 development packet (verify_part1_development.py)", "exit %d" % code, (out + err).decode("utf-8", "replace").strip().splitlines()[-1][:160] if (out + err).strip() else ""))
code, out, err = run("C. resource receipt recheck", ["docs/evidence/part1-resource-recheck-20261201.py"], isolated=True)
results.append(("C. RES-008 resource receipt recheck", "exit %d" % code, (out + err).decode("utf-8", "replace").strip().splitlines()[-1][:160] if (out + err).strip() else ""))

width = max(len(r[0]) for r in results)
clean = ("IDENTICAL", "MATCH", "YES", "exit 0")
not_clean = []
for label, verdict, detail in results:
    print("%-*s  %s%s" % (width, label, verdict, (chr(10) + " " * 6 + detail) if detail else ""))
    good = verdict.startswith(clean) or (verdict.endswith("match") and verdict.split()[0] == verdict.split()[2])
    if not good:
        not_clean.append(label)
print(chr(10) + "checks: %d, not clean: %d" % (len(results), len(not_clean)))
for label in not_clean:
    print("  not clean:", label)
