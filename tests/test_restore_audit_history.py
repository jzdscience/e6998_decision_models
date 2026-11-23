"""History restoration must preserve a clean publication ancestry and reject changed inputs."""
import hashlib
import importlib.util
import os
from pathlib import Path
import subprocess

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/restore_audit_history.py'
spec = importlib.util.spec_from_file_location('restore_audit_history', SCRIPT)
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


def git(repo, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    return subprocess.check_output(['git', '-C', str(repo), *args], env=env, stderr=subprocess.PIPE)


def init(repo, content):
    repo.mkdir()
    git(repo, 'init', '-b', 'main')
    git(repo, 'config', 'user.name', 'Fixture Author')
    git(repo, 'config', 'user.email', 'fixture@example.invalid')
    (repo / 'source.py').write_text(content)
    git(repo, 'add', '.')
    git(repo, 'commit', '-qm', 'Fixture source')
    return git(repo, 'rev-parse', 'HEAD').decode().strip()


@pytest.fixture
def inputs(tmp_path):
    historical, target = tmp_path / 'old source', tmp_path / 'new source'
    old = init(historical, 'ORIGINAL = 1\n')
    current = init(target, 'CURRENT = 2\n')
    bundle = tmp_path / 'source history.bundle'
    git(historical, 'bundle', 'create', str(bundle), 'main')
    manifest = {'required_commits': [old], 'bundle_heads': {'refs/heads/main': old},
                'sha256': hashlib.sha256(bundle.read_bytes()).hexdigest(), 'bytes': bundle.stat().st_size}
    return target, bundle, manifest, old, current


def test_restore_keeps_new_ancestry_refs_index_and_local_edits(inputs, monkeypatch):
    target, bundle, manifest, old, current = inputs
    (target / 'source.py').write_text('LOCAL EDIT\n')
    (target / 'untracked.txt').write_text('keep')
    before = r.state(target)
    monkeypatch.setenv('GIT_DIR', '/nonexistent/ambient-redirect')
    result = r.restore(target, bundle, manifest)
    assert result['status'] == 'PASS' and result['required_commits_verified'] == 1
    assert r.state(target) == before
    assert git(target, 'show', old + ':source.py') == b'ORIGINAL = 1\n'
    assert git(target, 'rev-list', '--all').decode().splitlines() == [current]
    assert git(target, 'rev-list', '--count', 'HEAD').strip() == b'1'
    assert (target / 'source.py').read_text() == 'LOCAL EDIT\n'
    assert (target / 'untracked.txt').read_text() == 'keep'
    assert r.restore(target, bundle, manifest) == result
    assert r.state(target) == before


@pytest.mark.parametrize('damage', ['sha', 'truncated', 'heads', 'missing-commit'])
def test_invalid_bundle_is_rejected_before_import(inputs, damage):
    target, bundle, manifest, old, _ = inputs
    if damage == 'sha':
        manifest['sha256'] = '0' * 64
    elif damage == 'truncated':
        bundle.write_bytes(bundle.read_bytes()[:-10])
    elif damage == 'heads':
        manifest['bundle_heads'] = {'refs/heads/unexpected': old}
    else:
        manifest['required_commits'] = ['1' * 40]
    before = r.state(target)
    with pytest.raises(r.RestoreError):
        r.restore(target, bundle, manifest)
    assert r.state(target) == before
    assert r.git(target, 'cat-file', '-e', old + '^{commit}', check=False).returncode != 0


def test_status_inspection_never_refreshes_index(inputs):
    target, bundle, manifest, _, _ = inputs
    source = target / 'source.py'
    os.utime(source, ns=(source.stat().st_atime_ns, source.stat().st_mtime_ns + 1_000_000_000))
    index = target / '.git/index'
    before = index.read_bytes()
    r.restore(target, bundle, manifest)
    assert index.read_bytes() == before
