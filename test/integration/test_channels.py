# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Publishing, deleting, installing, and promoting with channels of local file
# services. Install channels run their commands with the local shell.

import json
import os
import re
import subprocess
import sys
import tomllib

from pathlib import Path

import pytest


pytestmark = pytest.mark.skipif(
    sys.platform == 'win32',
    reason='install channels of local file services need a POSIX shell',
)

_PROFILE = '''
[settings]
channel = 'dev'

[profile.supplier]
name = 'Example'

[profile.services.store]
type        = 'local_file_service'
auth-method = 'none'
url         = 'file:{root}/store'

[profile.services.host]
type        = 'local_file_service'
auth-method = 'none'
url         = 'file:{root}/host'

[profile.services.bitbucket]
type        = 'bitbucket'
auth-method = 'none'
url         = 'https://bitbucket.example.com/'

[profile.channels.dev]
type           = 'rbbuild'
remote-service = 'store'
repository     = 'dev'
publish-also   = ['web']

[profile.channels.rel]
type           = 'rbbuild'
remote-service = 'store'
repository     = 'rel'
branch-pattern = ['release/1.*']

[profile.channels.mirror]
type           = 'rbbuild'
remote-service = 'store'
repository     = 'mirror'
redirect-repos = ['rel']

[profile.channels.readonly]
type           = 'rbbuild'
remote-service = 'store'
repository     = 'readonly'
permissions    = 'read'

[profile.channels.upload]
type           = 'rbbuild'
remote-service = 'store'
repository     = 'upload'
permissions    = 'upload'

[profile.channels.off]
type           = 'rbbuild'
remote-service = 'store'
repository     = 'off'
publish        = false

[profile.channels.feature]
type           = 'rbbuild'
remote-service = 'store'
repository     = 'feature'
development    = true
branch-pattern = ['feature/*']

[profile.channels.release]
type           = 'rbbuild'
remote-service = 'store'
repository     = 'release'
branch-pattern = ['release/*']

[profile.channels.files]
type           = 'plain'
remote-service = 'store'
repository     = 'files'

[profile.channels.web]
type         = 'install'
host         = 'host'
method       = 'archive'
repository   = 'www'
root-path    = '$PACKAGE'
pre-install  = ['test ! -e {root}/fail-pre']
post-install = ['echo "$RBB_PACKAGE $RBB_VERSION:$RBB_PREVIOUS_VERSION:$RBB_DIR" >> {root}/post.log']
verify       = ['test ! -e {root}/fail-verify']

[profile.channels.web-copy]
type         = 'install'
host         = 'host'
method       = 'archive'
repository   = 'copy'
rollback     = 'copy'
post-install = ['echo "$RBB_VERSION" >> {root}/copy.log']
verify       = ['test ! -e {root}/fail-verify']

[profile.channels.web-upload]
type        = 'install'
host        = 'host'
method      = 'archive'
repository  = 'upload'
permissions = 'upload'

[profile.channels.arm]
type       = 'install'
host       = 'host'
method     = 'archive'
repository = 'arm'
toolchains = ['linux-ubuntu-armhf']

[profile.channels.images]
type         = 'install'
host         = 'host'
method       = 'docker'
repository   = 'images'
post-install = ['echo "$RBB_IMAGE" >> {root}/images.log']

[profile.channels.debs]
type       = 'install'
host       = 'host'
method     = 'dpkg'
repository = 'debs'

[profile.channels.web-sudo]
type       = 'install'
host       = 'host'
method     = 'archive'
repository = 'sudo'
sudo       = true
'''

# Profile of a developer: installs on an own device when publishing to dev
_DEVICE_PROFILE = '''
[profile]
import = 'test'

[profile.services.device]
type        = 'local_file_service'
auth-method = 'none'
url         = 'file:{root}/device'

[profile.channels.device]
type       = 'install'
host       = 'device'
method     = 'archive'
repository = 'apps'

[profile.channels.dev]
publish-also = ['device']
'''

