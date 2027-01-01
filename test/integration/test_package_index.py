# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Files of Python packages from a package index (pkg:pypi) as dependencies.
# The index is simulated.

import hashlib
import io
import json
import tarfile
import zipfile

import pytest

from packaging.tags import sys_tags

from test.integration.test_dependencies import store  # noqa: F401


_PYPI = 'https://pypi.org/simple/'
_JSON = 'application/vnd.pypi.simple.v1+json'
_METADATA = '''Metadata-Version: 2.4
Name: demo
Version: {version}
License-Expression: BSD-3-Clause
Author: Jane Doe
Requires-Dist: other
'''

_SERVICE = '''
[profile.services.mirror]
type        = 'pypi'
auth-method = 'none'
url         = 'https://mirror.example.com/upload/'
index-url   = 'https://mirror.example.com/simple/'

[profile.channels.mirror]
type           = 'pypi'
remote-service = 'mirror'
'''

_UV_INDEX = '''
[profile.services.company]
type        = 'artifactory'
auth-method = 'none'
url         = 'https://company.example.com/'

[profile.uv.default-index]
remote-service = 'company'
repository     = 'python'
root-path      = 'simple'
'''


def _wheel(version: str) -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as archive:
        archive.writestr('demo.py', '')
        archive.writestr(f'demo-{version}.dist-info/METADATA',
                         _METADATA.format(version=version))
    return data.getvalue()


def _sdist(version: str) -> bytes:
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode='w:gz') as archive:
        content = _METADATA.format(version=version).encode()
        info = tarfile.TarInfo(f'demo-{version}/PKG-INFO')
        info.size = len(content)
        archive.addfile(info, io.BytesIO(content))
    return data.getvalue()


class Index:
    def __init__(self, requests_mock):
        self.mock = requests_mock


    # Serves the package demo with these files. yanked: withdrawn files
    def serve(self, *names, url=_PYPI, yanked=(), html=False, checksum=None):
        files = []
        for name in names:
            version = name.removesuffix('.tar.gz').split('-')[1]
            data = (_wheel if name.endswith('.whl') else _sdist)(version)
            file_url = f'{url}files/{name}'
            self.mock.get(file_url, content=data)
            files.append({
                'filename': name, 'url': file_url, 'yanked': name in yanked,
                'hashes': {'sha256': checksum
                           or hashlib.sha256(data).hexdigest()}})
        if html:
            links = ''.join(
                f'<a href="{f["url"]}#sha256={f["hashes"]["sha256"]}"'
                f'{" data-yanked" if f["yanked"] else ""}>{f["filename"]}</a>'
                for f in files)
            self.mock.get(f'{url}demo/', text=f'<html>{links}</html>',
                          headers={'Content-Type': 'text/html'})
        else:
            self.mock.get(f'{url}demo/', headers={'Content-Type': _JSON}, json={
                'meta': {'api-version': '1.1'}, 'name': 'demo',
                'files': files})


@pytest.fixture
def index(requests_mock):
    return Index(requests_mock)


def _staged(store) -> list:  # noqa: F811
    return sorted(path.name for path in store.staging().iterdir())


def _add_to_profile(store, text: str):  # noqa: F811
    path = (store.rbbuild.user_home
            / '.config/rbbuild/profiles/deps/deps.toml')
    path.write_text(path.read_text() + text)


def _package_data(store) -> dict:  # noqa: F811
    store.rbbuild.run(['-sbp'])
    path = store.project / 'obj/none-any/manifest.json'
    demo, = json.loads(path.read_text())['dependencies'].values()
    return demo['package']


# The package demo of the channel is another one
@pytest.mark.trace('SPEC-2008', 'SPEC-2304')
@pytest.mark.parametrize('html', [False, True])
@pytest.mark.parametrize('entry, version', [
    ('pkg:pypi/demo', '3.10.0'),
    ('pkg:pypi/Demo', '3.10.0'),
    ('pkg:pypi/demo@3.9.0', '3.9.0'),
    ('pkg:pypi/demo@4.0.0rc1', '4.0.0rc1'),
])
def test_version(store, index, entry, version, html):  # noqa: F811
    store.publish('demo', '9.0.0.1')
    names = [f'demo-{v}-py3-none-any.whl'
             for v in ('3.9.0', '3.10.0', '3.11.0', '4.0.0rc1')]
    index.serve(*names, yanked=names[2:3], html=html)

    assert store.install([entry]) == {'demo': version}
    assert _staged(store) == [f'demo-{version}-py3-none-any.whl']


