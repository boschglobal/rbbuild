#!/usr/bin/env python3

# SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Integration tests for rbbuild with the PyPA (Python package manager) build system.
#
# These tests cover the key behaviours introduced in the PyPA refactor:
#   - staging-indexdb.json is populated after rbbuild -I
#   - A second rbbuild -I reuses the existing venv (fast path, no pip install)
#   - build_requirements (build-system.requires) are marked build_only in manifest.json
#   - runtime dependencies are NOT marked build_only
#   - License fields prefer SPDX expressions over raw PyPI classifier strings
import json
import shutil
import subprocess
import sys
import tarfile
import zipfile

from pathlib import Path
import pytest

# Pure Python projects select the none-any toolchain by default
_TOOLCHAIN_ID = 'none-any'
_HOST_TOOLCHAIN_ID = 'win32-mingw' if sys.platform == 'win32' else 'linux-native'

# ---------------------------------------------------------------------------
# Minimal Python project used as the test subject.
#
# Runtime deps  : packaging, build, wheel
#   - 'build' must be a runtime dep so 'python -m build --no-isolation' works
#     inside the staging venv (the build module is imported at build time).
#
# Build-only dep: setuptools (build backend, NOT a runtime dep)
# ---------------------------------------------------------------------------
_PYPROJECT_TOML = '''\
[project]
name = "testproject"
version = "1.0"
dependencies = [
    "packaging>=25.0",
]

[tool.rbbuild.packaging.wheel]
type = "python"
files = ["testproject"]

[build-system]
requires = ["rbbuild"]
build-backend = "rbbuild.buildsystem.build"
'''

_JENKINSFILE = 'rbbuild() {\n    toolchains = [ "%s" ]\n}\n' % _HOST_TOOLCHAIN_ID

_INIT_PY = '# testproject\n'


# ---------------------------------------------------------------------------
# Mock venv inventory returned by _installed_from_venv.
# Matches exactly what the test pyproject.toml declares as runtime and build deps.
# ---------------------------------------------------------------------------
_MOCK_INSTALLED = {
    'packaging': {
        'name': 'packaging',
        'version': '26.2',
        'requires': [],
        'home_page': None,
        'license': None,
        'license_expression': 'Apache-2.0 OR BSD-2-Clause',
        'author': None,
        'author_email': 'Donald Stufft <donald@stufft.io>',
        'maintainer': None,
        'maintainer_email': None,
        'classifiers': [],
    },
    'build': {
        'name': 'build',
        'version': '1.5.0',
        'requires': [],
        'home_page': None,
        'license': None,
        'license_expression': 'MIT',
        'author': None,
        'author_email': None,
        'maintainer': None,
        'maintainer_email': None,
        'classifiers': [],
    },
    'wheel': {
        'name': 'wheel',
        'version': '0.47.0',
        'requires': [],
        'home_page': None,
        'license': None,
        'license_expression': 'MIT',
        'author': None,
        'author_email': None,
        'maintainer': None,
        'maintainer_email': None,
        'classifiers': [],
    },
    'setuptools': {
        'name': 'setuptools',
        'version': '82.0.1',
        'requires': [],
        'home_page': None,
        'license': None,
        'license_expression': 'MIT',
        'author': 'Python Packaging Authority',
        'author_email': 'distutils-sig@python.org',
        'maintainer': None,
        'maintainer_email': None,
        'classifiers': [],
    },
}


# ---------------------------------------------------------------------------
# PyPA class-level mock functions (used as method replacements via monkeypatch)
# ---------------------------------------------------------------------------

# Returns the mock inventory and creates the venv directory so that
# subsequent venv_path.exists() checks (e.g. in build()) pass.
def _mock_installed_from_venv(self):
    self.venv_path.mkdir(parents=True, exist_ok=True)
    return dict(_MOCK_INSTALLED)


# Noop: no actual subprocess command is executed
def _mock_execute(self, pipcmd, *args, input=None, environ=None):
    pass


# build() now calls uv directly instead of execute_python('-m', 'build', ...).
# Create empty wheel and sdist so package() can find them.
def _mock_build(self, target=None, njobs=None):
    name = self.pyproject_toml['project']['name']
    self.paths.build.mkdir(parents=True, exist_ok=True)
    (self.paths.build / f'{name}-1.0-py3-none-any.whl').write_bytes(b'')
    (self.paths.build / f'{name}-1.0.tar.gz').write_bytes(b'')


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

