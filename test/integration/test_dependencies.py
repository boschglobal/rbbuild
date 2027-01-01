# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Declaration, resolution, and installation of dependencies, and queries with
# pkq. The packages are built with rbbuild and published to channels of a
# local file service.

import datetime
import hashlib
import io
import json
import shutil
import subprocess
import tarfile
import uuid

from pathlib import Path

import pytest
import tomlkit

from rbbuild.service.repository.local_file_storage import LocalFileService


_PROFILE = '''
[settings]
channel = 'dev'

[profile.supplier]
name = 'Example'

[profile.services.store]
type        = 'local_file_service'
auth-method = 'none'
url         = 'file:{root}/store'

[profile.services.github]
type        = 'github'
auth-method = 'none'
url         = 'https://api.github.com/'

[profile.channels.dev]
type           = 'rbbuild'
remote-service = 'store'
repository     = 'dev'
redirect-repos = ['rel']

[profile.channels.rel]
type           = 'rbbuild'
remote-service = 'store'
repository     = 'rel'

[profile.channels.feature]
type           = 'rbbuild'
remote-service = 'store'
repository     = 'feature'
development    = true
branch-pattern = ['feature/*']
'''


class Store:
    def __init__(self, root: Path, rbbuild, monkeypatch):
        self.root = root
        self.rbbuild = rbbuild
        self.monkeypatch = monkeypatch
        self.project = rbbuild.workdir


    # Builds the package <name>-<version> with the files {name: content} as
    # components and the dependencies deps, and publishes it to channel.
    # Returns the source folder.
    def publish(self, name: str, version: str, deps=(), files=None,
                channel: str = None, git: str = None, source: Path = None) -> Path:
        source = source or self.root / 'src' / f'{name}-{version}'
        source.mkdir(parents=True, exist_ok=True)
        files = files or {f'{name}.tar.gz': {f'{name}/{name}.txt': f'{name} {version}\n'}}
        packaging = ''
        for filename, content in files.items():
            _write_file(source / filename, content)
            packaging += f"\n[packaging.{filename.split('.')[0]}]\nfiles = ['{filename}']\n"
        (source / 'rbbuild.toml').write_text(
            f"[project]\nname = '{name}'\nversion = '{version}'\n"
            f"{packaging}\n[dependencies]\n{_deps_toml(deps)}")
        if git:
            _commit(source, git)
        self.rbbuild.workdir = source
        try:
            self.rbbuild.run(['-FIsbp', '--publish', *([channel] if channel else [])])
        finally:
            self.rbbuild.workdir = self.project
        return source


    # Installs the dependencies into the project and returns the installed
    # packages as {name: version}. The staging folder starts empty unless
    # keep is set.
    def install(self, deps, *options, project: str = '', keep: bool = False) -> dict:
        if not keep:
            shutil.rmtree(self.project / 'staging', ignore_errors=True)
        (self.project / 'rbbuild.toml').write_text(
            f"[project]\nname = 'app'\n\n{project}"
            + (f"\n[dependencies]\n{_deps_toml(deps)}" if deps is not None else ''))
        self.rbbuild.run(['-FI', *options])
        return self.installed()


    def installed(self) -> dict:
        index = json.loads((self.project / 'staging/staging-indexdb.json').read_text())
        return {entry['package']['version_package']: entry['package']['version_string']
                for entry in index.values()}


    def staging(self, toolchain: str = 'none-any') -> Path:
        return self.project / 'staging' / toolchain


# Entries are strings or tables with attributes
def _deps_toml(deps) -> str:
    entries = tomlkit.array()
    for entry in deps:
        if isinstance(entry, dict):
            table = tomlkit.inline_table()
            table.update(entry)
            entry = table
        entries.append(entry)
    return tomlkit.dumps({'deps': entries})


# A file name ending with .tar.gz gets an archive of the files {name: content}
def _write_file(path: Path, content):
    if path.name.endswith('.tar.gz'):
        with tarfile.open(path, 'w:gz') as archive:
            for name, text in content.items():
                data = text.encode()
                info = tarfile.TarInfo(name)
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
    else:
        path.write_text(content)


def _tar_gz(files: dict) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode='w:gz') as archive:
        for name, text in files.items():
            data = text.encode()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


# Commits the source folder to a git repository with the remote origin
def _commit(source: Path, origin: str):
    def git(*args):
        subprocess.run(['git', '-c', 'user.name=A', '-c', 'user.email=a@example.com', *args],
                       cwd=source, check=True, capture_output=True)
    if not (source / '.git').exists():
        git('init', '-q', '-b', 'main')
        git('remote', 'add', 'origin', origin)
    git('add', '-A')
    git('commit', '-q', '-m', 'Change')


def _head(source: Path) -> str:
    return subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=source, check=True,
                          capture_output=True, text=True).stdout.strip()


