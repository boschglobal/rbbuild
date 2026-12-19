# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import os
import subprocess
import sys
import tarfile

from pathlib import Path

import pytest

from rbbuild.core.channel import Channel
from rbbuild.package.component import Component
from rbbuild.service.installer import InstallError, Installer
from rbbuild.service.ssh_client import SSHClient

# The installation scripts run in a local sh that stands in for the host.
# Package managers, docker and sudo are stubs that log their calls.
pytestmark = pytest.mark.skipif(sys.platform == 'win32', reason='needs a POSIX shell')


_STUBS = {
    'dpkg': 'echo "dpkg $*" >> "$HOME/calls.log"; [ ! -e "$HOME/fail-dpkg" ]',
    'dpkg-deb': 'echo mypkg',
    'opkg': 'echo "opkg $*" >> "$HOME/calls.log"',
    'rpm': 'echo "rpm $*" >> "$HOME/calls.log"',
    'docker': (
        'echo "docker $*" >> "$HOME/calls.log"\n'
        'case "$1" in\n'
        '  load) echo "Loaded image: registry:5000/myapp:$(cat "$3")" ;;\n'
        '  image) [ -e "$HOME/image-id" ] && cat "$HOME/image-id" ;;\n'
        'esac\n'
        'exit 0'
    ),
    'python': (
        '[ "$1 $2" = "-m venv" ] || exit 1\n'
        'mkdir -p "$3/bin" && touch "$3/bin/python" && chmod +x "$3/bin/python"\n'
        'printf \'#!/bin/sh\\necho "pip $*" >> "$HOME/calls.log"\\n[ ! -e "$HOME/fail-pip" ]\\n\' > "$3/bin/pip"\n'
        'chmod +x "$3/bin/pip"'
    ),
    'sudo': 'printf "%s\\n" "sudo $*" >> "$HOME/calls.log"; shift; exec "$@"',
}


class Host:
    def __init__(self, tmp_path: Path):
        self.home = tmp_path / 'home'
        self.home.mkdir()
        bin_dir = tmp_path / 'bin'
        bin_dir.mkdir()
        for name, body in _STUBS.items():
            stub = bin_dir / name
            stub.write_text(f'#!/bin/sh\n{body}\n')
            stub.chmod(0o755)
        self.env = {**os.environ, 'HOME': str(self.home), 'PATH': f'{bin_dir}{os.pathsep}{os.environ["PATH"]}'}
        self.client = SSHClient('myhost', transfer='cat', runner=self._runner)


    def _runner(self, args, stderr=None, input=None, stdin=None, stdout=None):
        return subprocess.run(
            ['sh', '-c', args[-1]], cwd=self.home, env=self.env,
            input=input, stdin=stdin, stdout=stdout, stderr=stderr,
        )


    def calls(self):
        log = self.home / 'calls.log'
        return log.read_text().splitlines() if log.exists() else []


def _installer(host, folder, **cfg):
    cfg = {'type': 'install', 'host': 'myhost', **cfg}
    channel = Channel(
        name='target', default_channel='target', channels_config={'target': cfg},
        source_path='', for_dependencies=False)
    return Installer(channel, host.client, str(folder))


def _archive(tmp_path, version, name='docs', filename='index.html'):
    content = tmp_path / f'content-{version}-{name}'
    content.mkdir()
    (content / filename).write_text(version)
    archive = tmp_path / f'mypkg-{version}-{name}.tar.gz'
    with tarfile.open(archive, 'w:gz') as tar:
        tar.add(content / filename, arcname=filename)
    return Component(name=name, suffix='tar.gz', filename=archive.name, localpath=archive)


def _file(tmp_path, filename, content='x'):
    path = tmp_path / filename
    path.write_text(content)
    return Component(name=filename.split('.')[0], suffix=filename.split('.', 1)[1],
                     filename=filename, localpath=path)


def _env_hook(name):
    return f'echo "$RBB_VERSION $RBB_PREVIOUS_VERSION $RBB_DIR" >> "$HOME/{name}.log"'


