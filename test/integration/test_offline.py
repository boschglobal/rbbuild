# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Work without a network connection (--offline).

import json
import os
import shutil
import subprocess

from pathlib import Path

import pytest

import rbbuild.buildsystem.pypa as pypa_mod


_PROFILE = '''
[profile]
import = 'standalone'

[settings]
channel = 'store'

[profile.services.store]
type        = '{type}'
auth-method = 'none'
url         = '{url}'

[profile.channels.store]
type           = 'rbbuild'
remote-service = 'store'
repository     = 'store'
permissions    = 'delete'

[profile.services.github]
type        = 'github'
auth-method = 'none'
url         = 'https://api.github.com/'

[profile.services.jira]
type        = 'jira'
auth-method = 'none'
url         = 'https://jira.example.com/'

[profile.issuetracker.PROJECT]
remote-service = 'jira'
'''

_PROJECT = '''
[project]
name    = '{name}'
version = '{version}'

[packaging.data]
files = ['data.txt']
'''

_CACHED = ['1.0.0.0', '2.0.0.0']


class Cache:
    def __init__(self, rbbuild, root: Path):
        self.rbbuild = rbbuild
        self.root = root
        self.path = rbbuild.user_home / '.cache/rbbuild/dist'


    def write_profile(self, service: str, url: str):
        folder = self.rbbuild.user_home / '.config/rbbuild/profiles/demo'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'demo.toml').write_text(_PROFILE.format(type=service, url=url))


    # Builds a package and returns its folder
    def build(self, version: str) -> Path:
        folder = self.root / f'lib-{version}'
        folder.mkdir()
        (folder / 'rbbuild.toml').write_text(_PROJECT.format(name='lib', version=version))
        (folder / 'data.txt').write_text(version)
        git = ['git', '-C', str(folder), '-c', 'user.name=Test', '-c', 'user.email=test@example.com']
        for args in (['init', '-q'], ['remote', 'add', 'origin', 'https://github.com/my-org/lib.git'],
                     ['add', '.'], ['commit', '-q', '-m', version]):
            subprocess.run([*git, *args], check=True)
        self.rbbuild.workdir = folder
        self.rbbuild.run(['-sbp'])
        return folder


    def files(self) -> list:
        return sorted(str(path.relative_to(self.path)) for path in self.path.rglob('*'))


# The versions of the package lib are in the download cache of a server. A
# request to a server fails, since requests_mock has no answer for it.
@pytest.fixture
def cache(rbbuild_empty, tmp_path, monkeypatch, requests_mock):
    for variable in ('BRANCH_NAME', 'RBB_CHANNEL', 'BUILD_NUMBER', 'GITHUB_RUN_NUMBER', 'RBB_DIST_PATH'):
        monkeypatch.delenv(variable, raising=False)
    cache = Cache(rbbuild_empty, tmp_path)
    (tmp_path / 'store').mkdir()
    cache.write_profile('local_file_service', f'file:{tmp_path}/store')
    (rbbuild_empty.user_home / '.config/rbbuild/rbbuild.toml').write_text(
        "[settings]\nprofile = 'demo'\n")
    for version in _CACHED:
        cache.build(version)
        rbbuild_empty.run(['--publish'])
    shutil.copytree(tmp_path / 'store', cache.path)
    cache.write_profile('artifactory', 'https://store.example.com/')
    yield cache
    assert requests_mock.call_count == 0


def _write_dependency(cache, entry: str) -> Path:
    app = cache.root / 'app'
    app.mkdir()
    (app / 'rbbuild.toml').write_text(
        f"[project]\nname = 'app'\n\n[[dependencies]]\ndeps = ['{entry}']\n")
    cache.rbbuild.workdir = app
    return app


@pytest.mark.trace('SPEC-0008')
def test_packages_of_cache(cache, pkq_empty):
    files = cache.files()

    app = _write_dependency(cache, 'lib')
    cache.rbbuild.run(['-FI', '--offline'])
    assert [path.read_text() for path in (app / 'staging').rglob('data.txt')] == ['2.0.0.0']

    pkq_empty.run(['--offline', '-l'])
    assert '[*] lib' in pkq_empty.read_console()
    pkq_empty.run(['--offline', '-l', 'lib'])
    console = pkq_empty.read_console()
    assert all(f'lib-{version}' in console for version in _CACHED)
    assert cache.files() == files


@pytest.mark.trace('SPEC-0008')
def test_promote_from_cache(cache, promote_empty):
    promote_empty.run(['--offline', '-m', 'store:local', 'lib-1.0.0.0'])

    local = promote_empty.user_home / '.cache/rbbuild/local'
    assert [path.read_text() for path in local.rglob('data.txt')] == ['1.0.0.0']


@pytest.mark.trace('SPEC-0008')
@pytest.mark.parametrize('args', [
    ['--jql', 'PROJECT:status=Open'],
    ['--changelog', 'PROJECT:1.0'],
    ['--jira-releases', 'PROJECT'],
    ['lib-1.0.0.0..2.0.0.0', '--diff-mode', 'commits'],
])
def test_query_that_needs_a_server(cache, pkq_empty, args):
    with pytest.raises(ConnectionError, match='--offline'):
        pkq_empty.run(['--offline', *args])


