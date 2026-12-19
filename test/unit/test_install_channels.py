# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

from unittest.mock import MagicMock, patch

import pytest

from rbbuild.core.channel import Channel, check_readable, publish_channel_names
from rbbuild.package.component import Component
from rbbuild.package.package import Package
from rbbuild.service.repository.manager import RepositoryManager

# Selection of channels for publishing and dependencies, and the dispatch of
# uploads and promotions to install channels.


_CHANNELS = {
    'release': {
        'type': 'rbbuild', 'remote_service': 'svc', 'repository': 'r',
        'branch_pattern': ['main', 'v*'],
    },
    'test': {
        'type': 'rbbuild', 'remote_service': 'svc', 'repository': 't',
        'branch_pattern': ['develop', 'release/*'],
        'publish_also': ['staging', 'mirror'],
    },
    'staging': {'type': 'install', 'host': 'devhost', 'method': 'archive'},
    'mirror': {'type': 'rbbuild', 'remote_service': 'svc', 'repository': 'm'},
    'device': {'type': 'install', 'host': 'devhost', 'method': 'opkg'},
    'development': {'type': 'rbbuild', 'remote_service': 'svc', 'repository': 'd', 'development': True},
}


def _on_branch(name):
    repo = MagicMock()
    repo.head.is_detached = False
    repo.head.ref.name = name
    return patch('rbbuild.core.channel.Repo', return_value=repo)


@pytest.fixture(autouse=True)
def _no_branch_name(monkeypatch):
    monkeypatch.delenv('BRANCH_NAME', raising=False)


def _channel(name, **kwargs):
    return Channel(name=name, default_channel='development', channels_config=_CHANNELS,
                   source_path='/src', **kwargs)


def _names(selection, channels=_CHANNELS):
    return publish_channel_names(selection, 'development', channels, '/src')


# --- publish targets ---

def test_publish_selection_lists_channels_in_order():
    assert _names(' device, release ') == ['device', 'release']


def test_publish_selection_brings_publish_also():
    assert _names('test') == ['test', 'staging', 'mirror']
    assert _names('test,mirror,device') == ['test', 'staging', 'mirror', 'device']


def test_publish_without_selection_uses_matching_channel():
    with _on_branch('develop'):
        assert _names(None) == ['test', 'staging', 'mirror']


def test_publish_without_match_uses_default_channel():
    with _on_branch('feature/x'):
        assert _names(None) == ['development']


# CI checkouts are detached: BRANCH_NAME is the branch, or the tag of a tag build
def test_branch_name_selects_channel(monkeypatch):
    monkeypatch.setenv('BRANCH_NAME', 'v1.2.3')
    assert _names(None) == ['release']


def test_several_matching_channels_are_an_error():
    channels = {**_CHANNELS, 'other': {'type': 'rbbuild', 'remote_service': 'svc', 'branch_pattern': ['main']}}
    with _on_branch('main'), pytest.raises(SyntaxError, match='several channels: release, other'):
        _names(None, channels)


# publish-also is one level deep: also prevents cycles (a -> b -> a)
@pytest.mark.parametrize('links', [
    {'a': ['b'], 'b': ['a']},
    {'a': ['b'], 'b': ['c'], 'c': []},
])
def test_publish_also_is_one_level(links):
    channels = {n: {'type': 'rbbuild', 'remote_service': 'svc', 'publish_also': p} for n, p in links.items()}
    with pytest.raises(SyntaxError, match='only one level'):
        _names('a', channels)


def test_publish_also_of_unknown_channel():
    channels = {'a': {'type': 'rbbuild', 'remote_service': 'svc', 'publish_also': ['nope']}}
    with pytest.raises(LookupError, match='nope'):
        _names('a', channels)


def test_published_repositories_need_same_development():
    with pytest.raises(SyntaxError, match='differ in "development"'):
        _names('development,release')


# --- dependency channel ---

def test_dependencies_from_first_selected_repository_channel():
    assert _channel('device,mirror,release').name == 'mirror'


def test_dependencies_of_install_selection_from_default_channel():
    assert _channel('device').name == 'development'


def test_dependencies_from_matching_channel():
    with _on_branch('main'):
        assert _channel(None).name == 'release'


