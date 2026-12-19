# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import json
import shlex
import shutil
import subprocess
import sys

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from dependency_injector import providers

from rbbuild.core.channel import Channel
from rbbuild.package.component import Component
from rbbuild.package.package import Package
from rbbuild.service.remote_service import AuthMethod
from rbbuild.service.repository.manager import RepositoryManager
from rbbuild.service.repository.repository import VersionConflictError
from rbbuild.service.repository.ssh import SSH
from rbbuild.service.ssh_client import SSHClient, SSHError, parse_ssh_url, sftp_quote

# Unit tests for the SSH repository. FakeSSH emulates ssh, sftp and scp on the
# local machine: remote scripts are run by the local sh, so the scripts that
# SSH sends are tested for real. These tests need a POSIX shell.

posix_only = pytest.mark.skipif(sys.platform == 'win32', reason='needs a POSIX shell')


class FakeSSH:
    def __init__(self, home: Path):
        self.home = home
        self.calls = []


    def __call__(self, args, stderr=None, input=None, stdin=None, stdout=None):
        self.calls.append(args)
        program = args[0]
        if program == 'ssh':
            return subprocess.run(
                ['sh', '-c', args[-1]], cwd=self.home, input=input,
                stdin=stdin, stdout=stdout, stderr=stderr,
            )
        if program == 'sftp':
            src, dst = shlex.split(input.decode())[1:]
            if input.startswith(b'put'):
                self._copy(Path(src), self._remote(dst))
            else:
                self._copy(self._remote(src), Path(dst))
            return subprocess.CompletedProcess(args, 0, b'', b'')
        if program == 'scp':
            src, dst = args[-2:]
            if ':' in dst and not Path(dst).exists():
                self._copy(Path(src), self._remote(shlex.split(dst.split(':', 1)[1])[0]))
            else:
                self._copy(self._remote(shlex.split(src.split(':', 1)[1])[0]), Path(dst))
            return subprocess.CompletedProcess(args, 0, b'', b'')
        raise AssertionError(f'unexpected program {program}')


    def _remote(self, path: str) -> Path:
        return self.home / path


    def _copy(self, src: Path, dst: Path):
        shutil.copyfile(src, dst)


def _make_ssh(tmp_path, chtype='rbbuild', root_path='components', force=False,
              dry_run=False, transfer='sftp', url=None, user=None, repository='repo'):
    home = tmp_path / 'home'
    home.mkdir(exist_ok=True)
    channel = MagicMock(
        remote_service='svc', repository=repository, root_path=root_path, type=chtype)
    channel.name = 'development'
    manifest = MagicMock()
    manifest.make_filename.side_effect = (
        lambda name, version, toolchain, legacy=False:
        f'{name}-{version}{"-legacy" if legacy else ""}-manifest.json')
    tmpdir = tmp_path / 'tmp'
    tmpdir.mkdir(exist_ok=True)
    svc = SSH(
        channel=channel,
        cache=MagicMock(),
        manifest=manifest,
        temp_folder=MagicMock(path=tmpdir),
        url=url or f'ssh://myserver{(tmp_path / "srv").as_posix()}',
        auth_method=AuthMethod.NONE,
        user=user,
        credentials=None,
        op_mode=MagicMock(force=force, dry_run=dry_run),
        truststore=False,
        options={'transfer': transfer},
    )
    svc.client._runner = FakeSSH(home)
    return svc


def _component(tmp_path, filename='mypkg-1.0.tar.xz', content=b'data'):
    localfile = tmp_path / 'build' / filename
    localfile.parent.mkdir(exist_ok=True)
    localfile.write_bytes(content)
    return Component(name='default', suffix='tar.xz', filename=filename, localpath=localfile)


def _remote_file(tmp_path, *parts) -> Path:
    return tmp_path.joinpath('srv', 'repo', 'components', *parts)


# ---------------------------------------------------------------------------
# URL and command line
# ---------------------------------------------------------------------------

@pytest.mark.parametrize('url, expected', [
    ('ssh://myserver/srv/rbbuild', ('myserver', None, None, '/srv/rbbuild')),
    ('ssh://jdoe@myserver:2222/srv/rbbuild/', ('myserver', 2222, 'jdoe', '/srv/rbbuild')),
    ('ssh://myserver/~/rbbuild', ('myserver', None, None, 'rbbuild')),
    ('ssh://myserver/~', ('myserver', None, None, '')),
    ('ssh://myserver', ('myserver', None, None, '')),
    ('ssh://myserver/my%20folder', ('myserver', None, None, '/my folder')),
    ('ssh://[fd00::1]/srv', ('fd00::1', None, None, '/srv')),
])
def test_parse_ssh_url(url, expected):
    assert parse_ssh_url(url) == expected


