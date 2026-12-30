# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# End-to-end tests of the trace tool with documentation/examples/traceability.

import json
import shutil

from pathlib import Path

import pytest

from rbbuild.docsystem.pandoc import PDF_ENGINE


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


@pytest.mark.trace('SPEC-4201')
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


@pytest.mark.trace('SPEC-4201')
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


_PYPROJECT = '''
[project]
name    = 'booking'
version = '1.0'

[tool.rbbuild]
build-tools = []
test-tools  = ['trace']

[tool.rbbuild.trace.documents.requirements]
path   = 'doc/requirements'
prefix = 'REQ'
{requirements}

[tool.rbbuild.trace.documents.specification]
path    = 'doc/specification'
prefix  = 'SPEC'
refines = ['requirements']
tested  = true
{specification}
'''

_REQUIREMENTS = '''# General

* [REQ-0001] Users shall book rooms.
* [REQ-0002] Users shall cancel bookings.
'''

_SPECIFICATION = '''# Pages

* [SPEC-1001] The page lists the rooms. (REQ-0001)
* [SPEC-1002] The page cancels bookings. (REQ-0002)
'''

# Assembled, so that the trace scan of this file does not find it
_MARKER = '@pytest.mark.' + 'trace'


def _test_file(*ids) -> str:
    args = ', '.join(f"'{i}'" for i in ids)
    return f'import pytest\n\n\n{_MARKER}({args})\ndef test_item():\n    pass\n'


_TEST = _test_file('SPEC-1001', 'SPEC-1002')


# Writes a project with two documents and a test; files replace or add to
# the defaults, an empty text removes the file. Returns the errors of the
# trace report.
def _trace(rbbuild, source_path: Path, files=None, requirements='',
           specification='') -> list:
    project = {
        'pyproject.toml': _PYPROJECT.format(requirements=requirements,
                                            specification=specification),
        'doc/requirements/0000-general.md': _REQUIREMENTS,
        'doc/specification/10-pages/1000-pages.md': _SPECIFICATION,
        'test/test_pages.py': _TEST,
        **(files or {}),
    }
    for name, text in project.items():
        if text:
            path = source_path / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8')
    try:
        rbbuild.run(['-T'])
    except RuntimeError as ex:
        assert 'finding' in str(ex)
    data = json.loads((_report(source_path) / 'trace.json').read_text(encoding='utf-8'))
    return data['errors']


@pytest.mark.trace('SPEC-4202', 'SPEC-4208')
def test_trace_report(rbbuild, source_path):
    assert _trace(rbbuild, source_path) == []

    report = _report(source_path)
    assert '1.0' in (report / 'trace.md').read_text(encoding='utf-8')
    data = json.loads((report / 'trace.json').read_text(encoding='utf-8'))
    assert sorted(data['documents']['specification']['items']) == ['SPEC-1001', 'SPEC-1002']
    console = rbbuild.read_console()
    assert 'requirements refined: 2/2' in console
    assert 'specification referenced by tests: 2/2' in console


@pytest.mark.trace('SPEC-4202')
def test_trace_item_numbers_from_100(rbbuild, source_path):
    path = 'doc/specification/10-pages/1010-more.md'
    assert _trace(rbbuild, source_path, {
        path: '* [SPEC-10100] More pages.\n',
        'test/test_more.py': _test_file('SPEC-10100'),
    }) == []
    data = json.loads((_report(source_path) / 'trace.json').read_text(encoding='utf-8'))
    assert list(data['documents']['specification']['items']) == [
        'SPEC-1001', 'SPEC-1002', 'SPEC-10100']

    assert _trace(rbbuild, source_path, {path: '* [SPEC-10003] More pages.\n',
                                         'test/test_more.py': _test_file('SPEC-1001')}) == [
        f'{path}:1: malformed identifier SPEC-10003']


@pytest.mark.trace('SPEC-4202')
def test_trace_names_and_code_blocks(rbbuild, source_path):
    errors = _trace(rbbuild, source_path, {
        'doc/requirements/0000-general.md': _REQUIREMENTS + '\n```\n* [REQ-0001] Example\n```\n',
        'doc/requirements/General.md': '* [REQ-0003] Misplaced.\n',
    })
    assert errors == ['doc/requirements/General.md: file name must match NNNN-description.md']


@pytest.mark.trace('SPEC-4203', 'SPEC-4207')
def test_trace_references(rbbuild, source_path):
    errors = _trace(rbbuild, source_path, {
        'doc/requirements/0000-general.md': _REQUIREMENTS + '* [REQ-0004] See SPEC-1001.\n'
                                            '* [REQ-0005] See REQ-0003.\n'
                                            '* [REQ-0006] Users shall pay.\n',
    }, requirements="retired = ['REQ-0003', 'REQ-0006']")
    assert errors == [
        'doc/requirements/0000-general.md:7: REQ-0006: is retired',
        'doc/requirements/0000-general.md:5: REQ-0004: requirements does not refine specification (SPEC-1001)',
        'doc/requirements/0000-general.md:6: REQ-0005 references retired item REQ-0003',
    ]


