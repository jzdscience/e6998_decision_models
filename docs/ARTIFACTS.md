# Artifacts outside Git

The repository holds the experiment harness, frozen protocols, tests, analysis and audit code, accepted result
summaries, portable Decision Lab evidence, acceptance receipts and an index of every result archive. Raw answers,
predictions and serving traces, prepared and sealed data, model weights, environments, runtime logs and the Git objects
of the historical source commits stay outside Git, so a clone does not contain them. This page lists those artifacts and
explains how to obtain, place and verify them and which checks read them. The reproduction steps that use them are in
[REPRODUCIBILITY.md](REPRODUCIBILITY.md), and the GPU node runtime is described in [GPU_NODE.md](GPU_NODE.md).

## What the repository holds

| Path | Content |
|---|---|
| `decision_study/` | Python package with the Study 1 (V1) pipeline, `v2/` for Study 2 (V2), `v3/` for Study 3 (V3), the follow-up studies, Study 4 (`learnability/`), budget serving and the Decision Lab |
| `configs/` | Frozen protocol and runtime configurations |
| `scripts/` | Entry points, release verifiers, audit and recovery tools ([index](../scripts/README.md)) |
| `tests/` | CPU test suite |
| `reports/` | Accepted result summaries, figures, audit scripts and receipts, one folder per returned study, and the portable Lab evidence in `decision-lab-*` |
| `records/` | [Bundle index](../records/BUNDLE_INDEX.json), [audit-source manifest](../records/AUDIT_SOURCE_HISTORY.json), acceptance and preparation receipts, patch receipts |
| `analysis/`, `notebooks/` | Result-figure code with pinned plotting dependencies; Study 1 notebooks |
| Repository root | `V2_RELEASE_MANIFEST.json`, `V3_RELEASE_MANIFEST.json` and `SOURCE_SHA256.json`, read by the release verifiers |

`reports/formal-2026-11-02/analysis/metrics.json` is a byte copy of the `analysis/metrics.json` member of the Study 1
prediction archive (SHA-256 `a6922bee…`) and is the source of the paper's selective-risk intervals.

## What stays outside Git

| Artifact | Where it lives | Needed for |
|---|---|---|
| 30 result archives (pilots, diagnostics and accepted bundles) | `<evidence-root>/records/bundles/` | Metric, integrity and replay audits; the 15 archives behind the paper's results are listed with SHA-256 in [REPRODUCIBILITY.md](REPRODUCIBILITY.md) section 6 |
| Extracted or run directories for 23 of the archives | `<evidence-root>/results/returned-*`, `results/aux-cpu-matrix-v1/` and one `.validation/` directory, as recorded in each index entry's `extracted_directory` | The follow-up audits of step `audits-1106` and the CPU-matrix parameter replay |
| Study 2 and Study 3 prepared and sealed data | `<evidence-root>/results/solo-v2-prepared/` and `results/solo-v3-prepared/`; also inside the release ZIPs `decision-study-v2-ready.zip` and `decision-study-v3-ready.zip` | Release verifiers (eight files) and the 9B serving audit (Study 3 sealed gold) |
| Study 1 CLINC150 gold | `<evidence-root>/results/returned-kev-2026-11-01/data/gold.json` | Raw recheck of the service study |
| CLINC150 CPU-baseline training data | `<evidence-root>/results/cheap-baselines-prepared/` | Refitting the CLINC CPU baselines |
| Complete audit archives of accepted returns | `<evidence-root>/records/audits/` | Provenance; the CPU-matrix audit reads `records/audits/cpu-matrix-2026-11-11/expected-training.json` |
| Study 4 embedding matrices (176) | Inside the archive `learnability-embeddings-20261118-b1db99604470.zip` | Full Study 4 text-head refit |
| `audit-source-history-2026-11-22.bundle` (6,205,275 bytes) | Any path, passed with `--bundle` | Full test suite, original-source audits and historical node checkouts |
| Model weights | Hugging Face caches in the GPU node's runtime directory | GPU reruns |
| Environments, runtime logs and run directories | The GPU node's `<runtime-root>` (about 89 GB, kept in place) | GPU reruns |

Several archives hold sealed gold labels and node paths. They are distributed by the project team on request and are not
published through GitHub.

