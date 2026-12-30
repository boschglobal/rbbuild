# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Components of [packaging]. The build script writes the files to package,
# which needs no compiler.

import json
import shutil
import sys
import tarfile
import zipfile

import pytest


pytestmark = pytest.mark.skipif(sys.platform == 'win32',
                                reason='the build script is a shell script')

_BUILD_SCRIPT = '''#!/bin/sh
mkdir -p "$RBB_BUILD_PATH/bin" "$RBB_BUILD_PATH/lib"
echo prog > "$RBB_BUILD_PATH/bin/prog"
echo lib > "$RBB_BUILD_PATH/lib/libx.so"
echo debug > "$RBB_BUILD_PATH/lib/libx.so.debug"
'''


@pytest.fixture
def project(rbbuild, monkeypatch):
    for variable in ('BUILD_NUMBER', 'GITHUB_RUN_NUMBER', 'RBB_PACKAGE_NAME',
                     'RBB_PACKAGE_VERSION', 'RBB_TOOLCHAIN_ID'):
        monkeypatch.delenv(variable, raising=False)
    script = rbbuild.workdir / 'rbbuild-build.sh'
    script.write_text(_BUILD_SCRIPT)
    script.chmod(0o755)
    (rbbuild.workdir / 'README.md').write_text('demo\n')
    return rbbuild


# Builds and packages the project with the given [packaging] sections and
# returns the components of the manifest by name
def _package(rbbuild, packaging: str, toolchain: str = 'none-any') -> dict:
    (rbbuild.workdir / 'rbbuild.toml').write_text(
        f"[project]\nname = 'demo'\nversion = '1.2.3.4'\n\n{packaging}")
    rbbuild.run(['-sbp'])
    manifest = json.loads((rbbuild.workdir / 'obj' / toolchain / 'manifest.json').read_text())
    return {component['name']: component for component in manifest['package']['components']}


def _names(path) -> list:
    if path.suffix == '.zip':
        with zipfile.ZipFile(path) as archive:
            return sorted(archive.namelist())
    with tarfile.open(path) as archive:
        return sorted(member.name for member in archive.getmembers() if member.isfile())


@pytest.mark.trace('SPEC-5001', 'SPEC-5002', 'SPEC-5003')
def test_packaging_auto(project):
    components = _package(project, """
[packaging.readme]
files = ['README.md']

[packaging.bin]
files = [{src = '$OBJ/bin/*', strip = '$OBJ/'}, {src = '$OBJ/lib/*', strip = '$OBJ/'}]
""")

    readme = components['readme']
    assert readme['type'] == 'plain'
    assert readme['filename'] == 'README.md'
    assert readme['suffix'] == 'md'
    archive = components['bin']
    assert archive['type'] == 'archive'
    assert archive['filename'] == 'demo-1.2.3.4-bin.tar.xz'
    assert _names(project.workdir / 'obj/none-any' / archive['filename']) == [
        'bin/prog', 'lib/libx.so', 'lib/libx.so.debug']


# The project has no language, so it needs no compiler
@pytest.mark.skipif(shutil.which('cmake') is None, reason='cmake is required')
@pytest.mark.trace('SPEC-5003', 'SPEC-5005')
@pytest.mark.parametrize('component, archives', [
    ('dev', {'default': ('demo-1.2.3.4-linux-native-default.tar.xz', ['share/app.txt']),
             'dev': ('demo-1.2.3.4-linux-native-dev.tar.xz', ['include/app.h'])}),
    # The same component, named explicitly
    ('default', {'default': ('demo-1.2.3.4-linux-native-default.tar.xz',
                             ['include/app.h', 'share/app.txt'])}),
])
def test_cmake_install_without_component(project, component, archives):
    (project.workdir / 'rbbuild-build.sh').unlink()
    (project.workdir / 'app.txt').write_text('app\n')
    (project.workdir / 'app.h').write_text('\n')
    (project.workdir / 'CMakeLists.txt').write_text(f'''cmake_minimum_required(VERSION 3.25)
project(demo NONE)
include(RBBuild)
install(FILES app.txt DESTINATION share)
install(FILES app.h DESTINATION include COMPONENT {component})
RBPackage()
''')

    components = _package(project, '', toolchain='linux-native')

    del components['sbom']
    assert {name: component['filename'] for name, component in components.items()} == {
        name: filename for name, (filename, _) in archives.items()}
    for filename, files in archives.values():
        assert _names(project.workdir / 'obj/linux-native' / filename) == files


@pytest.mark.trace('SPEC-5002')
def test_packaging_archive(project):
    components = _package(project, """
[packaging.lib]
type = 'archive'
suffix = 'zip'
files = [{src = '$OBJ/lib/*', strip = '$OBJ/lib', dest = 'usr/lib'}]
exclude = ['**/*.debug']
""")

    archive = components['lib']
    assert archive['filename'] == 'demo-1.2.3.4-lib.zip'
    assert _names(project.workdir / 'obj/none-any' / archive['filename']) == ['usr/lib/libx.so']


@pytest.mark.trace('SPEC-5002')
def test_packaging_plain_of_build_output(project):
    components = _package(project, """
[packaging.prog]
type = 'plain'
files = ['$OBJ/bin/prog']
build-only = true
""")

    prog = components['prog']
    assert prog['filename'] == 'prog'
    assert prog['build_only'] is True


@pytest.mark.trace('SPEC-5002')
@pytest.mark.parametrize('packaging, message', [
    ("type = 'plain'\nfiles = ['$OBJ/lib/*']", 'type="plain" requires exactly one matched file'),
    ("type = 'plain'\nsuffix = 'zip'\nfiles = ['README.md']",
     '"suffix" must not be used with a plain component'),
    ("type = 'tarball'\nfiles = ['README.md']", 'unknown type "tarball"'),
])
def test_packaging_errors(project, packaging, message):
    with pytest.raises(SyntaxError, match=message):
        _package(project, f'[packaging.x]\n{packaging}\n')
