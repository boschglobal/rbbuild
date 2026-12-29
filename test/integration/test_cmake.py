# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# CMake projects, with and without the CMake modules of rbbuild. Projects of
# the languages NONE need no compiler.

import json
import os
import shutil
import subprocess
import sys
import tarfile

import pytest


pytestmark = [
    pytest.mark.skipif(sys.platform == 'win32',
                       reason='the toolchain linux-native is required'),
    pytest.mark.skipif(shutil.which('cmake') is None,
                       reason='cmake is required'),
]

_TOOLCHAIN = 'linux-native'

# Creates the package named by the spec file like rpmbuild, which is not
# available on all systems
_RPMBUILD = '''#!/bin/sh
[ "$1" = "--version" ] && { echo "RPM version 4.20.0"; exit 0; }
while [ $# -gt 0 ]; do
    case "$1" in "_topdir "*) topdir="${1#_topdir }";; esac
    spec="$1"
    shift
done
mkdir -p "$topdir/RPMS"
name=$(sed -n 's/^%define _rpmfilename *//p' "$spec")
echo rpm > "$topdir/RPMS/$name"
'''


@pytest.fixture
def project(rbbuild, monkeypatch):
    for variable in ('BUILD_NUMBER', 'GITHUB_RUN_NUMBER', 'RBB_PACKAGE_NAME',
                     'RBB_PACKAGE_VERSION', 'RBB_TOOLCHAIN_ID'):
        monkeypatch.delenv(variable, raising=False)
    (rbbuild.workdir / 'app.txt').write_text('app\n')
    (rbbuild.workdir / 'app.h').write_text('\n')
    return rbbuild


def _write_project(rbbuild, cmakelists: str, config: str = '',
                   languages: str = 'NONE'):
    (rbbuild.workdir / 'rbbuild.toml').write_text(
        f"[project]\nname = 'demo'\nversion = '1.2.3.4'\n\n{config}")
    (rbbuild.workdir / 'CMakeLists.txt').write_text(
        'cmake_minimum_required(VERSION 3.25)\n'
        f'project(demo {languages})\n{cmakelists}')


def _build_path(rbbuild):
    return rbbuild.workdir / 'obj' / _TOOLCHAIN


# The files of the manifest as {(component, suffix): file name}. All of them
# exist and have a checksum.
def _package(rbbuild) -> dict:
    rbbuild.run(['-sbp'])
    manifest = json.loads(
        (_build_path(rbbuild) / f'demo-1.2.3.4-{_TOOLCHAIN}-manifest.json').read_text())
    assert manifest['package']['toolchain'] == _TOOLCHAIN
    files = {}
    for component in manifest['package']['components']:
        if component['name'] == 'sbom':
            continue
        assert component['checksum']
        files[component['name'], component['suffix']] = component['filename']
    return files


@pytest.mark.skipif(shutil.which('cc') is None, reason='a C compiler is required')
@pytest.mark.trace('SPEC-3501')
def test_plain_project_is_built(project, capfd):
    (project.workdir / 'main.c').write_text('int main(void) { return 0; }\n')
    _write_project(project, 'add_executable(app main.c)\ninstall(TARGETS app)\n',
                   languages='C')

    project.run(['-sb'])

    assert (_build_path(project) / 'app').is_file()
    # rbbuild passes no options that CMake deprecated
    assert 'deprecated' not in capfd.readouterr().err


# CPack of the project itself creates no package of rbbuild
@pytest.mark.parametrize('cpack', ['', 'include(CPack)\n'])
@pytest.mark.trace('SPEC-5012')
def test_plain_project_is_not_packaged(project, cpack):
    _write_project(project, f'install(FILES app.txt DESTINATION share)\n{cpack}')
    project.run(['-sb'])

    with pytest.raises(RuntimeError, match=r'\[packaging.<name>\] .* RBPackage'):
        project.run(['-p'])

    assert not (_build_path(project) / 'manifest.json').exists()
    assert not list(_build_path(project).glob('demo-*'))


# rbbuild.toml is enough to package an existing CMake project
@pytest.mark.parametrize('cpack', ['', 'include(CPack)\n'])
@pytest.mark.trace('SPEC-5012')
def test_plain_project_with_packaging_section(project, cpack):
    _write_project(project, f'''file(WRITE ${{CMAKE_BINARY_DIR}}/libapp.so "lib")
install(FILES app.txt DESTINATION share)
{cpack}''', config='''[packaging.runtime]
type = 'archive'
files = [{src = '$OBJ/libapp.so', strip = '$OBJ/', dest = 'usr/lib'}]
''')

    files = _package(project)

    assert files == {('runtime', 'tar.xz'): f'demo-1.2.3.4-{_TOOLCHAIN}-runtime.tar.xz'}
    with tarfile.open(_build_path(project) / files['runtime', 'tar.xz']) as archive:
        assert archive.getnames() == ['usr/lib/libapp.so']