_ANY = 'demo-1.0-py3-none-any.whl'
_NATIVE = f'demo-1.0-{next(iter(sys_tags()))}.whl'
_FOREIGN = 'demo-1.0-cp27-cp27m-win32.whl'
_SDIST = 'demo-1.0.tar.gz'


@pytest.mark.trace('SPEC-2306')
@pytest.mark.parametrize('names, flags, expected', [
    ([_ANY, _FOREIGN, _NATIVE, _SDIST], '', _NATIVE),
    ([_SDIST, _ANY, _FOREIGN], '', _ANY),
    ([_FOREIGN, _SDIST], '', _SDIST),
    ([_ANY, _SDIST], ' suffix=tar.gz', _SDIST),
    ([_ANY, _SDIST], ' suffix=whl', _ANY),
])
def test_file(store, index, names, flags, expected):  # noqa: F811
    index.serve(*names)

    store.install([f'pkg:pypi/demo package_install_action=copy{flags}'])

    assert _staged(store) == [expected]


@pytest.mark.trace('SPEC-2304')
def test_source_distribution_is_extracted(store, index):  # noqa: F811
    index.serve(_SDIST)

    store.install(['pkg:pypi/demo'])

    assert (store.staging() / 'demo-1.0/PKG-INFO').is_file()


@pytest.mark.trace('SPEC-2306')
@pytest.mark.parametrize('names, flags', [
    ([_FOREIGN], ''), ([_SDIST], ' suffix=whl'), ([_ANY], ' suffix=tar.gz')])
def test_no_file_fits(store, index, names, flags):  # noqa: F811
    index.serve(*names)

    with pytest.raises(Exception, match='demo.*(wheel|file)'):
        store.install([f'pkg:pypi/demo{flags}'])


@pytest.mark.trace('SPEC-2304')
def test_unknown_package(store, index, requests_mock):  # noqa: F811
    store.publish('demo', '1.0.0.1')
    requests_mock.get(f'{_PYPI}demo/', status_code=404)

    with pytest.raises(RuntimeError, match='demo'):
        store.install(['pkg:pypi/demo'])
    assert requests_mock.called


@pytest.mark.trace('SPEC-2305')
def test_index_of_channel(store, index):  # noqa: F811
    _add_to_profile(store, _SERVICE)
    index.serve(_ANY, url='https://mirror.example.com/simple/')

    store.install(['pkg:pypi/demo channel=mirror'])

    assert _staged(store) == [_ANY]


@pytest.mark.trace('SPEC-2305')
def test_channel_is_no_index(store, index):  # noqa: F811
    store.publish('demo', '1.0.0.1')

    with pytest.raises(SyntaxError, match='dev.*package index'):
        store.install(['pkg:pypi/demo channel=dev'])


@pytest.mark.trace('SPEC-2305')
def test_default_index_of_uv(store, index):  # noqa: F811
    _add_to_profile(store, _UV_INDEX)
    index.serve(_ANY, url='https://company.example.com/python/simple/')

    store.install(['pkg:pypi/demo'])

    assert _staged(store) == [_ANY]


@pytest.mark.trace('SPEC-2307')
def test_checksum(store, index):  # noqa: F811
    index.serve(_ANY, checksum='0' * 64)

    with pytest.raises(Exception, match='[Cc]hecksum'):
        store.install(['pkg:pypi/demo'])


@pytest.mark.trace('SPEC-2204', 'SPEC-2304')
def test_offline(store, index, requests_mock):  # noqa: F811
    index.serve(_ANY)
    store.install(['pkg:pypi/demo@1.0'])
    requests_mock.reset_mock()

    store.install(['pkg:pypi/demo@1.0'], '--offline')

    assert _staged(store) == [_ANY]
    assert not requests_mock.called


@pytest.mark.trace('SPEC-5113')
@pytest.mark.parametrize('name', [_ANY, _SDIST])
def test_metadata(store, index, name):  # noqa: F811
    index.serve(name)
    store.install(['pkg:pypi/demo'])

    demo = _package_data(store)

    assert demo['purl'] == 'pkg:pypi/demo@1.0'
    assert demo['licenses'] == [{'expression': 'BSD-3-Clause'}]
    assert demo['copyright'] == 'Author: Jane Doe'


@pytest.mark.trace('SPEC-5103', 'SPEC-5113')
def test_metadata_of_entry(store, index):  # noqa: F811
    index.serve(_ANY)
    store.install([{'entry': 'pkg:pypi/demo', 'licenses': ['MIT']}])

    assert _package_data(store)['licenses'] == [{'expression': 'MIT'}]


