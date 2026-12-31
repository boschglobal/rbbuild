# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# The tools of the suite, CI, credentials, offline work, completion,
# installation, and licenses.

import importlib.metadata
import io
import json
import os
import shutil
import subprocess
import sys
import sysconfig
import tarfile
import tomllib

from pathlib import Path

import pytest

from packaging.requirements import Requirement

import rbbuild.__main__ as rbbuild_mod
import rbbuild.pkq      as pkq_mod
import rbbuild.promote  as promote_mod
import rbbuild.rbbconf  as rbbconf_mod
import rbbuild.rbfoss   as rbfoss_mod

from rbbuild.librbb.term import term


_REPOSITORY = Path(__file__).resolve().parents[2]
_PYPROJECT = tomllib.loads((_REPOSITORY / 'pyproject.toml').read_text(encoding='utf-8'))

_TOOLS = ('rbbuild', 'pkq', 'promote', 'rbbconf', 'rbfoss', 'rbreq', 'rbbuild-gui')

# The build script writes a file of the build folder, which is packaged
_PROJECT = '''
[project]
name    = 'demo'
version = '1.0'

[rbbuild]
build-scripts = ['build.py']
{rbbuild}

[packaging.out]
files = ['$OBJ/out.txt']
'''

_BUILD_SCRIPT = f'''#!{sys.executable}
import os
from pathlib import Path
(Path(os.environ['RBB_BUILD_PATH']) / 'out.txt').write_text('out')
'''

_CI_PROFILE = '''
[settings]
channel = 'store'
ci      = 'main'

[profile.supplier]
name = 'Example'

[profile.services.store]
type        = 'local_file_service'
auth-method = 'none'
url         = 'file:{root}/store'

[profile.channels.store]
type           = 'rbbuild'
remote-service = 'store'
repository     = 'store'

[profile.services.ci]
type        = '{ci}'
auth-method = 'none'
url         = 'https://ci.example.com/'

[profile.ci.main]
remote-service = 'ci'
'''

_CI_VARIABLES = ('BUILD_NUMBER', 'BUILD_URL', 'GITHUB_RUN_NUMBER', 'GITHUB_SERVER_URL',
                 'GITHUB_REPOSITORY', 'GITHUB_RUN_ID', 'BRANCH_NAME', 'RBB_CHANNEL',
                 'RBB_CREDENTIALS')

_skip_on_windows = pytest.mark.skipif(
    sys.platform == 'win32', reason='build scripts and bash need a POSIX system')


@pytest.fixture(autouse=True)
def _no_ci(monkeypatch):
    for variable in _CI_VARIABLES:
        monkeypatch.delenv(variable, raising=False)


def _write_project(workdir: Path, rbbuild: str = ''):
    (workdir / 'rbbuild.toml').write_text(_PROJECT.format(rbbuild=rbbuild))
    script = workdir / 'build.py'
    script.write_text(_BUILD_SCRIPT)
    script.chmod(0o755)


def _manifest(workdir: Path) -> dict:
    manifests = list(workdir.glob('obj/none-any/demo-*-manifest.json'))
    assert len(manifests) == 1
    return json.loads(manifests[0].read_text())['package']


def _write_profile(user_home: Path, name: str, text: str):
    profile = user_home / f'.config/rbbuild/profiles/{name}/{name}.toml'
    profile.parent.mkdir(parents=True)
    profile.write_text(text)


@pytest.mark.trace('SPEC-0001')
def test_tools_of_the_suite():
    assert sorted(_PYPROJECT['project']['scripts']) == sorted(_TOOLS)


@_skip_on_windows
@pytest.mark.trace('SPEC-0002')
def test_order_of_actions(rbbuild_empty):
    _write_project(rbbuild_empty.workdir)
    rbbuild_empty.run(['-p', '-b', '-s'])
    components = [c['name'] for c in _manifest(rbbuild_empty.workdir)['components']]
    assert 'out' in components


@_skip_on_windows
@pytest.mark.trace('SPEC-0002')
@pytest.mark.parametrize('actions, built', [
    ('', True),
    ("actions = ['setup']", False),
])
def test_default_actions(rbbuild_empty, actions, built):
    _write_project(rbbuild_empty.workdir, actions)
    rbbuild_empty.run([])
    assert (rbbuild_empty.workdir / 'obj/none-any/out.txt').exists() == built