| Later archive | Bytes | Content |
|---|---|---|
| `direct-matrix-preflight-20261112-015242-88e7392ab96f.zip` | 5,356,090 | Prepared inputs, run controls and raw preflight answers; no formal predictions, freeze, evaluation access, evaluation or sealed gold |
| `direct-matrix-formal-20261112-045015-689c0b68f5cb.zip` | 11,144,379 | 20,400 new predictions, 28,600 historical reference rows, freeze, access and evaluation receipts, logs and four exported per-ID gold subsets (`sealed/*-gold.json`); no weights, environments or caches |
| `cpu-matrix-formal-20261112-89bf19f06b31.zip` | 54,211,276 | Prepared inputs, training labels, features, 8 models, 36,800 predictions, freeze and evaluation receipts and 22 source snapshot files; test gold is read from the direct-matrix archive |
| `anli-learnability-complete-20261115-08d88006855a.zip` | 76,459,118 | 67,311 predictions, inputs and gold, fitted models, frozen scores and receipts; the 176 embedding matrices are bound by SHA-256 and omitted |
| `learnability-embeddings-20261118-b1db99604470.zip` | 130,758,157 | The 176 embedding matrices of Study 4 and their frozen metadata |
| `budget-serving-complete-20261118-a7ea868624ab.zip` | 96,952,826 | Complete serving evidence for 60 cells and 269,195 offers |

## Obtaining the artifacts

1. Request the archives from the project team by the file names in the `archive` field of
   [records/BUNDLE_INDEX.json](../records/BUNDLE_INDEX.json). Ask at the same time for
   `audit-source-history-2026-11-22.bundle` and, if the release verifiers will be run, for the two release ZIPs.
2. Create one directory, `<evidence-root>`, and place every archive at its indexed relative path, for example
   `<evidence-root>/records/bundles/v3-return-20261103-232529-a8d0dc672d83.zip`. Keep the original bytes and the
   relative layout, because the index, the receipts and the audit scripts resolve paths against this root.
3. Verify every file against the index (next section) before an audit reads it.
4. Export `EVIDENCE_ROOT=<evidence-root>` for `scripts/reproduce_cpu.sh` and the audit scripts. Without it, the driver
   falls back to the authors' local default, a materials folder next to the checkout.
5. Download model checkpoints from the public Hugging Face repositories at the revisions pinned in
   [REPRODUCIBILITY.md](REPRODUCIBILITY.md) section 4. Only GPU reruns need them. The CLINC CPU-baseline entry script
   fetches its own inputs, two raw CLINC150 files at a fixed official revision and the eight all-MiniLM-L6-v2 files,
   and checks each by SHA-256 (prepared data about 255 KB, encoder about 90.9 MB). On the node these land in
   `results/aux-clinc-cheap-v1-inputs/` and the outputs in `results/aux-clinc-cheap-v1/` under the runtime root.

## Layout of `<evidence-root>`

```text
<evidence-root>/
  records/
    bundles/                         the 30 indexed archives, named with the first 12 hex digits of their SHA-256
    audits/<study>-<date>/           complete audit archives
  results/
    returned-<study>-<date>/         extracted archives
    returned-kev-2026-11-01/data/gold.json   Study 1 CLINC150 gold
    solo-v2-prepared/data/, sealed/   Study 2 prepared and sealed files
    solo-v3-prepared/data/, sealed/   Study 3 prepared and sealed files
    cheap-baselines-prepared/        CLINC150 CPU-baseline training data
    aux-cpu-matrix-v1/               CPU-matrix run directory
  .validation/returned-pilot-2026-10-30-202110/   extracted first Kev-4B pilot
```

The `archive` and `extracted_directory` fields of the index are relative to `<evidence-root>`. Seven archives have no
extracted directory (the three 9B serving archives, both direct-matrix archives, the budget-serving archive and the
embedding supplement), and audits read them as ZIP files. Accepted reports in Git keep their original bytes, so their
links to `results/`, `.validation/` and `records/bundles/` point into this tree. Their `SHA256.json` and
`AUDIT_MANIFEST.json` files describe the original evidence tree and also list the original Chinese report text, which is
preserved at tag `course-submission-2026-11-22`.

## Verifying archives against the index

Each index entry records `archive`, `bytes` and `sha256`. To check one archive (use `sha256sum` on Linux):

```bash
shasum -a 256 <evidence-root>/records/bundles/v2-complete-20261103-082852-f340f4b159cb.zip
# expected f340f4b159cb21a0df35a6386db1800e263e85fc012ff85cd2449e7d21f2cdec, 14,081,855 bytes
```

To check every indexed archive that is present, run from the repository root:

```bash
EVIDENCE_ROOT=<evidence-root> python3 - <<'EOF'
import hashlib, json, os, pathlib, sys
root = pathlib.Path(os.environ["EVIDENCE_ROOT"])
index = json.loads(pathlib.Path("records/BUNDLE_INDEX.json").read_text())
failed = 0
for entry in index["bundles"]:
    path = root / entry["archive"]
    if not path.is_file():
        print("MISSING", entry["archive"])
        continue
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    ok = path.stat().st_size == entry["bytes"] and digest.hexdigest() == entry["sha256"]
    failed += not ok
    print("OK     " if ok else "FAIL   ", entry["archive"])
sys.exit(1 if failed else 0)
EOF
```