@pytest.fixture
def store(tmp_path, user_home_empty, rbbuild_empty, monkeypatch):
    root = tmp_path / 'deps'
    profile = user_home_empty / '.config/rbbuild/profiles/deps/deps.toml'
    profile.parent.mkdir(parents=True)
    profile.write_text(_PROFILE.replace('{root}', str(root)))
    for toolchain in ('linux-native', 'linux-ubuntu-armhf'):
        (profile.parent / f'toolchains/{toolchain}.toml').parent.mkdir(exist_ok=True)
        (profile.parent / f'toolchains/{toolchain}.toml').write_text('[toolchain]\n')
    (user_home_empty / '.config/rbbuild/rbbuild.toml').write_text("[settings]\nprofile = 'deps'\n")
    for variable in ('BRANCH_NAME', 'RBB_CHANNEL', 'BUILD_NUMBER', 'RBB_DIST_PATH'):
        monkeypatch.delenv(variable, raising=False)
    yield Store(root, rbbuild_empty, monkeypatch)


@pytest.mark.trace('SPEC-2001')
@pytest.mark.parametrize('entry, version', [
    ('b', '2.0.0.1'),
    ('b-1.0.0.1', '1.0.0.1'),
    ('b@1.0.0.1', '1.0.0.1'),
    ('b@', '2.0.0.1'),
    ('b<2', '1.0.0.1'),
    ('b>=1,!=2.0.0.1', '1.0.0.1'),
    ('dev:b-1.0.0.1', '1.0.0.1'),
    ('pkg:rbbuild/b@1.0.0.1', '1.0.0.1'),
])
def test_entry(store, entry, version):
    store.publish('b', '1.0.0.1')
    store.publish('b', '2.0.0.1')

    assert store.install([entry]) == {'b': version}


@pytest.mark.trace('SPEC-2002')
def test_entry_from_redirected_channel(store):
    store.publish('b', '1.0.0.1', channel='rel')

    assert store.install(['b']) == {'b': '1.0.0.1'}


@pytest.mark.trace('SPEC-2003')
@pytest.mark.parametrize('entry, name, version', [
    ('https://example.com/files/tool-1.2.tar.gz', 'tool', '1.2'),
    ('https://example.com/files/latest.tar.gz name=tool version=1.3', 'tool', '1.3'),
])
def test_entry_url(store, requests_mock, entry, name, version):
    requests_mock.get(entry.split()[0], content=_tar_gz({'tool/README': 'tool'}))

    assert store.install([entry]) == {name: version}
    assert (store.staging() / 'tool/README').read_text() == 'tool'


@pytest.mark.trace('SPEC-2004')
@pytest.mark.parametrize('flags, files', [
    ('', ['bin.tar.gz', 'doc.txt']),
    (' components=doc', ['doc.txt']),
    (' suffix=tar.gz', ['bin.tar.gz']),
])
def test_components(store, flags, files):
    store.publish('b', '1.0.0.1', files={'bin.tar.gz': {'bin/b': 'b'}, 'doc.txt': 'doc'})

    store.install([f'b{flags}'])

    installed = {'bin.tar.gz': (store.staging() / 'bin/b').exists(),
                 'doc.txt': (store.staging() / 'doc.txt').exists()}
    assert sorted(name for name, exists in installed.items() if exists) == files


@pytest.mark.trace('SPEC-2005')
@pytest.mark.parametrize('section, options, installed', [
    ("restrict-platform = 'linux'", ['--platform', 'linux'], {'b'}),
    ("restrict-platform = 'win32'", ['--platform', 'linux'], set()),
    ("restrict-toolchain = 'ubuntu-*'", ['-t', 'linux-ubuntu-armhf'], {'b'}),
    ("restrict-toolchain = 'ubuntu-*'", ['-t', 'linux-native'], set()),
])
def test_restricted_dependencies(store, section, options, installed):
    store.publish('b', '1.0.0.1')
    store.publish('c', '1.0.0.1')

    project = f"[[dependencies]]\ndeps = ['c']\n\n[[dependencies]]\ndeps = ['b']\n{section}\n"
    assert set(store.install(None, *options, project=project)) == installed | {'c'}


@pytest.mark.trace('SPEC-2005')
@pytest.mark.parametrize('key, installed', [
    ('deps.linux', {'b'}),
    ('deps.win32', set()),
    ('deps.native', {'b'}),
    ('deps.ubuntu-*', set()),
])
def test_restricted_dependencies_of_deps_json(store, key, installed):
    store.publish('b', '1.0.0.1')
    store.publish('c', '1.0.0.1')
    (store.project / 'deps.json').write_text(json.dumps({'/': {'deps': ['c'], key: ['b']}}))

    store.rbbuild.run(['-FI', '--platform', 'linux', '-t', 'linux-native'])

    assert set(store.installed()) == installed | {'c'}