# Populate source_path with a minimal buildable Python project.
@pytest.fixture
def pypa_project(source_path):
    (source_path / 'pyproject.toml').write_text(_PYPROJECT_TOML)
    (source_path / 'Jenkinsfile').write_text(_JENKINSFILE)
    pkg_dir = source_path / 'testproject'
    pkg_dir.mkdir()
    (pkg_dir / '__init__.py').write_text(_INIT_PY)
    yield source_path


# Patch PyPA methods to eliminate real pip, venv, and subprocess calls.
# Tests are instant because no I/O or network activity takes place.
@pytest.fixture
def pypa_mocked(pypa_project, monkeypatch):
    from rbbuild.buildsystem import pypa as pypa_mod
    monkeypatch.setattr(pypa_mod.PyPA, '_installed_from_venv', _mock_installed_from_venv)
    monkeypatch.setattr(pypa_mod.PyPA, '_execute',             _mock_execute)
    monkeypatch.setattr(pypa_mod.PyPA, 'build',                _mock_build)
    yield


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

# Without a pyproject.toml with a build-backend, PyPA is disabled.
# rbbuild -FI, -b, and -p should all complete without creating any files.
def test_pypa_no_pyproject_is_noop(rbbuild):
    rbbuild.run(['-FI'])
    rbbuild.run(['-b'])
    rbbuild.run(['-p'])
    assert len([*rbbuild.workdir.iterdir()]) == 0


# rbbuild -I must create a Python venv in the staging directory.
def test_pypa_install_creates_venv(pypa_mocked, rbbuild):
    rbbuild.run(['-I'])

    venv_path = rbbuild.workdir / 'staging' / _TOOLCHAIN_ID / '.venv'
    assert venv_path.is_dir(), f'venv not found at {venv_path}'


# rbbuild -I must write all installed packages to staging-indexdb.json.
def test_pypa_install_populates_staging_indexdb(pypa_mocked, rbbuild):
    rbbuild.run(['-I'])

    indexdb_path = rbbuild.workdir / 'staging' / 'staging-indexdb.json'
    assert indexdb_path.exists(), 'staging-indexdb.json was not created'

    with open(indexdb_path) as f:
        sindex = json.load(f)

    assert 'packaging' in sindex, 'packaging must appear in staging-indexdb.json'
    pkg = sindex['packaging']['package']
    assert pkg['version_package'] == 'packaging'
    assert pkg['version_string'], 'version_string must be non-empty'


# rbbuild -sb must produce a wheel and a source distribution.
@pytest.mark.trace('SPEC-3001', 'SPEC-3301')
def test_pypa_build_produces_artifacts(pypa_mocked, rbbuild):
    rbbuild.run(['-I'])
    rbbuild.run(['-sb'])

    build_dir = rbbuild.workdir / 'obj' / _TOOLCHAIN_ID
    wheels = list(build_dir.glob('testproject-1.0*.whl'))
    sdists = list(build_dir.glob('testproject-1.0*.tar.gz'))

    assert wheels, f'No wheel found in {build_dir}'
    assert sdists, f'No sdist found in {build_dir}'


# rbbuild -p must list runtime deps in manifest.json with a pkg:pypi PURL.
def test_pypa_manifest_contains_runtime_deps(pypa_mocked, rbbuild):
    rbbuild.run(['-I'])
    rbbuild.run(['-sb'])
    rbbuild.run(['-p'])

    manifest_path = rbbuild.workdir / 'obj' / _TOOLCHAIN_ID / 'manifest.json'
    assert manifest_path.exists()

    with open(manifest_path) as f:
        manifest = json.load(f)

    deps = manifest.get('dependencies', {})
    child = None
    for key, item in deps.items():
        if key.startswith('pkg:pypi/packaging@'):
            child = item
            break

    assert child is not None, 'packaging (runtime dep) must be in manifest.json'

    pkg = child['package']
    purl = pkg.get('purl', '')
    assert purl.startswith('pkg:pypi/packaging@'), (
        f'Unexpected purl: {purl!r}'
    )