# Programs of the host that the tests replace: they log their arguments
_STUBS = {
    'docker': '''echo "docker $*" >> {root}/docker.log
if [ "$1" = load ]; then echo "Loaded image: example/site:1.0"; fi
''',
    'dpkg': 'echo "dpkg $*" >> {root}/dpkg.log\n',
    'sudo': 'echo "sudo $1" >> {root}/sudo.log\nshift\nexec "$@"\n',
}

_PROJECT = '''
[project]
name    = 'site'
version = '1.2'

[packaging.html]
type  = 'archive'
files = ['site/index.html']
'''


class Channels:
    def __init__(self, root: Path, rbbuild):
        self.root = root
        self.rbbuild = rbbuild
        self.store = root / 'store/store'
        self.host = root / 'host/host'


    # Builds the package site and returns its version
    def package(self, *options) -> str:
        self.rbbuild.run(['-sbp', *options])
        manifests = list((self.rbbuild.workdir / 'obj')
                         .glob('*/site-*-manifest.json'))
        # A version conflict while publishing adds a second manifest
        manifest = max(manifests, key=lambda m: m.stat().st_mtime_ns)
        return json.loads(manifest.read_text())['package']['version_string']


    def versions(self, repository: str, package: str = 'site') -> list:
        folder = self.store / repository / package
        if not folder.exists():
            return []
        return sorted(v.name for v in folder.iterdir())


    # Adds a component of the file name to the package
    def add_component(self, name: str, filename: str, content: bytes):
        path = self.rbbuild.workdir / filename
        path.write_bytes(content)
        with open(self.rbbuild.workdir / 'rbbuild.toml', 'a') as project:
            project.write(f"\n[packaging.{name}]\nfiles = ['{filename}']\n")


    def log(self, name: str) -> list:
        log = self.root / name
        return log.read_text().splitlines() if log.exists() else []


@pytest.fixture
def channels(tmp_path, user_home_empty, rbbuild_empty, monkeypatch):
    root = tmp_path / 'channels'
    root.mkdir()
    profile = user_home_empty / '.config/rbbuild/profiles/test/test.toml'
    profile.parent.mkdir(parents=True)
    profile.write_text(_PROFILE.replace('{root}', str(root)))
    toolchain = profile.parent / 'toolchains/linux-native.toml'
    toolchain.parent.mkdir()
    toolchain.write_text('[toolchain]\nnative = true\n')
    (user_home_empty / '.config/rbbuild/rbbuild.toml').write_text(
        "[settings]\nprofile = 'test'\n")
    (rbbuild_empty.workdir / 'rbbuild.toml').write_text(_PROJECT)
    (rbbuild_empty.workdir / 'site').mkdir()
    (rbbuild_empty.workdir / 'site/index.html').write_text('<h1>site</h1>')
    stubs = root / 'bin'
    stubs.mkdir()
    for name, script in _STUBS.items():
        (stubs / name).write_text('#!/bin/sh\n' + script.replace('{root}', str(root)))
        (stubs / name).chmod(0o755)
    monkeypatch.setenv('PATH', f'{stubs}:{os.environ["PATH"]}')
    for variable in ('BRANCH_NAME', 'RBB_CHANNEL'):
        monkeypatch.delenv(variable, raising=False)
    yield Channels(root, rbbuild_empty)


@pytest.mark.trace('SPEC-6001', 'SPEC-6002', 'SPEC-6005', 'SPEC-6007',
                   'SPEC-6013', 'SPEC-6017', 'SPEC-6101', 'SPEC-6102',
                   'SPEC-6104', 'SPEC-6105', 'SPEC-6108')
