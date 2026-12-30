# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Build, toolchains, and versions. Most tests build with a custom build
# script, which needs no compiler; the CMake tests are skipped without cmake.

import datetime
import re
import shutil
import subprocess
import sys

import pytest

import rbbuild.buildsystem.cmake as cmake_module


_skip_on_windows = pytest.mark.skipif(sys.platform == 'win32',
                                      reason='the build scripts are shell scripts')
_skip_without_cmake = pytest.mark.skipif(
    shutil.which('cmake') is None or shutil.which('c++') is None,
    reason='cmake and a C++ compiler are required')

pytestmark = _skip_on_windows

# Writes its arguments and the variables RBB_* to $RBB_BUILD_PATH/build.txt,
# and a program to $RBB_BUILD_PATH/prog that prints its arguments and paths
_BUILD_SCRIPT = '''#!/bin/sh
{ echo "args: $*"; env | grep '^RBB_' | sort; } > "$RBB_BUILD_PATH/build.txt"
cat > "$RBB_BUILD_PATH/prog" <<'EOF'
#!/bin/sh
echo "args: $*"
echo "PATH=$PATH"
echo "LD_LIBRARY_PATH=$LD_LIBRARY_PATH"
exit ${EXIT_CODE:-0}
EOF
chmod +x "$RBB_BUILD_PATH/prog"
exit ${BUILD_EXIT_CODE:-0}
'''

# The revision counts the days in UTC, starting with 1 on 2018-04-16
_REVISION = (datetime.datetime.now(datetime.UTC).date() - datetime.date(2018, 4, 15)).days


@pytest.fixture
def project(rbbuild, monkeypatch):
    for variable in ('BUILD_NUMBER', 'GITHUB_RUN_NUMBER', 'RBB_PACKAGE_NAME',
                     'RBB_PACKAGE_VERSION', 'RBB_TOOLCHAIN_ID'):
        monkeypatch.delenv(variable, raising=False)
    script = rbbuild.workdir / 'rbbuild-build.sh'
    script.write_text(_BUILD_SCRIPT)
    script.chmod(0o755)
    _write_project(rbbuild, "version = '1.2'\n")
    return rbbuild


def _write_project(rbbuild, project: str):
    (rbbuild.workdir / 'rbbuild.toml').write_text(f"[project]\nname = 'demo'\n{project}")


# The output of the build script as {key: value}, with the arguments as 'args'
def _build_txt(rbbuild, toolchain: str = 'none-any') -> dict:
    lines = (rbbuild.workdir / 'obj' / toolchain / 'build.txt').read_text().splitlines()
    return dict(line.replace(': ', '=', 1).split('=', 1) for line in lines)


@pytest.mark.trace('SPEC-3001', 'SPEC-3004', 'SPEC-3204')
def test_build_script(project):
    project.run(['-b', '-j', '3', 'all'])

    build = _build_txt(project)
    assert build['args'] == '-j 3 all'
    assert build['RBB_TOOLCHAIN_ID'] == 'none-any'
    assert build['RBB_PACKAGE_NAME'] == 'demo'
    assert build['RBB_PACKAGE_VERSION'] == f'1.2.{_REVISION}.0'
    assert build['RBB_SOURCE_PATH'] == str(project.workdir)
    assert build['RBB_BUILD_PATH'] == str(project.workdir / 'obj/none-any')


@pytest.mark.trace('SPEC-3004')
def test_build_script_fails(project, monkeypatch):
    monkeypatch.setenv('BUILD_EXIT_CODE', '3')

    with pytest.raises(RuntimeError, match='Command failed'):
        project.run(['-b'])


@pytest.mark.trace('SPEC-3005')
def test_execute(project):
    project.run(['-b'])

    project.run(['-x', 'prog', '--', 'a', 'b'])

    output = project.read_console()
    assert 'Calling prog a b' in output


