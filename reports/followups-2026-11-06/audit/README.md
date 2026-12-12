# Independent audit: CPU/GPU service study and StartLux-9B size control

Five read-only scripts recheck the two bundles returned on 2026-11-06. The first four are
byte-identical to the versions used for acceptance on 2026-11-06, which are kept in the external
validation directory `.validation/followups-return-2026-11-06/`; `recheck_from_raw.py` is a separate
standard-library recount written on 2026-11-07.

1. `audit_service.py` uses the standard library and NumPy and never imports the experiment code. It
   verifies the source files, settings, the 15 arrival schedules and the freeze, access and evaluation
   chain of the service bundle, rebuilds every cell's counts from the raw responses and the arrival and
   worker timestamps of all 390,571 successful requests, recomputes every saved metric, and compares
   the MiniLM labels with the accepted CPU-baseline predictions and the GPU labels with Study 1 (V1).
2. `audit_supplement.py` checks the 34-file source inventory, the exact 64-input warm-up, the client
   bound of 64 requests in flight, the correlation of GPU request IDs, and that no attempt followed an
   interruption.
3. `audit_service_runtime.py` checks the source files at the recorded commit, the runtime controls and
   bindings against the Study 1 runtime, the lifecycle of the 60 cells (one complete attempt each, all
   finished before the first quality access, service intervals in the fixed order without overlap) and
   the resource samples.
4. `audit_size_control.py` verifies the size-control archive inventory, its 32 source files, the hashes
   of the Study 3 (V3) reference predictions, the freeze, access and evaluation chain, the smoke and
   token evidence and the runtime configuration. It then re-parses the raw responses, rescores all four
   models and redoes the premise-paired bootstrap.
5. `recheck_from_raw.py` imports no project code and reads only the extracted per-request traces,
   prediction shards and gold. It recounts the offered, admitted, correct and timely correct requests of
   the 60 cells and the StartLux-9B correct count and paired counts.

None of the scripts fits, tunes, starts a model or a service, or writes into the original evidence.
They do not remeasure latency or rerun any GPU model, and the bootstrap in `recheck_from_raw.py` uses
Python's random-number generator in place of the project's NumPy generator.

## Inputs

1. From the external evidence root, restored and verified as described in section 1 of
   [docs/REPRODUCIBILITY.md](../../../docs/REPRODUCIBILITY.md) and in
   [docs/ARTIFACTS.md](../../../docs/ARTIFACTS.md), with archive hashes in
   [records/BUNDLE_INDEX.json](../../../records/BUNDLE_INDEX.json):
   - `records/bundles/service-complete-20261106-d212c130c707.zip` and its extraction
     `results/returned-service-complete-2026-11-06/`;
   - `records/bundles/size-control-complete-20261106-f427f7762bac.zip` and its extraction
     `results/returned-size-control-complete-2026-11-06/`;
   - `records/bundles/formal-experiment-20261102-181054-be748917f2f2.zip`, the Study 1 archive with
     the CLINC gold;
   - `records/bundles/cheap-baselines-20261105-073350-7f00178c7bd1.zip`, the CPU baseline bundle;
   - `records/bundles/v3-return-20261103-232529-a8d0dc672d83.zip`, the Study 3 archive;
   - `results/returned-kev-2026-11-01/data/gold.json`, the Study 1 CLINC gold read by
     `recheck_from_raw.py`;
   - `results/returned-benchmark-2026-11-02-130735/runtime/`, the Study 1 serving-benchmark runtime
     files that `audit_service_runtime.py` compares with the service runtime.
2. The Git objects of source commit `8b5370d8aea7ed57dc42c92f4fe07bcf023a8e07`, which the scripts read
   with `git show`. Import them once with
   `python3 scripts/restore_audit_history.py --bundle <path>/audit-source-history-2026-11-22.bundle`.
3. `audit_service.py` needs NumPy, which the CPU environment `.venv-cheap-baselines` provides
   ([configs/cheap_baseline_requirements.txt](../../../configs/cheap_baseline_requirements.txt)). The
   four original scripts check identities with assertions, so do not run them with `python -O`.

## Command

Run the commands from the repository root; outputs go to a new temporary directory.

