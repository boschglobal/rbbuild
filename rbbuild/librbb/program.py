# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import shutil
import sys

from pathlib import Path
from typing import Optional


# Path of a program from PATH, else from the environment of rbbuild, which is
# not in PATH, e.g., after "uv tool install"
def find_program(name: str) -> Optional[str]:
    return shutil.which(name) or shutil.which(name, path=str(Path(sys.executable).parent))


# Path of a program of the extra "tools"
def require_program(name: str) -> str:
    found = find_program(name)
    if not found:
        raise FileNotFoundError(
            f'{name} not found. Install it, or install rbbuild with all tools: '
            f'uv pip install "rbbuild[tools]"')
    return found
