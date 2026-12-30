# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import re
import subprocess

from typing import Optional

from rbbuild.package.package import Tool


# Tool of the manifest and the SBOM for a program that a build tool runs, with
# the version that the program reports, e.g., "cmake version 4.1.2"
def program_tool(executable: Optional[str], name: str, vendor: str = None) -> Optional[Tool]:
    if not executable:
        return None
    try:
        proc = subprocess.run([executable, '--version'], capture_output=True,
                              text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return Tool(vendor=vendor, name=name)
    match = re.search(r'\d+(?:\.\d+)+', proc.stdout or '')
    return Tool(vendor=vendor, name=name, version=match.group(0) if match else None)