@pytest.mark.trace('SPEC-4203', 'SPEC-4211')
def test_trace_links(rbbuild, source_path):
    errors = _trace(rbbuild, source_path, {
        'doc/specification/10-pages/1000-pages.md':
            '# Pages\n\n'
            '* [SPEC-1001] The page lists the rooms. ([REQ-0001](../../requirements/0000-general.md))\n'
            '* [SPEC-1002] The page cancels bookings. ([REQ-0002](../1000-pages.md))\n',
    })
    assert errors == [
        'doc/specification/10-pages/1000-pages.md:4: link to REQ-0002 points to '
        'doc/specification/1000-pages.md, but it is defined in doc/requirements/0000-general.md',
    ]
    data = json.loads((_report(source_path) / 'trace.json').read_text(encoding='utf-8'))
    items = data['documents']['requirements']['items']
    assert items['REQ-0001']['refined_by'] == ['SPEC-1001']
    assert items['REQ-0002']['refined_by'] == ['SPEC-1002']


# Tests of other frameworks reference items with a comment
@pytest.mark.trace('SPEC-4210')
def test_trace_comments_in_tests(rbbuild, source_path):
    comment = '# ' + 'trace:'
    errors = _trace(rbbuild, source_path, {
        'test/test_pages.py': _test_file('SPEC-1001'),
        'test/ctest/CMakeLists.txt': f'add_test(NAME cancel COMMAND cancel)\n{comment} SPEC-1002\n',
    })
    assert errors == []
    data = json.loads((_report(source_path) / 'trace.json').read_text(encoding='utf-8'))
    assert data['documents']['specification']['items']['SPEC-1002']['tests'] == [
        'test/ctest/CMakeLists.txt:2']


@pytest.mark.trace('SPEC-4212')
def test_trace_report_lists_external_links(rbbuild, source_path):
    _trace(rbbuild, source_path, {
        'doc/requirements/0000-general.md':
            '# General\n\n'
            '* [REQ-0001] Users shall book rooms ([#7](https://github.com/example/rooms/issues/7)).\n'
            '* [REQ-0002] Users shall cancel bookings.\n',
    })
    report = (_report(source_path) / 'trace.md').read_text(encoding='utf-8')
    assert '| REQ-0001 | SPEC-1001 | <https://github.com/example/rooms/issues/7> |' in report


# A test that cannot be imported is still scanned
@pytest.mark.trace('SPEC-4204')
def test_trace_scans_tests_statically(rbbuild, source_path):
    errors = _trace(rbbuild, source_path, {
        'test/test_pages.py': 'import not_installed\n' + _TEST,
        'test/test_cancel.py': _test_file('SPEC-1009'),
    })
    assert errors == ['test/test_cancel.py:4: test references unknown item SPEC-1009']


@pytest.mark.trace('SPEC-4205', 'SPEC-4206')
def test_trace_status(rbbuild, source_path):
    errors = _trace(rbbuild, source_path, {
        'doc/specification/10-pages/1000-pages.md': _SPECIFICATION
            + '* [SPEC-1003] (experimental) The page shows a map. (REQ-0001)\n'
            + '* [SPEC-1004] (planned) The page shows prices. (REQ-0001)\n'
            + '* [SPEC-1005] The page shows photos. (REQ-0001)\n',
        'test/test_prices.py': _test_file('SPEC-1004'),
    }, requirements='complete = true', specification='complete = true')
    assert errors == [
        'test/test_prices.py:4: test references planned item SPEC-1004',
        'doc/specification/10-pages/1000-pages.md:7: SPEC-1005: no test',
    ]
    assert 'specification referenced by tests: 2/3' in rbbuild.read_console()


@pytest.mark.trace('SPEC-4206')
def test_trace_complete_requirements(rbbuild, source_path):
    errors = _trace(rbbuild, source_path, {
        'doc/requirements/0000-general.md': _REQUIREMENTS + '* [REQ-0003] Users shall pay.\n'
                                            '* [REQ-0004] (planned) Users shall rate.\n',
    }, requirements='complete = true')
    assert errors == ['doc/requirements/0000-general.md:5: REQ-0003: not refined']


@pytest.mark.skipif(
    any(shutil.which(tool) is None
        for tool in ('pandoc', 'pandoc-plantuml', PDF_ENGINE)),
    reason=f'pandoc, pandoc-plantuml or {PDF_ENGINE} not available in PATH',
)
@pytest.mark.trace('SPEC-4209')
def test_trace_report_in_document(rbbuild, source_path):
    _trace(rbbuild, source_path)
    pyproject = source_path / 'pyproject.toml'
    pyproject.write_text(
        pyproject.read_text(encoding='utf-8').replace(
            "test-tools  = ['trace']",
            "test-tools  = ['trace']\ndocumentation-tools = ['pandoc']")
        + "\n[tool.rbbuild.pandoc.specification]\n"
          "files = ['doc/specification/**/*.md', '$GENERATED_TRACE_REPORT']\n",
        encoding='utf-8')
    (source_path / 'test/test_pages.py').write_text(_test_file('SPEC-1001', 'SPEC-1009'),
                                                    encoding='utf-8')

    rbbuild.run(['-D'])

    report = (_report(source_path) / 'trace.md').read_text(encoding='utf-8')
    assert 'test/test_pages.py:4: test references unknown item SPEC-1009' in report
    assert 'specification referenced by tests: 1/2' in report
    assert list(source_path.glob('obj/**/specification.pdf'))
