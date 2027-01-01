# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Files of a package on a Python package index:
# https://packaging.python.org/en/latest/specifications/simple-repository-api/

import functools
import os
import subprocess

from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import List, Optional, Set
from urllib.parse import parse_qs, urldefrag, urljoin

import packaging

from packaging.tags import sys_tags
from packaging.utils import (
    InvalidSdistFilename,
    InvalidWheelFilename,
    parse_sdist_filename,
    parse_wheel_filename,
)
from packaging.version import Version

from rbbuild.core.toolchain import Toolchain


ACCEPT = ('application/vnd.pypi.simple.v1+json, '
          'application/vnd.pypi.simple.v1+html;q=0.2, text/html;q=0.01')

_PRINT_TAGS = '''
import sys
sys.path.insert(0, sys.argv[1])
from packaging.tags import sys_tags
print(*sys_tags())
'''


@dataclass
class IndexFile:
    filename: str
    url: str
    sha256: Optional[str]
    yanked: bool


    @property
    def is_wheel(self) -> bool:
        return self.filename.endswith('.whl')


    @property
    def suffix(self) -> str:
        return 'tar.gz' if self.filename.endswith('.tar.gz') else self.filename.rpartition('.')[2]


    # None for other files, e.g., installers of old packages
    @property
    def version(self) -> Optional[Version]:
        try:
            parse = parse_wheel_filename if self.is_wheel else parse_sdist_filename
            return parse(self.filename)[1]
        except (InvalidSdistFilename, InvalidWheelFilename):
            return None


class _LinkParser(HTMLParser):
    def __init__(self, url: str):
        super().__init__()
        self._url = url
        self._attrs = None
        self.files: List[IndexFile] = []


    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self._attrs = dict(attrs)


    def handle_endtag(self, tag):
        if tag == 'a':
            self._attrs = None


    def handle_data(self, data):
        if self._attrs and self._attrs.get('href') and data.strip():
            url, fragment = urldefrag(urljoin(self._url, self._attrs['href']))
            self.files.append(IndexFile(
                filename=data.strip(), url=url,
                sha256=parse_qs(fragment).get('sha256', [None])[0],
                yanked='data-yanked' in self._attrs))


# Reads the answer of an index, in the JSON or the HTML format
def parse_index(response) -> List[IndexFile]:
    if 'json' in response.headers.get('Content-Type', ''):
        files = [
            IndexFile(filename=f['filename'], url=urljoin(response.url, f['url']),
                      sha256=f.get('hashes', {}).get('sha256'),
                      yanked=f.get('yanked', False) is not False)
            for f in response.json()['files']
        ]
    else:
        parser = _LinkParser(response.url)
        parser.feed(response.text)
        files = parser.files
    return [f for f in files if f.version is not None]


# Versions that may be selected without naming them
def selectable_versions(files: List[IndexFile]) -> List[str]:
    versions = {f.version for f in files if not f.yanked}
    releases = {v for v in versions if not v.is_prerelease}
    return [str(v) for v in releases or versions]


# Tags of the wheels that the Python of the toolchain can install, best first.
# The Python may have no packages, so that it gets the path of packaging.
def supported_tags(toolchain: Optional[Toolchain]) -> List[str]:
    python = toolchain.python_path if toolchain else None
    if not python:
        return _own_tags()
    environ = toolchain.apply_python_environment(os.environ.copy())
    path = Path(packaging.__file__).parents[1]
    proc = subprocess.run([str(python), '-c', _PRINT_TAGS, str(path)],
                          env=environ, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f'{python} of toolchain {toolchain} failed: {proc.stderr.strip()}')
    return proc.stdout.split()


@functools.cache
def _own_tags() -> List[str]:
    return [str(tag) for tag in sys_tags()]


# The best wheel, else the source distribution
def select_file(files: List[IndexFile], tags: List[str],
                suffixes: Set[str]) -> Optional[IndexFile]:
    ranks = {tag: rank for rank, tag in enumerate(tags)}
    wheels, sdists = [], []
    for file in files:
        if suffixes and file.suffix not in suffixes:
            continue
        if not file.is_wheel:
            sdists.append(file)
            continue
        _, _, build, wheel_tags = parse_wheel_filename(file.filename)
        fitting = [ranks[str(tag)] for tag in wheel_tags if str(tag) in ranks]
        if fitting:
            # A higher build number wins among equal tags
            wheels.append((-min(fitting), build, file.filename, file))
    if wheels:
        return max(wheels)[-1]
    return sdists[0] if sdists else None
