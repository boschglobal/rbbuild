# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import json

from pathlib import Path
from types import SimpleNamespace

import pytest

from rbbuild.buildsystem import trace
from rbbuild.buildsystem.trace import Trace
from rbbuild.docsystem.pandoc import Pandoc


CONFIG = {
    'documents': {
        'requirements': {'path': 'doc/requirements', 'prefix': 'REQ'},
        'specification': {
            'path': 'doc/specification', 'prefix': 'SPEC',
            'refines': ['requirements'], 'tested': True,
        },
    },
}

MARKER = '@pytest.mark.trace'


def _write(root: Path, rel: str, text: str):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def _project(root: Path):
    _write(root, 'doc/requirements/0000-general.md',
           '# General\n\n* [REQ-0001] First.\n* [REQ-0002] Second.\n')
    _write(root, 'doc/requirements/01-ui/0100-devices.md',
           '* [REQ-0101] Phones\n  and tablets.\n')
    _write(root, 'doc/specification/20-web/2000-pages.md',
           '* [SPEC-2001] Layout. (REQ-0001,\n  REQ-0101)\n'
           '* [SPEC-2002] Other. See SPEC-2001.\n')
    _write(root, 'test/unit/test_pages.py',
           f"{MARKER}('SPEC-2001')\ndef test_a():\n    pass\n")


def _check(root, config=CONFIG):
    return trace.check(config, root)


def test_valid_project(tmp_path):
    _project(tmp_path)
    result = _check(tmp_path)
    assert result.errors == []
    assert sorted(result.items) == ['REQ-0001', 'REQ-0002', 'REQ-0101',
                                    'SPEC-2001', 'SPEC-2002']
    assert result.refined_by('REQ-0001') == ['SPEC-2001']
    assert result.refined_by('REQ-0101') == ['SPEC-2001']
    assert result.refined_by('REQ-0002') == []
    assert result.tests == {'SPEC-2001': ['test/unit/test_pages.py:1']}
    assert result.coverage() == ['requirements refined: 2/3',
                                 'specification referenced by tests: 1/2']


def test_reference_within_document_is_no_refinement(tmp_path):
    _project(tmp_path)
    result = _check(tmp_path)
    assert result.items['SPEC-2002'].refs == {'SPEC-2001'}
    assert result.refined_by('SPEC-2001') == []


@pytest.mark.parametrize('rel, text, error', [
    ('doc/requirements/0000-general.md', '* [REQ-0001] a\n* [REQ-0001] b\n',
     'REQ-0001: already defined at doc/requirements/0000-general.md:1'),
    ('doc/requirements/0000-general.md', '* [SPEC-0001] a\n', 'prefix must be REQ'),
    ('doc/requirements/0000-general.md', '* [REQ-0101] a\n', 'must start with 00 (file number)'),
    ('doc/requirements/0000-general.md', '* [REQ-0000] a\n', 'item numbers start with 01'),
    ('doc/requirements/0000-general.md', '* [REQ-00-01] a\n', 'malformed identifier REQ-00-01'),
    ('doc/requirements/0000-general.md', '* [REQ-00001] a\n', 'malformed identifier REQ-00001'),
    ('doc/requirements/0000-general.md', '* [REQ-01100] a\n', 'must start with 00 (file number)'),
    ('doc/requirements/0000-general.md', '* [REQ-001] a\n', 'malformed identifier REQ-001'),
    ('doc/requirements/0000-general.md', '* [REQ-0001] see REQ-0009\n',
     'REQ-0001 references unknown item REQ-0009'),
    ('doc/requirements/General.md', '', 'file name must match NNNN-description.md'),
    ('doc/requirements/ui/0100-a.md', '', 'folder name must match NN-category'),
    ('doc/requirements/01-ui/0200-a.md', '', 'file number must start with the folder number'),
    ('doc/requirements/01-ui/02-x/0100-a.md', '', 'more than one subfolder level'),
])
def test_document_findings(tmp_path, rel, text, error):
    _write(tmp_path, rel, text)
    (tmp_path / 'doc/specification').mkdir(parents=True)
    errors = _check(tmp_path).errors
    assert any(error in e for e in errors), errors


