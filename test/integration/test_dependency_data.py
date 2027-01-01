# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Corrections of the data of dependencies, and declared components, in the
# manifest and the SBOM of a Python project

import io
import json
import re
import shutil
import tarfile

from pathlib import Path

import pytest
import tomlkit

from packageurl import PackageURL

from rbbuild.buildsystem.pypa import PyPA
from rbbuild.package.package import Package


_PROJECT = '''
[project]
name         = 'app'
version      = '1.0'
dependencies = ['jinja2']

[build-system]
requires      = ['rbbuild']
build-backend = 'rbbuild.buildsystem.build'

[tool.rbbuild.packaging.app]
type  = 'python'
files = ['app']
'''

# jinja2 requires markupsafe, and names its license only as a classifier
_METADATA = {
    'jinja2-3.1.6': (
        'Classifier: License :: OSI Approved :: BSD License\n'
        'Requires-Dist: MarkupSafe>=2.0\n'),
    'markupsafe-3.0.4': 'License-Expression: BSD-3-Clause\n',
}

_CPE = 'cpe:2.3:a:palletsprojects:jinja:3.1.6:*:*:*:*:python:*:*'
_URL = 'https://example.com/files/zlib-1.3.1.tar.gz'
_EXAMPLE = (Path(__file__).resolve().parents[2]
            / 'documentation/examples/sbom-metadata')
_EXAMPLE_URL = 'https://zlib.net/fossils/zlib-1.3.1.tar.gz'


# Corrects a package that a package manager installed
def _update(purl: str, **attributes) -> dict:
    return {'entry': purl, 'package_install_action': 'update-metadata',
            **attributes}


# Declares software that rbbuild does not install
def _declare(purl: str, **attributes) -> dict:
    return {'entry': purl, 'package_install_action': 'metadata-only',
            **attributes}


class App:
    def __init__(self, rbbuild):
        self.rbbuild = rbbuild
        self.root = rbbuild.workdir


    # Packages the project with the entries as dependencies. section contains
    # the attributes of all entries. Returns the components of the SBOM by name.
    def package(self, *entries, options=(), section=None) -> dict:
        deps = tomlkit.array()
        for entry in entries:
            if isinstance(entry, dict):
                table = tomlkit.inline_table()
                table.update(entry)
                entry = table
            deps.append(entry)
        (self.root / 'pyproject.toml').write_text(
            _PROJECT + '\n[[tool.rbbuild.dependencies]]\n'
            + tomlkit.dumps({**(section or {}), 'deps': deps}))
        return self.build(*options)


    def build(self, *options) -> dict:
        self.rbbuild.run(['-FIsbp', *options])
        return {c['name']: c for c in self.sbom()['components']}


    def sbom(self) -> dict:
        path, = (self.root / 'obj/none-any').glob('*-sbom.cdx.json')
        return json.loads(path.read_text())


    def manifest(self, name: str) -> dict:
        path = self.root / 'obj/none-any/manifest.json'
        packages = [dependency['package'] for dependency in
                    json.loads(path.read_text())['dependencies'].values()]
        package, = (p for p in packages if p['version_package'] == name)
        return package


# The venv contains the metadata of the packages only, uv is not called
@pytest.fixture
def app(rbbuild_empty, monkeypatch):
    root = rbbuild_empty.workdir
    (root / 'app').mkdir()
    (root / 'app/__init__.py').write_text('')
    site = root / 'staging/none-any/.venv/lib/python3.14/site-packages'
    for package, metadata in _METADATA.items():
        name, version = package.split('-')
        folder = site / f'{package}.dist-info'
        folder.mkdir(parents=True)
        (folder / 'METADATA').write_text(
            f'Metadata-Version: 2.4\nName: {name}\nVersion: {version}\n'
            + metadata)
    monkeypatch.setattr(PyPA, '_execute', lambda *args, **kwargs: None)
    return App(rbbuild_empty)


# Packages that only need each other are dependencies of the project, too
@pytest.mark.trace('SPEC-5203')
def test_cyclic_python_packages(app):
    site, = app.root.glob('staging/none-any/.venv/lib/*/site-packages')
    with open(site / 'markupsafe-3.0.4.dist-info/METADATA', 'a') as metadata:
        metadata.write('Requires-Dist: jinja2\n')

    app.package()

    sbom = app.sbom()
    edges = {d['ref']: d['dependsOn'] for d in sbom['dependencies']}
    assert edges[sbom['metadata']['component']['bom-ref']] == [
        'pkg:pypi/jinja2@3.1.6']


