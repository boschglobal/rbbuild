# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import subprocess

from unittest.mock import MagicMock

import pytest

from rbbuild.buildsystem.npm import NPM


@pytest.mark.parametrize('offline', [False, True])
def test_npm_offline(tmp_path, monkeypatch, offline):
    monkeypatch.delenv('npm_config_offline', raising=False)
    environs = []
    monkeypatch.setattr(subprocess, 'run', lambda argv, env, **kwargs: (
        environs.append(env) or MagicMock(returncode=0)))
    npm = NPM(paths=MagicMock(dist=tmp_path), op_mode=MagicMock(offline=offline))
    npm.fetch(MagicMock(), fi_hint=True)

    assert environs[0].get('npm_config_offline') == ('true' if offline else None)