# Items from 100 on, sorted after 99
def test_item_numbers_with_more_than_two_digits(tmp_path):
    _project(tmp_path)
    _write(tmp_path, 'doc/requirements/0000-general.md',
           '* [REQ-00100] a\n* [REQ-0099] b\n* [REQ-001000] c\n')
    _write(tmp_path, 'doc/requirements/01-ui/0100-devices.md', '')
    _write(tmp_path, 'doc/specification/20-web/2000-pages.md',
           '* [SPEC-20100] a (REQ-0099, REQ-00100)\n* [SPEC-2099] b (REQ-0099)\n')
    _write(tmp_path, 'test/unit/test_pages.py', f"{MARKER}('SPEC-20100')\n")
    _write(tmp_path, 'test/CMakeLists.txt', '# ' + 'trace: SPEC-20100\n')
    result = _check(tmp_path)

    assert result.errors == []
    requirements, specification = result.documents
    assert [i.id for i in result.items_of(requirements)] == [
        'REQ-0099', 'REQ-00100', 'REQ-001000']
    assert [i.id for i in result.items_of(specification)] == ['SPEC-2099', 'SPEC-20100']
    assert result.refined_by('REQ-0099') == ['SPEC-2099', 'SPEC-20100']
    assert result.tests == {'SPEC-20100': ['test/CMakeLists.txt:1',
                                           'test/unit/test_pages.py:1']}


def test_links_to_items_are_references(tmp_path):
    _project(tmp_path)
    _write(tmp_path, 'doc/specification/20-web/2000-pages.md',
           '* [SPEC-2001] Layout. ([REQ-0001](../../requirements/0000-general.md),\n'
           '  [REQ-0101](../../requirements/01-ui/0100-devices.md#devices))\n'
           '* [SPEC-2002] Other. See [SPEC-2001](2000-pages.md) and [SPEC-2001]().\n')
    result = _check(tmp_path)
    assert result.errors == []
    assert result.refined_by('REQ-0001') == ['SPEC-2001']
    assert result.refined_by('REQ-0101') == ['SPEC-2001']
    assert result.items['SPEC-2002'].refs == {'SPEC-2001'}


@pytest.mark.parametrize('text, error', [
    ('* [SPEC-2001] Layout. ([REQ-0001](../../requirements/01-ui/0100-devices.md))\n',
     'link to REQ-0001 points to doc/requirements/01-ui/0100-devices.md, '
     'but it is defined in doc/requirements/0000-general.md'),
    ('* [SPEC-2001] Layout. ([REQ-0001](missing.md))\n',
     'link to REQ-0001 points to doc/specification/20-web/missing.md'),
    ('See [REQ-0009](../../requirements/0000-general.md).\n', 'link to unknown item REQ-0009'),
])
def test_link_findings(tmp_path, text, error):
    _project(tmp_path)
    _write(tmp_path, 'doc/specification/20-web/2000-pages.md', text)
    errors = _check(tmp_path).errors
    assert any(error in e for e in errors), errors


def test_reference_to_document_that_is_not_refined(tmp_path):
    _project(tmp_path)
    _write(tmp_path, 'doc/requirements/0000-general.md', '* [REQ-0001] see SPEC-2001\n')
    errors = _check(tmp_path).errors
    assert 'doc/requirements/0000-general.md:1: REQ-0001: requirements does not refine specification (SPEC-2001)' in errors


def test_identifiers_in_code_blocks_are_ignored(tmp_path):
    _project(tmp_path)
    _write(tmp_path, 'doc/requirements/0000-general.md',
           '* [REQ-0001] a\n\n```\n* [REQ-0001] example\nREQ-00-01\n```\n')
    result = _check(tmp_path)
    assert result.errors == []
    assert result.items['REQ-0001'].line == 1