@pytest.mark.trace('SPEC-5012')
def test_removed_rbpackage(project):
    _write_project(project, _packaged())
    assert _package(project)

    _write_project(project, 'install(FILES app.txt DESTINATION share)\n')

    with pytest.raises(RuntimeError, match='nothing to package'):
        project.run(['-sbp'])


@pytest.mark.parametrize('args, build_type', [([], 'RELEASE'), (['-d'], 'DEBUG')])
@pytest.mark.trace('SPEC-3502')
def test_cmake_arguments(project, args, build_type):
    modules = project.workdir / 'staging' / _TOOLCHAIN / 'cmake'
    modules.mkdir(parents=True)
    (modules / 'Dependency.cmake').write_text('set(DEPENDENCY found)\n')
    _write_project(project, '''include(Dependency)
file(WRITE ${CMAKE_BINARY_DIR}/vars.txt
    "${CMAKE_STAGING_PREFIX}|${CMAKE_BUILD_TYPE}|${DEPENDENCY}|${MY_OPTION}")
''', config="[cmake]\ncmake-defines = ['MY_OPTION=on']\n")

    project.run(['-s', *args])

    staging = project.workdir / 'staging' / _TOOLCHAIN
    assert (_build_path(project) / 'vars.txt').read_text() == f'{staging}|{build_type}|found|on'


@pytest.mark.trace('SPEC-3503', 'SPEC-3205')
def test_include_rbbuild(project):
    _write_project(project, '''include(RBBuild)
file(WRITE ${CMAKE_BINARY_DIR}/vars.txt
    "${VERSION_PACKAGE}|${VERSION_MAJOR}.${VERSION_MINOR}.${VERSION_REVISION}.${VERSION_BUILD}|${VERSION_STRING}|${RBB_TOOLCHAIN_ID}")
''')

    project.run(['-s'])

    assert (_build_path(project) / 'vars.txt').read_text() == (
        f'demo|1.2.3.4|demo-1.2.3.4|{_TOOLCHAIN}')


@pytest.mark.trace('SPEC-3504')
def test_extra_compiler_flags(project, monkeypatch):
    monkeypatch.setenv('RBB_EXTRA_C_FLAGS', '-DEXTRA_C')
    monkeypatch.setenv('RBB_EXTRA_CXX_FLAGS', '-DEXTRA_CXX')
    _write_project(project, '''include(RBBuild)
file(WRITE ${CMAKE_BINARY_DIR}/vars.txt "${CMAKE_C_FLAGS}|${CMAKE_CXX_FLAGS}")
''')

    project.run(['-s'])

    c_flags, cxx_flags = (_build_path(project) / 'vars.txt').read_text().split('|')
    assert c_flags.endswith(' -DEXTRA_C')
    assert cxx_flags.endswith(' -DEXTRA_CXX')


# CMakeLists.txt that installs app.txt without and app.h with COMPONENT
def _packaged(settings: str = '') -> str:
    return f'''include(RBBuild)
install(FILES app.txt DESTINATION share)
install(FILES app.h DESTINATION include COMPONENT dev)
{settings}
RBPackage()
'''


@pytest.mark.parametrize('generator, suffix', [
    ('', 'tar.xz'),
    ('TXZ', 'tar.xz'),
    ('TGZ', 'tar.gz'),
    ('TBZ2', 'tar.bz2'),
    ('TZST', 'tar.zst'),
    ('TZ', 'tar.Z'),
    ('TAR', 'tar'),
    ('ZIP', 'zip'),
    ('7Z', '7z'),
    ('7Z_ZSTD', '7z'),
    ('DEB', 'ipk'),
    ('RPM', 'rpm'),
])
@pytest.mark.trace('SPEC-5005', 'SPEC-5007')
def test_package_files(project, monkeypatch, generator, suffix):
    if generator == 'RPM' and shutil.which('rpmbuild') is None:
        rpmbuild = project.workdir / 'bin' / 'rpmbuild'
        rpmbuild.parent.mkdir()
        rpmbuild.write_text(_RPMBUILD)
        rpmbuild.chmod(0o755)
        monkeypatch.setenv('PATH', f'{rpmbuild.parent}{os.pathsep}{os.environ["PATH"]}')
    settings = f'set(RBPACKAGE_GENERATOR {generator})' if generator else ''
    _write_project(project, _packaged(settings))

    assert _package(project) == {
        ('default', suffix): f'demo-1.2.3.4-{_TOOLCHAIN}-default.{suffix}',
        ('dev', suffix): f'demo-1.2.3.4-{_TOOLCHAIN}-dev.{suffix}',
    }


