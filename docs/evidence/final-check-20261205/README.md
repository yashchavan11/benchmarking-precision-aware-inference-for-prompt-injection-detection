# Final check before the merge, December 5, 2026

Evidence for V-070. Everything here is text-free. No GPU, model or dataset file was used,
and no result, threshold or frozen file was changed.

After that check the deck and the report were revised: slides 3 to 5 were rebuilt (the two
slides on the outlier path became part of slide 3), and one reference that the text never
cited was removed from the report. `deliverables/` holds the revised versions.
`claims_check.py` was adapted to the revised deck and rerun, last on December 6 after wording
corrections from a teammate's automated review, and `claims-output.txt` is that run. The
versions checked on December 5 are at commit `bf13cdb`.

| File | What it is |
|---|---|
| `verify_all.py`, `verify-output.txt` | Regenerates every result table that has a documented offline command, from the committed evidence, and compares it with the committed file. 44 checks, none failed. |
| `claims_check.py`, `claims-output.txt` | Recomputes 142 claims made in the slides and the report from the primary evidence files (CSV and JSON records, the raw profiler record, the archived cost record), including the geometry of the charts. None failed. With `--script` it also checks seven numbers in the speaker script. |
| `deliverables/` | The text that was checked: the slide sources of the nine-slide deck (`deck.json`, `deck.css`, `slides/`) and the text of the report as extracted from its four-page PDF export. The deck and the report themselves are in Yash's Claude account. The speaker script is a local preparation file and is not stored here. |

## Running the checks again

From the repository root, with NumPy installed:

```sh
python docs/evidence/final-check-20261205/verify_all.py outputs/final-check-work
python -I docs/evidence/final-check-20261205/claims_check.py . docs/evidence/final-check-20261205/deliverables docs/evidence/final-check-20261205/deliverables/report-text.txt
```

The work directory must be new. The first command takes a few minutes; `--skip-boot`
leaves out the independent bootstrap. The second command needs no work directory:
it reads committed files only.

## What the checks do not cover

They rebuild tables from stored records. They do not run the detector again, so they do
not re-measure any time or score. They are automated checks by the session that produced
the deliverables, not a review by a teammate.

## Portable replay maintenance, December 6

The verifier now names the full development cost runs explicitly; smoke-run folders
with the same basename cannot shadow them. It reports child-command diagnostics and
returns a nonzero status for failed checks, missing outputs or interrupted verification
errors. Use a new work directory for every attempt; failed output is preserved.

Numerical tolerance is explicitly limited to regenerated CPU/batched/learned-fit JSON,
four Part 1 summary CSVs, and the independent Test-B diagnostic's printed summary.
Floating-point values use relative and absolute tolerance 1e-12; JSON types, keys and
list shapes, integer counts, booleans, labels and other text remain exact. The two Part 1
quality CSVs are checked at their actual `quality/` output paths. Missing expected files
fail. Markdown tables, primary Test-B outputs and its independently recomputed bootstrap
remain exact after newline normalization. This accommodates arithmetic roundoff across
Python/NumPy/BLAS platforms, not changed scientific results. The **original** frozen gate
must still match its freeze hash exactly; the regenerated fit never replaces it.
Existing freeze records, results and historical verification logs are unchanged.
Regression checks: `python -m unittest tests.test_verify_all -v`.