def test_publish_to_repository_and_install_channel(channels):
    version = channels.package('--publish')

    files = sorted(f.name for f in (channels.store / 'dev/site' / version).iterdir())
    assert files == [f'site-{version}-html.tar.xz',
                     f'site-{version}-manifest.json',
                     f'site-{version}-sbom.cdx.json']
    folder = channels.host / 'www/site'
    assert (folder / 'site/index.html').read_text() == '<h1>site</h1>'
    assert (folder / '.rbbuild/site').read_text().strip() == version
    assert channels.log('post.log') == [f'site {version}::{folder}']


@pytest.mark.trace('SPEC-6003')
@pytest.mark.parametrize('options, environment, channel', [
    ([], {}, 'dev'),
    ([], {'BRANCH_NAME': 'feature/x'}, 'feature'),
    ([], {'BRANCH_NAME': 'feature/x', 'RBB_CHANNEL': 'rel'}, 'rel'),
    (['-C', 'mirror'], {'RBB_CHANNEL': 'rel'}, 'mirror'),
])
def test_channel_selection(channels, monkeypatch, options, environment, channel):
    for variable, value in environment.items():
        monkeypatch.setenv(variable, value)
    channels.package()
    channels.rbbuild.run(['-n', '--publish', *options])
    assert f'Publishing artifacts to channel "{channel}"' in channels.rbbuild.read_console()


@pytest.mark.trace('SPEC-6003')
def test_several_channels_match_branch(channels, monkeypatch):
    monkeypatch.setenv('BRANCH_NAME', 'release/1.0')
    with pytest.raises(SyntaxError, match='several channels'):
        channels.package()


@pytest.mark.trace('SPEC-6004')
def test_development_channel(channels, monkeypatch):
    monkeypatch.setenv('BRANCH_NAME', 'feature/RBBUILD-1234-my-ticket')
    version = channels.package()
    assert re.fullmatch(r'1\.2\.\d+\.0\.dev1\+feature\.rbbuild\.1234', version)


# The channels feature (development = true), release, and dev (the default)
@pytest.mark.trace('SPEC-3207', 'SPEC-6004')
@pytest.mark.parametrize('branch, local', [
    ('feature/x', 'feature.x'),
    ('release/2.0', 'release.2.0'),
    ('main', 'main'),
])
def test_development_version_of_project(channels, monkeypatch, branch, local):
    project = channels.rbbuild.workdir / 'rbbuild.toml'
    project.write_text(_PROJECT.replace("'1.2'", "'1.2.3.4.dev2'"))
    monkeypatch.setenv('BRANCH_NAME', branch)
    assert channels.package() == f'1.2.3.4.dev2+{local}'


@pytest.mark.trace('SPEC-6008')
def test_publish_existing_version(channels):
    version = channels.package('--publish', '-C', 'rel')
    channels.rbbuild.run(['--publish', '-C', 'rel'])
    assert channels.versions('rel') == [version, f'{version}.1']


@pytest.mark.trace('SPEC-6010')
def test_publish_permissions(channels):
    channels.package()
    with pytest.raises(PermissionError):
        channels.rbbuild.run(['--publish', '-C', 'readonly'])
    channels.rbbuild.run(['--publish', '-C', 'off'])
    assert channels.versions('off') == []
    channels.rbbuild.run(['--publish', '-C', 'off', '--force'])
    assert len(channels.versions('off')) == 1


@pytest.mark.trace('SPEC-6011')
def test_publish_checks_all_channels_first(channels):
    channels.package()
    with pytest.raises(PermissionError):
        channels.rbbuild.run(['--publish', '-C', 'rel,readonly'])
    assert channels.versions('rel') == []


@pytest.mark.trace('SPEC-6011', 'SPEC-6105')
def test_publish_stops_at_first_error(channels):
    version = channels.package()
    (channels.root / 'fail-pre').touch()
    with pytest.raises(RuntimeError):
        channels.rbbuild.run(['--publish'])
    assert channels.versions('dev') == [version]
    assert not (channels.host / 'www/site').exists()
    assert channels.log('post.log') == []