@pytest.mark.parametrize('url', ['file:/srv', 'ssh:///srv', 'https://myserver/'])
def test_parse_ssh_url_invalid(url):
    with pytest.raises(SyntaxError):
        parse_ssh_url(url)


def test_sftp_quote():
    assert sftp_quote('a b/"c"\\d*') == '"a b/\\"c\\"\\\\d*"'
    assert sftp_quote('x*?[y]', source=True) == '"x\\*\\?\\[y]"'


def test_ssh_command_line():
    runner = MagicMock(return_value=subprocess.CompletedProcess([], 0, b'', b''))
    client = SSHClient('myserver', port=2222, user='jdoe',
                       options=['-i', 'key'], runner=runner)
    client.run('echo "a b"')
    args = runner.call_args.args[0]
    assert args == [
        'ssh', '-o', 'BatchMode=yes', '-o', 'Port=2222', '-o', 'User=jdoe',
        '-i', 'key', 'myserver', 'sh -c \'echo "a b"\'',
    ]


def test_sftp_command_line(tmp_path):
    runner = MagicMock(return_value=subprocess.CompletedProcess([], 0, b'', b''))
    client = SSHClient('myserver', runner=runner)
    client.put(tmp_path / 'f.txt', '/srv/f.txt')
    args = runner.call_args.args[0]
    assert args == ['sftp', '-b', '-', '-o', 'BatchMode=yes', 'myserver']
    batch = runner.call_args.kwargs['input'].decode()
    assert batch == f'put "{(tmp_path / "f.txt").as_posix()}" "/srv/f.txt"\n'


def test_scp_command_line_ipv6(tmp_path):
    runner = MagicMock(return_value=subprocess.CompletedProcess([], 0, b'', b''))
    client = SSHClient('fd00::1', transfer='scp', runner=runner)
    client.get('/srv/my file', tmp_path / 'f')
    args = runner.call_args.args[0]
    assert args[:3] == ['scp', '-O', '-q']
    assert args[-2:] == ["[fd00::1]:'/srv/my file'", str(tmp_path / 'f')]


def test_invalid_transfer_method():
    with pytest.raises(SyntaxError, match='transfer method'):
        SSHClient('myserver', transfer='rsync')


def test_invalid_options():
    with pytest.raises(SyntaxError, match='SSH options'):
        SSHClient('myserver', options='-v')


def test_missing_ssh_program():
    client = SSHClient('myserver', runner=MagicMock(side_effect=FileNotFoundError))
    with pytest.raises(SSHError, match='not found'):
        client.run('true')


def test_connection_error():
    runner = MagicMock(return_value=subprocess.CompletedProcess(
        [], 255, b'', b'Permission denied (publickey).'))
    client = SSHClient('myserver', runner=runner)
    with pytest.raises(SSHError, match='Permission denied'):
        client.run('true', ok_codes=None)


def test_command_error():
    runner = MagicMock(return_value=subprocess.CompletedProcess([], 1, b'', b'no such file'))
    client = SSHClient('myserver', runner=runner)
    with pytest.raises(SSHError, match='no such file'):
        client.run('false')


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

def _construct(**overrides):
    kwargs = dict(
        channel=MagicMock(remote_service='svc'),
        cache=MagicMock(),
        manifest=MagicMock(),
        temp_folder=MagicMock(),
        url='ssh://myserver/srv',
        auth_method=AuthMethod.NONE,
        user=None,
        credentials=None,
        op_mode=MagicMock(),
        truststore=False,
        options=None,
    )
    kwargs.update(overrides)
    return SSH(**kwargs)


def test_missing_url():
    with pytest.raises(SyntaxError, match='url is required'):
        _construct(url=None)


def test_auth_method_must_be_none():
    with pytest.raises(SyntaxError, match='auth-method none'):
        _construct(auth_method=AuthMethod.BASIC)


def test_credentials_are_ignored_with_warning():
    with patch('rbbuild.service.repository.ssh.term') as term:
        svc = _construct(credentials='secret')
    term.warning.assert_called_once()
    assert svc.auth is None


def test_user_of_user_config_overrides_url():
    assert _construct(url='ssh://jdoe@myserver/srv').client.user == 'jdoe'
    assert _construct(url='ssh://jdoe@myserver/srv', user='other').client.user == 'other'


def test_options():
    svc = _construct(options={'transfer': 'cat', 'ssh-options': ['-J', 'jumphost']})
    assert svc.client.transfer == 'cat'
    assert svc.client.options == ['-J', 'jumphost']


def test_can_copy_to():
    svc = _construct(user='jdoe')
    assert svc.can_copy_to(_construct(user='jdoe'))
    assert not svc.can_copy_to(_construct(user='other'))
    assert not svc.can_copy_to(_construct(url='ssh://otherserver/srv', user='jdoe'))