@pytest.mark.trace('SPEC-3005')
def test_execute_with_paths(project, capfd):
    project.run(['-b'])

    project.run(['-x', 'prog', '--', 'a'])

    output = capfd.readouterr().out
    build = project.workdir / 'obj/none-any'
    staging = project.workdir / 'staging/none-any'
    assert 'args: a' in output
    path = next(line for line in output.splitlines() if line.startswith('PATH='))
    assert path.split('=', 1)[1].split(':')[-2:] == [str(build), str(staging)]
    assert f'{staging}/lib' in output


@pytest.mark.trace('SPEC-3005')
def test_execute_fails(project, monkeypatch):
    project.run(['-b'])
    monkeypatch.setenv('EXIT_CODE', '4')

    with pytest.raises(RuntimeError, match='prog returned with 4'):
        project.run(['-x', 'prog'])


@pytest.mark.trace('SPEC-3101', 'SPEC-3104')
def test_toolchains_are_kept_apart(project, monkeypatch):
    project.run(['-b'])
    project.run(['-b', '-t', 'linux-native'])
    monkeypatch.setenv('RBB_TOOLCHAIN_ID', 'linux-ubuntu-armhf')
    project.run(['-b'])

    assert _build_txt(project)['RBB_TOOLCHAIN_ID'] == 'none-any'
    assert _build_txt(project, 'linux-native')['RBB_TOOLCHAIN_ID'] == 'linux-native'
    assert _build_txt(project, 'linux-ubuntu-armhf')['RBB_TOOLCHAIN_ID'] == 'linux-ubuntu-armhf'
    assert _build_txt(project, 'linux-ubuntu-armhf')['RBB_TOOLCHAIN_ID'] == 'linux-ubuntu-armhf'


@pytest.mark.trace('SPEC-3102')
def test_list_toolchains(project):
    project.run(['-l', '-t', 'linux-ubuntu-armhf'])

    output = project.read_console()
    assert ' linux-native' in output
    assert '*linux-ubuntu-armhf' in output
    assert 'win32-mingw' not in output


@pytest.mark.trace('SPEC-3008')
def test_clean(project):
    project.run(['-b'])
    project.run(['-b', '-t', 'linux-native'])
    (project.workdir / 'staging/none-any').mkdir(parents=True)

    project.run(['-c', '-t', 'linux-native'])
    assert (project.workdir / 'obj/none-any').exists()
    assert not (project.workdir / 'obj/linux-native').exists()

    project.run(['-c'])
    assert not (project.workdir / 'obj/none-any').exists()
    assert (project.workdir / 'staging/none-any').exists()

    project.run(['-c', '-f'])
    assert not (project.workdir / 'staging').exists()


@pytest.mark.trace('SPEC-3201', 'SPEC-3202', 'SPEC-3203')
@pytest.mark.parametrize('project_section, environment, version', [
    # Missing major and minor numbers are 0
    ("", {}, f'0.0.{_REVISION}.0'),
    ("version = '1'\n", {'BUILD_NUMBER': '7'}, f'1.0.{_REVISION}.7'),
    # Case 1: revision and build number are derived
    ("version = '1.2'\n", {}, f'1.2.{_REVISION}.0'),
    ("version = '1.2'\n", {'BUILD_NUMBER': '7'}, f'1.2.{_REVISION}.7'),
    ("version = '1.2'\n", {'GITHUB_RUN_NUMBER': '8'}, f'1.2.{_REVISION}.8'),
    ("version = '1.2'\n", {'BUILD_NUMBER': '7', 'GITHUB_RUN_NUMBER': '8'}, f'1.2.{_REVISION}.7'),
    # Case 2: all parts are pinned
    ("version = '1.2.3.4'\n", {}, '1.2.3.4'),
    ("version = '1.2.3.4'\n", {'BUILD_NUMBER': '9'}, '1.2.3.4'),
    # Case 3: the revision is pinned, the build number is derived
    ("version = '1.2.3'\n", {}, '1.2.3.0'),
    ("version = '1.2.3'\n", {'BUILD_NUMBER': '9'}, '1.2.3.9'),
    # RBB_PACKAGE_VERSION replaces version
    ("version = '1.2'\n", {'RBB_PACKAGE_VERSION': '2.3'}, f'2.3.{_REVISION}.0'),
    ("version = '1.2.3.4'\n", {'RBB_PACKAGE_VERSION': '2.3.5.6', 'BUILD_NUMBER': '9'}, '2.3.5.6'),
    ("version = '1.2.3.4'\n", {'RBB_PACKAGE_VERSION': '2.3', 'BUILD_NUMBER': '9'}, f'2.3.{_REVISION}.9'),
    ("version = '1.2.dev1'\n", {'RBB_PACKAGE_VERSION': '1.2.3.4'}, '1.2.3.4'),
])
def test_version(project, monkeypatch, project_section, environment, version):
    _write_project(project, project_section)
    for name, value in environment.items():
        monkeypatch.setenv(name, value)

    project.run(['-b'])

    assert _build_txt(project)['RBB_PACKAGE_VERSION'] == version


