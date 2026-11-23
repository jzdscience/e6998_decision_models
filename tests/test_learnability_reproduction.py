"""The no-GPU adapter must bind both input bytes and the code it executes."""
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile

import pytest

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture
def adapter():
    spec = importlib.util.spec_from_file_location('learnability_repro_test', REPO / 'scripts/audit_learnability_return.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _process(code, payload):
    return subprocess.CompletedProcess([], code, json.dumps(payload).encode(), b'')


def test_zero_exit_nonpass_is_a_failure(adapter):
    with pytest.raises(adapter.AuditError, match='non-PASS'):
        adapter.validate_audit(_process(0, {'status': 'BLOCKED', 'results': {}}),
                               {'status': 'BLOCKED', 'results': {}}, {})


def test_nonzero_exit_cannot_hide_behind_pass_json(adapter):
    payload = {'status': 'PASS_PACKAGED_EVIDENCE', 'results': {}}
    with pytest.raises(adapter.AuditError, match='exited 1'):
        adapter.validate_audit(_process(1, payload), payload, {})


def test_metrics_must_match_accepted_values(adapter):
    expected = {'status': 'PASS_PACKAGED_EVIDENCE', 'results': {'correct': 1249}}
    changed = {'status': 'PASS_PACKAGED_EVIDENCE', 'results': {'correct': 1250}}
    with pytest.raises(adapter.AuditError, match='differ'):
        adapter.validate_audit(_process(0, changed), expected, expected['results'])
    assert adapter.validate_audit(_process(0, expected), expected, expected['results']) == expected


def test_invalid_json_is_not_a_success(adapter):
    with pytest.raises(adapter.AuditError, match='JSON'):
        adapter.validate_audit(subprocess.CompletedProcess([], 0, b'PASS', b''), {}, {})


def test_accepted_receipt_is_byte_pinned(adapter, tmp_path):
    for name in adapter.EXPECTED_FILES:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((REPO / name).read_bytes())
    adapter.expected_results(tmp_path)
    name = next(iter(adapter.EXPECTED_FILES))
    with (tmp_path / name).open('ab') as stream:
        stream.write(b' ')
    with pytest.raises(adapter.AuditError, match='Accepted receipt changed'):
        adapter.expected_results(tmp_path)


def test_missing_bundle_is_prerequisite_not_success(adapter, tmp_path):
    with pytest.raises(adapter.PrerequisiteError, match='raw input missing'):
        adapter.prerequisites(REPO, tmp_path)


def test_missing_source_commit_is_prerequisite(adapter, monkeypatch, tmp_path):
    p = tmp_path / adapter.ARCHIVE
    p.parent.mkdir(parents=True)
    p.touch()
    monkeypatch.setattr(adapter, 'run', lambda *a, **k: subprocess.CompletedProcess([], 128, b'', b''))
    with pytest.raises(adapter.PrerequisiteError, match='Git history lacks'):
        adapter.prerequisites(REPO, tmp_path)


def test_numpy_missing_is_prerequisite(adapter, monkeypatch, tmp_path):
    p = tmp_path / adapter.ARCHIVE
    p.parent.mkdir(parents=True)
    p.touch()
    calls = iter([0, 1])
    monkeypatch.setattr(adapter, 'run', lambda *a, **k: subprocess.CompletedProcess([], next(calls), b'', b''))
    with pytest.raises(adapter.PrerequisiteError, match='needs NumPy'):
        adapter.prerequisites(REPO, tmp_path)


def test_wrong_archive_hash_refused_before_extraction(adapter, monkeypatch, tmp_path):
    source = tmp_path / 'wrong.zip'
    source.write_bytes(b'not the accepted archive')
    monkeypatch.setattr(adapter, 'ARCHIVE_BYTES', source.stat().st_size)
    with pytest.raises(adapter.AuditError, match='ZIP SHA-256'):
        adapter.extract_evidence(source, tmp_path / 'out')
    assert not (tmp_path / 'out').exists()


@pytest.mark.parametrize('name', ['../escape', '/absolute', 'a/../../escape', 'a\\escape', 'a//b', './x', ''])
def test_archive_paths_are_canonical_and_relative(adapter, name):
    with pytest.raises(adapter.AuditError, match='archive member'):
        adapter.safe_name(name)


def test_source_symlink_rejected(adapter, monkeypatch, tmp_path):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode='w', format=tarfile.PAX_FORMAT,
                      pax_headers={'comment': adapter.COMMIT}) as archive:
        link = tarfile.TarInfo('decision_study/__init__.py')
        link.type = tarfile.SYMTYPE
        link.linkname = '/outside/source.py'
        archive.addfile(link)
    monkeypatch.setattr(adapter, 'run', lambda *a, **k: subprocess.CompletedProcess([], 0, data.getvalue(), b''))
    with pytest.raises(adapter.AuditError, match='Non-regular Git archive'):
        adapter.extract_source(REPO, tmp_path / 'source', {})


def _package(root, top=''):
    package = root / 'decision_study'
    (package / 'learnability').mkdir(parents=True)
    (package / '__init__.py').write_text(top)
    (package / 'learnability/__init__.py').write_text('')
    (package / 'learnability/__main__.py').write_text("print('PINNED AUDIT RAN')\n")


def test_bootstrap_ignores_checkout_and_pythonpath(adapter, tmp_path):
    pinned = tmp_path / 'pinned source'
    decoy = tmp_path / 'mutable checkout'
    _package(pinned)
    _package(decoy, "raise RuntimeError('MUTABLE CHECKOUT WAS IMPORTED')\n")
    p = subprocess.run([sys.executable, '-I', '-B', '-c', adapter.BOOTSTRAP, str(pinned), str(tmp_path)],
                       cwd=decoy, env={**os.environ, 'PYTHONPATH': str(decoy)},
                       capture_output=True, text=True, timeout=30)
    assert p.returncode == 0, p.stderr
    assert p.stdout.strip() == 'PINNED AUDIT RAN'


def test_bootstrap_refuses_wrong_module_identity(adapter, tmp_path):
    pinned = tmp_path / 'source'
    _package(pinned, "__file__ = '/outside/__init__.py'\n")
    p = subprocess.run([sys.executable, '-I', '-B', '-c', adapter.BOOTSTRAP, str(pinned), str(tmp_path)],
                       capture_output=True, text=True, timeout=30)
    assert p.returncode != 0
    assert 'Refusing non-pinned project import' in p.stderr
    assert 'PINNED AUDIT RAN' not in p.stdout


def test_git_environment_cannot_redirect_source(adapter, monkeypatch):
    monkeypatch.setenv('GIT_DIR', '/wrong/git')
    monkeypatch.setenv('GIT_WORK_TREE', '/wrong/tree')
    env = adapter.git_env()
    assert 'GIT_DIR' not in env and 'GIT_WORK_TREE' not in env
    assert env['GIT_NO_REPLACE_OBJECTS'] == '1'


def test_cli_missing_input_exits_two_and_does_not_create_output(tmp_path):
    output = tmp_path / 'audit output'
    p = subprocess.run([sys.executable, '-I', '-B', str(REPO / 'scripts/audit_learnability_return.py'),
                        '--evidence-root', str(tmp_path), '--output', str(output)],
                       capture_output=True, text=True, timeout=30)
    assert p.returncode == 2
    assert 'PREREQUISITE:' in p.stderr and 'raw input missing' in p.stderr
    assert not output.exists()