@pytest.mark.trace('SPEC-2006')
def test_localversion(store, monkeypatch):
    store.publish('b', '1.0.0.1')
    versions = {}
    for branch in ('feature/ABC-1', 'feature/ABC-2'):
        monkeypatch.setenv('BRANCH_NAME', branch)
        source = store.publish('b', '1.0.0.2', channel='feature')
        manifest = json.loads(next((source / 'obj').glob('*/b-*-manifest.json')).read_text())
        versions[branch] = manifest['package']['version_string']
    monkeypatch.delenv('BRANCH_NAME')
    local = versions['feature/ABC-1'].split('+')[1]

    assert store.install([f'feature:b localversion={local}']) == {'b': versions['feature/ABC-1']}


@pytest.mark.trace('SPEC-2007')
@pytest.mark.parametrize('entry', [
    'b-$PACKAGE_VERSION',
    'b-$PACKAGE_MAJOR.$PACKAGE_MINOR.$PACKAGE_REVISION.$PACKAGE_BUILD',
])
def test_variables_of_the_repository(store, entry):
    store.publish('b', '1.0.0.1')
    store.publish('b', '1.2.0.1')

    installed = store.install([entry], project="version = '1.2.0.1'\n")

    assert installed == {'b': '1.2.0.1'}


@pytest.mark.trace('SPEC-2101')
def test_nested_dependencies(store):
    store.publish('c', '1.0.0.1')
    store.publish('b', '1.0.0.1', deps=['c-1.0.0.1'])
    store.publish('a', '1.0.0.1', deps=['b'])

    assert store.install(['a']) == {'a': '1.0.0.1', 'b': '1.0.0.1', 'c': '1.0.0.1'}
    assert (store.staging() / 'c/c.txt').exists()


@pytest.mark.trace('SPEC-2102')
@pytest.mark.parametrize('deps, version, warning', [
    (['a', 'c-2.0.0.1'], '2.0.0.1', 'instead of the requested c-1.0.0.1'),
    (['a', 'c'], '1.0.0.1', None),
    (['a', 'b', 'c'], '2.0.0.1', 'Different versions of c are requested'),
    (['c components=c', 'c-1.0.0.1'], '1.0.0.1', None),
])
def test_entries_of_the_repository_win(store, deps, version, warning):
    store.publish('c', '1.0.0.1')
    store.publish('c', '2.0.0.1')
    store.publish('a', '1.0.0.1', deps=['c-1.0.0.1'])
    store.publish('b', '1.0.0.1', deps=['c-2.0.0.1'])

    assert store.install(deps)['c'] == version
    console = store.rbbuild.read_console()
    assert (warning in console) if warning else ('requested' not in console)


@pytest.mark.trace('SPEC-2102')
@pytest.mark.parametrize('deps', [['a', 'b'], ['c-2.0.0.1', 'c-1.0.0.1']])
def test_conflicting_entries(store, deps):
    store.publish('c', '1.0.0.1')
    store.publish('c', '2.0.0.1')
    store.publish('a', '1.0.0.1', deps=['c-1.0.0.1'])
    store.publish('b', '1.0.0.1', deps=['c-2.0.0.1'])

    with pytest.raises(RuntimeError):
        store.install(deps)


@pytest.mark.trace('SPEC-2103')
def test_build_only(store):
    store.publish('c', '1.0.0.1')
    store.publish('t', '1.0.0.1', deps=['c'])
    store.publish('b', '1.0.0.1', deps=['t build_only'])

    # Installed for the repository that declares it
    assert store.install(['t build_only']) == {'t': '1.0.0.1', 'c': '1.0.0.1'}
    # Not for consumers
    assert store.install(['b']) == {'b': '1.0.0.1'}


@pytest.mark.trace('SPEC-2103')
def test_build_only_and_runtime_path(store):
    store.publish('c', '1.0.0.1')
    store.publish('b', '1.0.0.1', deps=['c build_only'])
    store.publish('x', '1.0.0.1', deps=['c'])

    for deps in (['b', 'x'], ['x', 'b']):
        assert store.install(deps) == {'b': '1.0.0.1', 'x': '1.0.0.1', 'c': '1.0.0.1'}


@pytest.mark.trace('SPEC-2104')
def test_traverse(store):
    store.publish('c', '1.0.0.1')
    store.publish('b', '1.0.0.1', deps=['c'])
    store.publish('a', '1.0.0.1', deps=['b traverse=0'])

    assert store.install(['b traverse=0']) == {'b': '1.0.0.1'}
    assert store.install(['a']) == {'a': '1.0.0.1'}


@pytest.mark.trace('SPEC-2201', 'SPEC-2203')
def test_installation_per_toolchain(store):
    store.publish('b', '1.0.0.1')
    (store.project / 'CMakeLists.txt').write_text('project(app)\n')

    for toolchain in ('linux-native', 'linux-ubuntu-armhf'):
        store.install(['b'], '-t', toolchain, keep=True)

    for toolchain in ('linux-native', 'linux-ubuntu-armhf'):
        assert (store.staging(toolchain) / 'b/b.txt').exists()
    index = json.loads((store.project / 'staging/staging-indexdb.json').read_text())
    assert sorted(index) == ['b@linux-native', 'b@linux-ubuntu-armhf']