A MISSING line is expected for an archive that the planned checks do not read. A FAIL line means the file differs from
the accepted bytes; obtain the archive again before using it. Each archive also carries an internal manifest, which the
audit scripts verify member by member.

## Restoring the audit-source history

The public repository starts from one new root commit, while the original audits and the historical node checkouts
verify exact historical source commits. Their Git objects are supplied in `audit-source-history-2026-11-22.bundle`.
[records/AUDIT_SOURCE_HISTORY.json](../records/AUDIT_SOURCE_HISTORY.json) pins its size (6,205,275 bytes), its SHA-256
(`5102c937a390176c948b8c3b708f4d77173918799930c1e90c7fd9fcb05d29f0`), its one head
(`refs/heads/anli-budget-serving-2026-11-16` at `cb817901…`) and ten required commits. Restore it once per clone, from
the repository root:

```bash
python3 scripts/restore_audit_history.py --bundle <bundle-dir>/audit-source-history-2026-11-22.bundle
```

The script runs these steps:

1. It copies the bundle to a private temporary file and checks the byte count and SHA-256 against the manifest.
2. It runs `git bundle verify` in a temporary bare repository and compares the bundle's head list with the manifest.
3. It unbundles into that temporary repository and confirms all ten commits.
4. It runs `git bundle unbundle` in the checkout, which imports objects without updating refs, and confirms the commits
   again.
5. It fails if HEAD, any ref, the index or the working-tree status changed.

On success it prints JSON with `"status": "PASS"`, `"required_commits_verified": 10` and four `*_unchanged: true`
fields. On failure it prints `FAIL: <reason>` and exits with status 1. `--repo-root` selects another checkout. Without
`--bundle` the script looks in the authors' local materials folder, so pass the path explicitly. No ref points to the
imported objects, so Git garbage collection can prune them; re-run the script after `git gc`. The new `main` history
stays independent of these objects. The demo, the portable Lab check and the figure checks work without the
restoration, while the standalone `pytest` run includes legacy-source regression tests and needs it.

| Commit | Used by |
|---|---|
| `797aff1edfe17d7daaf93551e6cfc236035b6945` | TF-IDF-400 CLINC150 baseline |
| `1b70899bbcf15ee686df04b36e0c333a2fc21e5c` | TF-IDF-1600 and MiniLM CLINC150 baselines |
| `8b5370d8aea7ed57dc42c92f4fe07bcf023a8e07` | CPU/GPU service study and StartLux-9B size control |
| `7c81947d8ed51b18ace9ba8ae0dad0476c9b6b19` | 9B serving follow-up; the `audits-9b` step requires it |
| `4b4e38ab9c040fe7eb02ae5075e87c595399d980` | Direct-accuracy matrix completion |
| `d1633be3e371c98ce491ae2a1b16bb8b935fb286` | Node runtime recovery tool, first release |
| `5db9d5650c82667390e950126972a644bccf72bf` | Node runtime recovery tool with the shared-blob fix |
| `ced73ff0ae3d62f300cb99c84dba3439f7ea01d4` | Study 4 preflight profile |
| `41dfb7547698691634fa0e5a4b8f87824436fc8f` | Study 4 run, its fixed-source audit and the full refit |
| `cb817901f35401855cea7bd92cccc8551f46044d` | Budget-serving follow-up; also read by the full Study 4 refit |

## Restoring the Study 2 and Study 3 prepared files

The original release verifiers check eight files at fixed locations under the checkout, and `.gitignore` excludes
`results/`:

```text
results/solo-v2/data/examples.jsonl
results/solo-v2/data/fit_gold.json
results/solo-v2/data/manifest.json
results/solo-v2/sealed/holdout_gold.json
results/solo-v3/data/examples.jsonl
results/solo-v3/data/fit_gold.json
results/solo-v3/data/manifest.json
results/solo-v3/sealed/holdout_gold.json
```

1. Take the eight files from the release ZIPs or from `<evidence-root>/results/solo-v2-prepared/` and
   `results/solo-v3-prepared/`, which use the same `data/` and `sealed/` names.
2. Copy them into the checkout at the paths above. If a target already exists and differs, stop and inspect it; the
   existing file stays as it is.
3. Compare every file with the SHA-256 pinned in the release manifests:

   ```bash
   python3 - <<'EOF'
   import hashlib, json, pathlib
   for version in (2, 3):
       files = json.loads(pathlib.Path(f"V{version}_RELEASE_MANIFEST.json").read_text())["files"]
       for name, expected in sorted(files.items()):
           if name.startswith("results/"):
               path = pathlib.Path(name)
               actual = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "missing"
               print("OK  " if actual == expected else "FAIL", name)
   EOF
   ```