def test_resource_url():
    svc = _construct(channel=MagicMock(remote_service='svc', repository='repo', root_path='c'))
    assert svc.resource_url(Package(name='mypkg', version='1.0')) == \
        'ssh://myserver/srv/repo/c/mypkg/1.0'


# ---------------------------------------------------------------------------
# Repository operations
# ---------------------------------------------------------------------------

@posix_only
@pytest.mark.parametrize('transfer', ['sftp', 'scp', 'cat'])
def test_upload_and_download(tmp_path, transfer):
    svc = _make_ssh(tmp_path, transfer=transfer)
    svc.upload_component('mypkg', '1.0', _component(tmp_path))

    remote = _remote_file(tmp_path, 'mypkg', '1.0', 'mypkg-1.0.tar.xz')
    assert remote.read_bytes() == b'data'
    assert [p.name for p in remote.parent.iterdir()] == ['mypkg-1.0.tar.xz']

    comp = Component(name='default', suffix='tar.xz', filename='mypkg-1.0.tar.xz')
    localfile = svc.get_component(Package(name='mypkg', version='1.0'), comp)
    assert localfile.read_bytes() == b'data'


@posix_only
def test_upload_conflict(tmp_path):
    svc = _make_ssh(tmp_path)
    svc.upload_component('mypkg', '1.0', _component(tmp_path))
    with pytest.raises(VersionConflictError):
        svc.upload_component('mypkg', '1.0', _component(tmp_path, content=b'new'))
    remote = _remote_file(tmp_path, 'mypkg', '1.0', 'mypkg-1.0.tar.xz')
    assert remote.read_bytes() == b'data'


# A file that appears between the check and the rename is not replaced
@posix_only
def test_upload_conflict_on_finalize(tmp_path):
    svc = _make_ssh(tmp_path)
    remote = _remote_file(tmp_path, 'mypkg', '1.0', 'mypkg-1.0.tar.xz')
    put = svc.client.put

    def put_and_race(localfile, target):
        put(localfile, target)
        remote.write_bytes(b'other')

    svc.client.put = put_and_race
    with pytest.raises(VersionConflictError):
        svc.upload_component('mypkg', '1.0', _component(tmp_path))
    assert remote.read_bytes() == b'other'
    assert [p.name for p in remote.parent.iterdir()] == ['mypkg-1.0.tar.xz']


@posix_only
def test_upload_dry_run(tmp_path):
    svc = _make_ssh(tmp_path, dry_run=True)
    svc.upload_component('mypkg', '1.0', _component(tmp_path))
    assert not _remote_file(tmp_path).exists()
    assert svc.client._runner.calls == []


def test_upload_missing_file(tmp_path):
    svc = _make_ssh(tmp_path)
    comp = Component(name='default', suffix='txt', filename='x.txt',
                     localpath=tmp_path / 'missing.txt')
    with pytest.raises(RuntimeError, match='does not exist'):
        svc.upload_component('mypkg', '1.0', comp)


@posix_only
def test_paths_with_special_characters(tmp_path):
    svc = _make_ssh(tmp_path, root_path="my comp's")
    svc.upload_component('mypkg', '1.0', _component(tmp_path, filename='a "b".txt'))
    remote = tmp_path / 'srv' / 'repo' / "my comp's" / 'mypkg' / '1.0' / 'a "b".txt'
    assert remote.read_bytes() == b'data'
    assert svc.list_files('mypkg', '1.0') == ['a "b".txt']


@posix_only
def test_relative_path_below_login_folder(tmp_path):
    svc = _make_ssh(tmp_path, url='ssh://myserver/~/rbbuild')
    svc.upload_component('mypkg', '1.0', _component(tmp_path))
    remote = tmp_path / 'home' / 'rbbuild' / 'repo' / 'components' / 'mypkg' / '1.0'
    assert (remote / 'mypkg-1.0.tar.xz').exists()


@posix_only
def test_listing(tmp_path):
    svc = _make_ssh(tmp_path)
    for name, version in [('mypkg', '1.0'), ('mypkg', '2.0'), ('other', '1.0')]:
        folder = _remote_file(tmp_path, name, version)
        folder.mkdir(parents=True)
        (folder / f'{name}-{version}-manifest.json').write_text('{}')
        (folder / f'{name}-{version}.tar.xz').write_text('')
    (_remote_file(tmp_path, 'mypkg', '1.0') / '.x.tar.xz.0.part').write_text('')

    assert svc.get_versions('mypkg') == ['1.0', '2.0']
    assert svc.get_versions('missing') == []
    assert list(svc.list_package_names(None)) == ['mypkg', 'other']
    assert list(svc.list_package_names('my*')) == ['mypkg']
    assert svc.list_files('mypkg', '1.0') == ['mypkg-1.0-manifest.json', 'mypkg-1.0.tar.xz']
    assert svc.list_manifest_names('mypkg', '1.0') == ['mypkg-1.0-manifest.json']


