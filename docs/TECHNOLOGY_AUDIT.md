# Technology rubric audit

The project has two execution paths. From a checkout with the [CPU prerequisites](USAGE.md#cpu-prerequisites-and-outputs),
`python3 reproduce.py` installs its own dependencies and reproduces the published analyses
from retained predictions and timings. It runs unattended and returns a failing exit
status if any required stage fails. A separate [Slurm command](USAGE.md#one-command-gpu-inference-and-reporting-rehearsal)
runs fresh inference and reporting on eligible validation data after GPU provisioning.

| Criterion | Gap found | Change and how to check it |
|---|---|---|
| One-command execution | The quickstart required separate setup, archive extraction and analysis commands. | [reproduce.py](../reproduce.py) runs setup through claim verification in order. Check the mode and final status in `receipt.json`. The [GPU wrapper](../scripts/rehearse_pipeline.sbatch) chains six measurements, quality analysis and both cost summaries within one allocation. |
| Separation of concerns | Scientific modules already had distinct responsibilities. The operator coordinated them manually. | Orchestration now calls the existing modules through their public commands. [Architecture](ARCHITECTURE.md#reproduction-orchestration) describes the boundaries. The existing evaluation and inference implementations remain in place. |
| Error handling and validation | A failed report claim could still produce a successful process exit. Optional test skips could go unnoticed. | The [claim checker](evidence/final-check-20261205/claims_check.py) fails on discrepancies. The [strict test runner](../scripts/run_tests.py) rejects skips and empty suites. The main runner refuses reused output directories, records stage logs and checks protected files before and after execution. |
| Isolation and dependencies | The former quickstart installed unpinned NumPy in the caller's environment. A plotting test depended on a local folder. | Each run creates a fresh virtual environment with [pinned CPU requirements](../requirements-reproduce.txt), checks package compatibility and records installed versions. The plotting test uses the installed Matplotlib. The [CUDA requirements](../requirements-inference.txt) remain separate. |
| Reproducible configuration | The frozen configuration existed, but the quickstart did not demonstrate its integrity checks. | The runner invokes the existing freeze validator against the [release pin](../scripts/release_pin.json) and [freeze record](evidence/part2-freeze-20261204/freeze-02.json). The verifier compares the saved results, regenerated fit, intervals and costs using the [existing comparison rules](evidence/final-check-20261205/README.md#portable-replay-maintenance-december-6). |
| Tests and smoke coverage | Setup, failures across commands and the combined workflow lacked one automated check. | [CPU tests](../tests/test_reproduce.py) exercise failed commands, altered claims, output preservation, skips, integrity changes and synthetic report hashes. [GPU wrapper tests](../tests/test_rehearse_pipeline.py) exercise order and failure propagation with stubs. [CI](../.github/workflows/reproduce.yml) runs the full CPU command. |
| Reproduction instructions | The quickstart demonstrated a synthetic evaluator and a partial replay. | The [README](../README.md#reproduce-the-results-with-one-command) now leads with the full command. [Usage](USAGE.md#automated-reproduction) covers prerequisites, smoke mode, generated files, failure diagnosis and hardware. |

## Verification boundaries

See [V-072](VALIDATION_LOG.md#v-072) for the observed checks. A successful CPU run verifies
the retained evidence and the checked report and slide sources. It cannot independently
measure GPU latency or establish how a different device would perform. Smoke mode checks
the synthetic report path and skips the full evidence replay and final claims stage.

Fresh inference requires access to a staged checkpoint, audited assets, validation data,
the pinned inference environment and an Explorer A100 80GB allocation. The new wrapper
uses the existing fitted gate and validation role. Its local tests use stand-ins for the
cluster and model commands. Cluster provisioning and a native GPU run remain outside the
local verification. The original Test-A and Test-B releases are complete and remain closed.