@pytest.mark.trace('SPEC-2201')
def test_installdir_and_namespace(store):
    store.publish('b', '1.0.0.1')
    store.publish('c', '1.0.0.1')

    project = ("[[dependencies]]\ndeps = ['b installdir=tools']\n\n"
               "[[dependencies]]\ndeps = ['c']\nnamespace = '/extra'\n")
    store.install(None, project=project)

    assert (store.staging() / 'tools/b/b.txt').exists()
    assert (store.staging() / 'extra/c/c.txt').exists()


# The index of a former call names the folder of the replaced version
@pytest.mark.trace('SPEC-2203')
def test_update_in_installdir(store):
    store.publish('b', '1.0.0.1', files={'bin.tar.gz': {'old.txt': 'b 1'}})
    store.publish('b', '2.0.0.1', files={'bin.tar.gz': {'new.txt': 'b 2'}})
    store.publish('c', '1.0.0.1', files={'bin.tar.gz': {'old.txt': 'c 1'}})

    store.install(['b-1.0.0.1 installdir=tools', 'c'])
    store.install(['b-2.0.0.1 installdir=tools', 'c'], keep=True)

    assert [path.name for path in (store.staging() / 'tools').glob('*.txt')] == ['new.txt']
    assert (store.staging() / 'old.txt').read_text() == 'c 1'


@pytest.mark.trace('SPEC-2202', 'SPEC-2203')
def test_update_of_copied_archives(store):
    store.publish('b', '1.0.0.1', files={'old.tar.gz': {'b.txt': 'b 1'}})
    store.publish('b', '2.0.0.1', files={'new.tar.gz': {'b.txt': 'b 2'}})

    store.install(['b-1.0.0.1 package_install_action=copy'])
    store.install(['b-2.0.0.1 package_install_action=copy'], keep=True)

    assert [path.name for path in store.staging().glob('*.tar.gz')] == ['new.tar.gz']


@pytest.mark.trace('SPEC-2201', 'SPEC-2203')
def test_clean_and_install_in_installdir(store):
    store.publish('b', '1.0.0.1')
    (store.project / 'CMakeLists.txt').write_text('project(app)\n')
    deps = ['b installdir=tools']
    for toolchain in ('linux-native', 'linux-ubuntu-armhf'):
        store.install(deps, '-t', toolchain, keep=True)

    store.rbbuild.run(['-cf', '-t', 'linux-native'])
    assert not store.staging('linux-native').exists()
    index = json.loads((store.project / 'staging/staging-indexdb.json').read_text())
    assert list(index) == ['tools/b@linux-ubuntu-armhf']

    store.install(deps, '-t', 'linux-native', keep=True)
    assert (store.staging('linux-native') / 'tools/b/b.txt').exists()


@pytest.mark.trace('SPEC-2201')
@pytest.mark.parametrize('installdir', ['../outside', '/tmp/outside'])
def test_installdir_outside_of_staging(store, installdir):
    store.publish('b', '1.0.0.1')

    with pytest.raises(SyntaxError, match='outside'):
        store.install([f'b installdir={installdir}'])


@pytest.mark.trace('SPEC-2202')
@pytest.mark.parametrize('flags, files', [
    ('', ['bin/b', 'doc.txt']),
    (' package_install_action=copy', ['bin.tar.gz', 'doc.txt']),
])
def test_install_action(store, flags, files):
    store.publish('b', '1.0.0.1', files={'bin.tar.gz': {'bin/b': 'b'}, 'doc.txt': 'doc'})

    store.install([f'b{flags}'])

    # The SBOM of the package is installed, too
    found = sorted(str(path.relative_to(store.staging())) for path in store.staging().rglob('*')
                   if path.is_file() and not path.name.endswith('sbom.cdx.json'))
    assert found == files


@pytest.mark.trace('SPEC-2203')
def test_new_version_replaces_files(store):
    store.publish('b', '1.0.0.1', files={'old.txt': 'old'})
    store.publish('b', '2.0.0.1', files={'new.txt': 'new'})

    store.install(['b-1.0.0.1'])
    assert (store.staging() / 'old.txt').exists()

    store.install(['b-2.0.0.1'], keep=True)
    assert not (store.staging() / 'old.txt').exists()
    assert (store.staging() / 'new.txt').exists()


