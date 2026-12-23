# SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import functools
import os
import subprocess
import shutil
import sys

from pathlib import Path
from typing import List, Optional, Tuple

from rbbuild.core.runtime_settings import OperationMode
from rbbuild.core.paths import Paths
from rbbuild.core.toolchain import Toolchain
from rbbuild.librbb.term import term


class PyTest:
    def __init__(
        self,
        paths: Paths,
        toolchain: Toolchain,
        op_mode: OperationMode,
    ):
        self.paths    = paths
        self.op_mode  = op_mode

        # Pass information to pytest via environment variables.
        # Copy os.environ rather than aliasing it, so this doesn't leak
        # RBB_TOOLCHAIN_ID into the real process environment.
        self.environ = toolchain.apply_python_environment(os.environ.copy())
        self.environ['RBB_TOOLCHAIN_ID'] = str(toolchain)


    @functools.cached_property
    def pytest_executable(self) -> str:
        exe = shutil.which('pytest')
        if not exe:
            raise LookupError('pytest not found')
        return exe


    # The venv of PyPA projects, created by rbbuild -FI (see PyPA.venv_path)
    @property
    def venv_path(self) -> Path:
        return self.paths.staging / '.venv'


    @property
    def venv_python(self) -> Path:
        if sys.platform == 'win32':
            return self.venv_path / 'Scripts' / 'python.exe'
        return self.venv_path / 'bin' / 'python'


    @property
    def venv_site_packages(self) -> Optional[Path]:
        if sys.platform == 'win32':
            candidates = [self.venv_path / 'Lib' / 'site-packages']
        else:
            candidates = sorted((self.venv_path / 'lib').glob('python*/site-packages'))
        return next((p for p in candidates if p.is_dir()), None)


    # Python version (major.minor) of the venv: uv writes version_info to
    # pyvenv.cfg, the venv module of Python writes version.
    @property
    def venv_python_version(self) -> Optional[str]:
        cfg = self.venv_path / 'pyvenv.cfg'
        if not cfg.is_file():
            return None
        values = {}
        for line in cfg.read_text(encoding='utf-8').splitlines():
            key, sep, value = line.partition('=')
            if sep:
                values[key.strip()] = value.strip()
        version = values.get('version_info') or values.get('version')
        if not version:
            return None
        return '.'.join(version.split('.')[:2])


    # Tests of PyPA projects need the dependencies of the project venv. A venv
    # with pytest and pytest-cov, e.g., from the dev group, runs its own pytest.
    # Otherwise, the pytest of rbbuild runs with the venv's packages on
    # PYTHONPATH, which does not process .pth files (editable installs), and
    # packages built for another Python version cannot be loaded.
    def command(self) -> Tuple[List[str], dict]:
        environ = dict(self.environ)
        site_packages = self.venv_site_packages
        if site_packages is None:
            return [self.pytest_executable], environ

        path_key = next((key for key in environ if key.upper() == 'PATH'), 'PATH')
        environ[path_key] = os.pathsep.join(filter(None, [str(self.venv_python.parent),
                                                          environ.get(path_key)]))
        environ['VIRTUAL_ENV'] = str(self.venv_path)
        if (site_packages / 'pytest').is_dir() and (site_packages / 'pytest_cov').is_dir():
            return [str(self.venv_python), '-m', 'pytest'], environ

        python_version = f'{sys.version_info.major}.{sys.version_info.minor}'
        venv_version = self.venv_python_version
        if venv_version and venv_version != python_version:
            raise RuntimeError(f'{self.venv_path} uses Python {venv_version}, '
                               f'rbbuild uses Python {python_version}')
        if (site_packages / 'pytest').is_dir():
            term.warning(str(site_packages / 'pytest'),
                         'pytest of the project venv without pytest-cov takes precedence over the pytest of rbbuild')

        environ['PYTHONPATH'] = os.pathsep.join(filter(None, [str(site_packages),
                                                              environ.get('PYTHONPATH')]))
        return [self.pytest_executable], environ


    def run_tests(self):
        if 'RBB_DISABLE_TEST' in os.environ:
            term.info('Skipping pytest. RBB_DISABLE_TEST defined.')
            return False

        argv, environ = self.command()
        argv += [
            '-x',
            '--ignore',     str(self.paths.build_root),
            '--ignore',     str(self.paths.staging_root),
            '--junit-xml',  str(self.paths.build / 'Testing/pytest/Test.xml'),
            '--cov',        str(self.paths.source),
            '--cov-report', 'term',
            '--cov-report', f'xml:{str(self.paths.build / "Testing/pytest/Coverage.xml")}',
        ]

        # See https://pytest-cov.readthedocs.io/en/latest/reporting.html
        if 'GITHUB_STEP_SUMMARY' in os.environ:
            argv.extend([
                '--cov-report', f'markdown-append:{os.environ["GITHUB_STEP_SUMMARY"]}',
            ])

        if self.op_mode.verbose:
            term.info(f'Current working directory: {str(Path.cwd())}')
            term.info(f'Environment variables: {environ})')
            term.info(f'Command: {" ".join(argv)}')

        proc = subprocess.run(argv, bufsize=0, env=environ)

        if self.op_mode.verbose:
            term.info(f'pytest return code: {proc.returncode}')

        # Execution was successful
        if proc.returncode == 0:
            return True

        # No tests found
        elif proc.returncode == 5:
            return False

        raise RuntimeError(f'Failed with error code {proc.returncode}: {" " .join(argv)})')