_NOT_FOUND = r'lib-3.0.0.0.* in the download cache \(--offline\)'


@pytest.mark.trace('SPEC-0017')
@pytest.mark.parametrize('args', [
    ['-l', 'lib-3.0.0.0'],
    ['--tree', 'lib-3.0.0.0'],
    ['lib-3.0.0.0', '--manifest'],
    ['-r', 'lib-1.0.0.0', 'lib-3.0.0.0'],
])
def test_missing_package_of_query(cache, pkq_empty, args):
    with pytest.raises(RuntimeError):
        pkq_empty.run(['--offline', *args])
    assert 'lib-3.0.0.0 in the download cache (--offline)' in pkq_empty.read_console()


@pytest.mark.trace('SPEC-0017')
def test_missing_package(cache, pkq_empty, promote_empty):
    _write_dependency(cache, 'lib-3.0.0.0')
    with pytest.raises(RuntimeError, match=_NOT_FOUND):
        cache.rbbuild.run(['-FI', '--offline'])
    with pytest.raises(LookupError, match=_NOT_FOUND):
        promote_empty.run(['--offline', '-m', 'store:local', 'lib-3.0.0.0'])
    with pytest.raises(LookupError, match=r'store:other in the download cache \(--offline\)'):
        cache.rbbuild.run(['--offline', '--delete', 'store:other'])
    with pytest.raises(LookupError, match=_NOT_FOUND):
        pkq_empty.run(['--offline', 'lib-1.0.0.0..3.0.0.0'])


@pytest.mark.trace('SPEC-0017')
def test_missing_file(cache):
    _write_dependency(cache, 'lib-1.0.0.0')
    next(cache.path.rglob('1.0.0.0/data.txt')).unlink()
    with pytest.raises(LookupError, match=r'data.txt of lib-1.0.0.0 .*\(--offline\)'):
        cache.rbbuild.run(['-FI', '--offline'])


@pytest.mark.trace('SPEC-0018')
def test_changes_of_server(cache, promote_empty):
    folder = cache.build('3.0.0.0')
    for args in (['--publish'],
                 ['--upload', 'store:lib-3.0.0.0', str(folder / 'data.txt')],
                 ['--delete', 'store:lib-1.0.0.0']):
        with pytest.raises(ConnectionError, match='store cannot be changed with --offline'):
            cache.rbbuild.run(['--offline', *args])
    cache.rbbuild.run(['--offline', '--publish', '-C', 'local'])
    with pytest.raises(ConnectionError, match='store cannot be changed with --offline'):
        promote_empty.run(['--offline', '-m', 'local:store', 'local:lib-3.0.0.0'])


@pytest.mark.trace('SPEC-0018')
def test_changes_of_local_file_service(cache):
    cache.build('3.0.0.0')
    cache.rbbuild.run(['--publish', '-C', 'local', '--offline'])

    local = cache.rbbuild.user_home / '.cache/rbbuild/local'
    assert [path.read_text() for path in local.rglob('data.txt')] == ['3.0.0.0']


@pytest.mark.trace('SPEC-0019')
@pytest.mark.parametrize('options, offline', [([], None), (['--offline'], '1')])
def test_uv(cache, monkeypatch, options, offline):
    monkeypatch.delenv('UV_OFFLINE', raising=False)
    environs = []
    monkeypatch.setattr(pypa_mod.PyPA, '_execute', lambda self, argv, input=None, environ=None: (
        environs.append(environ)))
    app = _write_dependency(cache, 'lib')
    (app / 'rbbuild.toml').unlink()
    (app / 'pyproject.toml').write_text(
        "[project]\nname = 'app'\nversion = '1.0'\ndependencies = ['example']\n")
    cache.rbbuild.run(['-FI', *options])

    assert environs
    assert {environ.get('UV_OFFLINE') for environ in environs} == {offline}


@pytest.mark.trace('SPEC-0019')
@pytest.mark.parametrize('options, offline', [([], ''), (['--offline'], 'true')])
def test_npm(cache, monkeypatch, options, offline):
    monkeypatch.delenv('npm_config_offline', raising=False)
    bin_path = cache.root / 'bin'
    bin_path.mkdir()
    (bin_path / 'npm').write_text('#!/bin/sh\necho "$1:$npm_config_offline" >> npm.txt\n')
    (bin_path / 'npm').chmod(0o755)
    monkeypatch.setenv('PATH', str(bin_path), prepend=os.pathsep)
    app = _write_dependency(cache, 'lib')
    (app / 'rbbuild.toml').write_text("[project]\nname = 'app'\n")
    (app / 'package.json').write_text(json.dumps({'name': 'app'}))
    cache.rbbuild.run(['-F', *options])

    assert (app / 'npm.txt').read_text().split() == [f'install:{offline}']