@pytest.mark.trace('SPEC-6006')
def test_dependencies_from_redirect_channel(channels):
    version = channels.package('--publish', '-C', 'rel')
    rbbuild = channels.rbbuild
    (rbbuild.workdir / 'deps.json').write_text(
        json.dumps({'/': {'deps': [f'site-{version}']}}))
    rbbuild.run(['-FI', '-C', 'mirror,web'])
    index = json.loads((rbbuild.workdir / 'staging/staging-indexdb.json').read_text())
    assert index['site@none-any']['package']['version_string'] == version
    assert (rbbuild.workdir / 'staging/none-any/site/index.html').exists()


@pytest.mark.trace('SPEC-6012')
def test_install_channel_cannot_be_read(channels, pkq_empty, promote_empty):
    version = channels.package('--publish')
    with pytest.raises(SyntaxError, match='install channel'):
        channels.rbbuild.run(['--delete', f'web:site-{version}'])
    with pytest.raises(SyntaxError, match='install channel'):
        pkq_empty.run(['-l', 'web:site'])
    with pytest.raises(RuntimeError, match='Install channel web'):
        promote_empty.run(['-m', 'web:rel', f'rel:site-{version}'])


@pytest.mark.trace('SPEC-6014')
def test_upload_files_to_plain_channel(channels):
    rbbuild = channels.rbbuild
    (rbbuild.workdir / 'notes.txt').write_text('notes')
    rbbuild.run(['--upload', 'files:notes-1.0', 'notes.txt'])
    assert 'notes.txt' in [f.name for f in (channels.store / 'files/notes/1.0').iterdir()]


@pytest.mark.trace('SPEC-6015', 'SPEC-6016', 'SPEC-6010')
def test_delete(channels):
    version = channels.package('--publish', '-C', 'rel')
    channels.rbbuild.run(['-n', '--delete', f'rel:site-{version}'])
    assert channels.versions('rel') == [version]
    channels.rbbuild.run(['--delete', f'rel:site-{version}'])
    assert channels.versions('rel') == []

    version = channels.package('--publish', '-C', 'upload')
    with pytest.raises(PermissionError):
        channels.rbbuild.run(['--delete', f'upload:site-{version}'])


@pytest.mark.trace('SPEC-6016', 'SPEC-6110')
def test_publish_dry_run(channels):
    channels.package('-n', '--publish')
    assert channels.versions('dev') == []
    assert not channels.host.exists()
    assert 'site-' in channels.rbbuild.read_console()


@pytest.mark.trace('SPEC-6106')
def test_failed_installation_stays_without_rollback(channels):
    channels.package('--publish', '-C', 'web')
    (channels.rbbuild.workdir / 'site/index.html').write_text('<h1>new</h1>')
    (channels.root / 'fail-verify').touch()
    with pytest.raises(RuntimeError, match='rollback = never'):
        channels.package('--publish', '-C', 'web')
    assert (channels.host / 'www/site/site/index.html').read_text() == '<h1>new</h1>'


@pytest.mark.trace('SPEC-6106')
def test_failed_installation_is_rolled_back(channels):
    folder = channels.host / 'copy'
    version = channels.package('--publish', '-C', 'web-copy')
    (channels.rbbuild.workdir / 'site/index.html').write_text('<h1>new</h1>')
    (channels.root / 'fail-verify').touch()
    with pytest.raises(RuntimeError, match='rolled back'):
        channels.package('--publish', '-C', 'web-copy')
    assert (folder / 'site/index.html').read_text() == '<h1>site</h1>'
    assert not Path(f'{folder}.tmp').exists()
    # post-install of the failed version, then of the previous one
    assert channels.log('copy.log') == [version] * 3


@pytest.mark.trace('SPEC-6106')
def test_failed_first_installation_is_removed(channels):
    (channels.root / 'fail-verify').touch()
    with pytest.raises(RuntimeError, match='rolled back'):
        channels.package('--publish', '-C', 'web-copy')
    assert not (channels.host / 'copy').exists()


