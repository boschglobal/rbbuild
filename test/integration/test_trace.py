# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# End-to-end tests of the trace tool with documentation/examples/traceability.

import json
import shutil

from pathlib import Path

import pytest


_EXAMPLE = (Path(__file__).resolve().parents[2]
            / 'documentation' / 'examples' / 'traceability')


def _setup_example(source_path: Path):
    shutil.copytree(_EXAMPLE, source_path, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns('obj', 'staging', '__pycache__'))
    pyproject = source_path / 'pyproject.toml'
    text = pyproject.read_text(encoding='utf-8')
    # The example's own tests are run by pytest elsewhere
    pyproject.write_text(text.replace("test-tools          = ['pytest', 'trace']",
                                      "test-tools          = ['trace']"),
                         encoding='utf-8')


def _report(source_path: Path) -> Path:
    reports = list((source_path / 'obj').glob('*/Testing/trace'))
    assert len(reports) == 1
    return reports[0]


def test_trace_example(rbbuild, source_path):
    _setup_example(source_path)

    rbbuild.run(['-T'])

    console = rbbuild.read_console()
    assert 'requirements refined: 4/4' in console
    assert 'specification referenced by tests: 3/3' in console
    report = _report(source_path)
    assert '| SPEC-2001 | test/test_pages.py:12 |' in (report / 'trace.md').read_text(encoding='utf-8')
    data = json.loads((report / 'trace.json').read_text(encoding='utf-8'))
    assert data['errors'] == []
    assert data['documents']['requirements']['items']['REQ-0101']['refined_by'] == ['SPEC-2001']


def test_trace_example_with_finding(rbbuild, source_path):
    _setup_example(source_path)
    pages = source_path / 'doc' / 'specification' / '20-web-ui' / '2000-pages.md'
    pages.write_text(pages.read_text(encoding='utf-8') + '* [SPEC-2004] See REQ-0009.\n',
                     encoding='utf-8')

    with pytest.raises(RuntimeError, match='1 finding'):
        rbbuild.run(['-T'])

    data = json.loads((_report(source_path) / 'trace.json').read_text(encoding='utf-8'))
    assert data['errors'] == [
        'doc/specification/20-web-ui/2000-pages.md:15: SPEC-2004 references unknown item REQ-0009',
    ]