# Serves an archive without files at _URL and _EXAMPLE_URL
@pytest.fixture
def zlib_url(requests_mock):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode='w:gz'):
        pass
    for url in (_URL, _EXAMPLE_URL):
        requests_mock.get(url, content=data.getvalue())


@pytest.mark.trace('SPEC-2009', 'SPEC-2010', 'SPEC-5110')
@pytest.mark.parametrize('purl', [
    'pkg:pypi/jinja2@3.1.6', 'pkg:pypi/jinja2', 'pkg:pypi/Jinja2'])
def test_correct_installed_package(app, cdx_1_6, purl):
    components = app.package(_update(
        purl, licenses=['BSD-3-Clause'], cpe=_CPE, component_type='library',
        copyright='(C) Pallets'))

    jinja2 = components['jinja2']
    assert jinja2['purl'] == 'pkg:pypi/jinja2@3.1.6'
    assert jinja2['licenses'] == [{'expression': 'BSD-3-Clause'}]
    assert jinja2['cpe'] == _CPE
    assert jinja2['type'] == 'library'
    assert jinja2['copyright'] == '(C) Pallets'
    manifest = app.manifest('jinja2')
    assert manifest['version_string'] == '3.1.6'
    assert manifest['cpe'] == _CPE
    assert cdx_1_6.validate(next(app.root.glob('obj/none-any/*.cdx.json')))


# Attributes that the entry does not set are kept
@pytest.mark.trace('SPEC-2009', 'SPEC-5110')
def test_correct_dependency_of_dependency(app):
    components = app.package(
        _update('pkg:pypi/markupsafe', copyright='(C) Pallets'))

    names = list(components) + [
        child['name'] for component in components.values()
        for child in component.get('components', [])]
    assert names.count('markupsafe') == 1
    assert components['markupsafe']['copyright'] == '(C) Pallets'
    assert components['markupsafe']['licenses'] == [
        {'expression': 'BSD-3-Clause'}]


@pytest.mark.trace('SPEC-2010')
@pytest.mark.parametrize('purl', [
    'pkg:pypi/jinja2@3.1.5', 'pkg:pypi/django', 'pkg:npm/jinja2', 'jinja2'])
def test_outdated_correction(app, purl):
    with pytest.raises(Exception) as error:
        app.package(_update(purl, licenses=['BSD-3-Clause']))

    assert purl in str(error.value)
    assert 'update-metadata' in str(error.value)


@pytest.mark.trace('SPEC-2011', 'SPEC-5111')
@pytest.mark.parametrize('purl', [
    'pkg:deb/ubuntu/nginx@1.28.0', 'pkg:github/nginx/nginx@1.28.0',
    'pkg:generic/nginx@1.28.0', 'pkg:pypi/nginx@1.28.0'])
def test_declare_component(app, cdx_1_6, purl):
    components = app.package(_declare(
        purl, licenses=['BSD-2-Clause'], integration_type='other'))

    nginx = components['nginx']
    assert nginx['purl'] == purl
    assert nginx['version'] == '1.28.0'
    assert nginx['licenses'] == [{'expression': 'BSD-2-Clause'}]
    assert nginx['properties'] == [
        {'name': 'rbbuild:integration_type', 'value': 'other'}]
    assert app.manifest('nginx')['purl'] == purl
    assert cdx_1_6.validate(next(app.root.glob('obj/none-any/*.cdx.json')))


@pytest.mark.trace('SPEC-2009', 'SPEC-2011', 'SPEC-5110', 'SPEC-5111')
def test_action_of_string_and_section(app):
    components = app.package(
        'pkg:deb/ubuntu/nginx@1.28.0',
        'pkg:pypi/jinja2 package_install_action=update-metadata',
        section={'package_install_action': 'metadata-only'})

    assert components['nginx']['purl'] == 'pkg:deb/ubuntu/nginx@1.28.0'
    assert components['jinja2']['purl'] == 'pkg:pypi/jinja2@3.1.6'


