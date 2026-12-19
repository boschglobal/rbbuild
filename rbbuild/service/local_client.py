# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import shutil
import subprocess

from pathlib import Path
from typing import Callable, List, Optional, Tuple


# Runs shell scripts and copies files on the local machine, with the
# interface of SSHClient (run, run_lines, put). Used by install channels
# whose remote service is a local file service. Needs a POSIX shell (sh).
class LocalClient:
    def __init__(self, runner: Callable[..., subprocess.CompletedProcess] = subprocess.run):
        self._runner = runner


    def __str__(self) -> str:
        return 'localhost'


    def run(
        self,
        script: str,
        ok_codes: Optional[Tuple[int, ...]] = (0,),
        **kwargs,
    ) -> subprocess.CompletedProcess:
        try:
            proc = self._runner(['sh', '-c', script], stderr=subprocess.PIPE, **kwargs)
        except FileNotFoundError:
            raise RuntimeError('sh not found: local install channels need a POSIX shell') from None
        if ok_codes is not None and proc.returncode not in ok_codes:
            stderr = (proc.stderr or b'').decode(errors='replace').strip()
            raise RuntimeError(f'Command failed on {self} ({proc.returncode}): {stderr}')
        return proc


    def run_lines(self, script: str) -> List[str]:
        proc = self.run(script, stdout=subprocess.PIPE)
        return [line for line in proc.stdout.decode().splitlines() if line]


    def put(self, localfile: Path, remote: str):
        shutil.copyfile(localfile, remote)