@pytest.mark.trace('SPEC-0004')
@pytest.mark.parametrize('module, args', [
    (rbbuild_mod, []),
    (pkq_mod, ['-l']),
    (promote_mod, ['-m', 'a:b', 'pkg-1.0']),
    (rbbconf_mod, ['-g']),
    (rbfoss_mod, []),
])
def test_error_exits_with_status_1(module, args, user_home_empty, source_path,
                                   monkeypatch):
    output = io.StringIO()
    monkeypatch.setattr(term, 'log_file', output)
    monkeypatch.setattr(term, 'out_file', output)
    monkeypatch.chdir(source_path)
    monkeypatch.setattr(sys, 'argv', ['tool', '-P', 'missing', *args])
    with pytest.raises(SystemExit) as ex:
        module.run()
    assert ex.value.code == 1
    assert 'Could not find profile missing' in output.getvalue()


@_skip_on_windows
@pytest.mark.trace('SPEC-0005', 'SPEC-0006', 'SPEC-5102', 'SPEC-5204')
@pytest.mark.parametrize('ci, variables, build, url', [
    ('jenkins',
     {'BUILD_NUMBER': '42', 'BUILD_URL': 'https://ci.example.com/job/demo/42/'},
     '42', 'https://ci.example.com/job/demo/42/'),
    ('github_actions',
     {'GITHUB_RUN_NUMBER': '7', 'GITHUB_SERVER_URL': 'https://github.com',
      'GITHUB_REPOSITORY': 'example/demo', 'GITHUB_RUN_ID': '99'},
     '7', 'https://github.com/example/demo/actions/runs/99'),
])
def test_build_in_ci(rbbuild_empty, user_home_empty, tmp_path, monkeypatch,
                     ci, variables, build, url):
    _write_profile(user_home_empty, 'ci',
                   _CI_PROFILE.replace('{root}', str(tmp_path)).replace('{ci}', ci))
    for variable, value in {**variables, 'BRANCH_NAME': 'feature/x'}.items():
        monkeypatch.setenv(variable, value)
    workdir = rbbuild_empty.workdir
    _write_project(workdir)
    git = ['git', '-C', str(workdir), '-c', 'user.name=Test', '-c', 'user.email=test@example.com']
    subprocess.run([*git, 'init', '-q', '-b', 'main'], check=True)
    subprocess.run([*git, 'remote', 'add', 'origin', 'https://git.example.com/demo.git'], check=True)
    subprocess.run([*git, 'add', '.'], check=True)
    subprocess.run([*git, 'commit', '-q', '-m', 'Demo'], check=True)

    rbbuild_empty.run(['-P', 'ci', '-sbp'])

    package = _manifest(workdir)
    assert package['version_string'].split('.')[3] == build
    commit = subprocess.run([*git, 'rev-parse', 'HEAD'], check=True,
                            capture_output=True, text=True).stdout.strip()
    assert package['git'] == {'repo': 'https://git.example.com/demo.git',
                              'hash': commit, 'branch': 'feature/x'}
    assert package['build_url'] == url
    sbom = json.loads(next(workdir.glob('obj/none-any/demo-*-sbom.cdx.json')).read_text())
    assert sbom['metadata']['component']['externalReferences'] == [
        {'type': 'vcs', 'url': 'https://git.example.com/demo.git',
         'comment': f'hash {commit}, branch feature/x'},
        {'type': 'build-meta', 'url': url},
    ]


@pytest.mark.trace('SPEC-0007')
def test_credentials_from_environment(rbbconf_empty, monkeypatch):
    monkeypatch.setenv('RBB_CREDENTIALS', 'fake_artifactory:secret:me')
    rbbconf_empty.run(['-P', 'test', '-g', 'service'])
    console = rbbconf_empty.read_console()
    assert '[service.fake_artifactory]' in console
    assert "user = 'me'" in console

    monkeypatch.setenv('RBB_CREDENTIALS', 'unknown:secret')
    with pytest.raises(RuntimeError, match='remote service unknown is not configured'):
        rbbconf_empty.run(['-P', 'test', '-g', 'service'])


@pytest.mark.trace('SPEC-0007')
def test_credentials_in_project_files(rbbuild_empty):
    (rbbuild_empty.workdir / 'rbbuild.toml').write_text(
        "[service.local]\ncredentials = 'secret'\n")
    with pytest.raises(SyntaxError, match=r'\[service.local\] has credentials'):
        rbbuild_empty.run([])


