# Operator handoff for the registered Part 1 study

The execution snapshot is `5f393bd77c113d553bb356ec06a2d6d36ca7a048`.
The development evidence was published on main at `be4f004`. The branch tools run
from a separate checkout. The original Explorer snapshot verifies every file under
`code/`, including unexpected files. Keep that directory intact.

## Recheck the existing evidence on a laptop

Extract the two archives linked in the [review packet](README.md) under a single new
directory. Pass its `study` subdirectory to the verifier from the branch checkout:

```sh
python scripts/verify_part1_development.py --study-root /path/to/extracted/study
```

The command rederives the FP32 threshold from the saved validation predictions and
rebuilds the profiling summary from 18 trials. It checks that both workflows used
matching scientific execution conditions. It can run before human review.

## Release and launch

1. Record the actual decision and reference from Yash and Shreyas against the plan,
   validation workflow and profiling workflow digests in the review packet. Under
   D-014, the pinned freeze command requires that record. Preserve the original
   decision even if the held-out comparison later shows an unfavorable result.
2. On Explorer set `run_root=/scratch/chavan.yas/precision-aware-inference/part1-20261130-01`,
   `snapshot="$run_root/code"`, **`study_root="$run_root/study"`**, and
   `launcher="$snapshot/scripts/run_part1.sbatch"`. The retained plan and workflow
   trees are inside `study/`; scheduler logs for this run are in **`$run_root/logs/`**.
   Use the original environment, module and verified tokenizer/checkpoint paths in
   [USAGE](../../USAGE.md#full-part-1-study-validation-profiling-and-frozen-test-a).
3. From the snapshot, use its `study freeze` command and the reviewed hashes.
   After it validates the release, stage the registered text-free A membership as
   described in USAGE. Check it and the source against the D-008 hashes. The original
   official source contains both partitions; the loader selects A before tokenization.
4. Check the current queue, compatible hardware and available wall time. Submit
   the existing `test-a` worker from the snapshot with the verified freeze, absolute
   paths, a fresh study output, and stdout/stderr in `$run_root/logs/`. Keep all three
   treatments in the same allocation. Record the actual job ID and accounting.
5. Check each run's completion and exact 11,758-ID coverage, its common schedule,
   environment and threshold. Retain the original three runs, comparison,
   uncertainty and error outputs, logs and relative evidence references. Use the
   branch's offline analysis supplement for the reliability curves and reviewed
   validation-resource comparison. Record Test-A exposure and the P1-D/P1-E closeouts
   only after successful execution, independent verification and analysis.

## Runtime planning

At the observed validation rates, processing 11,758 requests per mode would take
approximately **6.2, 6.3 and 21.2 minutes** for FP32, FP16 and INT8 respectively.
The 33.6-minute sum covers measured serial request windows on the validation mix.
The Test-A job also runs environment/tests, prepares the full input population, loads
three models, flushes predictions to disk, verifies the release dependencies and
computes 2,000 bootstrap draws. Its length distribution and I/O time may differ.
Allow for these costs when deciding whether a one-hour `sharing` request is feasible.

The safer wall-time reservation is the approved two-hour `gpu` request on a matched
A100 80GB PCIe. At **23:17 ET on November 30**, Slurm's estimates were **00:09 ET on
December 1** for one hour on the previously used sharing node `d3233` and **00:07 ET on
December 2** for two hours on `gpu`. These were scheduling estimates. Check again
after review. Validation and profiling together used 18m57s of the 3.5 GPU-hour budget.
Preserve partial outputs on a timeout. Use a fresh destination for an authorized retry
and retain the original method, failure record and accumulated GPU time.