def _log(host, name):
    return (host.home / f'{name}.log').read_text().splitlines()


# --- archive ---

def test_archive_install_and_update(tmp_path):
    host = Host(tmp_path)
    folder = tmp_path / 'www' / 'docs'
    installer = _installer(host, folder, method='archive', post_install=[_env_hook('post')])

    installer.install('mypkg', '1.0', [_archive(tmp_path, '1.0')])
    installer.install('mypkg', '1.1', [_archive(tmp_path, '1.1')])

    assert (folder / 'index.html').read_text() == '1.1'
    assert (folder / '.rbbuild' / 'mypkg').read_text() == '1.1\n'
    assert _log(host, 'post') == [f'1.0  {folder}', f'1.1 1.0 {folder}']
    assert list((host.home / '.cache' / 'rbbuild' / 'incoming').iterdir()) == []


# Several packages share a folder: each keeps its own state
def test_archive_shared_folder(tmp_path):
    host = Host(tmp_path)
    folder = tmp_path / 'www'
    installer = _installer(host, folder, method='archive')

    installer.install('mypkg', '1.0', [_archive(tmp_path, '1.0', filename='a.html')])
    installer.install('other', '2.0', [_archive(tmp_path, '2.0', filename='b.html')])

    assert (folder / 'a.html').read_text() == '1.0'
    assert (folder / 'b.html').read_text() == '2.0'
    assert (folder / '.rbbuild' / 'other').read_text() == '2.0\n'


def test_rollback_never_keeps_failed_installation(tmp_path):
    host = Host(tmp_path)
    folder = tmp_path / 'www'
    _installer(host, folder, method='archive').install('mypkg', '1.0', [_archive(tmp_path, '1.0')])

    failing = _installer(host, folder, method='archive', post_install=[_env_hook('post')], verify=['false'])
    with pytest.raises(InstallError, match='rollback = never'):
        failing.install('mypkg', '1.1', [_archive(tmp_path, '1.1')])

    assert (folder / 'index.html').read_text() == '1.1'
    assert _log(host, 'post') == [f'1.1 1.0 {folder}']
    assert not (tmp_path / 'www.tmp').exists()


def test_rollback_copy_restores_folder(tmp_path):
    host = Host(tmp_path)
    folder = tmp_path / 'www'
    installer = _installer(host, folder, method='archive', rollback='copy')
    installer.install('mypkg', '1.0', [_archive(tmp_path, '1.0')])
    assert not (tmp_path / 'www.tmp').exists()

    failing = _installer(host, folder, method='archive', rollback='copy',
                         post_install=[_env_hook('post')], verify=['false'])
    with pytest.raises(InstallError, match='rolled back to 1.0'):
        failing.install('mypkg', '1.1', [_archive(tmp_path, '1.1', filename='new.html')])

    assert (folder / 'index.html').read_text() == '1.0'
    assert not (folder / 'new.html').exists()
    assert (folder / '.rbbuild' / 'mypkg').read_text() == '1.0\n'
    assert not (tmp_path / 'www.tmp').exists()
    assert _log(host, 'post') == [f'1.1 1.0 {folder}', f'1.0 1.1 {folder}']


def test_rollback_copy_of_first_install_removes_folder(tmp_path):
    host = Host(tmp_path)
    folder = tmp_path / 'www'
    installer = _installer(host, folder, method='archive', rollback='copy', verify=['false'])

    with pytest.raises(InstallError, match='rolled back'):
        installer.install('mypkg', '1.0', [_archive(tmp_path, '1.0')])

    assert not folder.exists()
    assert not (tmp_path / 'www.tmp').exists()


def test_failed_pre_install_changes_nothing(tmp_path):
    host = Host(tmp_path)
    folder = tmp_path / 'www'
    installer = _installer(host, folder, method='archive', pre_install=['false'])

    with pytest.raises(Exception):
        installer.install('mypkg', '1.0', [_archive(tmp_path, '1.0')])

    assert not folder.exists()
    assert list((host.home / '.cache' / 'rbbuild' / 'incoming').iterdir()) == []


