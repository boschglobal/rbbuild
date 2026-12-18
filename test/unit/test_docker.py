# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import gzip
import subprocess

from compression import zstd
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from rbbuild.buildsystem.docker import Docker, image_name, image_tag
from rbbuild.buildsystem.packaging import Packaging
from rbbuild.package.component import Component
from rbbuild.package.package import Package

# Unit tests for the docker build tool. FakeEngine records the commands and
# writes a fake image archive for "save".


class FakeEngine:
    def __init__(self, returncode=0):
        self.calls = []
        self.returncode = returncode
        self.contexts = []


    def __call__(self, args):
        self.calls.append(args)
        if args[1] == 'build':
            context = Path(args[-1])
            self.contexts.append(sorted(
                p.relative_to(context).as_posix() for p in context.rglob('*') if p.is_file()))
        elif args[1] == 'save':
            Path(args[args.index('-o') + 1]).write_bytes(b'image ' + args[-1].encode())
        return subprocess.CompletedProcess(args, self.returncode)


@pytest.fixture
def project(tmp_path, monkeypatch):
    source = tmp_path / 'src'
    (source / 'obj').mkdir(parents=True)
    (source / 'Dockerfile').write_text('FROM scratch\n')
    (source / 'web' / 'static').mkdir(parents=True)
    (source / 'web' / 'static' / 'index.html').write_text('<html/>')
    (source / 'nginx.conf').write_text('')
    (source / 'obj' / 'mypkg-1.0-py3-none-any.whl').write_text('wheel')
    monkeypatch.chdir(source)
    return source


def _paths(source):
    return MagicMock(source=source, build=source / 'obj')


def _docker(source, config, engine=None):
    paths = _paths(source)
    engine = engine or FakeEngine()
    return Docker(config, paths, Packaging({}, paths), runner=engine), engine


def _package(version='1.0'):
    pkg = Package(name='mypkg', version=version)
    pkg.components.append(Component(
        name='mypkg', suffix='whl', filename='mypkg-1.0-py3-none-any.whl', localpath='obj'))
    return pkg


@pytest.mark.parametrize('name, expected', [
    ('MyPkg-App', 'mypkg-app'),
    ('my pkg+app', 'my-pkg-app'),
    ('registry.example.com/team/app', 'registry.example.com/team/app'),
])
def test_image_name(name, expected):
    assert image_name(name) == expected


def test_image_tag():
    assert image_tag('1.2.3.4.dev1+rbbuild.1234') == '1.2.3.4.dev1-rbbuild.1234'


def test_available(project):
    assert Docker({'app': {}}, _paths(project), MagicMock()).available
    assert not Docker({}, _paths(project), MagicMock()).available
    assert not Docker(None, _paths(project), MagicMock()).available


def test_package_builds_and_saves_image(project):
    docker, engine = _docker(project, {'app': {}})
    pkg = _package()
    docker.package(pkg)

    build, save = engine.calls
    assert build == [
        'docker', 'build',
        '-f', str(project / 'Dockerfile'),
        '-t', 'mypkg-app:1.0',
        '--label', 'org.opencontainers.image.title=mypkg',
        '--label', 'org.opencontainers.image.version=1.0',
        str(project / 'obj' / 'docker' / 'app'),
    ]
    assert save[:3] == ['docker', 'save', '-o']
    assert save[-1] == 'mypkg-app:1.0'

    comp = pkg.components[-1]
    assert comp.name == 'app'
    assert comp.suffix == 'tar.gz'
    assert comp.filename == 'mypkg-1.0-app.tar.gz'
    assert comp.localpath == 'obj'
    assert comp.checksum
    with gzip.open(project / 'obj' / comp.filename) as fd:
        assert fd.read() == b'image mypkg-app:1.0'
    assert not list((project / 'obj').glob('*.tmp'))