@pytest.mark.trace('SPEC-0007')
def test_credentials_in_profile(rbbconf_empty, user_home_empty):
    _write_profile(user_home_empty, 'secret',
                   "[profile.services.store]\ntype = 'artifactory'\n"
                   "url = 'https://example.com/'\ncredentials = 'secret'\n")
    with pytest.raises(SyntaxError, match=r'\[profile.services.store\] has credentials'):
        rbbconf_empty.run(['-P', 'secret', '-g'])


# Only remote services fill the download cache; the server is faked
@pytest.mark.trace('SPEC-0008')
def test_offline(rbbuild_empty, requests_mock, tmp_path):
    archive = tmp_path / 'lib-1.0.tar.gz'
    (tmp_path / 'lib.txt').write_text('lib')
    with tarfile.open(archive, 'w:gz') as tar:
        tar.add(tmp_path / 'lib.txt', arcname='lib.txt')
    url = 'https://downloads.example.com/lib-1.0.tar.gz'
    requests_mock.get(url, content=archive.read_bytes())
    requests_mock.head(url, headers={'Content-Length': str(archive.stat().st_size)})
    workdir = rbbuild_empty.workdir
    (workdir / 'deps.json').write_text(json.dumps({'/': {'deps': [url]}}))
    rbbuild_empty.run(['-F'])
    calls = requests_mock.call_count
    assert calls > 0

    rbbuild_empty.run(['-FI', '--offline'])

    assert requests_mock.call_count == calls
    assert list(workdir.glob('staging/**/lib.txt'))


@_skip_on_windows
@pytest.mark.skipif(shutil.which('bash') is None, reason='bash not available')
@pytest.mark.trace('SPEC-0009')
@pytest.mark.parametrize('words, expected', [
    ('rbbuild --pub', '--publish'),
    ('pkq --diff-mode ', 'commits'),
    ('rbbuild -P ', 'standalone'),
    ('rbbconf -P test -l ', 'channels'),
    ('rbbuild -P test -C ', 'example-development'),
    ('rbbconf -s rbreq.', 'rbreq.max-line='),
    ('rbbconf --sou', '--source-path'),
    ('rbreq --ret', '--retire'),
    ('rbreq SPEC-420', 'SPEC-4201'),
])
def test_bash_completion(user_home_empty, words, expected):
    script = _REPOSITORY / 'share/bash-completion/completions/rbbuild'
    tool = words.split()[0]
    function = '_rbbuild' if tool == 'rbbuild' else f'_{tool}'
    command = (f'source {script}; COMP_WORDS=({words}); '
               f'COMP_CWORD={len(words.split()) - (0 if words.endswith(" ") else 1)}; '
               f'{"COMP_WORDS+=(\"\"); " if words.endswith(" ") else ""}'
               f'{function}; printf "%s\\n" "${{COMPREPLY[@]}}"')
    env = {**os.environ, 'HOME': str(user_home_empty),
           'PATH': f'{Path(sys.executable).parent}{os.pathsep}{os.environ["PATH"]}'}
    result = subprocess.run(['bash', '-c', command], env=env, check=True,
                            capture_output=True, text=True)
    assert expected in result.stdout.split()


# Editable, as in the developer setup. The packages that rbbuild depends on
# come from the current environment, so that no network is needed.
@pytest.mark.trace('SPEC-0012')
@pytest.mark.parametrize('installer', ['uv', 'pip'])
def test_install(installer, tmp_path, user_home_empty):
    venv = tmp_path / 'venv'
    subprocess.run([sys.executable, '-m', 'venv', str(venv)], check=True)
    bindir = venv / ('Scripts' if sys.platform == 'win32' else 'bin')
    python = bindir / ('python.exe' if sys.platform == 'win32' else 'python')
    purelib = subprocess.run([str(python), '-c', 'import sysconfig; print(sysconfig.get_path("purelib"))'],
                             check=True, capture_output=True, text=True).stdout.strip()
    (Path(purelib) / 'dependencies.pth').write_text(sysconfig.get_path('purelib') + '\n')
    options = ['--no-deps', '--no-build-isolation', '-e', str(_REPOSITORY)]
    if installer == 'uv':
        subprocess.run(['uv', 'pip', 'install', '--python', str(python), *options], check=True)
    else:
        subprocess.run([str(python), '-m', 'pip', 'install', '-q', *options], check=True)

    env = {**os.environ, 'HOME': str(user_home_empty), 'USERPROFILE': str(user_home_empty)}
    for tool in _TOOLS[:-1]:
        result = subprocess.run([str(bindir / tool), '--help'], env=env,
                                capture_output=True, text=True)
        assert result.returncode == 0, result.stdout + result.stderr
    requires = importlib.metadata.distribution('rbbuild').metadata['Requires-Python']
    assert requires.replace(' ', '') == '>=3.14'


