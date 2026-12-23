# SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import os
import shutil
import subprocess
import sys

from unittest.mock import MagicMock

import pytest

from rbbuild.buildsystem.pytest import PyTest
from rbbuild.core.runtime_settings import OperationMode
from rbbuild.core.toolchain import Toolchain

# Unit tests for rbbuild.buildsystem.pytest.PyTest.


def _op_mode(**kwargs) -> OperationMode:
    defaults = dict(
        debug=False, verbose=False, force=False, ignore_errors=False,
        dry_run=False, offline=False, manifest_only=False, transitive=True,
    )
    defaults.update(kwargs)
    return OperationMode(**defaults)


# PyTest.__init__ must not mutate the real process os.environ - it should
# only set RBB_TOOLCHAIN_ID on its own copy, used for the pytest subprocess.
def test_init_does_not_mutate_real_os_environ(monkeypatch):
    monkeypatch.delenv('RBB_TOOLCHAIN_ID', raising=False)

    pytest_tool = PyTest(paths=MagicMock(), toolchain=Toolchain(tcid=None, toolchains_config={}), op_mode=_op_mode())

    assert pytest_tool.environ['RBB_TOOLCHAIN_ID'] == 'none-any'
    assert 'RBB_TOOLCHAIN_ID' not in os.environ



_PYTHON = f'{sys.version_info.major}.{sys.version_info.minor}'


# Creates a venv in the layout of the current platform. pyvenv_cfg is the
# content of pyvenv.cfg (None: no such file).
def _pytest_tool(tmp_path, packages=None, pyvenv_cfg=f'version_info = {_PYTHON}\n') -> PyTest:
    paths = MagicMock()
    paths.staging = tmp_path
    if packages is not None:
        venv = tmp_path / '.venv'
        if sys.platform == 'win32':
            site_packages = venv / 'Lib' / 'site-packages'
        else:
            site_packages = venv / 'lib' / f'python{_PYTHON}' / 'site-packages'
        site_packages.mkdir(parents=True)
        for name in packages:
            (site_packages / name).mkdir()
        if pyvenv_cfg is not None:
            (venv / 'pyvenv.cfg').write_text(pyvenv_cfg, encoding='utf-8')
    return PyTest(paths=paths, toolchain=Toolchain(tcid=None, toolchains_config={}), op_mode=_op_mode())


# Projects without a venv (e.g., CMake) keep using the pytest of rbbuild.
def test_command_without_venv(tmp_path, monkeypatch):
    monkeypatch.setattr(shutil, 'which', lambda name: f'/rbbuild/bin/{name}')
    argv, environ = _pytest_tool(tmp_path).command()
    assert argv == ['/rbbuild/bin/pytest']
    assert environ.get('PYTHONPATH') == os.environ.get('PYTHONPATH')
    assert environ.get('VIRTUAL_ENV') == os.environ.get('VIRTUAL_ENV')


def test_command_with_venv_packages_on_pythonpath(tmp_path, monkeypatch):
    monkeypatch.setattr(shutil, 'which', lambda name: f'/rbbuild/bin/{name}')
    monkeypatch.setenv('PYTHONPATH', '/existing')
    pytest_tool = _pytest_tool(tmp_path, ['requests'])
    argv, environ = pytest_tool.command()
    assert argv == ['/rbbuild/bin/pytest']
    assert environ['PYTHONPATH'] == os.pathsep.join([str(pytest_tool.venv_site_packages), '/existing'])
    assert environ['VIRTUAL_ENV'] == str(tmp_path / '.venv')
    path_key = next(key for key in environ if key.upper() == 'PATH')
    assert environ[path_key].split(os.pathsep)[0] == str(pytest_tool.venv_python.parent)


# A pytest in the project venv shadows the one of rbbuild: warn, but run.
def test_command_with_pytest_in_venv(tmp_path, monkeypatch):
    warnings = []
    monkeypatch.setattr(shutil, 'which', lambda name: f'/rbbuild/bin/{name}')
    monkeypatch.setattr('rbbuild.buildsystem.pytest.term.warning', lambda *args: warnings.append(args))
    argv, environ = _pytest_tool(tmp_path, ['pytest']).command()
    assert argv == ['/rbbuild/bin/pytest']
    assert len(warnings) == 1
    assert 'takes precedence' in warnings[0][1]


# A venv with pytest and pytest-cov, e.g., from the dev group, runs its own
# pytest, also with another Python version than rbbuild.
def test_command_with_pytest_and_pytest_cov_in_venv(tmp_path, monkeypatch):
    warnings = []
    monkeypatch.setattr('rbbuild.buildsystem.pytest.term.warning', lambda *args: warnings.append(args))
    monkeypatch.setenv('PYTHONPATH', '/existing')
    pytest_tool = _pytest_tool(tmp_path, ['pytest', 'pytest_cov'], 'version_info = 2.7\n')
    argv, environ = pytest_tool.command()
    assert argv == [str(pytest_tool.venv_python), '-m', 'pytest']
    assert environ['PYTHONPATH'] == '/existing'
    assert environ['VIRTUAL_ENV'] == str(tmp_path / '.venv')
    assert warnings == []


# uv writes version_info, the venv module of Python writes version.
@pytest.mark.parametrize('pyvenv_cfg', [
    'home = /usr/bin\nversion_info = 2.7\n',
    'home = /usr/bin\nversion = 2.7.18\n',
])
def test_command_with_other_python_version_in_venv(tmp_path, pyvenv_cfg):
    with pytest.raises(RuntimeError, match=r'uses Python 2\.7, rbbuild uses Python'):
        _pytest_tool(tmp_path, ['requests'], pyvenv_cfg).command()


# Without a version in pyvenv.cfg, the version cannot be checked.
@pytest.mark.parametrize('pyvenv_cfg', [None, 'home = /usr/bin\n', f'version = {_PYTHON}.0\n'])
def test_command_with_same_or_unknown_python_version_in_venv(tmp_path, monkeypatch, pyvenv_cfg):
    monkeypatch.setattr(shutil, 'which', lambda name: f'/rbbuild/bin/{name}')
    argv, environ = _pytest_tool(tmp_path, ['requests'], pyvenv_cfg).command()
    assert argv == ['/rbbuild/bin/pytest']


# The command of PyTest.command() is the one that is executed.
def test_run_tests_uses_command(tmp_path, monkeypatch):
    calls = []
    monkeypatch.delenv('RBB_DISABLE_TEST', raising=False)
    monkeypatch.setattr(subprocess, 'run', lambda argv, **kwargs: calls.append((argv, kwargs)) or MagicMock(returncode=0))
    monkeypatch.setattr(shutil, 'which', lambda name: f'/rbbuild/bin/{name}')
    assert _pytest_tool(tmp_path, ['requests']).run_tests() is True
    argv, kwargs = calls[0]
    assert argv[0] == '/rbbuild/bin/pytest'
    assert '--cov' in argv
    assert kwargs['env']['VIRTUAL_ENV'] == str(tmp_path / '.venv')
