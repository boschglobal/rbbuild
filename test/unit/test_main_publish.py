# SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

from unittest.mock import MagicMock

import pytest

from rbbuild.__main__ import RBBuildMain
from rbbuild.package.component import Component
from rbbuild.package.package import Package
from rbbuild.service.repository.repository import VersionConflictError

# Unit tests for RBBuildMain.publish() version-conflict retry loop.
# build_tools()/package() are stubbed on the instance so only the
# orchestration logic in publish() itself is under test.


def _make_paths(tmp_path):
    (tmp_path / 'manifest.json').write_text('{}')
    paths = MagicMock()
    paths.build = tmp_path
    paths.source = tmp_path
    return paths


def _make_manifest(pkg):
    manifest = MagicMock()
    manifest.manifest_parser.parse.return_value = pkg
    manifest.make_filename.return_value = f'{pkg.name}-{pkg.version}-manifest.json'
    return manifest


def _channel(name, permissions='upload', is_install=False):
    channel = MagicMock()
    channel.name = name
    channel.permissions = permissions
    channel.is_install = is_install
    return channel


def _make_channel_factory(permissions='upload'):
    return lambda name, **kwargs: _channel(name, permissions)


def _make_rbbuild_main(pkg, pkgman, tmp_path, permissions='upload'):
    rbbuild_main = RBBuildMain()
    rbbuild_main.build_tools = lambda: [pkgman]
    rbbuild_main.package = MagicMock()

    def _call(chname='development'):
        return rbbuild_main.publish(
            chname,
            paths=_make_paths(tmp_path),
            manifest=_make_manifest(pkg),
            channel_factory=_make_channel_factory(permissions),
            default_channel='development',
            channels_config={'development': {'type': 'rbbuild'}},
        )

    return rbbuild_main, _call


# No conflict: publish succeeds on the first attempt, no repackage happens.
def test_publish_succeeds_without_conflict(tmp_path):
    pkg = Package(name='mypkg', version='1.2.3.4')
    pkg.toolchain = None
    pkg.components = []

    pkgman = MagicMock()
    rbbuild_main, call = _make_rbbuild_main(pkg, pkgman, tmp_path)

    call()

    pkgman.publish.assert_called_once()
    rbbuild_main.package.assert_not_called()
    assert pkg.version == '1.2.3.4'


# A single conflict appends a 5th version digit, repackages once, and
# succeeds on retry.
def test_publish_retries_once_on_single_conflict(tmp_path):
    pkg = Package(name='mypkg', version='1.2.3.4')
    pkg.toolchain = None
    pkg.components = []

    pkgman = MagicMock()
    pkgman.publish.side_effect = [VersionConflictError('already published'), None]
    rbbuild_main, call = _make_rbbuild_main(pkg, pkgman, tmp_path)

    call()

    assert pkgman.publish.call_count == 2
    rbbuild_main.package.assert_called_once()
    assert pkg.version == '1.2.3.4.1'


# A pre-existing 5th digit is incremented (not reset) on each conflict, and
# repackage is called once per conflict encountered.
def test_publish_increments_existing_fifth_digit_on_repeated_conflicts(tmp_path):
    pkg = Package(name='mypkg', version='1.2.3.4')
    pkg.toolchain = None
    pkg.components = []

    pkgman = MagicMock()
    pkgman.publish.side_effect = [
        VersionConflictError('already published'),
        VersionConflictError('already published'),
        None,
    ]
    rbbuild_main, call = _make_rbbuild_main(pkg, pkgman, tmp_path)

    call()

    assert pkgman.publish.call_count == 3
    assert rbbuild_main.package.call_count == 2
    assert pkg.version == '1.2.3.4.2'


# A non-conflict error must propagate immediately without repackaging.
def test_publish_propagates_non_conflict_errors(tmp_path):
    pkg = Package(name='mypkg', version='1.2.3.4')
    pkg.toolchain = None
    pkg.components = []

    pkgman = MagicMock()
    pkgman.publish.side_effect = RuntimeError('network down')
    rbbuild_main, call = _make_rbbuild_main(pkg, pkgman, tmp_path)

    with pytest.raises(RuntimeError, match='network down'):
        call()

    pkgman.publish.assert_called_once()
    rbbuild_main.package.assert_not_called()