# manifest.json lists the runtime and the build-only dependencies, each with
# the packages they need, but no other dependency group, e.g., dev.
def test_pypa_manifest_contains_build_only_deps(pypa_mocked, rbbuild, monkeypatch):
    from rbbuild.buildsystem import pypa as pypa_mod

    with open(rbbuild.workdir / 'pyproject.toml', 'a') as fd:
        fd.write('\n[dependency-groups]\nbuild-only = ["setuptools>=61.0"]\ndev = ["wheel>=0.43"]\n')

    def installed_from_venv(self):
        installed = _mock_installed_from_venv(self)
        installed['setuptools'] = {**installed['setuptools'], 'requires_dist': ['build>=1.0']}
        return installed

    monkeypatch.setattr(pypa_mod.PyPA, '_installed_from_venv', installed_from_venv)
    rbbuild.run(['-I'])
    rbbuild.run(['-sb'])
    rbbuild.run(['-p'])

    with open(rbbuild.workdir / 'obj' / _TOOLCHAIN_ID / 'manifest.json') as f:
        deps = json.load(f)['dependencies']
    build_only = {
        key.split('@')[0].removeprefix('pkg:pypi/'):
            all(comp.get('build_only', False) for comp in item['package']['components'])
        for key, item in deps.items()
    }
    assert build_only == {'packaging': False, 'setuptools': True, 'build': True}


# License entries in manifest.json must prefer SPDX over raw classifier strings.
# When a package supplies a License-Expression metadata field, that expression
# must be used rather than the raw PyPI classifier string. Packages that have no
# SPDX expression and whose classifier does not map to a known SPDX ID (e.g.,
# colorama's ambiguous "BSD License") are permitted to keep the raw classifier name.
def test_pypa_manifest_licenses_are_not_raw_classifiers(pypa_mocked, rbbuild):
    rbbuild.run(['-I'])
    rbbuild.run(['-sb'])
    rbbuild.run(['-p'])

    manifest_path = rbbuild.workdir / 'obj' / _TOOLCHAIN_ID / 'manifest.json'
    with open(manifest_path) as f:
        manifest = json.load(f)

    # These packages provide a License-Expression field; the manifest must use
    # an expression or id entry, NOT a raw classifier string.
    spdx_expected = {
        'packaging',   # License-Expression: Apache-2.0 OR BSD-2-Clause
    }

    violations = []
    for pkg_name in spdx_expected:
        dep = None
        for key, item in manifest.get('dependencies', {}).items():
            if key.startswith(f'pkg:pypi/{pkg_name}@'):
                dep = item
                break
        if not dep:
            continue
        for lic_entry in dep.get('package', {}).get('licenses', []):
            # Each lic_entry is a License.to_dict(): {'expression': ...} or {'name': ...}
            name = lic_entry.get('name', '')
            if name.startswith('License ::'):
                violations.append(f'{pkg_name}: {name!r}')

    assert not violations, (
        'Raw PyPI classifier strings found where SPDX was expected:\n'
        + '\n'.join(violations)
    )


# Another build backend is called with uv
@pytest.mark.trace('SPEC-5014')
def test_pypa_components_of_other_backend(pypa_mocked, rbbuild, monkeypatch):
    from rbbuild.buildsystem import pypa as pypa_mod

    pyproject = rbbuild.workdir / 'pyproject.toml'
    pyproject.write_text(pyproject.read_text().replace(
        'rbbuild.buildsystem.build', 'setuptools.build_meta'))
    commands = []
    monkeypatch.setattr(pypa_mod.PyPA, 'uv', lambda self, *args, **kwargs: commands.append(args[0]))
    rbbuild.run(['-I'])

    rbbuild.run(['-sbp'])

    assert 'build' in commands
    manifest = json.loads(
        (rbbuild.workdir / 'obj' / _TOOLCHAIN_ID / 'manifest.json').read_text())
    components = {c['name']: c['filename'] for c in manifest['package']['components']}
    assert components['wheel'] == 'testproject-1.0-py3-none-any.whl'
    assert components['sdist'] == 'testproject-1.0.tar.gz'


# Files of other versions in the build folder are not packaged, whatever the
# order of their names
@pytest.mark.trace('SPEC-5014')
@pytest.mark.parametrize('versions', [('1.9.0', '1.10.0'), ('1.10.0', '1.9.0')])
def test_pypa_components_of_rebuilt_version(pypa_mocked, rbbuild, monkeypatch, versions):
    from rbbuild.buildsystem import pypa as pypa_mod

    def uv(self, *args, **kwargs):
        if args[0] == 'build':
            out_dir = Path(args[args.index('--out-dir') + 1])
            for suffix in ('-py3-none-any.whl', '.tar.gz'):
                (out_dir / f'testproject-{version}{suffix}').write_bytes(b'')

    monkeypatch.setattr(pypa_mod.PyPA, 'uv', uv)
    monkeypatch.setattr(pypa_mod.PyPA, 'build', lambda self, target=None, njobs=None: None)
    template = _PYPROJECT_TOML.replace('rbbuild.buildsystem.build', 'setuptools.build_meta')
    for version in versions:
        (rbbuild.workdir / 'pyproject.toml').write_text(
            template.replace('version = "1.0"', f'version = "{version}"'))
        rbbuild.run(['-Isbp'])

    manifest = json.loads(
        (rbbuild.workdir / 'obj' / _TOOLCHAIN_ID / 'manifest.json').read_text())
    components = {c['name']: c['filename'] for c in manifest['package']['components']}
    assert components['wheel'] == f'testproject-{versions[-1]}-py3-none-any.whl'
    assert components['sdist'] == f'testproject-{versions[-1]}.tar.gz'