@pytest.mark.trace('SPEC-6107')
def test_install_same_version(channels):
    channels.package('--publish', '-C', 'web')
    channels.rbbuild.run(['--publish', '-C', 'web'])
    channels.rbbuild.run(['--publish', '-C', 'web-upload'])
    with pytest.raises(RuntimeError, match='already installed'):
        channels.rbbuild.run(['--publish', '-C', 'web-upload'])


@pytest.mark.trace('SPEC-6103')
def test_install_skips_what_does_not_fit(channels):
    channels.package('-t', 'linux-native', '--publish', '-C', 'arm,debs')
    assert not (channels.host / 'arm').exists()
    assert not (channels.host / 'debs').exists()
    assert channels.log('dpkg.log') == []
    console = channels.rbbuild.read_console()
    assert 'Toolchain linux-native does not fit arm' in console
    assert 'no component of site fits method dpkg' in console


@pytest.mark.trace('SPEC-6017', 'SPEC-6103', 'SPEC-6109')
def test_install_docker_image(channels):
    channels.add_component('image', 'image.tar', b'image')
    version = channels.package('--publish', '-C', 'images')
    load, tag = channels.log('docker.log')
    assert load.startswith('docker load -i ')
    assert load.endswith('/image.tar')
    assert tag == 'docker tag example/site:1.0 example/site:installed'
    assert channels.log('images.log') == ['example/site:installed']
    assert (channels.host / 'images/.rbbuild/site').read_text().strip() == version


@pytest.mark.trace('SPEC-6102', 'SPEC-6103')
def test_install_debian_package(channels):
    channels.add_component('deb', 'app.deb', b'deb')
    channels.package('--publish', '-C', 'debs')
    log = channels.log('dpkg.log')
    assert len(log) == 1 and log[0].startswith('dpkg -i ')


@pytest.mark.trace('SPEC-6108')
def test_install_with_sudo(channels):
    channels.package('--publish', '-C', 'web-sudo')
    assert (channels.host / 'sudo/site/index.html').exists()
    assert set(channels.log('sudo.log')) == {'sudo -n'}


@pytest.mark.trace('SPEC-6111')
def test_profile_of_developer_device(channels, user_home_empty):
    profile = user_home_empty / '.config/rbbuild/profiles/device/device.toml'
    profile.parent.mkdir(parents=True)
    profile.write_text(_DEVICE_PROFILE.replace('{root}', str(channels.root)))
    version = channels.package('--publish', '-P', 'device')
    assert channels.versions('dev') == [version]
    assert (channels.root / 'device/device/apps/site/index.html').exists()


# Sets a value of a channel in the profile
def _set_channel_value(user_home, channel, key, value):
    profile = user_home / '.config/rbbuild/profiles/test/test.toml'
    head, section, tail = profile.read_text().partition(f'[profile.channels.{channel}]\n')
    tail, separator, rest = tail.partition('\n[')
    tail = ''.join(line for line in tail.splitlines(True) if not line.startswith(key))
    profile.write_text(f'{head}{section}{key} = {value}\n{tail}{separator}{rest}')


@pytest.mark.trace('SPEC-1107')
@pytest.mark.parametrize('value, is_on', [
    ("'False'", False), ("'false'", False), ("'0'", False), ('0', False),
    ("'True'", True), ("'true'", True), ("'1'", True), ('1', True)])
def test_channel_settings_of_other_types(channels, user_home_empty, value, is_on):
    for channel, key in (('rel', 'publish'), ('dev', 'development'), ('web-sudo', 'sudo')):
        _set_channel_value(user_home_empty, channel, key, value)

    assert ('.dev1' in channels.package()) == is_on
    channels.rbbuild.run(['--publish', '-C', 'rel'])
    assert bool(channels.versions('rel')) == is_on
    channels.rbbuild.run(['--publish', '-C', 'web-sudo'])
    assert bool(channels.log('sudo.log')) == is_on