def test_install_channel_by_explicit_name():
    channel = _channel('device', for_dependencies=False)
    assert channel.is_install
    assert channel.remote_service == 'devhost'
    assert channel.repository == ''


def test_check_readable():
    check_readable('release', _CHANNELS, 'pkq')
    with pytest.raises(SyntaxError, match='device is an install channel and cannot be read'):
        check_readable('device', _CHANNELS, 'pkq')


def test_channel_without_remote_service():
    with pytest.raises(SyntaxError, match='remote-service is required'):
        Channel(name='x', default_channel='x', channels_config={'x': {'type': 'rbbuild'}}, source_path='')


# --- RepositoryManager ---

def _repoman(service, dry_run=False):
    repoman = RepositoryManager.__new__(RepositoryManager)
    repoman.service = lambda channel: service
    repoman.op_mode = MagicMock(force=False, dry_run=dry_run)
    return repoman


def _pkg(channel, toolchain=None):
    pkg = Package(name='mypkg', version='1.0')
    pkg.channel = channel
    pkg.toolchain = toolchain
    pkg.components = [Component(name='app', suffix='ipk', filename='mypkg_1.0_armv7.ipk')]
    return pkg


def test_upload_to_install_channel_installs():
    channel = _channel('device', for_dependencies=False)
    service = MagicMock()
    pkg = _pkg(channel)
    with patch('rbbuild.service.repository.manager.Installer') as installer_cls:
        installer_cls.return_value.install.return_value = pkg.components
        assert list(_repoman(service).upload(pkg)) == pkg.components

    installer_cls.assert_called_once_with(channel, service.client, service.install_folder.return_value)
    installer_cls.return_value.install.assert_called_once_with('mypkg', '1.0', pkg.components)
    service.upload_component.assert_not_called()


# rbbuild --publish -n must not run anything on the host
def test_dry_run_upload_to_install_channel_installs_nothing():
    channel = _channel('device', for_dependencies=False)
    service = MagicMock()
    pkg = _pkg(channel)
    with patch('rbbuild.service.repository.manager.Installer') as installer_cls:
        installer_cls.return_value.fits.return_value = True
        installer_cls.return_value.files.return_value = pkg.components
        assert list(_repoman(service, dry_run=True).upload(pkg)) == []

    installer_cls.return_value.install.assert_not_called()
    service.client.run.assert_not_called()


def test_install_channel_needs_ssh_service():
    channel = _channel('device', for_dependencies=False)
    with pytest.raises(SyntaxError, match='type ssh'):
        list(_repoman(MagicMock(spec=[])).upload(_pkg(channel)))


def test_install_skips_unfitting_toolchain():
    cfg = dict(_CHANNELS, device={**_CHANNELS['device'], 'toolchains': ['linux-armv7']})
    channel = Channel(name='device', default_channel='device', channels_config=cfg,
                      source_path='', for_dependencies=False)
    service = MagicMock()
    assert list(_repoman(service).upload(_pkg(channel, toolchain='linux-native'))) == []


def test_promote_into_install_channel_downloads_and_installs():
    source = _channel('release')
    destination = _channel('device', for_dependencies=False)
    pkg = _pkg(source)
    repoman = _repoman(MagicMock())
    downloaded = [Component(name='app', suffix='ipk', filename='mypkg_1.0_armv7.ipk', localpath='/tmp/x')]
    repoman.download = MagicMock(return_value=iter(downloaded))
    with patch('rbbuild.service.repository.manager.Installer') as installer_cls:
        installer_cls.return_value.install.return_value = downloaded
        assert list(repoman.promote(pkg, destination)) == downloaded

    installer_cls.return_value.install.assert_called_once_with('mypkg', '1.0', downloaded)


def test_promote_into_read_only_install_channel():
    cfg = dict(_CHANNELS, device={**_CHANNELS['device'], 'permissions': 'read'})
    destination = Channel(name='device', default_channel='device', channels_config=cfg,
                          source_path='', for_dependencies=False)
    with pytest.raises(PermissionError):
        list(_repoman(MagicMock()).promote(_pkg(_channel('release')), destination))


def test_delete_from_install_channel_is_an_error():
    channel = _channel('device', for_dependencies=False)
    with pytest.raises(SyntaxError, match='cannot be deleted'):
        _repoman(MagicMock()).delete(_pkg(channel))