# Licenses as SPDX identifiers and as classifiers of the package metadata
_LICENSES = {
    'MIT', 'BSD-2-Clause', 'BSD-3-Clause', '0BSD', 'Apache-2.0', 'ISC',
    'PSF-2.0', 'Python-2.0', 'MPL-2.0', 'CC0-1.0', 'Unlicense',
    'LGPL-2.1-only', 'LGPL-2.1-or-later', 'LGPL-3.0-only', 'LGPL-3.0-or-later',
}
_CLASSIFIERS = {
    'MIT License', 'BSD License', 'Apache Software License', 'ISC License (ISCL)',
    'Python Software Foundation License', 'Mozilla Public License 2.0 (MPL 2.0)',
    'GNU Lesser General Public License v3 (LGPLv3)', 'Public Domain',
}
# The GPL of docutils only covers its Emacs mode, which is not installed
_EXCEPTIONS = {'docutils'}


def _license_ok(metadata) -> bool:
    expression = metadata.get('License-Expression')
    if expression:
        return any(all(part.strip('() ') in _LICENSES for part in alternative.split(' AND '))
                   for alternative in expression.split(' OR '))
    classifiers = [c.rsplit(' :: ', 1)[1] for c in metadata.get_all('Classifier') or []
                   if c.startswith('License ::')]
    if classifiers:
        return all(c in _CLASSIFIERS for c in classifiers)
    return (metadata.get('License') or '') in _LICENSES


@pytest.mark.trace('SPEC-0016')
def test_licenses_of_dependencies():
    project = _PYPROJECT['project']
    extras = project['optional-dependencies'].values()
    todo = [Requirement(r) for r in [*project['dependencies'], *sum(extras, [])]]
    for requirement in todo:
        importlib.metadata.distribution(requirement.name)
    found, failed = set(), []
    while todo:
        requirement = todo.pop()
        key = requirement.name.lower().replace('_', '-')
        if key in found:
            continue
        found.add(key)
        try:
            distribution = importlib.metadata.distribution(requirement.name)
        except importlib.metadata.PackageNotFoundError:
            # Not needed on this platform or in this version
            continue
        if key not in _EXCEPTIONS and not _license_ok(distribution.metadata):
            failed.append(requirement.name)
        todo.extend(r for r in map(Requirement, distribution.requires or [])
                    if r.marker is None or r.marker.evaluate({'extra': ''}))
    assert failed == []


@pytest.mark.trace('SPEC-0020')
def test_programs_are_an_extra():
    project = _PYPROJECT['project']
    extras = {extra: {Requirement(r).name for r in requirements}
              for extra, requirements in project['optional-dependencies'].items()}
    programs = {'uv', 'cmake', 'ninja', 'sphinx', 'ruff'}

    assert not programs & {Requirement(r).name for r in project['dependencies']}
    assert extras.keys() == {'tools', 'ui'}
    assert extras['tools'] == programs


# Programs of the test run, before a test changes PATH
_PATH = os.environ['PATH']


def _which(program: str) -> str:
    return shutil.which(program, path=_PATH)


# A project that needs all programs of the extra tools
def _write_project_with_programs(workdir: Path):
    (workdir / 'CMakeLists.txt').write_text(
        'cmake_minimum_required(VERSION 3.25)\nproject(demo LANGUAGES NONE)\n')
    (workdir / 'pyproject.toml').write_text(
        "[project]\nname = 'demo'\nversion = '1.0'\n\n"
        "[build-system]\nrequires = ['setuptools']\n"
        "build-backend = 'setuptools.build_meta'\n\n"
        "[tool.rbbuild]\nsca-tools = ['ruff']\ndocumentation-tools = ['sphinx']\n\n"
        "[tool.rbbuild.sphinx.manual]\nsourcedir = 'doc'\n")
    (workdir / 'doc').mkdir()
    (workdir / 'doc/index.rst').write_text('Manual\n======\n')


