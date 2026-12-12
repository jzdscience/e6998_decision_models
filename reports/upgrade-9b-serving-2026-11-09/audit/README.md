# Independent audit: 9B serving follow-up

The two scripts in this folder use only the Python standard library. They read the original result ZIPs and
the sealed Study 3 (V3) gold directly, import none of the project's evaluation, verification or routing
code, run no model, fit nothing and write nothing back to their inputs.

1. `audit_integrity.py` checks the identity and lifecycle evidence of the formal and preflight bundles in
   2,097 checks: archive sizes and SHA-256, the 36 source files at commit `7c81947`, the 17 prepared files,
   the three roles' tokenizer reports (3,290 inputs each), the raw preflight evidence, 78 completion receipts,
   52 engine starts with the `--max-num-seqs 64` limit, the 36 cells with their single attempts and stop
   checks, the 3,985 GPU samples and the freeze, access and evaluation chain.
2. `audit_metrics.py` replays all 36 cells from the raw traces with the sealed gold. It recomputes the
   counts, the 500 ms and 1,000 ms SLO metrics, correct goodput, latency percentiles, the matched historical
   subset, the three-repeat summaries and the label changes between repeated inputs. It also checks 140,576
   stage predictions against the raw HTTP responses, replays the routing of 35,860 live cascade requests from
   the front-model probabilities and compares 9,600 historical predictions with the saved predictions in the
   Study 3 and size-control archives.

The audits do not re-tokenize inputs or rerun the production evaluation. Their hash checks establish an
internally consistent artifact chain, and they have no operating-system record of file access. The GPU
samples are device-level and give no per-process accounting, and the per-cell `finished.json` stop receipts
are checked for presence and content while `freeze.json` does not bind their hashes.

## Inputs

| Script | Inputs | Outputs |
|---|---|---|
| `audit_integrity.py` | Formal bundle, revision 4 preflight bundle and Study 3 return bundle, located under `--evidence-root` through the relative paths in [records/BUNDLE_INDEX.json](../../../records/BUNDLE_INDEX.json); a Git checkout that contains commit `7c81947` | `integrity-audit.json` |
| `audit_metrics.py` | Formal bundle, Study 3 sealed gold, Study 3 return bundle, size-control bundle | `audit-receipt.json`, `recomputed.json`, `cells.csv`, `stall-analysis.json`, `stall_late_rows.csv` |

| Input | Path under `<evidence-root>` | SHA-256 |
|---|---|---|
| Formal bundle | `records/bundles/upgrade-formal-20261109-9baeca3eb7f8.zip` | `9baeca3eb7f84a86fdc1f63bc16114c1a91c756bbefe323840152d7901f91be7` |
| Revision 4 preflight bundle | `records/bundles/upgrade-preflight-r4-20261109-8adafb29ff45.zip` | `8adafb29ff4501e55c4a5c3e9572d97a63a5e6d82e63cf862d86b54d14589ce3` |
| Study 3 return bundle | `records/bundles/v3-return-20261103-232529-a8d0dc672d83.zip` | `a8d0dc672d83c3edcb85d005e66fa4b3d000132729f98f0beaab6865dfc57a9e` |
| Size-control bundle | `records/bundles/size-control-complete-20261106-f427f7762bac.zip` | `f427f7762bac745d9316cb02195c09f98ab551794de1da047509be7f9fe7d1ed` |
| Study 3 sealed gold | `results/solo-v3-prepared/sealed/holdout_gold.json` | `ed3525b721ed564a4cdf733e94ac381cfebb4ba06eb4a3a6844a1a0b37824f14` |

`audit_integrity.py` runs `git show` to check the hashes of the 36 source files at `7c81947`, so it needs a
checkout with the full history; a source snapshot without `.git` cannot run that check. In the public
repository the historical objects come from the external audit-source bundle, which
`python3 scripts/restore_audit_history.py --bundle <audit-source-history-2026-11-22.bundle>` imports
([docs/REPRODUCIBILITY.md](../../../docs/REPRODUCIBILITY.md), section 1).

## Command

Run the commands from the repository root; the outputs go to a new temporary directory.