@posix_only
def test_list_package_names_of_missing_channel(tmp_path):
    svc = _make_ssh(tmp_path)
    assert list(svc.list_package_names(None)) == []


@posix_only
@pytest.mark.parametrize('legacy', [False, True])
def test_get_package(tmp_path, legacy):
    svc = _make_ssh(tmp_path)
    folder = _remote_file(tmp_path, 'mypkg', '1.0')
    folder.mkdir(parents=True)
    fname = f'mypkg-1.0{"-legacy" if legacy else ""}-manifest.json'
    (folder / fname).write_text('{"x": 1}')

    path = svc.get_package(Package(name='mypkg', version='1.0'))
    assert path.name == fname
    assert json.loads(path.read_text()) == {'x': 1}


@posix_only
def test_get_package_not_found(tmp_path):
    svc = _make_ssh(tmp_path)
    with pytest.raises(LookupError):
        svc.get_package(Package(name='mypkg', version='1.0'))


@posix_only
def test_get_package_plain(tmp_path):
    svc = _make_ssh(tmp_path, chtype='plain')
    folder = _remote_file(tmp_path, 'tool', '1.0')
    folder.mkdir(parents=True)
    (folder / 'tool.zip').write_text('')

    data = json.loads(svc.get_package(Package(name='tool', version='1.0')).read_text())
    assert [c['filename'] for c in data['package']['components']] == ['tool.zip']


def test_get_package_unknown_channel_type(tmp_path):
    svc = _make_ssh(tmp_path, chtype='pypi')
    with pytest.raises(RuntimeError, match='Unknown SSH channel type'):
        svc.get_package(Package(name='mypkg', version='1.0'))


@posix_only
def test_delete(tmp_path):
    svc = _make_ssh(tmp_path)
    svc.upload_component('mypkg', '1.0', _component(tmp_path))
    assert svc.delete('mypkg', '1.0') is True
    assert not _remote_file(tmp_path, 'mypkg', '1.0').exists()
    assert svc.delete('mypkg', '1.0') is False


@posix_only
def test_copy_between_channels(tmp_path):
    svc = _make_ssh(tmp_path)
    svc.upload_component('mypkg', '1.0', _component(tmp_path))
    destination = MagicMock(repository='release', root_path='components')

    args = dict(localfile=Path('mypkg-1.0.tar.xz'), name='mypkg', version='1.0',
                source_channel=svc.channel, destination_channel=destination, sha1sum=None)
    assert svc.copy(**args) is True
    copied = tmp_path / 'srv' / 'release' / 'components' / 'mypkg' / '1.0' / 'mypkg-1.0.tar.xz'
    assert copied.read_bytes() == b'data'

    # Existing files are skipped, unless forced
    copied.write_bytes(b'old')
    assert svc.copy(**args) is False
    assert copied.read_bytes() == b'old'

    svc.op_mode.force = True
    assert svc.copy(**args) is True
    assert copied.read_bytes() == b'data'


# Profile options and the user of the user configuration reach the service
def test_service_from_repository_manager(tmp_path):
    channel = Channel(
        name='myserver',
        default_channel='myserver',
        channels_config={'myserver': {
            'type': 'rbbuild', 'remote_service': 'my_server', 'repository': 'default'}},
        source_path=str(tmp_path),
    )
    repoman = RepositoryManager(
        deps_parser=MagicMock(),
        selected_channel=channel,
        target_toolchain=None,
        op_mode=MagicMock(),
        cache_provider=lambda channel: MagicMock(),
        services_config={'my_server': {
            'type': 'ssh', 'url': 'ssh://myserver/srv', 'transfer': 'cat'}},
        user_config={'my_server': {'user': 'jdoe'}},
        toolchains_config={},
        ssh=providers.Factory(
            SSH, manifest=MagicMock(), temp_folder=MagicMock(), op_mode=MagicMock()),
    )
    svc = repoman.service(channel)
    assert isinstance(svc, SSH)
    assert svc.client.transfer == 'cat'
    assert svc.client.user == 'jdoe'


# Install channels: <path of url>/<repository>/<root_path>; /~/ is the login folder
@pytest.mark.parametrize('url, expected', [
    ('ssh://myserver/srv', '/srv/repo/$PACKAGE'),
    ('ssh://myserver/~/apps', 'apps/repo/$PACKAGE'),
    ('ssh://myserver', 'repo/$PACKAGE'),
])
def test_install_folder(tmp_path, url, expected):
    svc = _make_ssh(tmp_path, url=url, root_path='$PACKAGE')
    assert svc.install_folder() == expected