4. Run the verifiers:

   ```bash
   .venv-lab/bin/python scripts/verify_v2_release.py
   .venv-lab/bin/python scripts/verify_v3_release.py
   ```

| Release ZIP | SHA-256 |
|---|---|
| `decision-study-v2-ready.zip` | `a8aba344b370f95dd2e2d86ca4eec6428d7f0604a4deb230de5d8a050251559d` |
| `decision-study-v3-ready.zip` | `8fdd6f8dbbff4f9daac2cd342ebc0a2a67ac77f1f5d8a7b805862fdfb2237fb9` |

Extract only the eight files, since unpacking a whole historical release ZIP over the working tree would replace current
source files. The verifiers stay strict, and a clone fails them until the eight files are in place. When the repository
was adopted on 2026-11-03, the files were restored in a temporary verification tree and the verifiers passed 30+22 and
25+22 file checks; the working checkout keeps no prepared data. The files establish release-file identity, and a model
rerun additionally needs the installed models, a real runtime and a GPU allocation. On the GPU node,
`scripts/prepare_node_checkout.py` performs steps 1 to 4 with the same hash checks. Historical run metadata binds absolute
server paths, so copying result directories and editing their bindings cannot restore a run; a new round freezes new
code and run identities under its own protocol.

## Working from a clean clone

With Python 3.11 to 3.13, from the repository root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[test]'
python3 scripts/restore_audit_history.py --bundle <bundle-dir>/audit-source-history-2026-11-22.bundle
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B -m pytest -q
.venv/bin/python -m decision_study --help
.venv/bin/python -m decision_study.v2 --help
.venv/bin/python -m decision_study.v3 --help
```

Tests that need original Study 1 artifacts or the optional Gradio dependency skip when those are absent. The HTTP
software tests bind temporary local ports and call no real model. The Lab installation is described in
[REPRODUCIBILITY.md](REPRODUCIBILITY.md) section 2; its tracked portable evidence replays the accepted results without
the original run directories.

## Which checks need which inputs

`bash scripts/reproduce_cpu.sh --strict` runs the seven default steps and fails when a selected step lacks an input;
without `--strict`, a missing input shows as SKIP. REPRODUCIBILITY.md sections 3 and 5 describe each step, and the
README in each report's `audit/` folder gives the exact command lines.

| Check | Entry point | Inputs beyond the clone |
|---|---|---|
| Decision Lab and portable evidence | `.venv-lab/bin/python -m decision_study.lab check`; step `lab` | None |
| Result figures; 9B serving report tables and figure | Steps `figures` and `report-9b` | Plotting pins in `analysis/requirements-figures.txt` |
| CPU test suite | Step `tests`, or `pytest` | Restored audit-source history; `.venv-cheap-baselines` for the CLINC baseline tests; some conditional tests skip without archived inputs |
| Service-study and size-control audits | Step `audits-1106` | Service-study, size-control and Study 3 archives; extracted `results/returned-service-complete-2026-11-06/` and `results/returned-size-control-complete-2026-11-06/`; Study 1 CLINC150 gold |
| 9B serving audits and Lab follow-up rebuild | Step `audits-9b` | 9B serving formal and r4 preflight archives, Study 3 and size-control archives, `results/solo-v3-prepared/sealed/holdout_gold.json`, commit `7c81947` in the local history |
| Study 4 fixed-source audit | Step `audits-learnability` | Compact Study 4 archive; commit `41dfb75` |
| Study 4 full text-head refit | `scripts/reproduce_learnability_refit.py` | Compact Study 4 archive, embedding supplement archive, commits `41dfb75` and `cb81790`, a Python with NumPy |
| Budget-serving trace audit | `scripts/audit_budget_serving_return.py` | A read-only extraction of the budget-serving archive, the archive itself, and the Study 4 overlay written by the refit |
| Direct-matrix re-scoring | `reports/direct-matrix-2026-11-11/audit/recompute.py` | Direct-matrix formal archive; the production audit `python -m decision_study.direct_matrix audit` also needs a checkout at `4b4e38a` |
| CPU-matrix re-scoring and parameter replay | Scripts in `reports/cpu-matrix-2026-11-11/audit/` | CPU-matrix and direct-matrix archives (test gold comes from the latter), the expected-training oracle under `records/audits/cpu-matrix-2026-11-11/`, and `results/aux-cpu-matrix-v1/` for the replay |
| Study 2 and Study 3 release verifiers | `scripts/verify_v2_release.py`, `scripts/verify_v3_release.py` | The eight prepared files |
| Manuscript build | `bash scripts/reproduce_cpu.sh --strict --only paper --paper-dir <paper-dir>` | Separately supplied TeX source, `pdflatex` and `bibtex` |

## Provenance

This page carries the content of the original Chinese guide, preserved at tag `course-submission-2026-11-22`:
<https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/ARTIFACTS_ZH.md>.