# ---------------------------------------------------------------------------
# rbbuild-native Python packaging (build-backend = rbbuild.buildsystem.build)
#
# These tests verify that when a project carries a [packaging.*] entry with
# type = 'python' in rbbuild.toml (and no external pyproject.toml), rbbuild -p
# calls build_sdist + build_wheel and writes the artefacts to obj/<toolchain>/.
# ---------------------------------------------------------------------------

_RBBUILD_TOML_PYTHON = '''\
[project]
name = "testpkg"
version = "1.0"

[packaging.lib]
type = "python"
files = [{src = "testpkg"}]
'''

_PYTHON_INIT_PY = '# testpkg\n'


@pytest.fixture
def rbbuild_python_project(source_path):
    (source_path / 'rbbuild.toml').write_text(_RBBUILD_TOML_PYTHON)
    (source_path / 'Jenkinsfile').write_text(_JENKINSFILE)
    pkg_dir = source_path / 'testpkg'
    pkg_dir.mkdir()
    (pkg_dir / '__init__.py').write_text(_PYTHON_INIT_PY)
    yield source_path


# rbbuild -p must produce a source distribution (.tar.gz) under obj/<toolchain>/.
@pytest.mark.trace('SPEC-3301')
def test_rbbuild_python_pkg_sdist_created(rbbuild_python_project, rbbuild):
    rbbuild.run(['-sbp'])
    build_dir = rbbuild.workdir / 'obj' / _TOOLCHAIN_ID
    sdists = list(build_dir.glob('*.tar.gz'))
    assert sdists, f'No sdist found under {build_dir}'


# rbbuild -p must produce a wheel (.whl) under obj/<toolchain>/.
@pytest.mark.trace('SPEC-3301')
def test_rbbuild_python_pkg_wheel_created(rbbuild_python_project, rbbuild):
    rbbuild.run(['-sbp'])
    build_dir = rbbuild.workdir / 'obj' / _TOOLCHAIN_ID
    wheels = list(build_dir.glob('*.whl'))
    assert wheels, f'No wheel found under {build_dir}'


# A pure Python package does not record a toolchain: neither in the manifest
# and SBOM file names nor in manifest.json.
def test_rbbuild_python_pkg_has_no_toolchain(rbbuild_python_project, rbbuild):
    rbbuild.run(['-sbp'])
    build_dir = rbbuild.workdir / 'obj' / _TOOLCHAIN_ID
    manifests = [*build_dir.glob('testpkg-*-manifest.json')]
    assert len(manifests) == 1
    assert _TOOLCHAIN_ID not in manifests[0].name
    assert _HOST_TOOLCHAIN_ID not in manifests[0].name
    assert [*build_dir.glob('testpkg-*-sbom.cdx.json')]
    with open(build_dir / 'manifest.json') as fd:
        assert 'toolchain' not in json.load(fd)['package']


# The wheel filename must use the py3-none-any compatibility tag.
@pytest.mark.trace('SPEC-3302')
def test_rbbuild_python_pkg_wheel_tag(rbbuild_python_project, rbbuild):
    rbbuild.run(['-sbp'])
    build_dir = rbbuild.workdir / 'obj' / _TOOLCHAIN_ID
    wheel = next(build_dir.glob('*.whl'))
    assert '-py3-none-any.whl' in wheel.name


# The sdist tarball must contain a PKG-INFO entry at the archive root.
@pytest.mark.trace('SPEC-3301')
def test_rbbuild_python_pkg_sdist_contains_pkg_info(rbbuild_python_project, rbbuild):
    rbbuild.run(['-sbp'])
    build_dir = rbbuild.workdir / 'obj' / _TOOLCHAIN_ID
    sdist = next(build_dir.glob('*.tar.gz'))
    with tarfile.open(sdist, 'r:gz') as tar:
        names = tar.getnames()
    assert any('PKG-INFO' in n for n in names)


