#!/usr/bin/env python3
"""Replay the accepted learnability audit with its exact Git source, on CPU.

Exit 0: verified; 2: a prerequisite is unavailable; 1: evidence/audit failure.
No project modules from the working checkout or code from the result ZIP run.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys
import tarfile
import tempfile
import zipfile

COMMIT = "41dfb7547698691634fa0e5a4b8f87824436fc8f"
ARCHIVE = "records/bundles/anli-learnability-complete-20261115-08d88006855a.zip"
ARCHIVE_SHA = "08d88006855aef956bac8722293e24f333afd6cb4249f400dd9393cdf9649874"
ARCHIVE_BYTES = 76459118
EXPECTED_FILES = {
    "reports/learnability-2026-11-15/audit/official-audit.json": "18a3e2591ecc74ec197991755683e6c5191a05116d804e88fd8dbd8ff5a3c452",
    "reports/learnability-2026-11-15/results.json": "27bcca5b43a3064a50f20e567342f7dd3d6403761ae1a6a0fa6fe7ab14d1d15b",
}
LIMIT = ("176 embedding matrices are omitted from the compact bundle. This replays "
         "the fixed-source packaged-evidence audit, including reported metrics from frozen "
         "scores; it does not independently replay complete text-head training.")
BOOTSTRAP = r'''
import pathlib, runpy, sys
pinned = pathlib.Path(sys.argv[1]).resolve()
sys.path.insert(0, str(pinned))
import decision_study
import decision_study.learnability
for name, module in tuple(sys.modules.items()):
    if name == 'decision_study' or name.startswith('decision_study.'):
        path = getattr(module, '__file__', None)
        if path is None or not pathlib.Path(path).resolve().is_relative_to(pinned):
            raise RuntimeError('Refusing non-pinned project import: ' + name)
sys.argv = ['decision_study.learnability', 'audit', '--output-dir', sys.argv[2]]
runpy.run_module('decision_study.learnability', run_name='__main__', alter_sys=True)
'''


class AuditError(RuntimeError):
    pass


class PrerequisiteError(AuditError):
    pass


def digest(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def require(ok: bool, message: str) -> None:
    if not ok:
        raise AuditError(message)


def safe_name(name: str) -> str:
    p = PurePosixPath(name)
    require(bool(name) and not p.is_absolute() and '\\' not in name
            and '..' not in p.parts and p.as_posix() == name,
            f"Unsafe or non-canonical archive member: {name!r}")
    return name


def run(args: list[str], **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, timeout=kwargs.pop('timeout', 60), **kwargs)


def prerequisites(repo: Path, evidence: Path) -> Path:
    archive = evidence / ARCHIVE
    if not archive.is_file():
        raise PrerequisiteError(f"ANLI learnability: raw input missing: {archive} (set EVIDENCE_ROOT)")
    try:
        found = run(['git', '-C', str(repo), 'cat-file', '-e', COMMIT + '^{commit}'], env=git_env())
    except FileNotFoundError as exc:
        raise PrerequisiteError('ANLI learnability: Git is required') from exc
    if found.returncode:
        raise PrerequisiteError(f'ANLI learnability: Git history lacks {COMMIT}; run scripts/restore_audit_history.py with the supplied source bundle')
    numpy = run([sys.executable, '-I', '-B', '-c', 'import numpy'], timeout=30)
    if numpy.returncode:
        raise PrerequisiteError('ANLI learnability: selected Python needs NumPy')
    return archive


def git_env() -> dict[str, str]:
    # The explicit -C repository and commit must not be redirected by ambient Git settings.
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    env['GIT_NO_REPLACE_OBJECTS'] = '1'
    return env


def expected_results(repo: Path) -> tuple[dict, dict]:
    values = []
    for name, expected_sha in EXPECTED_FILES.items():
        path = repo / name
        require(path.is_file(), f'Missing accepted receipt: {name}')
        require(digest(path) == expected_sha, f'Accepted receipt changed: {name}')
        values.append(json.loads(path.read_text()))
    official, results = values
    require(official.get('status') == 'PASS_PACKAGED_EVIDENCE', 'Accepted receipt is not PASS')
    require(official.get('results') == results, 'Accepted results disagree with audit receipt')
    return official, results


def extract_evidence(archive: Path, target: Path) -> dict:
    require(archive.stat().st_size == ARCHIVE_BYTES, 'Returned ZIP size differs from accepted archive')
    require(digest(archive) == ARCHIVE_SHA, 'Returned ZIP SHA-256 differs from accepted archive')
    with zipfile.ZipFile(archive) as bundle:
        members = bundle.infolist()
        require(len(members) == 1457 and len({m.filename for m in members}) == len(members),
                'Unexpected ZIP member count or duplicate names')
        require(sum(m.file_size for m in members) <= 1024 ** 3, 'ZIP expansion exceeds 1 GiB')
        for member in members:
            name = safe_name(member.filename)
            mode = member.external_attr >> 16
            require(not member.is_dir() and stat.S_IFMT(mode) in (0, stat.S_IFREG),
                    f'Non-regular ZIP member: {name}')
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with bundle.open(member) as source, path.open('xb') as dest:
                while block := source.read(1024 * 1024):
                    dest.write(block)
    manifest = json.loads((target / 'BUNDLE_MANIFEST.json').read_text())
    expected = set(manifest) | {'BUNDLE_MANIFEST.json', 'OMITTED_FEATURES.json'}
    require(len(manifest) == 1455 and expected == {m.filename for m in members}, 'Manifest does not cover the ZIP')
    for name, item in manifest.items():
        path = target / safe_name(name)
        require(path.stat().st_size == item['bytes'] and digest(path) == item['sha256'],
                f'Packaged evidence changed: {name}')
    return json.loads((target / 'study.json').read_text())['source_files']


def extract_source(repo: Path, target: Path, source_files: dict) -> None:
    result = run(['git', '-C', str(repo), '-c', 'core.attributesFile=/dev/null',
                  'archive', '--format=tar', COMMIT, '--', 'decision_study', 'scripts', 'configs'],
                 env=git_env())
    require(result.returncode == 0, 'Could not export the pinned Git source')
    require(len(result.stdout) <= 32 * 1024 ** 2, 'Unexpectedly large pinned source archive')
    with tarfile.open(fileobj=io.BytesIO(result.stdout), mode='r:') as archive:
        require(archive.pax_headers.get('comment') == COMMIT, 'Git archive commit identity differs')
        files = set()
        for member in archive:
            name = safe_name(member.name.rstrip('/') if member.isdir() else member.name)
            require(member.isfile() or member.isdir(), f'Non-regular Git archive entry: {name}')
            if member.isdir():
                continue
            require(name not in files, f'Duplicate source member: {name}')
            files.add(name)
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            stream = archive.extractfile(member)
            require(stream is not None, f'Unreadable Git source: {name}')
            with stream, path.open('xb') as dest:
                dest.write(stream.read())
    require(len(source_files) == 152 and files == set(source_files) | {'scripts/README.md'},
            'Pinned source inventory differs from accepted study')
    for name, expected_sha in source_files.items():
        require(digest(target / safe_name(name)) == expected_sha,
                f'Pinned source bytes differ: {name}')


def validate_audit(process: subprocess.CompletedProcess, expected: dict, results: dict) -> dict:
    require(process.returncode == 0, f'Pinned audit exited {process.returncode}; see official-audit.stderr')
    try:
        output = json.loads(process.stdout)
    except (ValueError, UnicodeDecodeError) as exc:
        raise AuditError('Pinned audit did not produce a JSON result') from exc
    require(output.get('status') == 'PASS_PACKAGED_EVIDENCE', 'Pinned audit returned a non-PASS verdict')
    require(output == expected and output.get('results') == results,
            'Recomputed audit/results differ from the accepted evidence')
    return output


def audit(repo: Path, evidence: Path, output: Path) -> dict:
    archive = prerequisites(repo, evidence)
    expected, results = expected_results(repo)
    require(not output.exists(), f'Output already exists; choose a new directory: {output}')
    output.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix='learnability-audit-') as work:
        root = Path(work).resolve()
        extracted, pinned = root / 'evidence', root / 'source'
        source_files = extract_evidence(archive, extracted)
        extract_source(repo, pinned, source_files)
        process = run([sys.executable, '-I', '-B', '-c', BOOTSTRAP, str(pinned), str(extracted)],
                      cwd=root, timeout=600)
        (output / 'official-audit.json').write_bytes(process.stdout)
        (output / 'official-audit.stderr').write_bytes(process.stderr)
        validate_audit(process, expected, results)
    receipt = {'status': 'PASS', 'audit_status': 'PASS_PACKAGED_EVIDENCE',
               'source_commit': COMMIT, 'verified_source_files': 152,
               'archive_sha256': ARCHIVE_SHA, 'manifest_files': 1455,
               'reported_predictions_replayed': 67311, 'model_calls': 0,
               'accepted_audit_equal': True, 'accepted_results_equal': True,
               'scope': 'Fixed-source raw-answer/metric/frozen-score audit; no new model fitting',
               'limit': LIMIT}
    (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo-root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--evidence-root', type=Path)
    parser.add_argument('--output', type=Path, required=True, help='New directory for audit logs and receipt')
    args = parser.parse_args(argv)
    repo = args.repo_root.resolve()
    evidence = args.evidence_root or Path(os.environ.get('EVIDENCE_ROOT',
                    str(repo.parent / 'materials/artifacts/decision-study')))
    try:
        result = audit(repo, evidence.resolve(), args.output.resolve())
    except PrerequisiteError as exc:
        print(f'PREREQUISITE: {exc}', file=sys.stderr)
        return 2
    except (AuditError, OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile,
            tarfile.TarError, subprocess.TimeoutExpired) as exc:
        print(f'FAIL: {exc}', file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