def test_item_text_ends_at_blank_line(tmp_path):
    _project(tmp_path)
    _write(tmp_path, 'doc/specification/20-web/2000-pages.md',
           '* [SPEC-2001] Layout.\n\nText about REQ-0001.\n')
    result = _check(tmp_path)
    assert result.items['SPEC-2001'].refs == set()


def test_retired_items(tmp_path):
    _project(tmp_path)
    config = json.loads(json.dumps(CONFIG))
    config['documents']['requirements']['retired'] = ['REQ-0002', 'REQ-0003']
    _write(tmp_path, 'doc/specification/20-web/2000-pages.md',
           '* [SPEC-2001] Layout. (REQ-0001, REQ-0003)\n')
    _write(tmp_path, 'test/unit/test_pages.py', f"{MARKER}('REQ-0003')\n")
    errors = _check(tmp_path, config).errors
    assert 'doc/requirements/0000-general.md:4: REQ-0002: is retired' in errors
    assert 'doc/specification/20-web/2000-pages.md:1: SPEC-2001 references retired item REQ-0003' in errors
    assert 'test/unit/test_pages.py:1: test references retired item REQ-0003' in errors


def test_malformed_retired_identifier(tmp_path):
    _project(tmp_path)
    config = json.loads(json.dumps(CONFIG))
    config['documents']['requirements']['retired'] = ['SPEC-2009']
    with pytest.raises(ValueError, match='retired identifier SPEC-2009'):
        _check(tmp_path, config)


def test_test_references(tmp_path):
    _project(tmp_path)
    _write(tmp_path, 'test/unit/test_more.py',
           f"import pytest\n\n{MARKER}('SPEC-2001', \"SPEC-2002\")\n"
           f"def test_b():\n    pass\n\n{MARKER}('SPEC-2099')\n"
           f"{MARKER}('REQ-0001')\n")
    result = _check(tmp_path)
    assert result.tests['SPEC-2002'] == ['test/unit/test_more.py:3']
    assert 'test/unit/test_more.py:7: test references unknown item SPEC-2099' in result.errors
    assert ('test/unit/test_more.py:8: test references REQ-0001, but '
            'requirements is not tested') in result.errors


# Assembled, so that the trace scan of this file does not find them
COMMENT = '# ' + 'trace:'
CPP_COMMENT = '// ' + 'trace:'


def test_test_references_in_comments(tmp_path):
    _project(tmp_path)
    _write(tmp_path, 'test/cmake/CMakeLists.txt',
           f"add_test(NAME pages COMMAND pages)\n{COMMENT} SPEC-2002\n")
    _write(tmp_path, 'test/cpp/test_pages.cpp',
           f"{CPP_COMMENT} SPEC-2001, SPEC-2002 check the layout\n"
           f"TEST(Pages, Layout) {{}}\n{CPP_COMMENT} SPEC-2099\n")
    _write(tmp_path, 'test/cpp/notes.txt', f"{COMMENT} SPEC-2001\n")
    result = _check(tmp_path)
    assert result.tests == {
        'SPEC-2001': ['test/cpp/test_pages.cpp:1', 'test/unit/test_pages.py:1'],
        'SPEC-2002': ['test/cmake/CMakeLists.txt:2', 'test/cpp/test_pages.cpp:1'],
    }
    assert result.errors == ['test/cpp/test_pages.cpp:3: test references unknown item SPEC-2099']


def test_test_files_configurable(tmp_path):
    _project(tmp_path)
    _write(tmp_path, 'test/robot/pages.robot', f"{COMMENT} SPEC-2002\n")
    config = dict(CONFIG, test_files=['*.robot'])
    result = _check(tmp_path, config)
    assert result.tests == {'SPEC-2002': ['test/robot/pages.robot:1']}