# Installers need pyproject.toml to build a wheel from the sdist
@pytest.mark.trace('SPEC-3301')
def test_rbbuild_python_pkg_sdist_contains_pyproject(pypa_mocked, rbbuild):
    rbbuild.run(['-Isbp'])
    build_dir = rbbuild.workdir / 'obj' / _TOOLCHAIN_ID
    sdist = next(path for path in build_dir.glob('*.tar.gz') if path.stat().st_size)
    with tarfile.open(sdist, 'r:gz') as tar:
        root = sdist.name.removesuffix('.tar.gz')
        assert tar.extractfile(f'{root}/pyproject.toml').read().decode() == _PYPROJECT_TOML


# The wheel must contain WHEEL, METADATA, and RECORD inside a .dist-info directory.
@pytest.mark.trace('SPEC-3301')
def test_rbbuild_python_pkg_wheel_dist_info(rbbuild_python_project, rbbuild):
    rbbuild.run(['-sbp'])
    build_dir = rbbuild.workdir / 'obj' / _TOOLCHAIN_ID
    wheel = next(build_dir.glob('*.whl'))
    with zipfile.ZipFile(wheel) as zf:
        names = zf.namelist()
    assert any(n.endswith('.dist-info/WHEEL') for n in names)
    assert any(n.endswith('.dist-info/METADATA') for n in names)
    assert any(n.endswith('.dist-info/RECORD') for n in names)


# Both sdist and wheel must appear as components in manifest.json.
@pytest.mark.trace('SPEC-5013')
def test_rbbuild_python_pkg_manifest_contains_sdist_and_wheel(rbbuild_python_project, rbbuild):
    rbbuild.run(['-sbp'])
    manifest_path = rbbuild.workdir / 'obj' / _TOOLCHAIN_ID / 'manifest.json'
    assert manifest_path.exists(), 'manifest.json was not created'

    with open(manifest_path) as f:
        manifest = json.load(f)

    components = {c['name']: c for c in manifest['package'].get('components', [])}
    assert 'lib_sdist' in components, 'sdist component missing from manifest.json'
    assert 'lib' in components, 'wheel component missing from manifest.json'
    assert components['lib_sdist']['suffix'] == 'tar.gz'
    assert components['lib']['suffix'] == 'whl'


# ---------------------------------------------------------------------------
# rbbuild-native Python packaging — shared_data (.data wheel section)
#
# These tests verify that:
#   - shared_data entries produce a .data/data/ section in the generated wheel
#   - exclude correctly removes data files from the purelib section
#   - pip installs the shared data files to {prefix}/share/<name>/
# ---------------------------------------------------------------------------

_RBBUILD_TOML_SHARED_DATA = '''\
[project]
name = "testpkg"
version = "1.0"

[packaging.lib]
type = "python"
files = [{src = "testpkg"}]
shared-data = [
    {src = "shared/config.cfg", strip = "shared", dest = "share/testpkg"},
]
'''

_SHARED_CONFIG_CFG = '[defaults]\nkey=value\n'


@pytest.mark.trace('SPEC-5013')
def test_rbbuild_python_pkg_several_wheels(rbbuild_python_project, rbbuild):
    config = rbbuild.workdir / 'rbbuild.toml'
    config.write_text(f'''{config.read_text()}
[packaging.tools]
type = "python"
files = [{{src = "testpkg"}}]
''')

    rbbuild.run(['-sbp'])

    manifest = json.loads(
        (rbbuild.workdir / 'obj' / _TOOLCHAIN_ID / 'manifest.json').read_text())
    components = {c['name']: c['filename'] for c in manifest['package']['components']}
    assert set(components) == {'lib', 'lib_sdist', 'tools', 'tools_sdist', 'sbom'}
    assert components['lib'].startswith('testpkg_lib-')
    assert components['tools'].startswith('testpkg_tools-')


@pytest.fixture
def rbbuild_shared_data_project(source_path):
    (source_path / 'rbbuild.toml').write_text(_RBBUILD_TOML_SHARED_DATA)
    (source_path / 'Jenkinsfile').write_text(_JENKINSFILE)
    pkg_dir = source_path / 'testpkg'
    pkg_dir.mkdir()
    (pkg_dir / '__init__.py').write_text(_PYTHON_INIT_PY)
    shared_dir = source_path / 'shared'
    shared_dir.mkdir()
    (shared_dir / 'config.cfg').write_text(_SHARED_CONFIG_CFG)
    yield source_path


