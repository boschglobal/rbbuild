# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Components of [packaging]. The build script writes the files to package,
# which needs no compiler.

import json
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
def _package(rbbuild, packaging: str) -> dict:
    (rbbuild.workdir / 'rbbuild.toml').write_text(
        f"[project]\nname = 'demo'\nversion = '1.2.3.4'\n\n{packaging}")
    rbbuild.run(['-sbp'])
    manifest = json.loads((rbbuild.workdir / 'obj/none-any/manifest.json').read_text())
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