def test_marker_and_test_folders_configurable(tmp_path):
    _project(tmp_path)
    _write(tmp_path, 'checks/test_x.py', "@mark.spec('SPEC-2002')\n")
    config = dict(CONFIG, marker='spec', tests=['checks'])
    result = _check(tmp_path, config)
    assert result.tests == {'SPEC-2002': ['checks/test_x.py:1']}


def test_missing_document_folder(tmp_path):
    errors = _check(tmp_path).errors
    assert 'doc/requirements: folder of document requirements not found' in errors


@pytest.mark.parametrize('documents, error', [
    ({'a': {'prefix': 'A'}}, 'path is missing'),
    ({'a': {'path': 'a'}}, 'prefix is missing'),
    ({'a': {'path': 'a', 'prefix': 'a-1'}}, 'upper-case letters'),
    ({'a': {'path': 'a', 'prefix': 'A'}, 'b': {'path': 'b', 'prefix': 'A'}}, 'prefix A'),
    ({'a': {'path': 'a', 'prefix': 'A', 'refines': ['c']}}, 'unknown document c'),
    ({'a': {'path': 'a', 'prefix': 'A', 'refines': ['a']}}, 'unknown document a'),
])
def test_configuration_errors(tmp_path, documents, error):
    with pytest.raises(ValueError, match=error):
        trace.check({'documents': documents}, tmp_path)


def test_document_names_are_normalized(tmp_path):
    config = {'documents': {
        'system-requirements': {'path': 'r', 'prefix': 'REQ'},
        'spec': {'path': 's', 'prefix': 'SPEC', 'refines': ['system_requirements']},
    }}
    documents = trace.load_documents(config, tmp_path)
    assert documents[0].name == 'system-requirements'
    assert documents[1].refines == ['system-requirements']


def test_report_markdown(tmp_path):
    _project(tmp_path)
    report = trace.report_markdown(_check(tmp_path), '1.2.3.4')
    assert report.startswith('# Trace report\n\nVersion: 1.2.3.4\n\nTests: the tests that reference')
    assert '* requirements refined: 2/3' in report
    assert '| Item | Refined by |\n|---|---|\n| REQ-0001 | SPEC-2001 |' in report
    assert '| REQ-0002 | (not refined) |' in report
    assert '| SPEC-2001 | test/unit/test_pages.py:1 |' in report
    assert '| SPEC-2002 | (no test) |' in report
    assert 'Findings' not in report


def test_external_links_of_items(tmp_path):
    _project(tmp_path)
    _write(tmp_path, 'doc/requirements/0000-general.md',
           '# General\n\nSee [the wiki](https://wiki.example.com/rooms).\n\n'
           '* [REQ-0001] First ([#25](https://github.com/example/rooms/issues/25),\n'
           '  <https://jira.example.com/browse/ROOMS-1>, [local](0000-general.md)).\n'
           '* [REQ-0002] Second.\n')
    result = _check(tmp_path)
    assert result.items['REQ-0001'].links == [
        'https://github.com/example/rooms/issues/25', 'https://jira.example.com/browse/ROOMS-1']
    assert result.items['REQ-0002'].links == []
    report = trace.report_markdown(result, '1.0')
    assert ('| Item | Refined by | Links |\n|---|---|---|\n| REQ-0001 | SPEC-2001 | '
            '<https://github.com/example/rooms/issues/25>, '
            '<https://jira.example.com/browse/ROOMS-1> |') in report
    assert '| REQ-0002 | (not refined) |  |' in report
    assert '| Item | Tests |\n' in report
    data = json.loads(trace.report_json(result, '1.0'))
    assert data['documents']['requirements']['items']['REQ-0001']['links'] == result.items['REQ-0001'].links


def test_report_markdown_lists_findings(tmp_path):
    _project(tmp_path)
    _write(tmp_path, 'doc/requirements/0000-general.md', '* [REQ-0000] a\n')
    report = trace.report_markdown(_check(tmp_path), '1.0')
    assert '## Findings' in report
    assert 'item numbers start with 01' in report