# Entries of a file from PyPI and from a URL
_FILE_ENTRIES = [
    'pkg:pypi/demo', f'https://example.com/files/{_ANY}']


@pytest.mark.trace('SPEC-2013', 'SPEC-2308')
@pytest.mark.parametrize('flag, passed_on', [
    ('', False), (' traverse=0', False), (' build_only', False),
    (' suffix=whl', False), (' traverse=1', True),
    (' traverse=1 suffix=whl', True), (' traverse=1 build_only', False)])
@pytest.mark.parametrize('entry', _FILE_ENTRIES)
def test_users_of_package(store, index, entry, flag, passed_on):  # noqa: F811
    index.serve(_ANY)
    index.serve(_ANY, url='https://example.com/')
    store.publish('a', '1.0.0.1', deps=[entry + flag])

    # The repository of the entry
    store.install([entry + flag])
    assert _staged(store) == [_ANY]

    assert ('demo' in store.install(['a'])) is passed_on
    assert (store.staging() / _ANY).is_file() is passed_on


@pytest.mark.trace('SPEC-2013')
@pytest.mark.parametrize('entry', _FILE_ENTRIES)
def test_file_is_listed(store, index, entry):  # noqa: F811
    index.serve(_ANY)
    index.serve(_ANY, url='https://example.com/')
    store.publish('a', '1.0.0.1', deps=[entry])
    store.install(['a'])
    store.rbbuild.run(['-sbp'])

    path, = (store.project / 'obj/none-any').glob('*-sbom.cdx.json')
    assert 'demo' in [
        c['name'] for c in json.loads(path.read_text())['components']]


@pytest.mark.trace('SPEC-2203', 'SPEC-2304')
def test_other_version_replaces_file(store, index):  # noqa: F811
    index.serve(_ANY, 'demo-2.0-py3-none-any.whl')
    store.install(['pkg:pypi/demo@1.0'])

    store.install(['pkg:pypi/demo@2.0'], keep=True)

    assert _staged(store) == ['demo-2.0-py3-none-any.whl']


# The index may name files on another host, e.g., PyPI does
@pytest.mark.trace('SPEC-2305')
def test_credentials(store, index, requests_mock):  # noqa: F811
    _add_to_profile(store, _UV_INDEX.replace("'none'", "'bearer-token'"))
    config = store.rbbuild.user_home / '.config/rbbuild/rbbuild.toml'
    config.write_text(config.read_text()
                      + "\n[service.company]\ncredentials = 'secret'\n")
    url = 'https://company.example.com/python/simple/'
    index.serve(_ANY, url='https://files.example.com/')
    listing = requests_mock.request_history
    requests_mock.get(f'{url}demo/', headers={'Content-Type': _JSON}, json={
        'files': [{
            'filename': _ANY, 'url': f'https://files.example.com/files/{_ANY}',
            'hashes': {'sha256': hashlib.sha256(_wheel('1.0')).hexdigest()}}]})

    store.install(['pkg:pypi/demo'])

    sent = {request.hostname: request.headers.get('Authorization')
            for request in listing}
    assert sent == {'company.example.com': 'Bearer secret',
                    'files.example.com': None}


@pytest.mark.trace('SPEC-2306')
def test_python_of_toolchain(store, index, tmp_path):  # noqa: F811
    python = tmp_path / 'python'
    python.write_text('#!/bin/sh\necho cp27-cp27m-win32 py3-none-any\n')
    python.chmod(0o755)
    toolchains = (store.rbbuild.user_home
                  / '.config/rbbuild/profiles/deps/toolchains')
    (toolchains / 'linux-other.toml').write_text(
        f"[toolchain]\n\n[python]\nexecutable = '{python}'\n")
    index.serve(_ANY, _FOREIGN, _NATIVE)

    store.install(['pkg:pypi/demo'], '-t', 'linux-other')

    assert (store.staging('linux-other') / _FOREIGN).is_file()


# uv installed the package for a, and a declares the other one
@pytest.mark.trace('SPEC-2011', 'SPEC-2308')
def test_users_do_not_fetch_declared_package(store, index):  # noqa: F811
    store.publish('a', '1.0.0.1', deps=[{
        'entry': 'pkg:pypi/demo@1.0',
        'package_install_action': 'metadata-only'}])

    assert store.install(['a']) == {'a': '1.0.0.1'}
    assert not index.mock.called