def test_same_version_needs_overwrite(tmp_path):
    host = Host(tmp_path)
    folder = tmp_path / 'www'
    _installer(host, folder, method='archive').install('mypkg', '1.0', [_archive(tmp_path, '1.0')])

    upload_only = _installer(host, folder, method='archive', permissions='upload')
    with pytest.raises(InstallError, match='already installed'):
        upload_only.install('mypkg', '1.0', [_archive(tmp_path, '1.0', name='again')])

    overwrite = _installer(host, folder, method='archive', permissions='overwrite')
    overwrite.install('mypkg', '1.0', [_archive(tmp_path, '1.0', name='again2')])


# --- folder ---

# $PACKAGE in the folder: one folder per package; relative folders are
# below the home folder
def test_folder_with_package_name(tmp_path):
    host = Host(tmp_path)
    installer = _installer(host, 'apps/$PACKAGE', method='archive', post_install=[_env_hook('post')])
    installer.install('mypkg', '1.0', [_archive(tmp_path, '1.0')])
    installer.install('other', '2.0', [_archive(tmp_path, '2.0')])
    assert (host.home / 'apps' / 'mypkg' / 'index.html').read_text() == '1.0'
    assert (host.home / 'apps' / 'other' / 'index.html').read_text() == '2.0'
    assert _log(host, 'post')[0] == f'1.0  {host.home}/apps/mypkg'


@pytest.mark.parametrize('folder', ['', '/', '.'])
def test_folder_must_not_be_root_or_home(tmp_path, folder):
    host = Host(tmp_path)
    with pytest.raises(SyntaxError, match='must not be the root or home folder'):
        _installer(host, folder, method='archive').install('mypkg', '1.0', [_archive(tmp_path, '1.0')])


# --- pip ---

def test_pip_installs_wheel_in_venv_and_rolls_back(tmp_path):
    host = Host(tmp_path)
    folder = tmp_path / 'apps' / 'myapp'
    installer = _installer(host, folder, method='pip', rollback='copy')
    installer.install('mypkg', '1.0', [_file(tmp_path, 'mypkg-1.0-py3-none-any.whl')])

    assert (folder / 'bin' / 'pip').exists()
    assert host.calls()[-1].startswith('pip install --no-cache-dir --quiet --force-reinstall ')
    assert host.calls()[-1].endswith('/mypkg-1.0-py3-none-any.whl')

    (host.home / 'fail-pip').touch()
    with pytest.raises(InstallError, match='rolled back to 1.0'):
        installer.install('mypkg', '1.1', [_file(tmp_path, 'mypkg-1.1-py3-none-any.whl')])

    assert (folder / '.rbbuild' / 'mypkg').read_text() == '1.0\n'


def test_pip_reuses_venv(tmp_path):
    host = Host(tmp_path)
    folder = tmp_path / 'venv'
    installer = _installer(host, folder, method='pip')
    installer.install('mypkg', '1.0', [_file(tmp_path, 'mypkg-1.0-py3-none-any.whl')])
    (folder / 'marker').touch()
    installer.install('other', '2.0', [_file(tmp_path, 'other-2.0-py3-none-any.whl')])
    assert (folder / 'marker').exists()


# --- package managers ---

def test_dpkg_install(tmp_path):
    host = Host(tmp_path)
    folder = tmp_path / 'state'
    _installer(host, folder, method='dpkg').install('mypkg', '1.0', [_file(tmp_path, 'mypkg_1.0_amd64.deb')])
    assert host.calls()[-1].startswith('dpkg -i ')
    assert host.calls()[-1].endswith('/mypkg_1.0_amd64.deb')
    assert (folder / '.rbbuild' / 'mypkg').read_text() == '1.0\n'