def _write_program(path: Path, script: str):
    path.write_text(f'#!/bin/sh\n{script}\n')
    path.chmod(0o755)


# rbbuild is installed in an environment without the extra tools.
# PATH only has the Python executable of the toolchain linux-native.
@pytest.fixture
def environment_without_programs(tmp_path, monkeypatch):
    bindir = tmp_path / 'environment/bin'
    bindir.mkdir(parents=True)
    path = tmp_path / 'path'
    path.mkdir()
    (path / 'python3.14').symlink_to(sys.executable)
    monkeypatch.setattr(sys, 'executable', str(bindir / 'python'))
    monkeypatch.setenv('PATH', str(path))
    return bindir


@_skip_on_windows
@pytest.mark.trace('SPEC-0022')
@pytest.mark.parametrize('options, program', [
    (['-FI'], 'uv'),
    (['-s', '-t', 'linux-native'], 'cmake'),
    (['-D'], 'sphinx-build'),
    (['--sca'], 'ruff'),
])
def test_missing_program(rbbuild_empty, environment_without_programs,
                         options, program):
    _write_project_with_programs(rbbuild_empty.workdir)
    with pytest.raises(Exception, match=rf'{program}.*rbbuild\[tools\]'):
        rbbuild_empty.run(options)


@_skip_on_windows
@pytest.mark.trace('SPEC-0022')
def test_missing_program_that_is_not_needed(rbbuild_empty, environment_without_programs):
    (rbbuild_empty.workdir / 'rbbuild.toml').write_text(
        "[project]\nname = 'demo'\nversion = '1.0'\n\n"
        "[packaging.readme]\nfiles = ['README.md']\n")
    (rbbuild_empty.workdir / 'README.md').write_text('demo\n')
    rbbuild_empty.run(['-FIsbp'])
    assert list(rbbuild_empty.workdir.glob('obj/*/demo-*-manifest.json'))


# The program logs its call and fails, which ends the action
@_skip_on_windows
@pytest.mark.trace('SPEC-0021')
@pytest.mark.parametrize('options, program', [
    (['-FI'], 'uv'),
    (['-s', '-t', 'linux-native'], 'cmake'),
    (['-D'], 'sphinx-build'),
    (['--sca'], 'ruff'),
])
def test_program_of_environment(rbbuild_empty, environment_without_programs,
                                tmp_path, options, program):
    _write_project_with_programs(rbbuild_empty.workdir)
    log = tmp_path / 'log'
    _write_program(environment_without_programs / 'ninja', 'exit 1')
    _write_program(environment_without_programs / program, f'echo called >> {log}\nexit 1')
    with pytest.raises(Exception):
        rbbuild_empty.run(options)
    assert log.exists()


@_skip_on_windows
@pytest.mark.trace('SPEC-0021')
def test_toolchain_python_of_environment(rbbuild_empty, environment_without_programs,
                                         tmp_path):
    (tmp_path / 'path/python3.14').rename(environment_without_programs / 'python3.14')
    log = tmp_path / 'log'
    _write_program(tmp_path / 'path/ninja', 'exit 1')
    _write_program(tmp_path / 'path/cmake', f'echo "$*" >> {log}')
    _write_project_with_programs(rbbuild_empty.workdir)
    rbbuild_empty.run(['-s', '-t', 'linux-native'])
    assert f'{environment_without_programs}/python3.14' in log.read_text()


# ninja is called by rbbuild and by CMake
@_skip_on_windows
@pytest.mark.skipif(shutil.which('ninja') is None or shutil.which('cmake') is None,
                    reason='CMake and Ninja are required')
@pytest.mark.trace('SPEC-0021')
def test_ninja_of_environment(rbbuild_empty, environment_without_programs, monkeypatch):
    for program in ('cmake', 'ninja'):
        (environment_without_programs / program).symlink_to(_which(program))
    (rbbuild_empty.workdir / 'CMakeLists.txt').write_text(
        'cmake_minimum_required(VERSION 3.25)\nproject(demo LANGUAGES NONE)\n'
        'add_custom_target(out ALL COMMAND ${CMAKE_COMMAND} -E touch out.txt)\n')
    rbbuild_empty.run(['-sb', '-t', 'linux-native'])
    assert (rbbuild_empty.workdir / 'obj/linux-native/out.txt').exists()