# The wheel must contain a .data/data/share/testpkg/config.cfg entry.
@pytest.mark.trace('SPEC-3303')
def test_rbbuild_python_pkg_wheel_has_data_section(rbbuild_shared_data_project, rbbuild):
    rbbuild.run(['-sbp'])
    build_dir = rbbuild.workdir / 'obj' / _TOOLCHAIN_ID
    wheel = next(build_dir.glob('*.whl'))
    with zipfile.ZipFile(wheel) as zf:
        names = zf.namelist()
    data_entries = [n for n in names if '.data/data/' in n]
    assert data_entries, f'No .data section entries in wheel. Entries: {names}'
    assert any(n.endswith('share/testpkg/config.cfg') for n in data_entries), (
        f'Expected share/testpkg/config.cfg not found. .data entries: {data_entries}'
    )


# The shared data file must not appear at the purelib root of the wheel.
def test_rbbuild_python_pkg_shared_file_not_in_purelib(rbbuild_shared_data_project, rbbuild):
    rbbuild.run(['-sbp'])
    build_dir = rbbuild.workdir / 'obj' / _TOOLCHAIN_ID
    wheel = next(build_dir.glob('*.whl'))
    with zipfile.ZipFile(wheel) as zf:
        names = zf.namelist()
    purelib_entries = [n for n in names if not n.endswith('.dist-info/') and '.data/' not in n]
    assert not any(n.endswith('config.cfg') for n in purelib_entries), (
        f'config.cfg found in purelib section: {purelib_entries}'
    )


# Installing the wheel into a venv must place the shared data at {venv}/share/testpkg/.
@pytest.mark.trace('SPEC-3303')
def test_rbbuild_python_pkg_shared_data_installed_in_venv(rbbuild_shared_data_project, rbbuild, tmp_path):
    rbbuild.run(['-sbp'])
    build_dir = rbbuild.workdir / 'obj' / _TOOLCHAIN_ID
    wheel = next(build_dir.glob('*.whl'))

    uv = shutil.which('uv')
    venv_path = tmp_path / 'test_venv'
    subprocess.run([uv, 'venv', str(venv_path)], check=True)
    subprocess.run(
        [uv, 'pip', 'install', '--python', str(venv_path), str(wheel)],
        check=True)

    data_file = venv_path / 'share' / 'testpkg' / 'config.cfg'
    assert data_file.exists(), f'Shared data not installed at expected path {data_file}'
    assert '[defaults]' in data_file.read_text()



# The docker build tool runs after pypa, so the wheel is in the build context
# and the saved image is a component of the manifest.
@pytest.mark.trace('SPEC-3002', 'SPEC-3003', 'SPEC-5004')
def test_pypa_wheel_in_docker_image(pypa_mocked, rbbuild, monkeypatch):
    from rbbuild.buildsystem import docker as docker_mod

    with open(rbbuild.workdir / 'pyproject.toml', 'a') as fd:
        fd.write('\n[tool.rbbuild.docker.app]\ninputs = ["wheel"]\n')
    (rbbuild.workdir / 'Dockerfile').write_text('FROM scratch\n')

    contexts = []

    def engine(args, **kwargs):
        if args[1] == '--version':
            return subprocess.CompletedProcess(args, 0, stdout='Docker version 28.1.1, build 4eba377')
        if args[1] == 'build':
            contexts.append(sorted(p.name for p in (Path(args[-1]) / 'components').iterdir()))
        elif args[1] == 'save':
            Path(args[args.index('-o') + 1]).write_bytes(b'image')
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(docker_mod.subprocess, 'run', engine)
    rbbuild.run(['-I'])
    rbbuild.run(['-sb'])
    rbbuild.run(['-p'])

    with open(rbbuild.workdir / 'obj' / _TOOLCHAIN_ID / 'manifest.json') as fd:
        manifest = json.load(fd)
    version = manifest['package']['version_string']
    components = {c['name']: c['filename'] for c in manifest['package']['components']}
    assert contexts == [[components['wheel']]]
    assert components['app'] == f'testproject-{version}-app.tar.gz'
    assert {'vendor': None, 'name': 'docker', 'version': '28.1.1'} in manifest['tools']