```bash
export EVIDENCE_ROOT=<evidence-root>   # holds records/bundles/ and results/solo-v3-prepared/
A=reports/upgrade-9b-serving-2026-11-09/audit
OUT=$(mktemp -d)
python3 -I $A/audit_integrity.py --repo-root "$PWD" --evidence-root "$EVIDENCE_ROOT" --output "$OUT/integrity"
python3 -I $A/audit_metrics.py --evidence-root "$EVIDENCE_ROOT" --output "$OUT/metrics"
```

`audit_metrics.py` can also take its inputs one by one through `--bundle`, `--gold`, `--v3-bundle` and
`--size-bundle`, without `EVIDENCE_ROOT`. `audit_integrity.py` has no such options and reads its three ZIPs
from `--evidence-root` (or `EVIDENCE_ROOT`) through the bundle index, so it needs the complete evidence-root
layout. The checks in `audit_metrics.py` are `assert` statements, and both scripts refuse to run under
`python -O`. Each script exits with a non-zero status when any check fails. On 2026-11-10 the integrity
audit took about 3 s and the metric replay about 8 s on a local Mac.

## Outputs and acceptance

The audit passes when both scripts exit with status 0, `integrity-audit.json` and `audit-receipt.json` both
report `"status": "PASS"`, the receipt's `discrepancies` list is empty, and the six outputs match the
receipts accepted on 2026-11-10, which are copied byte for byte into [../evidence/](../evidence/):

| Output | SHA-256 |
|---|---|
| `integrity-audit.json` | `99b1d5c0451eced1a09d97e15ecd4322a43238bf38d2b2f0efd19f56c53af4be` |
| `audit-receipt.json` | `e4d0dcc4ed75b5d485c82ee07708f64c3247a30495cd646dcd49e52698452896` |
| `recomputed.json` | `812493682b545e6f98ef439b4ec541f8d43a3e2901db5a9baf16a7ef4eb1f8d7` |
| `cells.csv` | `aa60854cf91dd4319abc9c2c1479b41bf155a80553799df061974da26d2eac3a` |
| `stall-analysis.json` | `336e8533b4c3019b07c85dcc2ec63b30a8efc8ffbaa72f84501eb088a76fcaf5` |
| `stall_late_rows.csv` | `6419eb0d160e4d75d66c0478af5e3b844d8690df74574b8b716293ac2df3b6b6` |

Step 4 of `scripts/reproduce_cpu.sh` (`audits-9b`) runs the same two commands, compares the six outputs with
`../evidence/`, requires both receipts to report PASS and also rebuilds the Decision Lab follow-up bundle for
comparison with `reports/decision-lab-followups-2026-11-10/`. With `--strict`, a missing input fails the step.

The acceptance receipt
[records/upgrade-service-acceptance-2026-11-10.json](../../../records/upgrade-service-acceptance-2026-11-10.json)
records the SHA-256 of the scripts and outputs as accepted, when they were kept in an ignored local
validation directory:

| Accepted script | SHA-256 |
|---|---|
| `integrity/audit_integrity.py` | `27a59de292b99b3aff11ba3e6c376a28caf199db91c4cf96f78a051863c0691c` |
| `metrics/audit_metrics.py` | `d0431f3090c33aa92c32070221ac3ccd739e117bd989affc15f7f40594a052ad` |

The accepted versions inferred the repository root from their own location, read the evidence root from a
fixed relative path and wrote their outputs next to themselves. The versions in this folder take their
inputs from arguments or `EVIDENCE_ROOT`, require `--output` and add the `-O` guard; the checking and
computing code is unchanged, and the complete difference is in
[CHANGES_FROM_ACCEPTED.diff](CHANGES_FROM_ACCEPTED.diff). Rerun on a local Mac on 2026-11-10, the portable
scripts produced six outputs byte-identical to the accepted receipts. The bundle identities written to
`integrity-audit.json` use only the immutable fields of the bundle-index entries (id, path, SHA-256, size,
source commit, protocol revision, member count and timestamps), so later edits to review notes in the index
leave the output unchanged.