# The server does not have the installed version anymore
@pytest.mark.trace('SPEC-2203')
def test_update_of_deleted_version(store):
    old = {'old.tar.gz': {'b/old.txt': 'old'}, 'old_plain.txt': 'old'}
    store.publish('b', '1.0.0.1', files=old)
    store.install(['b'])
    assert (store.staging() / 'b/old.txt').exists()
    store.rbbuild.run(['--delete', 'b-1.0.0.1'])
    store.publish('b', '2.0.0.1', files={'new.tar.gz': {'b/new.txt': 'new'}})

    assert store.install(['b'], keep=True) == {'b': '2.0.0.1'}
    assert (store.staging() / 'b/new.txt').exists()
    assert not (store.staging() / 'b/old.txt').exists()
    assert not (store.staging() / 'old_plain.txt').exists()


# The deleted version is still in the cache
@pytest.mark.trace('SPEC-2204')
def test_deleted_version_in_cache(store):
    store.publish('b', '1.0.0.1')
    store.publish('b', '2.0.0.1')
    assert store.install(['b']) == {'b': '2.0.0.1'}
    store.rbbuild.run(['--delete', 'b-2.0.0.1'])

    assert store.install(['b']) == {'b': '1.0.0.1'}


@pytest.mark.trace('SPEC-2204')
@pytest.mark.parametrize('dist_path', [None, 'dist'])
def test_download_cache(store, requests_mock, monkeypatch, tmp_path, dist_path):
    url = 'https://example.com/files/tool-1.2.tar.gz'
    requests_mock.get(url, content=_tar_gz({'tool/README': 'tool'}))
    if dist_path:
        monkeypatch.setenv('RBB_DIST_PATH', str(tmp_path / dist_path))
    cache = tmp_path / dist_path if dist_path else store.rbbuild.user_home / '.cache/rbbuild/dist'
    store.publish('b', '1.0.0.1')

    store.install([url, 'b'])
    store.project = tmp_path / 'other'
    store.project.mkdir()
    store.rbbuild.workdir = store.project
    store.install([url, 'b'])

    assert [request.url for request in requests_mock.request_history
            if request.method == 'GET'] == [url]
    assert any(cache.rglob('tool-1.2.tar.gz'))
    assert any(cache.rglob('b-1.0.0.1-manifest.json'))


# The server has other content than the cache. Each file is only downloaded
# once per call, although -FI resolves and reads the packages twice.
@pytest.mark.trace('SPEC-2205')
@pytest.mark.parametrize('options, is_new', [
    (['-fF'], True),
    (['-fFI'], True),
    (['-F'], False),
    (['-fI'], False),
])
def test_forced_download(store, requests_mock, options, is_new):
    url = 'https://example.com/files/tool-1.2.tar.gz'
    server = requests_mock.get(url, content=_tar_gz({'tool/README': 'old'}))
    store.publish('b', '1.0.0.1')
    store.install([url, 'b'])
    cache = store.rbbuild.user_home / '.cache/rbbuild/dist'
    archive = next(cache.rglob('tool-1.2.tar.gz'))
    manifest = next(cache.rglob('b-1.0.0.1-manifest.json'))
    component = next(cache.rglob('b.tar.gz'))
    old = archive.read_bytes()
    published = manifest.read_text()
    manifest.write_text(published + '\n')
    component.write_bytes(old)
    new = _tar_gz({'tool/README': 'new'})
    server = requests_mock.get(url, content=new)

    store.rbbuild.run(options)

    assert server.call_count == (1 if is_new else 0)
    assert archive.read_bytes() == (new if is_new else old)
    assert manifest.read_text() == (published if is_new else published + '\n')
    assert (component.read_bytes() != old) == is_new


@pytest.mark.trace('SPEC-2205')
def test_forced_download_of_update(store):
    store.publish('b', '1.0.0.1')
    store.install(['b'])
    store.publish('b', '2.0.0.1')
    shutil.rmtree(next(path for path in store.root.rglob('1.0.0.1') if path.is_dir()))

    assert store.install(['b-2.0.0.1'], '-f', keep=True) == {'b': '2.0.0.1'}


@pytest.mark.trace('SPEC-2401')
def test_pkq_list(store, pkq_empty):
    store.publish('b', '1.0.0.1')
    store.publish('b', '2.0.0.1')
    store.publish('c', '1.0.0.1')

    pkq_empty.run(['-l'])
    assert '[*] b' in pkq_empty.read_console() and '[*] c' in pkq_empty.read_console()

    pkq_empty.run(['b', '-l', '--max-query-items', '1'])
    assert '2.0.0.1' in pkq_empty.read_console()
    assert '1.0.0.1' not in pkq_empty.read_console()


@pytest.mark.trace('SPEC-2401')
def test_pkq_details(store, pkq_empty):
    store.publish('b', '1.0.0.1', git='https://github.com/my-org/b.git')

    pkq_empty.run(['b-1.0.0.1', '-l'])

    output = pkq_empty.read_console()
    assert 'channel:' in output and 'dev' in output
    assert 'https://github.com/my-org/b.git' in output
    assert _head(store.root / 'src/b-1.0.0.1') in output