@pytest.mark.trace('SPEC-2011', 'SPEC-5111')
@pytest.mark.parametrize('purl, reason', [
    ('pkg:deb/ubuntu/nginx', 'version'),
    ('pkg:deb/ubuntu/nginx@>=1.28', 'version'),
    ('nginx-1.28.0', 'PackageURL'),
    ('pkg:pypi/jinja2@3.1.6', 'update-metadata'),
])
def test_invalid_declaration(app, purl, reason):
    with pytest.raises(Exception) as error:
        app.package(_declare(purl))

    assert purl in str(error.value)
    assert reason in str(error.value)


# A package manager that is not known to rbbuild yet, and that reports CPEs
@pytest.fixture
def cargo(monkeypatch):
    package = PyPA.package

    def package_with_cargo(self, mypkg):
        package(self, mypkg)
        serde = Package(name='serde', version='1.0.0')
        serde.purl = 'pkg:cargo/serde@1.0.0'
        serde.cpe = 'cpe:2.3:a:serde:serde:1.0.0:*:*:*:*:rust:*:*'
        mypkg.dependencies[str(serde.purl)] = serde
    monkeypatch.setattr(PyPA, 'package', package_with_cargo)


@pytest.mark.trace('SPEC-5112')
def test_data_of_build_tool(app, cargo):
    serde = app.package()['serde']

    assert serde['cpe'] == 'cpe:2.3:a:serde:serde:1.0.0:*:*:*:*:rust:*:*'


@pytest.mark.trace('SPEC-2009', 'SPEC-5110', 'SPEC-5112')
def test_correct_data_of_any_package_manager(app, cargo):
    cpe = 'cpe:2.3:a:serde:serde_core:1.0.0:*:*:*:*:rust:*:*'
    serde = app.package(_update('pkg:cargo/serde', cpe=cpe))['serde']

    assert serde['cpe'] == cpe
    assert serde['purl'] == 'pkg:cargo/serde@1.0.0'


@pytest.mark.trace('SPEC-5113')
def test_purl_of_url(app, zlib_url):
    purl = PackageURL.from_string(app.package({'entry': _URL})['zlib']['purl'])
    assert (purl.type, purl.name, purl.version) == ('generic', 'zlib', '1.3.1')
    assert purl.qualifiers == {'download_url': _URL}


@pytest.mark.trace('SPEC-5113')
def test_purl_attribute_of_url(app, zlib_url):
    purl = 'pkg:github/madler/zlib@1.3.1'

    assert app.package({'entry': _URL, 'purl': purl})['zlib']['purl'] == purl


@pytest.mark.trace('SPEC-2012')
@pytest.mark.parametrize('attributes', [
    {'cpe': 'nonsense'},
    {'cpe': 'cpe:2.3:a:zlib:zlib'},
    {'licenses': ['NoSuchLicense']},
])
def test_invalid_data(app, zlib_url, attributes):
    with pytest.raises(Exception) as error:
        app.package({'entry': _URL, **attributes})
    value, = attributes.values()
    assert 'zlib' in str(error.value)
    assert (value if isinstance(value, str) else value[0]) in str(error.value)


@pytest.mark.trace('SPEC-2012')
def test_license_reference(app, zlib_url):
    licenses = ['Zlib OR LicenseRef-Example']
    zlib = app.package({'entry': _URL, 'licenses': licenses})['zlib']
    assert zlib['licenses'] == [{'expression': licenses[0]}]


@pytest.mark.trace('SPEC-0024', 'SPEC-2010', 'SPEC-2011')
@pytest.mark.parametrize('entry', [
    _update('pkg:pypi/jinja2@3.1.5', licenses=['MIT']),
    _update('pkg:pypi/django', licenses=['MIT']),
    _declare('pkg:deb/ubuntu/nginx'),
    _declare('pkg:pypi/jinja2@3.1.6', licenses=['MIT']),
])
def test_ignore_errors_of_entry(app, entry):
    expected = app.package()

    assert app.package(entry, options=['--ignore-errors']) == expected
    assert entry['entry'] in app.rbbuild.read_console()


# The valid attributes of the entry are used
@pytest.mark.trace('SPEC-0024', 'SPEC-2012')
@pytest.mark.parametrize('name, value', [
    ('cpe', 'nonsense'), ('licenses', ['NoSuchLicense'])])