@pytest.mark.trace('SPEC-1107')
@pytest.mark.parametrize('channel, key', [
    ('rel', 'publish'), ('rel', 'development'), ('web-sudo', 'sudo')])
@pytest.mark.parametrize('value', ["'xxx'", "''", '2'])
def test_invalid_channel_settings(channels, user_home_empty, channel, key, value):
    _set_channel_value(user_home_empty, channel, key, value)
    with pytest.raises(SyntaxError, match=rf'profile\.channels\.{channel}.*{key}'):
        channels.package('--publish', '-C', channel)


# Publishes the package site to rel, with the dependency lib
def _publish_with_dependency(channels) -> str:
    rbbuild = channels.rbbuild
    (rbbuild.workdir / 'lib.txt').write_text('lib')
    rbbuild.run(['--upload', 'rel:lib-1.0', 'lib.txt'])
    (rbbuild.workdir / 'deps.json').write_text(
        json.dumps({'/': {'deps': ['rel:lib-1.0']}}))
    rbbuild.run(['-FI', '-C', 'rel'])
    return channels.package('--publish', '-C', 'rel')


@pytest.mark.trace('SPEC-6201', 'SPEC-6202')
def test_promote_with_dependencies(channels, promote_empty):
    version = _publish_with_dependency(channels)
    promote_empty.run(['-m', 'rel:release', f'rel:site-{version}'])
    assert channels.versions('release') == [version]
    assert channels.versions('release', 'lib') == ['1.0']
    manifest = channels.store / f'release/site/{version}/site-{version}-manifest.json'
    assert 'release' in manifest.read_text()

    promote_empty.run(['-m', 'rel:release', f'rel:site-{version}'])
    assert 'skipped' in promote_empty.read_console()


@pytest.mark.trace('SPEC-6201')
def test_promote_without_dependencies(channels, promote_empty):
    version = _publish_with_dependency(channels)
    promote_empty.run(['--no-traverse', '-m', 'rel:release', f'rel:site-{version}'])
    assert channels.versions('release') == [version]
    assert channels.versions('release', 'lib') == []


@pytest.mark.trace('SPEC-6203')
def test_promote_all_packages(channels, promote_empty):
    version = _publish_with_dependency(channels)
    promote_empty.run(['-A', '--no-traverse', '-m', 'rel:release'])
    assert channels.versions('release') == [version]
    assert channels.versions('release', 'lib') == ['1.0']


@pytest.mark.trace('SPEC-6203')
def test_promote_package_list(channels, promote_empty, tmp_path):
    version = _publish_with_dependency(channels)
    packages = tmp_path / 'packages.txt'
    with pytest.raises(SystemExit):
        promote_empty.run(['-g', str(packages), '-m', 'rel:release'])
    assert sorted(packages.read_text().split()) == ['rel:lib-1.0', f'rel:site-{version}']
    first = packages.read_text().split()[0]
    promote_empty.run(['-i', str(packages), '--range', '0-1', '--no-traverse',
                       '-m', 'rel:release'])
    promoted = channels.versions('release') + channels.versions('release', 'lib')
    assert promoted == [first.rsplit('-', 1)[1]]


@pytest.mark.trace('SPEC-6203')
def test_promote_ignore_errors(channels, promote_empty, tmp_path):
    version = _publish_with_dependency(channels)
    packages = tmp_path / 'packages.txt'
    packages.write_text(f'rel:missing-1.0\nrel:site-{version}\n')
    with pytest.raises(LookupError):
        promote_empty.run(['-i', str(packages), '-m', 'rel:release'])
    assert channels.versions('release') == []
    promote_empty.run(['-i', str(packages), '--ignore-errors', '-m', 'rel:release'])
    assert channels.versions('release') == [version]