@pytest.mark.trace('SPEC-3207')
@pytest.mark.parametrize('project_version, version', [
    ('1.dev1', f'1.0.{_REVISION}.7.dev1+rbbuild.1234'),
    ('1.2.dev3', f'1.2.{_REVISION}.7.dev3+rbbuild.1234'),
    ('1.2.3.dev0', '1.2.3.7.dev0+rbbuild.1234'),
    ('1.2.3.4.dev1', '1.2.3.4.dev1+rbbuild.1234'),
    ('6.1.99.dev1', '6.1.99.7.dev1+rbbuild.1234'),
    ('6.1.99.100.dev1', '6.1.99.100.dev1+rbbuild.1234'),
    ('6.dev1', f'6.0.{_REVISION}.7.dev1+rbbuild.1234'),
    # No digits: all of them keep their defaults
    ('.dev1', f'0.0.{_REVISION}.7.dev1+rbbuild.1234'),
])
def test_development_version(project, monkeypatch, project_version, version):
    _write_project(project, f"version = '{project_version}'\n")
    monkeypatch.setenv('BRANCH_NAME', 'RBBUILD-1234-my-ticket')
    monkeypatch.setenv('BUILD_NUMBER', '7')

    project.run(['-b'])

    assert _build_txt(project)['RBB_PACKAGE_VERSION'] == version


@pytest.mark.trace('SPEC-3207')
@pytest.mark.parametrize('project_version', ['1.2rc1', '1.2.post1', '1.2+local'])
def test_other_version_suffixes_are_errors(project, project_version):
    _write_project(project, f"version = '{project_version}'\n")

    with pytest.raises(SyntaxError, match=re.escape(project_version)):
        project.run(['-b'])


# Keys of the former version.properties
@pytest.mark.trace('SPEC-3206')
def test_version_keys_are_ignored(project, monkeypatch):
    monkeypatch.setenv('BUILD_NUMBER', '9')
    _write_project(project, "version = '1.2'\nversion-major = 3\nversion-minor = 4\n"
                            "version-revision = 5\nversion-build = 6\n")

    project.run(['-b'])

    assert _build_txt(project)['RBB_PACKAGE_VERSION'] == f'1.2.{_REVISION}.9'
    output = project.read_console()
    for key in ('version-major', 'version-minor', 'version-revision', 'version-build'):
        assert f'{key} of [project] is ignored: use version' in output


@pytest.mark.trace('SPEC-3206')
def test_tool_rbbuild_version_is_ignored(project):
    (project.workdir / 'rbbuild.toml').unlink()
    (project.workdir / 'pyproject.toml').write_text(
        "[project]\nname = 'demo'\nversion = '1.2.3.4'\n\n"
        "[tool.rbbuild.version]\nmajor = 3\nbuild = 6\n")

    project.run(['-b'])

    assert _build_txt(project)['RBB_PACKAGE_VERSION'] == '1.2.3.4'
    assert '[tool.rbbuild.version] is ignored: use version of [project]' in project.read_console()


