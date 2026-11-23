#!/usr/bin/env python3
"""Verify and import external audit-source objects without creating Git refs.

The course repository has a new root history. Its original audits still verify exact
historical commits. This restores those objects locally from the pinned external
bundle; they remain outside the ancestry of the course main branch.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


class RestoreError(RuntimeError):
    pass


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    env['GIT_NO_REPLACE_OBJECTS'] = '1'
    env['GIT_OPTIONAL_LOCKS'] = '0'
    p = subprocess.run(['git', '-C', str(repo), *args], env=env,
                       capture_output=True, timeout=120)
    if check and p.returncode:
        raise RestoreError(p.stderr.decode(errors='replace').strip() or 'Git command failed')
    return p


def state(repo: Path) -> dict:
    index = Path(git(repo, 'rev-parse', '--git-path', 'index').stdout.decode().strip())
    if not index.is_absolute():
        index = repo / index
    return {
        'head': git(repo, 'rev-parse', '--verify', 'HEAD', check=False).stdout,
        'symbolic_head': git(repo, 'symbolic-ref', '-q', 'HEAD', check=False).stdout,
        'refs': git(repo, 'for-each-ref', '--format=%(objectname) %(refname)').stdout,
        'status': git(repo, 'status', '--porcelain=v1', '-z', '--untracked-files=all').stdout,
        'index': index.read_bytes() if index.exists() else None,
    }


def require_commits(repo: Path, commits: list[str]) -> None:
    for commit in commits:
        if git(repo, 'cat-file', '-e', commit + '^{commit}', check=False).returncode:
            raise RestoreError('Bundle does not provide required commit: ' + commit)


def restore(repo: Path, bundle: Path, manifest: dict) -> dict:
    repo, bundle = repo.resolve(), bundle.resolve()
    if not bundle.is_file():
        raise RestoreError('Missing external source bundle: ' + str(bundle))
    commits = manifest['required_commits']
    if not commits or any(not re.fullmatch(r'[0-9a-f]{40}', c) for c in commits):
        raise RestoreError('Invalid required-commit manifest')
    before = state(repo)
    with tempfile.TemporaryDirectory(prefix='audit-source-restore-') as temporary:
        work = Path(temporary)
        frozen = work / 'source.bundle'
        # Verify and import the same private copy, even if the input path is later replaced.
        shutil.copyfile(bundle, frozen)
        digest = hashlib.sha256(frozen.read_bytes()).hexdigest()
        if frozen.stat().st_size != manifest['bytes'] or digest != manifest['sha256']:
            raise RestoreError('External source bundle SHA-256 or byte count differs from the manifest')
        verification = work / 'verification.git'
        verification.mkdir()
        git(verification, 'init', '--bare', '--quiet')
        git(verification, 'bundle', 'verify', str(frozen))
        heads = {}
        for line in git(verification, 'bundle', 'list-heads', str(frozen)).stdout.decode().splitlines():
            commit, name = line.split(' ', 1)
            heads[name] = commit
        if heads != manifest['bundle_heads']:
            raise RestoreError('Bundle head inventory differs from the manifest')
        git(verification, 'bundle', 'unbundle', str(frozen))
        require_commits(verification, commits)
        # unbundle imports objects and prints advertised refs; it does not update refs.
        git(repo, 'bundle', 'unbundle', str(frozen))
        require_commits(repo, commits)
    if state(repo) != before:
        raise RestoreError('Repository HEAD, refs, index or working-tree status changed during restore')
    return {'status': 'PASS', 'bundle_sha256': digest, 'required_commits_verified': len(commits),
            'refs_unchanged': True, 'head_unchanged': True, 'index_unchanged': True,
            'working_tree_status_unchanged': True}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo-root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--bundle', type=Path)
    args = parser.parse_args()
    repo = args.repo_root.resolve()
    manifest = json.loads((repo / 'records/AUDIT_SOURCE_HISTORY.json').read_text())
    bundle = args.bundle or repo.parent / 'materials/artifacts' / manifest['archive']
    try:
        result = restore(repo, bundle, manifest)
    except (RestoreError, OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        print('FAIL: ' + str(exc))
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