@pytest.mark.trace('SPEC-2402')
def test_pkq_tree(store, pkq_empty):
    store.publish('c', '1.0.0.1')
    store.publish('t', '1.0.0.1')
    store.publish('b', '1.0.0.1', deps=['c', 't build_only'])

    pkq_empty.run(['b-1.0.0.1', '--tree'])

    assert pkq_empty.read_console().splitlines() == [
        'b-1.0.0.1', 'c-1.0.0.1', 't-1.0.0.1 (build_only)']


@pytest.mark.trace('SPEC-2403')
def test_pkq_compare(store, pkq_empty):
    store.publish('c', '1.0.0.1')
    store.publish('c', '2.0.0.1')
    store.publish('d', '1.0.0.1')
    store.publish('e', '1.0.0.1')
    store.publish('b', '1.0.0.1', deps=['c-1.0.0.1', 'd'])
    store.publish('b', '2.0.0.1', deps=['c-2.0.0.1', 'e'])

    pkq_empty.run(['b-1.0.0.1..2.0.0.1', '--filter-changes', 'all'])

    output = pkq_empty.read_console()
    assert '[changed]' in output and '[new]' in output and '[deleted]' in output


@pytest.mark.trace('SPEC-2404')
def test_pkq_commits(store, pkq_empty, requests_mock):
    source = store.publish('b', '1.0.0.1', git='https://github.com/my-org/b.git')
    old = _head(source)
    store.publish('b', '2.0.0.1', git='https://github.com/my-org/b.git', source=source)
    new = _head(source)
    requests_mock.get(
        f'https://api.github.com/repos/my-org/b/compare/{old}...{new}',
        json={'commits': [{'sha': new, 'commit': {
            'message': 'Fix the parser (#25)', 'author': {'name': 'A', 'email': 'a@example.com'}}}]})

    pkq_empty.run(['b-1.0.0.1..2.0.0.1', '--diff-mode', 'commits'])

    output = pkq_empty.read_console()
    assert 'Fix the parser' in output
    assert '#25' in output


@pytest.mark.trace('SPEC-2405')
def test_pkq_reverse_search(store, pkq_empty):
    store.publish('c', '1.0.0.1')
    store.publish('b', '1.0.0.1', deps=['c'])
    store.publish('x', '1.0.0.1')

    pkq_empty.run(['-r', 'c-1.0.0.1'])
    output = pkq_empty.read_console()
    assert '[*] b-1.0.0.1' in output
    assert 'x-' not in output

    pkq_empty.run(['-r', 'c-1.0.0.1', 'x'])
    assert '[*] b-' not in pkq_empty.read_console()



@pytest.mark.trace('SPEC-3405')
def test_dependency_diagrams(store, pandoc_calls):
    store.publish('c', '1.0.0.1')
    store.publish('b', '1.0.0.1', deps=['c'])
    store.publish('d', '1.0.0.1')
    store.install(['b', 'd'], project=(
        "version = '1.0.0.1'\n\n[rbbuild]\ndocumentation-tools = ['pandoc']\n\n"
        "[pandoc.manual]\nfiles = ['$GENERATED_DEPS_DIAGRAM', '$GENERATED_MANIFEST_DIAGRAM']\n"))

    store.rbbuild.run(['-D'])

    deps, manifest = pandoc_calls[0][-2:]
    assert deps.endswith('deps_diagram.md')
    assert manifest.endswith('manifest_diagram.md')
    deps, manifest = Path(deps).read_text(), Path(manifest).read_text()
    assert deps.startswith('# Dependencies\n```plantuml\n')
    assert manifest.startswith('# Manifest\n```plantuml\n')
    assert 'package "c" as c_1_0_0_1 << 1.0.0.1 >>' in deps
    assert 'app_1_0_0_1 ..> b_1_0_0_1' in deps
    assert 'app_1_0_0_1 ..> d_1_0_0_1' in deps
    assert 'b_1_0_0_1 ..> c_1_0_0_1' in deps
    assert 'app_1_0_0_1 ..> c_1_0_0_1' not in deps
    assert 'app_1_0_0_1 ..> b_1_0_0_1' in manifest
    assert 'app_1_0_0_1 ..> d_1_0_0_1' in manifest
    assert 'c_1_0_0_1' not in manifest


_SBOM_ATTRIBUTES = {
    'entry': 'c-1.0.0.1',
    'integration_type': 'static_link',
    'licenses': ['Zlib'],
    'copyright': '(C) C authors',
    'ancestors': ['pkg:github/madler/zlib@1.3.1'],
    'cpe': 'cpe:2.3:a:example:c:1.0.0.1:*:*:*:*:*:*:*',
    'component_type': 'library',
    'supplier': {'name': 'C Corp'},
}

_APP = """version = '2.0.0.1'
license = 'MIT'
authors = [{name = 'Jane Doe', email = 'jane@example.com'}]

[packaging.doc]
files = ['README.md']
"""


