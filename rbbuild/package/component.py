# SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


# Suffixes of tar archives, which tar extracts without naming the compression
TAR_SUFFIXES = (
    '.tar',
    '.tar.gz', '.tgz',
    '.tar.bz2', '.tbz2', '.tbz',
    '.tar.xz', '.txz',
    '.tar.zst', '.tzst',
)

ARCHIVE_SUFFIXES = (*TAR_SUFFIXES, '.zip')


# Type of a component whose build tool cannot tell (e.g., CPack): by suffix
def archive_type(filename: str) -> Optional[str]:
    return 'archive' if filename.endswith(ARCHIVE_SUFFIXES) else None


# 'no_traverse' is the legacy spelling of 'traverse=0'.
def resolve_traverse(traverse: Optional[bool], no_traverse: Optional[bool]) -> bool:
    if traverse is not None and no_traverse is not None and bool(traverse) == bool(no_traverse):
        raise SyntaxError('"traverse" contradicts the legacy attribute "no_traverse"')
    if traverse is not None:
        return bool(traverse)
    if no_traverse is not None:
        return not no_traverse
    return True


@dataclass
class Component:
    name: str
    suffix: str
    filename: str = field(default=None, repr=False, compare=False, hash=False)
    checksum: str = field(default=None, repr=False, compare=False, hash=False)
    localpath: Path = field(default=None, repr=False, compare=False, hash=False)
    build_only: bool = field(default=False, repr=False, compare=False, hash=False)
    traverse: bool = field(default=True, repr=False, compare=False, hash=False)
    # How the file is consumed, set by the build tool that knows: archive (to
    # extract), plain (as is), docker (image), python (wheel or sdist). None:
    # unknown, e.g., DEB or RPM, or packages of earlier versions of rbbuild
    type: Optional[str] = field(default=None, repr=False, compare=False, hash=False)


    def __hash__(self) -> int:
        return hash((self.name, self.suffix))