def test_ignore_invalid_data(app, name, value):
    expected = app.package()['jinja2']
    entry = _update('pkg:pypi/jinja2', copyright='(C) Pallets')
    entry[name] = value

    jinja2 = app.package(entry, options=['--ignore-errors'])['jinja2']

    assert jinja2 == {**expected, 'copyright': '(C) Pallets'}
    assert entry['entry'] in app.rbbuild.read_console()


@pytest.mark.trace('SPEC-0024', 'SPEC-2012')
def test_ignore_invalid_data_of_url(app, zlib_url):
    entry = {'entry': _URL, 'cpe': 'nonsense', 'licenses': ['Zlib']}
    zlib = app.package(entry, options=['--ignore-errors'])['zlib']

    assert 'cpe' not in zlib
    assert zlib['licenses'] == [{'expression': 'Zlib'}]


# E.g., when a version conflict changes the version while publishing
@pytest.mark.trace('SPEC-2011')
def test_declare_component_twice(app):
    app.package(_declare('pkg:deb/ubuntu/nginx@1.28.0-2ubuntu1?arch=amd64'))
    app.rbbuild.run(['-FIsbp'])

    assert app.manifest('nginx')['version_string'] == '1.28.0-2ubuntu1'


@pytest.mark.trace('SPEC-0024')
def test_ignore_errors_of_resolution(app):
    with pytest.raises(Exception, match='Could not resolve'):
        app.package('nosuchpackage-1.0', options=['--ignore-errors'])


@pytest.mark.trace('SPEC-5114')
def test_version_of_cpe(app, zlib_url):
    cpe = 'cpe:2.3:a:zlib:zlib:*:*:*:*:*:*:*:*'
    zlib = app.package({'entry': _URL, 'cpe': cpe})['zlib']

    assert zlib['cpe'] == 'cpe:2.3:a:zlib:zlib:1.3.1:*:*:*:*:*:*:*'


@pytest.mark.trace('SPEC-5114')
def test_version_of_cpe_of_installed_package(app):
    cpe = _CPE.replace('3.1.6', '*')
    jinja2 = app.package(_update('pkg:pypi/jinja2', cpe=cpe))['jinja2']

    assert jinja2['cpe'] == _CPE


# A Python package is listed below the package that requires it
@pytest.mark.trace('SPEC-5203')
def test_dependencies_of_python_packages(app):
    app.package()

    edges = {d['ref']: d['dependsOn'] for d in app.sbom()['dependencies']}
    jinja2, markupsafe = 'pkg:pypi/jinja2@3.1.6', 'pkg:pypi/markupsafe@3.0.4'
    assert edges[jinja2] == [markupsafe]
    app_ref = app.sbom()['metadata']['component']['bom-ref']
    assert edges[app_ref] == [jinja2]


# The example documentation/examples/sbom-metadata. Its README shows the
# entries of pyproject.toml.
@pytest.mark.trace('SPEC-2009', 'SPEC-2011', 'SPEC-5110', 'SPEC-5111', 'SPEC-5113')
def test_example(app, cdx_1_6, zlib_url):
    shutil.copytree(_EXAMPLE, app.root, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns('obj', 'staging'))

    readme = (_EXAMPLE / 'README.md').read_text(encoding='utf-8')
    project = (_EXAMPLE / 'pyproject.toml').read_text(encoding='utf-8')
    blocks = re.findall(r'```toml\n(.*?)```', readme, re.DOTALL)
    assert len(blocks) == 3
    for block in blocks:
        assert block in project

    components = app.build()

    assert {name: components[name]['licenses'][0]['expression']
            for name in ('jinja2', 'zlib', 'nginx')} == {
        'jinja2': 'BSD-3-Clause', 'zlib': 'Zlib', 'nginx': 'BSD-2-Clause'}
    assert components['nginx']['purl'] == 'pkg:deb/ubuntu/nginx@1.28.0'
    assert components['zlib']['cpe'] == (
        'cpe:2.3:a:zlib:zlib:1.3.1:*:*:*:*:*:*:*')
    assert cdx_1_6.validate(next(app.root.glob('obj/none-any/*.cdx.json')))