def test_package_options(project):
    (project / 'docker').mkdir()
    (project / 'docker' / 'Dockerfile').write_text('FROM scratch\n')
    docker, engine = _docker(project, {'web': {
        'dockerfile': 'docker/Dockerfile',
        'image': 'registry.example.com/MyApp',
        'target': 'web',
        'platform': 'linux/amd64',
        'build_args': ['BASE=ubuntu:26.04', 'PORT=8000'],
        'engine': 'podman',
    }})
    docker.package(_package(version='1.0+local.1'))

    build = engine.calls[0]
    assert build[:4] == ['podman', 'build', '-f', str(project / 'docker' / 'Dockerfile')]
    assert build[build.index('-t') + 1] == 'registry.example.com/myapp:1.0-local.1'
    assert build[-9:-1] == [
        '--build-arg', 'BASE=ubuntu:26.04', '--build-arg', 'PORT=8000',
        '--target', 'web', '--platform', 'linux/amd64',
    ]
    assert engine.calls[1][0] == 'podman'


@pytest.mark.parametrize('suffix', ['tar', 'tar.xz', 'tar.zst'])
def test_package_suffix(project, suffix):
    docker, _ = _docker(project, {'app': {'suffix': suffix}})
    pkg = _package()
    docker.package(pkg)
    fpath = project / 'obj' / f'mypkg-1.0-app.{suffix}'
    assert pkg.components[-1].filename == fpath.name
    if suffix == 'tar.zst':
        assert zstd.decompress(fpath.read_bytes()) == b'image mypkg-app:1.0'
    elif suffix == 'tar':
        assert fpath.read_bytes() == b'image mypkg-app:1.0'


def test_package_with_toolchain(project):
    docker, _ = _docker(project, {'app': {}})
    pkg = _package()
    pkg.toolchain = 'linux-native'
    docker.package(pkg)
    assert pkg.components[-1].filename == 'mypkg-1.0-linux-native-app.tar.gz'


def test_build_context(project):
    docker, engine = _docker(project, {'app': {
        'inputs': ['mypkg'],
        'files': [
            'nginx.conf',
            {'src': 'web/static', 'strip': 'web', 'dest': 'www'},
        ],
    }})
    docker.package(_package())
    assert engine.contexts == [[
        'components/mypkg-1.0-py3-none-any.whl',
        'nginx.conf',
        'www/static/index.html',
    ]]


# Each build starts with a fresh context
def test_build_context_is_recreated(project):
    stale = project / 'obj' / 'docker' / 'app' / 'stale.txt'
    stale.parent.mkdir(parents=True)
    stale.write_text('')
    docker, engine = _docker(project, {'app': {}})
    docker.package(_package())
    assert engine.contexts == [[]]


def test_missing_input_component(project):
    docker, _ = _docker(project, {'app': {'inputs': ['other']}})
    with pytest.raises(LookupError, match='"other" not found'):
        docker.package(_package())


def test_missing_dockerfile(project):
    docker, _ = _docker(project, {'app': {'dockerfile': 'missing/Dockerfile'}})
    with pytest.raises(FileNotFoundError):
        docker.package(_package())


@pytest.mark.parametrize('config, message', [
    ({'image_name': 'x'}, 'unknown keys: image_name'),
    ({'suffix': 'zip'}, 'invalid suffix'),
    ({'build_args': {'A': '1'}}, 'build-args'),
    ({'build_args': ['A']}, 'build-args'),
])
def test_invalid_config(project, config, message):
    docker, _ = _docker(project, {'app': config})
    with pytest.raises(SyntaxError, match=message):
        docker.package(_package())


def test_build_failure(project):
    docker, _ = _docker(project, {'app': {}}, engine=FakeEngine(returncode=1))
    with pytest.raises(RuntimeError, match='Command failed'):
        docker.package(_package())


def test_engine_not_found(project):
    docker, _ = _docker(project, {'app': {}}, engine=MagicMock(side_effect=FileNotFoundError))
    with pytest.raises(RuntimeError, match='docker not found'):
        docker.package(_package())


def test_clean(project):
    docker, _ = _docker(project, {'app': {}})
    docker.package(_package())
    docker.clean(remove_staging=False)
    assert not (project / 'obj' / 'docker').exists()
    assert (project / 'obj' / 'mypkg-1.0-app.tar.gz').exists()
