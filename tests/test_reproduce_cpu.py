"""scripts/reproduce_cpu.sh must name a missing 9B serving input, and --strict must fail on it.

Runs only the targeted step against an empty evidence root, so it needs no external artifacts and no
GPU, and it never reaches an audit or a tracked file.
"""
import os
import subprocess
import sys

import pytest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def _run(tmp_path, *args):
    env = {**os.environ, "EVIDENCE_ROOT": str(tmp_path / "evidence"), "DECISION_PYTHON": sys.executable,
           "TMPDIR": str(tmp_path)}
    (tmp_path / "evidence/records/bundles").mkdir(parents=True, exist_ok=True)
    return subprocess.run(["bash", str(REPO / "scripts/reproduce_cpu.sh"), *args], cwd=tmp_path, env=env,
                          capture_output=True, text=True, timeout=180)


def test_missing_9b_inputs_are_named_in_a_visible_skip(tmp_path):
    relaxed = _run(tmp_path, "--only", "audits-9b")
    assert relaxed.returncode == 0, relaxed.stdout + relaxed.stderr
    assert "SKIP: 9B serving study: raw inputs missing" in relaxed.stdout
    assert "upgrade-formal-20261109-9baeca3eb7f8.zip" in relaxed.stdout
    assert "holdout_gold.json" in relaxed.stdout


def test_missing_9b_inputs_fail_strict_mode(tmp_path):
    strict = _run(tmp_path, "--strict", "--only", "audits-9b")
    assert strict.returncode == 1, strict.stdout + strict.stderr
    assert "FAIL (strict, would skip): 9B serving study" in strict.stdout
    assert "Failed: strict: 9B serving study" in strict.stdout


def test_only_rejects_unknown_steps(tmp_path):
    result = _run(tmp_path, "--only", "everything")
    assert result.returncode == 2
    assert "unknown step" in result.stderr


def test_missing_learnability_input_is_visible_skip(tmp_path):
    result = _run(tmp_path, '--only', 'audits-learnability')
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'SKIP: PREREQUISITE: ANLI learnability: raw input missing' in result.stdout
    assert 'anli-learnability-complete-20261115-08d88006855a.zip' in result.stdout


def test_missing_learnability_input_fails_strict(tmp_path):
    result = _run(tmp_path, '--strict', '--only', 'audits-learnability')
    assert result.returncode == 1, result.stdout + result.stderr
    assert 'FAIL (strict, would skip): PREREQUISITE: ANLI learnability' in result.stdout
    assert 'Failed: strict:' in result.stdout


def test_learnability_audit_failure_is_not_skipped_in_relaxed_mode(tmp_path, monkeypatch):
    # An adapter that exits 1 must fail the driver, even without --strict.
    source = REPO
    checkout = tmp_path / 'isolated source'
    (checkout / 'scripts').mkdir(parents=True)
    (checkout / 'scripts/reproduce_cpu.sh').write_bytes((source / 'scripts/reproduce_cpu.sh').read_bytes())
    (checkout / 'scripts/audit_learnability_return.py').write_text("print('FAIL: non-PASS audit')\nraise SystemExit(1)\n")
    monkeypatch.setitem(globals(), 'REPO', checkout)
    result = _run(tmp_path, '--only', 'audits-learnability')
    assert result.returncode == 1
    assert 'Failed: ANLI learnability audit' in result.stdout
    assert 'SKIP:' not in result.stdout


def test_paper_requires_explicit_source_directory(tmp_path):
    result = _run(tmp_path, '--only', 'paper')
    assert result.returncode == 2
    assert 'paper step requires --paper-dir' in result.stderr


def test_paper_rejects_missing_source_directory(tmp_path):
    result = _run(tmp_path, '--only', 'paper', '--paper-dir', str(tmp_path / 'missing'))
    assert result.returncode == 2
    assert '--paper-dir directory does not exist' in result.stderr


@pytest.mark.parametrize("use_symlink", [False, True])
def test_external_paper_path_with_spaces_builds_only_a_temporary_copy(tmp_path, monkeypatch, use_symlink):
    paper = tmp_path / 'external paper'
    paper.mkdir()
    source = 'test manuscript source\n'
    (paper / 'main.tex').write_text(source)
    binaries = tmp_path / 'fake-tex-bin'
    binaries.mkdir()
    # These shell doubles test invocation and isolation, not scientific/PDF correctness.
    for name in ['pdflatex', 'bibtex']:
        tool = binaries / name
        tool.write_text('#!/bin/sh\nprintf "ok\\n" > main.log\nprintf "test PDF\\n" > main.pdf\n')
        tool.chmod(0o755)
    monkeypatch.setenv('PATH', str(binaries) + os.pathsep + os.environ['PATH'])
    supplied = paper
    if use_symlink:
        supplied = tmp_path / 'paper link'
        supplied.symlink_to(paper, target_is_directory=True)
    result = _run(tmp_path, '--strict', '--only', 'paper', '--paper-dir', supplied.name)
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'OK, built' in result.stdout
    assert (paper / 'main.tex').read_text() == source
    assert not (paper / 'main.pdf').exists()
    assert not (paper / 'main.log').exists()


def test_paper_copy_failure_prevents_compilation(tmp_path, monkeypatch):
    paper = tmp_path / 'paper'
    paper.mkdir()
    (paper / 'main.tex').write_text('source')
    binaries = tmp_path / 'bin'
    binaries.mkdir()
    for name, body in {
        'cp': 'exit 1',
        'pdflatex': 'touch "$COMPILE_MARKER"',
        'bibtex': 'exit 0',
    }.items():
        tool = binaries / name
        tool.write_text('#!/bin/sh\n' + body + '\n')
        tool.chmod(0o755)
    marker = tmp_path / 'compile-called'
    monkeypatch.setenv('COMPILE_MARKER', str(marker))
    monkeypatch.setenv('PATH', str(binaries) + os.pathsep + os.environ['PATH'])
    result = _run(tmp_path, '--strict', '--only', 'paper', '--paper-dir', str(paper))
    assert result.returncode == 1, result.stdout + result.stderr
    assert 'Failed: paper build' in result.stdout
    assert not marker.exists()