# The manifest and the SBOM of app name the attributes of the entries and how
# each dependency is used: c is linked statically into b, b dynamically
def _build_app(store) -> dict:
    store.publish('c', '1.0.0.1')
    store.publish('b', '1.0.0.1', deps=[_SBOM_ATTRIBUTES])
    (store.project / 'README.md').write_text('app\n')
    store.install([{'entry': 'b', 'integration_type': 'dynamic_link'}], project=_APP)
    store.rbbuild.run(['-sbp'])
    return json.loads((store.project / 'obj/none-any/manifest.json').read_text())


@pytest.mark.trace('SPEC-5101', 'SPEC-5103', 'SPEC-5105', 'SPEC-5106')
def test_manifest(store):
    manifest = _build_app(store)

    package = manifest['package']
    assert package['version_package'] == 'app'
    assert package['version_string'] == '2.0.0.1'
    assert package['licenses'] == [{'expression': 'MIT'}]
    assert package['copyright'] == 'Author: Jane Doe <jane@example.com>'
    assert package['supplier'] == {'name': 'Example'}
    assert 'toolchain' not in package
    component = package['components'][0]
    readme = store.project / 'obj/none-any' / component['filename']
    assert component['checksum'] == hashlib.sha1(readme.read_bytes()).hexdigest()
    assert {tool['name'] for tool in manifest['tools']} >= {'rbbuild', 'deps'}
    b = manifest['dependencies']['b-1.0.0.1']
    assert b['package']['integration_type'] == 'dynamic_link'
    assert b['package']['channel'] == 'dev'
    assert b['package']['components'][0]['type'] == 'plain'
    # Attributes without a value are omitted
    assert not {'licenses', 'copyright', 'ancestors', 'cpe'} & set(b['package'])
    c = b['dependencies']['c']['package']
    assert c['integration_type'] == 'static_link'
    assert c['licenses'] == [{'expression': 'Zlib'}]
    assert c['copyright'] == '(C) C authors'
    assert c['ancestors'] == ['pkg:github/madler/zlib@1.3.1']
    assert c['cpe'] == _SBOM_ATTRIBUTES['cpe']
    assert c['component_type'] == 'library'
    assert c['supplier'] == {'name': 'C Corp'}


@pytest.mark.trace('SPEC-5108')
def test_manifest_format_version(store):
    manifest = _build_app(store)

    assert manifest['json_version'] == 5
    assert manifest['document_license'] == 'CC0-1.0'
    assert datetime.datetime.fromisoformat(manifest['timestamp']).tzinfo == datetime.UTC
    assert manifest['serial_number'] == uuid.UUID(manifest['serial_number']).urn
    # The version holds for the nested manifests, too
    assert set(manifest['dependencies']['b-1.0.0.1']) == {'package', 'dependencies'}


# Converts a manifest to the format of an earlier version
def _to_format_version(manifest: dict, version: int) -> dict:
    package = dict(manifest['package'])
    components = package.pop('components')
    if version == 4:
        package['components'] = [
            {('sha1sum' if key == 'checksum' else key): value for key, value in comp.items()}
            for comp in components]
    else:
        package['subcomponents'] = {}
        for comp in components:
            package['subcomponents'].setdefault(comp['name'], {})[comp['suffix']] = {
                'filename': comp['filename'], 'sha1sum': comp['checksum']}
        package['build_only_comps'] = [c['name'] for c in components if c.get('build_only')]
    return {
        'json_version': version,
        'package': package,
        'dependencies': {key: _to_format_version(child, version)
                         for key, child in manifest.get('dependencies', {}).items()},
    }


# Replaces the published manifests with change(manifest)
def _change_manifests(store, change):
    manifests = list((store.root / 'store').rglob('*-manifest.json'))
    assert manifests
    for path in manifests:
        path.write_text(json.dumps(change(json.loads(path.read_text()))))
    shutil.rmtree(store.rbbuild.user_home / '.cache/rbbuild/dist', ignore_errors=True)


@pytest.mark.parametrize('version', [2, 3, 4])
@pytest.mark.trace('SPEC-5109')
def test_manifest_of_earlier_format_version(store, version):
    store.publish('b', '1.0.0.1')
    store.publish('a', '1.0.0.1', deps=['b'])
    _change_manifests(store, lambda manifest: _to_format_version(manifest, version))

    assert store.install(['a']) == {'a': '1.0.0.1', 'b': '1.0.0.1'}
    assert (store.staging() / 'a/a.txt').read_text() == 'a 1.0.0.1\n'
    assert (store.staging() / 'b/b.txt').read_text() == 'b 1.0.0.1\n'