@pytest.mark.parametrize('method, filename, command', [
    ('opkg', 'mypkg_1.0_armv7.ipk', 'opkg install --force-reinstall --force-downgrade'),
    ('rpm', 'mypkg-1.0.x86_64.rpm', 'rpm -U --replacepkgs --oldpackage'),
])
def test_package_manager_commands(tmp_path, method, filename, command):
    host = Host(tmp_path)
    _installer(host, tmp_path / 'state', method=method).install('mypkg', '1.0', [_file(tmp_path, filename)])
    assert host.calls()[0].startswith(command + ' ')


def test_sudo_wraps_commands(tmp_path):
    host = Host(tmp_path)
    _installer(host, tmp_path / 'state', method='dpkg', sudo=True, post_install=['true']).install(
        'mypkg', '1.0', [_file(tmp_path, 'mypkg_1.0_amd64.deb')])
    assert all(call.startswith(('sudo -n sh -c', 'dpkg')) for call in host.calls())
    assert any(call.startswith('sudo') for call in host.calls())


# --- docker ---

def test_docker_load_and_tag(tmp_path):
    host = Host(tmp_path)
    installer = _installer(
        host, tmp_path / 'state', method='docker', post_install=['echo "$RBB_IMAGE" >> "$HOME/image.log"'])

    installer.install('mypkg', '1.0', [_file(tmp_path, 'mypkg-1.0-app.tar.gz', '1.0')])

    calls = [c for c in host.calls() if not c.startswith('docker load')]
    assert calls == ['docker tag registry:5000/myapp:1.0 registry:5000/myapp:installed']
    assert (host.home / 'image.log').read_text() == 'registry:5000/myapp:installed\n'


# --- configuration ---

# Components that do not fit the method are skipped (no error)
def test_no_matching_component(tmp_path):
    host = Host(tmp_path)
    assert _installer(host, tmp_path / 'state', method='rpm').install('mypkg', '1.0', [_file(tmp_path, 'mypkg.deb')]) == []
    assert host.calls() == []


# The type of packaging decides with the suffix: the source distribution of a
# Python package is no archive to extract, a Docker image or an npm tarball no
# archive either
def test_fit_by_type_of_packaging(tmp_path):
    def comp(filename, type):
        return Component(name=filename, suffix='x', filename=filename, type=type)

    components = [
        comp('mypkg-1.0.tar.gz', 'python'),
        comp('mypkg-1.0-site.tar.xz', 'archive'),
        comp('mypkg-1.0-prod.txz', 'archive'),
        comp('mypkg-1.0-image.tar', 'docker'),
        comp('mypkg-1.0-py3-none-any.whl', 'python'),
        comp('mypkg-1.0.tgz', 'npm'),
        comp('legacy.tar.gz', None),
    ]
    host = Host(tmp_path)
    fits = {m: [c.filename for c in _installer(host, tmp_path / 's', method=m).files(components)]
            for m in ('archive', 'docker', 'pip')}
    assert fits == {
        'archive': ['mypkg-1.0-site.tar.xz', 'mypkg-1.0-prod.txz', 'legacy.tar.gz'],
        'docker': ['mypkg-1.0-image.tar', 'legacy.tar.gz'],
        'pip': ['mypkg-1.0-py3-none-any.whl'],
    }


def test_fits_toolchains(tmp_path):
    installer = _installer(Host(tmp_path), tmp_path / 'state', method='dpkg', toolchains=['linux-aarch64'])
    assert installer.fits(None)
    assert installer.fits('linux-aarch64')
    assert not installer.fits('linux-native')


@pytest.mark.parametrize('cfg, message', [
    ({'method': 'zip'}, 'method must be one of'),
    ({'method': 'archive', 'rollback': 'snapshot'}, 'rollback must be one of'),
    ({'method': 'dpkg', 'rollback': 'copy'}, 'rollback copy is supported by'),
    ({'method': 'dpkg', 'verify': 'true'}, 'must be a list'),
])
def test_invalid_configuration(tmp_path, cfg, message):
    with pytest.raises(SyntaxError, match=message):
        _installer(Host(tmp_path), tmp_path / 'state', **cfg)