```bash
EVIDENCE_ROOT="<evidence-root>"
SERVICE_ZIP="$EVIDENCE_ROOT/records/bundles/service-complete-20261106-d212c130c707.zip"
SIZE_ZIP="$EVIDENCE_ROOT/records/bundles/size-control-complete-20261106-f427f7762bac.zip"
V3_ZIP="$EVIDENCE_ROOT/records/bundles/v3-return-20261103-232529-a8d0dc672d83.zip"
A=reports/followups-2026-11-06/audit
PY=.venv-cheap-baselines/bin/python
OUT=$(mktemp -d)/rerun

$PY $A/audit_service.py --archive "$SERVICE_ZIP" --evidence-root "$EVIDENCE_ROOT" --out "$OUT/service"
$PY $A/audit_supplement.py --archive "$SERVICE_ZIP" --evidence-root "$EVIDENCE_ROOT" --out "$OUT/service-supplement"
$PY $A/audit_service_runtime.py --repo-root "$PWD" --evidence-root "$EVIDENCE_ROOT" \
  --result-root "$EVIDENCE_ROOT/results/returned-service-complete-2026-11-06" --out "$OUT/runtime"
$PY $A/audit_size_control.py --bundle "$SIZE_ZIP" --v3-bundle "$V3_ZIP" --repo "$PWD" --out "$OUT/size"
python3 -I $A/recheck_from_raw.py \
  --service-root "$EVIDENCE_ROOT/results/returned-service-complete-2026-11-06" \
  --clinc-gold "$EVIDENCE_ROOT/results/returned-kev-2026-11-01/data/gold.json" \
  --size-root "$EVIDENCE_ROOT/results/returned-size-control-complete-2026-11-06" \
  --out "$OUT/raw-recheck.json"
```

The same five scripts run as step `audits-1106` of the CPU reproduction driver, which reads the
evidence root from `EVIDENCE_ROOT`:

```bash
EVIDENCE_ROOT="<evidence-root>" bash scripts/reproduce_cpu.sh --strict --only audits-1106
```

## Outputs and acceptance

| Script | Outputs | Tracked receipts in `../evidence/` |
|---|---|---|
| `audit_service.py` | `metrics-audit.json`, `cells.csv`, `aggregates.csv`, `prediction-consistency.json`, `allocation-sensitivity.json`, `cells.json`, `aggregates.json`, `per-input-prediction-counts.json` | [metrics-audit.json](../evidence/service/metrics-audit.json), [cells.csv](../evidence/service/cells.csv), [aggregates.csv](../evidence/service/aggregates.csv), [prediction-consistency.json](../evidence/service/prediction-consistency.json), [allocation-sensitivity.json](../evidence/service/allocation-sensitivity.json); the originals of the three other JSON files are kept only in the validation directory |
| `audit_supplement.py` | `supplemental-audit.json` | [supplemental-audit.json](../evidence/service/supplemental-audit.json) |
| `audit_service_runtime.py` | `service-runtime-audit.json`, `resource-summary.csv` | [service-runtime-audit.json](../evidence/service/service-runtime-audit.json), [resource-summary.csv](../evidence/service/resource-summary.csv) |
| `audit_size_control.py` | `identity-audit.json`, `metrics-audit.json`, `runtime-audit.json`, `audit-receipt.json` (script hash and output hashes) | [identity-audit.json](../evidence/size/identity-audit.json), [metrics-audit.json](../evidence/size/metrics-audit.json), [runtime-audit.json](../evidence/size/runtime-audit.json), [audit-receipt.json](../evidence/size/audit-receipt.json) |
| `recheck_from_raw.py` | one JSON file; an existing file is never overwritten | [raw-recheck-2026-11-07.json](../evidence/raw-recheck-2026-11-07.json) |

[../evidence/service/cli-validation.json](../evidence/service/cli-validation.json) records the check of
2026-11-06 that rerunning the service audits reproduces nine of their outputs byte for byte and that
the scripts refuse to overwrite existing outputs.

A failed check in the four original scripts stops them with an assertion error. `recheck_from_raw.py`
records its verdict in the `status` field and exits with status 0 even when that field reads `FAIL`, so
its output has to be read.

The commands above ran on the analysis machine on 2026-11-07 and took about 30 s for all five scripts.
Of the 14 outputs of the four original scripts, 13 were byte-identical to the original receipts in
`../evidence/` and in the validation directory. The service
`metrics-audit.json` differed only in its `archive` path field, because the command passes the
SHA-named archive while the 2026-11-06 run read the same-SHA original file from another location. The
output of `recheck_from_raw.py` was identical to
[../evidence/raw-recheck-2026-11-07.json](../evidence/raw-recheck-2026-11-07.json), with status PASS.
Its bootstrap intervals differ slightly from the NumPy intervals of the project, while point estimates
and counts must match exactly.

Step `audits-1106` of `scripts/reproduce_cpu.sh` passes when all five scripts exit with status 0 and
twelve comparisons with the tracked receipts succeed. The ten byte-for-byte comparisons cover
`aggregates.csv`, `cells.csv`, `prediction-consistency.json`, `allocation-sensitivity.json`,
`supplemental-audit.json`, `service-runtime-audit.json` and `resource-summary.csv` of the service
study, `identity-audit.json` and `runtime-audit.json` of the size control, and
`raw-recheck-2026-11-07.json`. The other two compare the
parsed JSON after removing one declared run-context field, `archive` from the service
`metrics-audit.json` and `numpy_version` from the size-control `metrics-audit.json`. The step finally
requires `"status": "PASS"` in the new raw recount. Without the three archives the step is skipped, and
under `--strict` a skip counts as a failure.

The original Chinese version of this README is preserved at tag `course-submission-2026-11-22`
(<https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/reports/followups-2026-11-06/audit/README.md>).