@pytest.mark.trace('SPEC-5109')
def test_manifest_of_later_format_version(store):
    store.publish('b', '1.0.0.1')
    _change_manifests(store, lambda manifest: {**manifest, 'json_version': 6})

    assert store.install(['b']) == {'b': '1.0.0.1'}
    assert 'b-1.0.0.1-manifest.json: the format version 6 is newer than 5' in (
        store.rbbuild.read_console())


@pytest.mark.trace('SPEC-5109')
def test_manifest_of_format_version_1(store):
    store.publish('b', '1.0.0.1')
    _change_manifests(store, lambda manifest: {
        'version': 1, 'linux-native': {'package': manifest['package']}})

    with pytest.raises(RuntimeError, match='b-1.0.0.1'):
        store.install(['b-1.0.0.1'])

    assert 'b-1.0.0.1-manifest.json: the manifest format version 1 is not supported' in (
        store.rbbuild.read_console())


@pytest.mark.trace('SPEC-5201', 'SPEC-5202', 'SPEC-5203', 'SPEC-5205')
def test_sbom(store, cdx_1_6):
    _build_app(store)

    path = next((store.project / 'obj/none-any').glob('app-2.0.0.1-sbom.cdx.json'))
    assert cdx_1_6.validate(path)
    sbom = json.loads(path.read_text())
    app = sbom['metadata']['component']
    assert app['licenses'] == [{'expression': 'MIT'}]
    assert app['copyright'] == 'Author: Jane Doe <jane@example.com>'
    b = next(component for component in sbom['components'] if component['name'] == 'b')
    assert b['properties'] == [{'name': 'rbbuild:integration_type', 'value': 'dynamic_link'}]
    # c is an assembly of b
    c = b['components'][0]
    assert c['name'] == 'c'
    assert c['type'] == 'library'
    assert c['properties'] == [{'name': 'rbbuild:integration_type', 'value': 'static_link'}]
    assert c['licenses'] == [{'expression': 'Zlib'}]
    assert c['supplier'] == {'name': 'C Corp'}
    assert c['cpe'] == _SBOM_ATTRIBUTES['cpe']
    assert c['pedigree'] == {'ancestors': [
        {'type': 'library', 'name': 'zlib', 'purl': 'pkg:github/madler/zlib@1.3.1', 'version': '1.3.1'}]}
    dependencies = {dependency['ref']: dependency['dependsOn'] for dependency in sbom['dependencies']}
    assert dependencies[app['bom-ref']] == [b['bom-ref']]
    assert dependencies[b['bom-ref']] == [c['bom-ref']]
    assert sbom['compositions'][0]['aggregate'] == 'complete'


@pytest.mark.trace('SPEC-5104')
def test_licenses(store):
    _build_app(store)

    store.rbbuild.run(['--licenses'])

    output = store.rbbuild.read_console()
    assert 'MIT' in output
    assert 'Zlib' in output
    assert '(C) C authors' in output


# The local file service stands in for a service on the network
@pytest.mark.trace('SPEC-5107')
def test_checksums_of_downloads(store, monkeypatch):
    store.publish('b', '1.0.0.1')
    archive = next((store.root / 'store').rglob('b.tar.gz'))
    archive.write_bytes(_tar_gz({'b/b.txt': 'changed'}))
    monkeypatch.setattr(LocalFileService, 'verify_checksums', True)

    with pytest.raises(RuntimeError, match='Checksum mismatch of b.tar.gz'):
        store.install(['b'])


# A package of the same name in the channel is not what the entry names
@pytest.mark.trace('SPEC-2008')
@pytest.mark.parametrize('action', ['', ' package_install_action=copy'])
@pytest.mark.parametrize('purl', [
    'pkg:npm/b', 'pkg:deb/ubuntu/b@1.0.0.1', 'pkg:cargo/b', 'pkg:github/b/b',
    'pkg:generic/b@1.0.0.1'])
def test_unsupported_package_url(store, purl, action):
    store.publish('b', '1.0.0.1')

    with pytest.raises(Exception) as error:
        store.install([purl + action])

    assert purl in str(error.value)
    assert 'pkg:pypi' in str(error.value)


# The users of a package do not fetch the software that it declares
@pytest.mark.trace('SPEC-2011', 'SPEC-5111')
def test_declared_component_of_dependency(store):
    purl = 'pkg:deb/ubuntu/nginx@1.28.0'
    store.publish('b', '1.0.0.1', deps=[
        {'entry': purl, 'package_install_action': 'metadata-only'}])

    assert store.install(['b']) == {'b': '1.0.0.1'}

    store.rbbuild.run(['-sbp'])
    path, = (store.project / 'obj/none-any').glob('*-sbom.cdx.json')
    assert purl in [
        c.get('purl') for c in json.loads(path.read_text())['components']]


@pytest.mark.trace('SPEC-2008')
def test_package_url_of_rbbuild(store):
    store.publish('b', '1.0.0.1')

    assert store.install(['pkg:rbbuild/b@1.0.0.1']) == {'b': '1.0.0.1'}