@pytest.mark.trace('SPEC-3203')
def test_package_name_from_environment(project, monkeypatch):
    monkeypatch.setenv('RBB_PACKAGE_NAME', 'other')

    project.run(['-b'])

    assert _build_txt(project)['RBB_PACKAGE_NAME'] == 'other'


_CMAKELISTS = '''cmake_minimum_required(VERSION 3.25)
project($ENV{RBB_PACKAGE_NAME})
include(RBBuild)
add_executable(main main.cc ${VERSION_SOURCES})
RBPackage()
'''

_MAIN = '''#include <iostream>
#include <demo_version.h>

int main(int argc, char* argv[]) {
    std::cout << demo_get_version_string() << " " << demo_get_version_info()->build;
    return argc - 1;
}
'''


@pytest.fixture
def cmake_project(rbbuild, monkeypatch):
    for variable in ('BUILD_NUMBER', 'GITHUB_RUN_NUMBER', 'RBB_PACKAGE_NAME',
                     'RBB_PACKAGE_VERSION', 'RBB_TOOLCHAIN_ID'):
        monkeypatch.delenv(variable, raising=False)
    _write_project(rbbuild, "version = '1.2.3.4'\n")
    (rbbuild.workdir / 'CMakeLists.txt').write_text(_CMAKELISTS)
    (rbbuild.workdir / 'main.cc').write_text(_MAIN)
    return rbbuild


def _cmake_cache(rbbuild) -> str:
    return (rbbuild.workdir / 'obj/linux-native/CMakeCache.txt').read_text()


@_skip_without_cmake
@pytest.mark.trace('SPEC-3001', 'SPEC-3005', 'SPEC-3205')
def test_cmake_program_with_its_version(cmake_project, capfd):
    cmake_project.run(['-sb'])
    capfd.readouterr()

    cmake_project.run(['-x', 'main'])

    assert capfd.readouterr().out.endswith('1.2.3.4 4')
    with pytest.raises(RuntimeError, match='main returned with 1'):
        cmake_project.run(['-x', 'main', '--', 'a'])


@_skip_without_cmake
@pytest.mark.trace('SPEC-3103', 'SPEC-3008')
def test_cmake_toolchain_file_and_debug(cmake_project):
    cmake_project.run(['-s'])
    cache = _cmake_cache(cmake_project)
    assert 'linux-native.cmake' in cache.split('CMAKE_TOOLCHAIN_FILE')[1].splitlines()[0]
    assert 'CMAKE_BUILD_TYPE:STRING=RELEASE' in cache

    cmake_project.run(['-c'])
    cmake_project.run(['-s', '-d'])
    assert 'CMAKE_BUILD_TYPE:STRING=DEBUG' in _cmake_cache(cmake_project)


@pytest.mark.trace('SPEC-3006')
@pytest.mark.parametrize('toolchain, generator, architecture', [
    ('visualstudio-2022-x64', 'Visual Studio 17 2022', 'x64'),
    ('visualstudio-2019', 'Visual Studio 16 2019', 'Win32'),
])
def test_visual_studio_solution(cmake_project, monkeypatch, toolchain, generator, architecture):
    profile = cmake_project.user_home / '.config/rbbuild/profiles/vs'
    (profile / 'toolchains/cmake').mkdir(parents=True)
    (profile / 'vs.toml').write_text("[profile]\nimport = 'test'\n")
    (profile / f'toolchains/cmake/win32-{toolchain}.cmake').write_text('')
    (profile / f'toolchains/win32-{toolchain}.toml').write_text('[toolchain]\n')
    calls = []

    def run(argv, *args, **kwargs):
        calls.append([str(arg) for arg in argv])
        return subprocess.CompletedProcess(argv, 0)
    monkeypatch.setattr(cmake_module.subprocess, 'run', run)

    cmake_project.run(['-s', '-P', 'vs', '--platform', 'win32', '-t', toolchain])

    argv = calls[0]
    assert argv[argv.index('-G') + 1] == generator
    assert argv[argv.index('-A') + 1] == architecture
