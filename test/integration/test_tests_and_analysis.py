# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Tests with rbbuild -T and the static code analysis with rbbuild --sca

import importlib.util
import os
import shutil
import sys
import xml.etree.ElementTree as ElementTree

from pathlib import Path

import pytest


_skip_without_cmake = pytest.mark.skipif(shutil.which('cmake') is None,
                                         reason='cmake not available in PATH')

_TESTS = '''import os


def test_toolchain():
    assert os.environ['RBB_TOOLCHAIN_ID'] == 'none-any'


def test_{name}():
    assert {result}
'''


# The pytest of the venv of the tests has pytest-cov
@pytest.fixture
def pytest_project(rbbuild, monkeypatch):
    monkeypatch.setenv('PATH', f'{Path(sys.executable).parent}{os.pathsep}{os.environ["PATH"]}')
    monkeypatch.delenv('RBB_DISABLE_TEST', raising=False)
    (rbbuild.workdir / 'rbbuild.toml').write_text(
        "[project]\nname = 'demo'\n\n[rbbuild]\ntest-tools = ['pytest']\n")
    return rbbuild


def _write_tests(rbbuild, result: str = 'True'):
    (rbbuild.workdir / 'test_demo.py').write_text(_TESTS.format(name='result', result=result))
    (rbbuild.workdir / 'demo.py').write_text('def add(a, b):\n    return a + b\n')


def _root(path: Path) -> str:
    return ElementTree.parse(path).getroot().tag


@pytest.mark.trace('SPEC-4001', 'SPEC-4002', 'SPEC-4003')
def test_pytest(pytest_project):
    _write_tests(pytest_project)
    # Tests in the build and staging folders are not collected
    for folder in ('obj', 'staging'):
        (pytest_project.workdir / folder).mkdir()
        (pytest_project.workdir / folder / 'test_other.py').write_text('def test_x():\n    assert False\n')

    pytest_project.run(['-T'])

    testing = pytest_project.workdir / 'obj/none-any/Testing/pytest'
    results = ElementTree.parse(testing / 'Test.xml').getroot()
    assert results.tag == 'testsuites'
    assert results.find('testsuite').get('tests') == '2'
    assert _root(testing / 'Coverage.xml') == 'coverage'
    assert 'demo.py' in (testing / 'Coverage.xml').read_text()


@pytest.mark.trace('SPEC-4001')
def test_pytest_fails(pytest_project):
    _write_tests(pytest_project, result='False')

    with pytest.raises(RuntimeError, match='error code 1'):
        pytest_project.run(['-T'])


@pytest.mark.trace('SPEC-4001')
def test_pytest_without_tests(pytest_project):
    pytest_project.run(['-T'])


@pytest.mark.trace('SPEC-4004')
def test_disabled_tests(pytest_project, monkeypatch):
    _write_tests(pytest_project, result='False')
    monkeypatch.setenv('RBB_DISABLE_TEST', '1')

    pytest_project.run(['-T'])

    assert 'all tests are skipped' in pytest_project.read_console()
    assert not (pytest_project.workdir / 'obj/none-any/Testing').exists()


_CMAKELISTS = '''cmake_minimum_required(VERSION 3.25)
project(demo NONE)
enable_testing()
add_test(NAME ok COMMAND ${{CMAKE_COMMAND}} -E true)
add_test(NAME other COMMAND ${{CMAKE_COMMAND}} -E {command})
'''


@pytest.fixture
def ctest_project(rbbuild, monkeypatch):
    monkeypatch.delenv('RBB_DISABLE_TEST', raising=False)
    (rbbuild.workdir / 'rbbuild.toml').write_text("[project]\nname = 'demo'\n")
    return rbbuild


@_skip_without_cmake
@pytest.mark.trace('SPEC-4001', 'SPEC-4003')
def test_ctest(ctest_project):
    (ctest_project.workdir / 'CMakeLists.txt').write_text(_CMAKELISTS.format(command='true'))

    ctest_project.run(['-s', '-T'])

    testing = ctest_project.workdir / 'obj/linux-native/Testing'
    results = ElementTree.parse(testing / 'ctest/Test.xml').getroot()
    assert results.tag == 'testsuite'
    assert results.get('tests') == '2'
    assert results.get('failures') == '0'
    assert [*testing.glob('*/Test.xml')]


@_skip_without_cmake
@pytest.mark.trace('SPEC-4001')
def test_ctest_fails(ctest_project):
    (ctest_project.workdir / 'CMakeLists.txt').write_text(_CMAKELISTS.format(command='false'))

    with pytest.raises(RuntimeError, match='error code'):
        ctest_project.run(['-s', '-T'])


@pytest.mark.trace('SPEC-4101')
def test_sca_without_tools(rbbuild):
    (rbbuild.workdir / 'rbbuild.toml').write_text("[project]\nname = 'demo'\n\n[rbbuild]\nsca-tools = []\n")

    rbbuild.run(['--sca'])

    assert 'No static code analysis tool available' in rbbuild.read_console()


def _python_project(rbbuild, source: str, sca_tools: str = "['ruff']"):
    (rbbuild.workdir / 'pyproject.toml').write_text(
        '[project]\nname = "demo"\nversion = "1.0"\nrequires-python = ">=3.12"\n\n'
        f'[tool.rbbuild]\nsca-tools = {sca_tools}\n')
    (rbbuild.workdir / 'demo.py').write_text(source)


@pytest.mark.trace('SPEC-4101', 'SPEC-4102')
def test_ruff_with_rules_of_the_profile(rbbuild):
    _python_project(rbbuild, 'import os\n')

    with pytest.raises(RuntimeError, match='ruff failed'):
        rbbuild.run(['-P', 'test', '--sca'])

    output = rbbuild.read_console()
    assert 'profiles/test/ruff.toml' in output
    assert 'target-version' in output
    assert 'py312' in output


@pytest.mark.trace('SPEC-4101', 'SPEC-4102')
def test_ruff_without_findings(rbbuild):
    _python_project(rbbuild, 'import os\n\nprint(os.name)\n')

    rbbuild.run(['-P', 'test', '--sca'])


_SPDX = '# SPDX-FileCopyrightText: 2026 Jane Doe\n#\n# SPDX-License-Identifier: MIT\n'


@pytest.mark.skipif(importlib.util.find_spec('reuse') is None, reason='reuse not installed')
@pytest.mark.trace('SPEC-4103')
def test_reuse(rbbuild):
    _python_project(rbbuild, _SPDX + '\nprint(1)\n', sca_tools="['reuse']")
    (rbbuild.workdir / 'LICENSES').mkdir()
    (rbbuild.workdir / 'LICENSES/MIT.txt').write_text('MIT License\n')
    (rbbuild.workdir / 'REUSE.toml').write_text(
        'version = 1\n\n[[annotations]]\npath = "pyproject.toml"\n'
        'SPDX-FileCopyrightText = "2026 Jane Doe"\nSPDX-License-Identifier = "MIT"\n')
    (rbbuild.workdir / 'rbbuild.toml').unlink(missing_ok=True)

    rbbuild.run(['--sca'])

    (rbbuild.workdir / 'other.py').write_text('print(2)\n')
    with pytest.raises(RuntimeError, match='reuse failed'):
        rbbuild.run(['--sca'])