@pytest.mark.trace('SPEC-6010')
def test_promote_into_read_only_channel(channels, promote_empty):
    version = _publish_with_dependency(channels)
    with pytest.raises(PermissionError, match='No permission to upload to'):
        promote_empty.run(['-m', 'rel:readonly', f'rel:site-{version}'])
    assert channels.versions('readonly') == []


@pytest.mark.trace('SPEC-6010')
def test_upload_files_to_read_only_channel(channels):
    (channels.rbbuild.workdir / 'notes.txt').write_text('notes')
    with pytest.raises(PermissionError, match='No permission to upload to'):
        channels.rbbuild.run(['--upload', 'readonly:notes-1.0', 'notes.txt'])
    assert channels.versions('readonly', 'notes') == []


@pytest.mark.trace('SPEC-6204')
def test_promote_into_install_channel(channels, promote_empty):
    version = _publish_with_dependency(channels)
    promote_empty.run(['-m', 'rel:web', f'rel:site-{version}'])
    assert (channels.host / 'www/site/site/index.html').exists()
    assert not (channels.host / 'www/lib').exists()
    with pytest.raises(RuntimeError, match='all-packages'):
        promote_empty.run(['-A', '-m', 'rel:web'])


@pytest.mark.trace('SPEC-6205')
def test_promote_tags_commit_on_bitbucket(channels, promote_empty, requests_mock):
    workdir = channels.rbbuild.workdir
    git = ['git', '-C', str(workdir), '-c', 'user.name=Test', '-c', 'user.email=test@example.com']
    subprocess.run([*git, 'init', '-q'], check=True)
    subprocess.run([*git, 'remote', 'add', 'origin',
                    'https://bitbucket.example.com/scm/PROJ/site.git'], check=True)
    subprocess.run([*git, 'add', '.'], check=True)
    subprocess.run([*git, 'commit', '-q', '-m', 'Site'], check=True)
    commit = subprocess.run([*git, 'rev-parse', 'HEAD'], check=True,
                            capture_output=True, text=True).stdout.strip()
    version = channels.package('--publish', '-C', 'rel')
    tags = requests_mock.post(
        'https://bitbucket.example.com/rest/api/1.0/projects/PROJ/repos/site/tags',
        status_code=201)

    promote_empty.run(['-T', '-m', 'rel:release', f'rel:site-{version}'])

    assert tags.call_count == 1
    assert tags.last_request.json() == {'name': version, 'startPoint': commit}


# Package indexes: a stub replaces uv
_INDEX = '''
[profile.services.index]
type        = 'pypi'
auth-method = 'none'
url         = 'https://upload.example.com/legacy/'
index-url   = 'https://index.example.com/simple/'

[profile.channels.index]
type           = 'pypi'
remote-service = 'index'
'''

_UV = '''#!/bin/sh
[ "$1" = "--version" ] && { echo "uv 0.14.0"; exit 0; }
echo "$*" >> {root}/uv.log
echo "$UV_PUBLISH_TOKEN" >> {root}/token.log
[ ! -e {root}/fail-uv ]
'''

_WHEEL = '''
[packaging.lib]
type  = 'python'
files = ['site_lib']
'''


@pytest.fixture
def index(channels, user_home_empty):
    profile = user_home_empty / '.config/rbbuild/profiles/test/test.toml'
    profile.write_text(profile.read_text() + _INDEX)
    uv = channels.root / 'bin/uv'
    uv.write_text(_UV.replace('{root}', str(channels.root)))
    uv.chmod(0o755)
    workdir = channels.rbbuild.workdir
    (workdir / 'rbbuild.toml').write_text(_PROJECT + _WHEEL)
    (workdir / 'site_lib').mkdir()
    (workdir / 'site_lib/__init__.py').write_text('')
    return channels