# A wheel of the package <name> 1.0 without files
def _wheel(folder: Path, name: str) -> Path:
    wheel = folder / f'{name}-1.0-py3-none-any.whl'
    dist_info = f'{name}-1.0.dist-info'
    files = {
        f'{dist_info}/METADATA': f'Metadata-Version: 2.1\nName: {name}\nVersion: 1.0\n',
        f'{dist_info}/WHEEL': 'Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: true\nTag: py3-none-any\n',
    }
    with zipfile.ZipFile(wheel, 'w') as archive:
        for path, content in files.items():
            archive.writestr(path, content)
        archive.writestr(f'{dist_info}/RECORD', ''.join(f'{path},,\n' for path in files)
                         + f'{dist_info}/RECORD,,\n')
    return wheel


# uv installs the dependencies, all groups, and the project, but no extras;
# the manifest lists the dependencies only. The wheels are local, so uv
# needs no index.
@pytest.mark.trace('SPEC-2301', 'SPEC-2302')
@pytest.mark.skipif(shutil.which('uv') is None, reason='uv not available in PATH')
def test_pypa_install_with_uv(rbbuild, tmp_path):
    wheels = tmp_path / 'wheels'
    wheels.mkdir()
    dep, devdep, extradep = (_wheel(wheels, name).as_uri() for name in ('dep', 'devdep', 'extradep'))
    (rbbuild.workdir / 'pyproject.toml').write_text(
        '[project]\nname = "app"\nversion = "1.0"\n'
        f'dependencies = ["dep @ {dep}"]\n'
        f'optional-dependencies = {{extra = ["extradep @ {extradep}"]}}\n'
        f'\n[dependency-groups]\ndev = ["devdep @ {devdep}"]\n'
        '\n[build-system]\nrequires = ["rbbuild"]\nbuild-backend = "rbbuild.buildsystem.build"\n')
    (rbbuild.workdir / 'app').mkdir()
    (rbbuild.workdir / 'app/__init__.py').write_text('')

    rbbuild.run(['-FIsbp'])

    site_packages = list((rbbuild.workdir / 'staging/none-any/.venv').glob('lib*/*/site-packages'))
    installed = sorted(path.name.split('-')[0] for path in site_packages[0].glob('*.dist-info'))
    assert installed == ['app', 'dep', 'devdep']
    manifest = json.loads((rbbuild.workdir / 'obj/none-any/manifest.json').read_text())
    assert [key.split('@')[0] for key in manifest['dependencies']] == ['pkg:pypi/dep']


# ---------------------------------------------------------------------------
# The build backend, called by a build frontend instead of rbbuild
# ---------------------------------------------------------------------------

def _build(folder: Path, out: Path, monkeypatch, hook='build_wheel', settings=None) -> Path:
    from rbbuild.buildsystem import build
    out.mkdir(exist_ok=True)
    with monkeypatch.context() as context:
        context.chdir(folder)
        return out / getattr(build, hook)(str(out), settings)


def _add_section(workdir: Path, text: str):
    with open(workdir / 'pyproject.toml', 'a') as fd:
        fd.write(text)


@pytest.mark.trace('SPEC-3304')
def test_backend_called_by_frontend(pypa_project, tmp_path, monkeypatch):
    monkeypatch.setenv('PATH', '')
    wheel = _build(pypa_project, tmp_path / 'out', monkeypatch)
    sdist = _build(pypa_project, tmp_path / 'out', monkeypatch, 'build_sdist')

    with zipfile.ZipFile(wheel) as archive:
        assert archive.read('testproject/__init__.py').decode() == _INIT_PY
        metadata = archive.read('testproject-1.0.dist-info/METADATA').decode()
    assert 'Requires-Dist: packaging>=25.0' in metadata
    with tarfile.open(sdist) as archive:
        assert 'testproject-1.0/testproject/__init__.py' in archive.getnames()


@pytest.mark.trace('SPEC-3304')
@pytest.mark.skipif(shutil.which('uv') is None, reason='uv not available in PATH')
def test_uv_build_with_backend(pypa_project, tmp_path):
    subprocess.run(['uv', 'build', '--offline', '--no-build-isolation', '--python', sys.executable,
                    '--out-dir', str(tmp_path / 'out'), str(pypa_project)], check=True)
    files = {path.name for path in (tmp_path / 'out').iterdir()} - {'.gitignore'}
    assert files == {'testproject-1.0.tar.gz', 'testproject-1.0-py3-none-any.whl'}