def test_report_json(tmp_path):
    _project(tmp_path)
    data = json.loads(trace.report_json(_check(tmp_path), '1.2.3.4'))
    assert data['version'] == '1.2.3.4'
    spec = data['documents']['specification']
    assert spec['refines'] == ['requirements']
    item = spec['items']['SPEC-2001']
    assert len(item.pop('checksum')) == 64
    assert item == {
        'location': 'specification/20-web/2000-pages.md:1',
        'heading': '',
        'text': 'Layout. (REQ-0001, REQ-0101)',
        'status': 'mandatory',
        'references': ['REQ-0001', 'REQ-0101'],
        'refined_by': [],
        'tests': ['test/unit/test_pages.py:1'],
        'links': [],
    }
    assert data['documents']['requirements']['items']['REQ-0001']['refined_by'] == ['SPEC-2001']
    assert data['errors'] == []


# Items with status: experimental and planned items are reported, but not
# counted in the coverage
def _status_project(root):
    _project(root)
    _write(root, 'doc/requirements/0000-general.md',
           '* [REQ-0001] First.\n* [REQ-0002] (experimental) Second.\n'
           '* [REQ-0003] (planned) Third.\n')


def test_status_of_items(tmp_path):
    _status_project(tmp_path)
    result = _check(tmp_path)
    assert result.errors == []
    assert result.items['REQ-0001'].status == ''
    assert result.items['REQ-0002'].status == 'experimental'
    assert result.items['REQ-0003'].status == 'planned'
    assert result.coverage() == ['requirements refined: 2/2',
                                 'requirements: 1 experimental, 1 planned',
                                 'specification referenced by tests: 1/2']


def test_status_in_reports(tmp_path):
    _status_project(tmp_path)
    result = _check(tmp_path)
    report = trace.report_markdown(result, '1.0')
    assert '| REQ-0003 (planned) | (not refined) |' in report
    data = json.loads(trace.report_json(result, '1.0'))
    assert data['documents']['requirements']['items']['REQ-0002']['status'] == 'experimental'


def test_unknown_status(tmp_path):
    _project(tmp_path)
    _write(tmp_path, 'doc/requirements/0000-general.md', '* [REQ-0001] (draft) a\n')
    assert _check(tmp_path).errors == [
        'doc/requirements/0000-general.md:1: REQ-0001: unknown status draft '
        '(experimental, planned)']


# References in parentheses are no status
def test_reference_after_identifier_is_no_status(tmp_path):
    _project(tmp_path)
    _write(tmp_path, 'doc/specification/20-web/2000-pages.md',
           '* [SPEC-2001] (REQ-0001) Layout.\n')
    result = _check(tmp_path)
    assert result.errors == []
    assert result.items['SPEC-2001'].status == ''
    assert result.items['SPEC-2001'].refs == {'REQ-0001'}


def test_test_must_not_reference_planned_item(tmp_path):
    _project(tmp_path)
    _write(tmp_path, 'doc/specification/20-web/2000-pages.md',
           '* [SPEC-2001] Layout.\n* [SPEC-2002] (planned) Later.\n'
           '* [SPEC-2003] (experimental) New.\n')
    _write(tmp_path, 'test/unit/test_pages.py',
           f"{MARKER}('SPEC-2001', 'SPEC-2002', 'SPEC-2003')\n")
    result = _check(tmp_path)
    assert result.errors == ['test/unit/test_pages.py:1: test references planned item SPEC-2002']
    assert sorted(result.tests) == ['SPEC-2001', 'SPEC-2003']


def _complete(config=CONFIG):
    config = json.loads(json.dumps(config))
    for doc in config['documents'].values():
        doc['complete'] = True
    return config


# Complete documents: mandatory items must be refined and tested
def test_complete_documents_report_gaps(tmp_path):
    _project(tmp_path)
    errors = _check(tmp_path, _complete()).errors
    assert errors == [
        'doc/requirements/0000-general.md:4: REQ-0002: not refined',
        'doc/specification/20-web/2000-pages.md:3: SPEC-2002: no test',
    ]