@pytest.mark.trace('SPEC-5007')
def test_package_with_several_generators(project):
    _write_project(project, _packaged('set(RBPACKAGE_GENERATOR TXZ ZIP)'))

    assert set(_package(project)) == {
        ('default', 'tar.xz'), ('default', 'zip'), ('dev', 'tar.xz'), ('dev', 'zip')}


@pytest.mark.skipif(not (shutil.which('rpmbuild') and shutil.which('rpm')),
                    reason='rpmbuild and rpm are required')
@pytest.mark.trace('SPEC-5011')
def test_rpm_metadata(project):
    _write_project(project, _packaged('''set(RBPACKAGE_GENERATOR RPM)
set(RBPACKAGE_REQUIRES "zlib >= 1.2.8")
set(RBPACKAGE_DESCRIPTION "Demo program")
set(RBPACKAGE_DESCRIPTION_dev "Demo headers")'''))

    files = _package(project)

    for component, description in [('default', 'Demo program'), ('dev', 'Demo headers')]:
        output = subprocess.run(
            ['rpm', '-qp', '--qf', '%{DESCRIPTION}\n', '--requires',
             _build_path(project) / files[component, 'rpm']],
            capture_output=True, text=True, check=True).stdout.splitlines()
        assert output[0] == description
        assert 'zlib >= 1.2.8' in output


@pytest.mark.trace('SPEC-5008')
def test_package_selected_components(project):
    _write_project(project, _packaged('set(RBPACKAGE_COMPONENTS dev)'))

    files = _package(project)

    assert set(files) == {('dev', 'tar.xz')}
    with tarfile.open(_build_path(project) / files['dev', 'tar.xz']) as archive:
        assert [member.name for member in archive if member.isfile()] == ['include/app.h']


@pytest.mark.trace('SPEC-5009')
def test_package_custom_artifacts(project):
    _write_project(project, _packaged('''
file(WRITE ${CMAKE_BINARY_DIR}/firmware.bin "firmware")
set(RBPACKAGE_CUSTOM_ARTIFACTS_FW ${CMAKE_BINARY_DIR}/firmware.bin app.txt)'''))

    files = _package(project)

    assert files['fw', 'bin'] == 'firmware.bin'
    assert files['fw', 'txt'] == 'app.txt'
    assert ('default', 'tar.xz') in files


@pytest.mark.parametrize('artifact, error', [
    ('missing.bin', 'Component "fw" was not created'),
    ('/etc/hosts.conf', 'inside the top-level source directory'),
])
@pytest.mark.trace('SPEC-5009', 'SPEC-5010')
def test_package_invalid_custom_artifact(project, artifact, error):
    _write_project(project, _packaged(
        f'set(RBPACKAGE_CUSTOM_ARTIFACTS_FW {artifact})'))

    with pytest.raises(FileNotFoundError, match=error):
        project.run(['-sbp'])

    assert not (_build_path(project) / 'manifest.json').exists()


@pytest.mark.parametrize('name', ['default', 'dev'])
@pytest.mark.trace('SPEC-5006')
def test_component_of_several_build_tools(project, name):
    _write_project(project, _packaged(),
                   config=f"[packaging.{name}]\ntype = 'archive'\nfiles = ['app.txt']\n")

    with pytest.raises(RuntimeError, match=f'"{name}" .tar.xz.'):
        project.run(['-sbp'])

    assert not (_build_path(project) / 'manifest.json').exists()


# The formats of a component may come from several build tools
@pytest.mark.trace('SPEC-5004', 'SPEC-5006')
def test_component_formats_of_several_build_tools(project):
    _write_project(project, _packaged(), config=(
        "[packaging.dev]\ntype = 'archive'\nsuffix = 'zip'\nfiles = ['app.txt']\n"))

    assert set(_package(project)) == {
        ('default', 'tar.xz'), ('dev', 'tar.xz'), ('dev', 'zip')}