# rbbuild generates the digits that version omits; a wheel built from its
# source distribution has the same version
@pytest.mark.trace('SPEC-3305')
def test_backend_version_of_sdist(pypa_mocked, rbbuild, tmp_path, monkeypatch):
    rbbuild.run(['-Isbp'])
    build_dir = rbbuild.workdir / 'obj' / _TOOLCHAIN_ID
    sdist = next(path for path in build_dir.glob('*.tar.gz') if path.stat().st_size)
    with tarfile.open(sdist) as archive:
        archive.extractall(tmp_path / 'sdist', filter='data')
    root = sdist.name.removesuffix('.tar.gz')
    assert root != 'testproject-1.0'

    wheel = _build(tmp_path / 'sdist' / root, tmp_path / 'out', monkeypatch)

    assert wheel.name == f'{root}-py3-none-any.whl'


@pytest.mark.trace('SPEC-3305')
def test_backend_version_of_repository(pypa_project, tmp_path, monkeypatch):
    wheel = _build(pypa_project, tmp_path / 'out', monkeypatch)
    assert wheel.name == 'testproject-1.0-py3-none-any.whl'


@pytest.mark.trace('SPEC-3306')
def test_backend_selects_component(pypa_project, tmp_path, monkeypatch):
    _add_section(pypa_project, '\n[tool.rbbuild.packaging.tools]\ntype = "python"\nfiles = ["tools"]\n')
    (pypa_project / 'tools').mkdir()
    (pypa_project / 'tools/__init__.py').write_text('')

    with pytest.raises(Exception, match='component.*(wheel.*tools|tools.*wheel)'):
        _build(pypa_project, tmp_path / 'out', monkeypatch)

    wheel = _build(pypa_project, tmp_path / 'out', monkeypatch, settings={'component': 'tools'})
    assert wheel.name == 'testproject_tools-1.0-py3-none-any.whl'
    with zipfile.ZipFile(wheel) as archive:
        assert 'tools/__init__.py' in archive.namelist()


@pytest.mark.trace('SPEC-3307')
def test_backend_refuses_compiled_code(pypa_project, tmp_path, monkeypatch):
    pyproject = pypa_project / 'pyproject.toml'
    pyproject.write_text(pyproject.read_text().replace(
        'files = ["testproject"]', 'files = ["testproject"]\nplatform-specific = true'))
    with pytest.raises(Exception, match='rbbuild -sbp'):
        _build(pypa_project, tmp_path / 'out', monkeypatch)


_BACKEND = '''
import tarfile, zipfile
from pathlib import Path

def _wheel(folder):
    name = 'app-1.0-py3-none-any.whl'
    with zipfile.ZipFile(Path(folder) / name, 'w') as archive:
        archive.writestr('app-1.0.dist-info/METADATA', 'Metadata-Version: 2.1\\nName: app\\nVersion: 1.0\\n')
        archive.writestr('app-1.0.dist-info/WHEEL',
                         'Wheel-Version: 1.0\\nRoot-Is-Purelib: true\\nTag: py3-none-any\\n')
        archive.writestr('app-1.0.dist-info/RECORD', '')
    return name

def build_wheel(folder, config_settings=None, metadata_directory=None):
    return _wheel(folder)

build_editable = build_wheel

def build_sdist(folder, config_settings=None):
    with tarfile.open(Path(folder) / 'app-1.0.tar.gz', 'w:gz') as archive:
        archive.add('pyproject.toml', 'app-1.0/pyproject.toml')
    return 'app-1.0.tar.gz'
'''


# The backend is a local wheel, so uv needs no index
@pytest.mark.trace('SPEC-3308')
@pytest.mark.skipif(shutil.which('uv') is None, reason='uv not available in PATH')
def test_other_backend_is_installed_by_uv(rbbuild, tmp_path):
    backend = _wheel(tmp_path, 'demobackend')
    with zipfile.ZipFile(backend, 'a') as archive:
        archive.writestr('demobackend.py', _BACKEND)
    (rbbuild.workdir / 'pyproject.toml').write_text(
        '[project]\nname = "app"\nversion = "1.0"\n'
        f'\n[build-system]\nrequires = ["demobackend @ {backend.as_uri()}"]\n'
        'build-backend = "demobackend"\n')

    rbbuild.run(['-FIsbp'])

    assert (rbbuild.workdir / 'obj/none-any/app-1.0-py3-none-any.whl').is_file()
    assert not list((rbbuild.workdir / 'staging').rglob('demobackend.py'))
