# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import importlib.util
import subprocess
import sys

from rbbuild.core.paths import Paths
from rbbuild.librbb.term import term


# reuse is GPL-3.0-or-later: it is run as a separate process, never imported.
class Reuse:
    def __init__(self, paths: Paths, runner=None):
        self.paths = paths
        self.runner = runner


    def static_code_analysis(self):
        if importlib.util.find_spec('reuse') is None:
            raise RuntimeError('reuse is listed in sca-tools, but not installed')
        argv = [sys.executable, '-m', 'reuse', 'lint']
        term.info(f'Executing command: {term.cyan(" ".join(argv))}')
        runner = self.runner or subprocess.run
        proc = runner(argv, cwd=self.paths.source)
        if proc.returncode != 0:
            raise RuntimeError(f'reuse failed with error code {proc.returncode}')