def test_complete_documents_skip_items_with_status(tmp_path):
    _status_project(tmp_path)
    _write(tmp_path, 'doc/specification/20-web/2000-pages.md',
           '* [SPEC-2001] Layout. (REQ-0001, REQ-0101)\n'
           '* [SPEC-2002] (planned) Other.\n')
    assert _check(tmp_path, _complete()).errors == []


def test_documents_are_not_complete_by_default(tmp_path):
    _project(tmp_path)
    assert _check(tmp_path).errors == []
    assert trace.load_documents(CONFIG, tmp_path)[0].complete is False


def _tool(tmp_path, config=CONFIG):
    paths = SimpleNamespace(source=tmp_path, build=tmp_path / 'obj' / 'none-any')
    return Trace(trace_config=config, paths=paths,
                 metadata=SimpleNamespace(version='1.2.3.4'))


def test_run_tests_writes_reports(tmp_path):
    _project(tmp_path)
    assert _tool(tmp_path).run_tests() is True
    outdir = tmp_path / 'obj' / 'none-any' / 'Testing' / 'trace'
    assert 'Version: 1.2.3.4' in (outdir / 'trace.md').read_text(encoding='utf-8')
    assert json.loads((outdir / 'trace.json').read_text(encoding='utf-8'))['errors'] == []


def test_run_tests_fails_on_findings(tmp_path):
    _project(tmp_path)
    _write(tmp_path, 'doc/requirements/0000-general.md', '* [REQ-0000] a\n')
    with pytest.raises(RuntimeError, match='finding'):
        _tool(tmp_path).run_tests()
    outdir = tmp_path / 'obj' / 'none-any' / 'Testing' / 'trace'
    assert (outdir / 'trace.md').is_file()


def test_run_tests_without_documents(tmp_path):
    with pytest.raises(RuntimeError, match='trace.documents'):
        _tool(tmp_path, {}).run_tests()


def _pandoc(tmp_path, documents):
    _write(tmp_path, 'doc/spec.md', '# Spec\n')
    paths = SimpleNamespace(source=tmp_path, build=tmp_path / 'obj' / 'none-any',
                            documentation=tmp_path / 'obj' / 'documentation')
    return Pandoc(pandoc_config={'spec': {'files': documents}}, project_config={},
                  paths=paths, trace_config=CONFIG)


def _pandoc_inputs(monkeypatch, docs) -> list[str]:
    calls = []
    monkeypatch.setattr('rbbuild.docsystem.pandoc.font_fallback_args',
                        lambda: [])
    monkeypatch.setattr('subprocess.run', lambda argv, **kw: calls.append(argv)
                        or SimpleNamespace(returncode=0, stderr=None))
    list(docs.build_documentation({}, SimpleNamespace(version='1.2.3.4')))
    return calls[0]


def test_pandoc_writes_trace_report_to_obj(tmp_path, monkeypatch):
    _project(tmp_path)
    docs = _pandoc(tmp_path, ['doc/spec.md', '$GENERATED_TRACE_REPORT'])
    argv = _pandoc_inputs(monkeypatch, docs)
    report = tmp_path / 'obj' / 'none-any' / 'Testing' / 'trace' / 'trace.md'
    assert argv[-1] == str(report)
    assert 'Version: 1.2.3.4' in report.read_text(encoding='utf-8')
    assert not (tmp_path / 'obj' / 'documentation' / 'trace_report.md').exists()


def test_pandoc_trace_report_lists_findings(tmp_path, monkeypatch):
    _project(tmp_path)
    _write(tmp_path, 'doc/requirements/0000-general.md', '* [REQ-0000] a\n')
    docs = _pandoc(tmp_path, ['$GENERATED_TRACE_REPORT'])
    argv = _pandoc_inputs(monkeypatch, docs)
    assert '## Findings' in Path(argv[-1]).read_text(encoding='utf-8')
