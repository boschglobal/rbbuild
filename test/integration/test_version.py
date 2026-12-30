# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# The version of rbbuild itself, shown by a copy of the package in a source
# checkout and in an installation.

import os
import re
import shutil
import subprocess
import sys

from pathlib import Path

import git
import pytest


_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def suite(tmp_path):
    root = tmp_path / 'suite'
    for folder in ('rbbuild', 'share'):
        shutil.copytree(_ROOT / folder, root / folder,
                        ignore=shutil.ignore_patterns('__pycache__'))
    return root


def _version(root: Path, module: str = 'rbbuild', **environment) -> str:
    env = {k: v for k, v in os.environ.items()
           if k not in ('BRANCH_NAME', 'BUILD_NUMBER', 'GITHUB_RUN_NUMBER')}
    env |= {'PYTHONPATH': str(root), 'HOME': str(root), 'USERPROFILE': str(root)}
    result = subprocess.run([sys.executable, '-m', module, '--version'],
                            cwd=root, env=env | environment,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    assert result.returncode == 0, result.stdout
    return result.stdout.strip()


@pytest.mark.trace('SPEC-3208')
@pytest.mark.parametrize('version, environment, expected', [
    ('6.1', {}, r'6\.1\.\d+\.0'),
    ('6.1.dev1', {}, r'6\.1\.\d+\.0\.dev1\+my\.branch'),
    ('6.1.dev1', {'BRANCH_NAME': 'main', 'BUILD_NUMBER': '7'}, r'6\.1\.\d+\.7\.dev1\+main'),
])
def test_version_of_checkout(suite, version, environment, expected):
    (suite / 'pyproject.toml').write_text(
        f"[project]\nname = 'rbbuild'\nversion = '{version}'\n")
    with git.Repo.init(suite, initial_branch='my_branch') as repo:
        repo.create_remote('origin', 'https://git.example.com/rbbuild.git')

    assert re.fullmatch(expected, _version(suite, **environment))


@pytest.mark.trace('SPEC-3208')
@pytest.mark.parametrize('module', ['rbbuild', 'rbbuild.pkq'])
@pytest.mark.parametrize('version', ['6.1.3200.0', '6.1.3180.0.dev1+my.branch'])
def test_version_of_installation(suite, module, version):
    metadata = suite / f'rbbuild-{version}.dist-info/METADATA'
    metadata.parent.mkdir()
    metadata.write_text(f'Metadata-Version: 2.4\nName: rbbuild\nVersion: {version}\n')

    assert _version(suite, module) == version