# publish() must reject channels without at least upload permission before
# ever attempting to publish (unchanged pre-existing behavior).
def test_publish_rejects_insufficient_permissions(tmp_path):
    pkg = Package(name='mypkg', version='1.2.3.4')
    pkg.toolchain = None
    pkg.components = []

    pkgman = MagicMock()
    rbbuild_main, call = _make_rbbuild_main(pkg, pkgman, tmp_path, permissions='read')

    with pytest.raises(PermissionError):
        call()

    pkgman.publish.assert_not_called()


def _publish_to_channels(tmp_path, pkg, pkgman, channels, selection, publish_also=None):
    rbbuild_main = RBBuildMain()
    rbbuild_main.build_tools = lambda: [pkgman]
    rbbuild_main.package = MagicMock()
    by_name = {c.name: c for c in channels}
    channels_config = {
        c.name: {'type': 'install' if c.is_install else 'rbbuild', 'publish_also': (publish_also or {}).get(c.name, [])}
        for c in channels
    }
    rbbuild_main.publish(
        selection,
        paths=_make_paths(tmp_path),
        manifest=_make_manifest(pkg),
        channel_factory=lambda name, **kwargs: by_name[name],
        default_channel='development',
        channels_config=channels_config,
    )
    return [call.args[0] for call in pkgman.publish.call_args_list], rbbuild_main


def _pkg_with_components(*names):
    pkg = Package(name='mypkg', version='1.2.3.4')
    pkg.toolchain = None
    pkg.components = [Component(name=n, suffix='tar.gz', filename=f'mypkg-{n}.tar.gz') for n in names]
    return pkg


# Install channels come after repository channels, whatever the selection order
def test_publish_repositories_before_install_channels(tmp_path):
    channels = [_channel('device', is_install=True), _channel('release')]
    published, _ = _publish_to_channels(
        tmp_path, _pkg_with_components('app'), MagicMock(), channels, 'device,release')
    assert [p.channel.name for p in published] == ['release', 'device']


# A conflict in a repository channel changes the version also for install channels
def test_publish_install_channel_gets_bumped_version(tmp_path):
    pkgman = MagicMock()
    versions = []

    def publish(pkg):
        versions.append((pkg.channel.name, pkg.version))
        if len(versions) == 1:
            raise VersionConflictError('already published')

    pkgman.publish.side_effect = publish
    channels = [_channel('release'), _channel('device', is_install=True)]
    _publish_to_channels(tmp_path, _pkg_with_components('app'), pkgman, channels, 'release,device')
    assert versions == [('release', '1.2.3.4'), ('release', '1.2.3.4.1'), ('device', '1.2.3.4.1')]


# The selected channel brings its publish-also channels; every channel gets
# the complete package
def test_publish_also(tmp_path):
    channels = [_channel('test'), _channel('mirror'), _channel('staging', is_install=True)]
    published, _ = _publish_to_channels(
        tmp_path, _pkg_with_components('app', 'docs'), MagicMock(), channels, 'test',
        publish_also={'test': ['staging', 'mirror']})
    assert [p.channel.name for p in published] == ['test', 'mirror', 'staging']
    assert all([c.name for c in p.components] == ['app', 'docs'] for p in published)


# All channels are checked before anything is published
def test_publish_checks_permissions_of_all_channels_first(tmp_path):
    pkgman = MagicMock()
    channels = [_channel('release'), _channel('mirror', permissions='read')]
    with pytest.raises(PermissionError):
        _publish_to_channels(tmp_path, _pkg_with_components('app'), pkgman, channels, 'release,mirror')
    pkgman.publish.assert_not_called()


# --- order of the action chain ---

def _run_actions(actions):
    main = RBBuildMain()
    calls = []
    for name in ('clean', 'fetch', 'install_deps', 'setup', 'build', 'static_code_analysis',
                 'stage', 'run_tests', 'run_executable', 'documentation', 'package', 'publish'):
        setattr(main, name, lambda *args, name=name, **kwargs: calls.append(name))
    args = MagicMock(list=False, generate_path=None, version=False, upload=None, delete=None,
                     licenses=False, verbose=False, execute='app')
    main.main(args, settings=MagicMock(), rbbuild_config={'actions': list(actions)},
              toolchain='none-any')
    return calls


# rbbuild -p --publish publishes what it packaged
def test_publish_runs_last():
    assert _run_actions(['publish', 'package', 'execute', 'documentation', 'build']) == [
        'build', 'run_executable', 'documentation', 'package', 'publish']


def test_unknown_action_is_reported_also_with_publish():
    with pytest.raises(SyntaxError, match='Unknown actions in "actions": install'):
        _run_actions(['publish', 'install'])
