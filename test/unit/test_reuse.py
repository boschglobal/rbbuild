# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import sys

from types import SimpleNamespace

import pytest

from rbbuild.buildsystem.reuse import Reuse


def _reuse(tmp_path, returncode=0):
    calls = []

    def runner(argv, **kwargs):
        calls.append((argv, kwargs))
        return SimpleNamespace(returncode=returncode)

    return Reuse(paths=SimpleNamespace(source=tmp_path), runner=runner), calls


def test_runs_lint_in_source_folder(tmp_path):
    reuse, calls = _reuse(tmp_path)
    reuse.static_code_analysis()
    assert calls == [([sys.executable, '-m', 'reuse', 'lint'], {'cwd': tmp_path})]


def test_findings_raise(tmp_path):
    reuse, _ = _reuse(tmp_path, returncode=1)
    with pytest.raises(RuntimeError, match='error code 1'):
        reuse.static_code_analysis()


def test_not_installed_raises(tmp_path, monkeypatch):
    monkeypatch.setattr('importlib.util.find_spec', lambda name: None)
    reuse, calls = _reuse(tmp_path)
    with pytest.raises(RuntimeError, match='not installed'):
        reuse.static_code_analysis()
    assert calls == []