@pytest.mark.trace('SPEC-6018', 'SPEC-6020')
def test_publish_to_package_index(index):
    version = index.package('--publish', '-C', 'index')

    calls = index.log('uv.log')
    assert calls and all(call.startswith('publish ') for call in calls)
    words = ' '.join(calls).split()
    assert 'https://upload.example.com/legacy/' in ' '.join(words)
    assert '--check-url' in ' '.join(words)
    assert 'https://index.example.com/simple/' in ' '.join(words)
    files = {Path(word).name for word in words if word.endswith(('.whl', '.gz', '.xz', '.json'))}
    assert files == {f'site-{version}-py3-none-any.whl', f'site-{version}.tar.gz'}


@pytest.mark.trace('SPEC-6018')
def test_publish_to_package_index_without_wheel(index):
    (index.rbbuild.workdir / 'rbbuild.toml').write_text(_PROJECT)
    with pytest.raises(Exception, match='wheel'):
        index.package('--publish', '-C', 'index')
    assert index.log('uv.log') == []


@pytest.mark.trace('SPEC-6019')
def test_credentials_of_package_index(index, monkeypatch):
    monkeypatch.setenv('RBB_CREDENTIALS', 'index:pypi-secret')
    index.package('--publish', '-C', 'index')
    assert set(index.log('token.log')) == {'pypi-secret'}
    assert 'pypi-secret' not in ' '.join(index.log('uv.log'))
    assert 'pypi-secret' not in index.rbbuild.read_console()


@pytest.mark.trace('SPEC-6019')
def test_package_index_without_credentials(index):
    index.package('--publish', '-C', 'index')
    assert set(index.log('token.log')) == {''}


@pytest.mark.trace('SPEC-6020')
def test_package_index_refuses_file(index):
    (index.root / 'fail-uv').write_text('')
    version = index.package()
    with pytest.raises(Exception):
        index.rbbuild.run(['--publish', '-C', 'index'])
    assert index.log('uv.log')
    manifests = list((index.rbbuild.workdir / 'obj').glob('*/site-*-manifest.json'))
    assert [m.name for m in manifests] == [f'site-{version}-manifest.json']


@pytest.mark.trace('SPEC-6021')
def test_package_index_refuses_local_version(index):
    project = index.rbbuild.workdir / 'rbbuild.toml'
    project.write_text(project.read_text().replace("'1.2'", "'1.2.dev1'"))
    with pytest.raises(Exception, match=r'1\.2\.\d+\.0\.dev1\+'):
        index.package('--publish', '-C', 'rel,index')
    assert index.versions('rel') == []
    assert index.log('uv.log') == []


@pytest.mark.trace('SPEC-6022')
def test_package_index_is_published_between(index):
    (index.root / 'fail-uv').write_text('')
    with pytest.raises(Exception):
        index.package('--publish', '-C', 'web,index,rel')
    assert index.log('uv.log')
    assert len(index.versions('rel')) == 1
    assert index.log('post.log') == []


@pytest.mark.trace('SPEC-6022')
def test_package_index_cannot_be_read(index, pkq_empty):
    with pytest.raises(SyntaxError, match='index.*cannot be read'):
        pkq_empty.run(['-l', 'index:site'])


@pytest.mark.trace('SPEC-6023')
@pytest.mark.parametrize('name, url, index_url', [
    ('pypi', 'https://upload.pypi.org/legacy/', 'https://pypi.org/simple/'),
    ('testpypi', 'https://test.pypi.org/legacy/', 'https://test.pypi.org/simple/'),
])
def test_channel_of_pypi(rbbconf_empty, name, url, index_url):
    rbbconf_empty.run(['-P', 'standalone', '-g', 'profile'])
    profile = tomllib.loads(rbbconf_empty.read_console())['profile']
    channel = profile['channels'][name]
    service = profile['services'][channel['remote-service']]
    assert (channel['type'], service['type']) == ('pypi', 'pypi')
    assert (service['url'], service['index-url']) == (url, index_url)

    rbbconf_empty.run(['-P', 'standalone', '-g', 'settings'])
    assert "default-channel = 'local'" in rbbconf_empty.read_console()
