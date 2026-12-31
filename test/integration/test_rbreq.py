# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Queries, checks, tests, and edits of trace items with rbreq.

import io
import json
import re

from pathlib import Path

import pytest

from rbbuild.librbb.term import ColorSchemeWhiteOnBlack, term


_CONFIG = '''
[{prefix}trace.documents.requirements]
path    = 'doc/requirements'
prefix  = 'REQ'
retired = ['REQ-0003']  # dropped in 1.0

[{prefix}trace.documents.specification]
path    = 'doc/specification'
prefix  = 'SPEC'
refines = ['requirements']
tested  = true
'''

_PYPROJECT = '''[project]
name    = 'booking'
version = '1.0'

[tool.pytest.ini_options]
markers = ['trace(*ids): items of the documents that the test verifies']
'''

_REQUIREMENTS_FILE = 'doc/requirements/0000-general.md'
_REQUIREMENTS = '''# General

* [REQ-0001] Users shall book rooms.
* [REQ-0002] Users shall cancel bookings.
* [REQ-0004] Users shall pay.
'''

_PAGES_FILE = 'doc/specification/10-pages/1000-pages.md'
_PAGES = '''# Web pages

* [SPEC-1001] The page lists the rooms.
  ([REQ-0001](../../requirements/0000-general.md))
* [SPEC-1002] The page cancels bookings, see
  [the issue](https://example.com/7). (REQ-0002)
* [SPEC-1003] (planned) The page shows prices. (REQ-0001)
* [SPEC-1004] The page shows photos. (REQ-0001)

The end.
'''

# Assembled, so that the trace scan of this file does not find them
_MARKER = '@pytest.mark.' + 'trace'
_COMMENT = '# ' + 'trace:'


# A test that writes its name to ran.txt
def _test(name: str, *ids, body: str = '') -> str:
    args = ', '.join(f"'{i}'" for i in ids)
    return (f'\n\n{_MARKER}({args})\ndef test_{name}():\n'
            f"    with open('ran.txt', 'a') as f:\n        f.write('{name}\\n')\n{body}")


_TESTS_FILE = 'test/test_pages.py'
_TESTS = ('import pytest\n' + _test('list', 'SPEC-1001')
          + _test('cancel', 'SPEC-1002')
          + '\n\ndef test_other():\n    raise RuntimeError\n')


class Project:
    def __init__(self, path: Path, run_rbreq):
        self.path = path
        self.run_rbreq = run_rbreq
        self.err = ''


    def write(self, name: str, text: str):
        path = self.path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')


    def read(self, name: str) -> str:
        return (self.path / name).read_text(encoding='utf-8')


    def replace(self, name: str, old: str, new: str):
        text = self.read(name)
        assert old in text
        self.write(name, text.replace(old, new))


    def files(self) -> dict:
        return {str(p.relative_to(self.path)): p.read_bytes()
                for p in self.path.rglob('*')
                if p.is_file()}


    # Returns the standard output
    def run(self, *args, status: int = 0, cwd: Path | None = None) -> str:
        code, out, self.err = self.run_rbreq(cwd or self.path, *args)
        assert code == status, out + self.err
        return out


    def json(self, *args, status: int = 0):
        return json.loads(self.run('--json', *args, status=status))


    def ids(self, *args) -> list:
        return [item['id'] for item in self.json(*args)]


    # Names of the tests that ran
    def ran(self) -> list:
        path = self.path / 'ran.txt'
        return sorted(path.read_text().split()) if path.exists() else []


@pytest.fixture
def project(source_path, user_home_empty, run_rbreq):
    project = Project(source_path, run_rbreq)
    project.write('pyproject.toml',
                  _PYPROJECT + _CONFIG.format(prefix='tool.rbbuild.'))
    project.write(_REQUIREMENTS_FILE, _REQUIREMENTS)
    project.write(_PAGES_FILE, _PAGES)
    project.write(_TESTS_FILE, _TESTS)
    return project


@pytest.mark.trace('SPEC-4224')
def test_project_with_rbbuild_toml(project):
    project.write('pyproject.toml', _PYPROJECT)
    project.write('rbbuild.toml', _CONFIG.format(prefix=''))
    assert project.ids('REQ-0001') == ['REQ-0001']


@pytest.mark.trace('SPEC-4224')
def test_source_path(project, tmp_path):
    out = project.run('--source-path', str(project.path), 'REQ-0001',
                      cwd=tmp_path)
    assert 'Users shall book rooms.' in out


@pytest.mark.trace('SPEC-4224')
def test_folder_without_project(project):
    folder = project.path / 'doc'
    project.run('-l', status=1, cwd=folder)
    assert f'No rbbuild.toml or pyproject.toml found in {folder}' in project.err
    assert '--source-path' in project.err


@pytest.mark.trace('SPEC-4224')
def test_project_without_documents(project):
    project.write('pyproject.toml', _PYPROJECT)
    project.run('-l', status=1)
    assert '[trace.documents.<name>]' in project.err


@pytest.mark.trace('SPEC-4225')
def test_several_items(project):
    assert project.ids('REQ-0001', 'SPEC-1001') == ['REQ-0001', 'SPEC-1001']
    project.run('SPEC-1001', 'SPEC-1002', '--set-status', 'experimental')
    assert project.ids('--status', 'experimental') == ['SPEC-1001', 'SPEC-1002']


@pytest.mark.trace('SPEC-4226')
@pytest.mark.parametrize('args, usage', [
    (['firmware-1.0'], '-p'),
    (['--references'], '<ID>'),
    (['--delete'], '<ID>'),
    (['-T'], '<ID>'),
    (['REQ-0001', '-l'], '-l'),
    (['REQ-0001', '-c'], '-c'),
    (['REQ-0001', '-a', _PAGES_FILE, '--text', 'More.'], '--refines'),
    (['-a', _PAGES_FILE], '--text'),
    (['-a', _PAGES_FILE], '--input'),
    (['-a', _PAGES_FILE, '--text', 'More.', '-i', 'text.md'], '--input'),
    (['-l', '-i', 'text.md'], '--input'),
    (['-l', '--title', 'Pages'], '--title'),
    (['SPEC-1001', '-T', '-o', 'out.txt'], '--output'),
    (['SPEC-1001', '--retire', '-o', 'out.txt'], '--output'),
    (['SPEC-1004', '--retire', '--delete'], '--delete'),
])
def test_misuse(project, args, usage):
    files = project.files()
    project.run(*args, status=1)
    assert usage in project.err
    assert project.files() == files


@pytest.mark.trace('SPEC-4227', 'SPEC-4231')
def test_list_has_one_line_per_item(project):
    assert project.run('-s', 'the page').splitlines() == [
        'SPEC-10 Web pages',
        '[SPEC-1001] The page lists the rooms. (REQ-0001)',
        '[SPEC-1002] The page cancels bookings, see the issue. (REQ-0002)',
        '[SPEC-1003] (planned) The page shows prices. (REQ-0001)',
        '[SPEC-1004] The page shows photos. (REQ-0001)',
    ]


@pytest.mark.trace('SPEC-4227')
def test_list_has_one_header_per_file(project):
    project.write('doc/specification/10-pages/1010-mobile.md',
                  '# Mobile pages\n\n* [SPEC-1011] The page rotates. (REQ-0001)\n')
    project.write('doc/specification/10-pages/1020-empty.md', '# Empty\n')
    # Numbered after the item of the other file
    project.replace(_PAGES_FILE, '\nThe end.', '* [SPEC-1012] The page prints. (REQ-0001)\n')
    lines = project.run('-l').splitlines()
    assert [line for line in lines if not line.startswith('[')] == [
        'REQ-00 General', '', 'SPEC-10 Web pages', '', 'SPEC-10 Mobile pages']
    assert lines[-2:] == [
        'SPEC-10 Mobile pages', '[SPEC-1011] The page rotates. (REQ-0001)']


@pytest.mark.trace('SPEC-4227')
def test_list_shortens_lines(project):
    # Lines with 80 and 81 characters
    text = 'The page ' + 'x' * (80 - len('[SPEC-1011] The page '))
    item = f'[SPEC-1011] {text}'
    project.write('doc/specification/10-pages/1010-long.md',
                  f'# {"Heading " * 12}\n\n* {item}\n* [SPEC-1012] {text}y\n')
    for args in (['-l', '1010-long'], ['-s', 'xxx'], ['--regex', 'xxx'],
                 ['--impact', '1010']):
        header, first, second = project.run(*args).splitlines()
        assert first == item
        assert second == f'[SPEC-1012] {text}'[:77] + '...'
        assert len(header) <= 80
        assert header.endswith('...')
    project.replace('doc/specification/10-pages/1010-long.md', 'y\n', 'y (REQ-0004)\n')
    lines = project.run('REQ-0004', '--referenced-by').splitlines()
    assert lines == ['items', second]
    assert f'{text}y' in ' '.join(project.run('SPEC-1012').split())


@pytest.mark.trace('SPEC-4255')
def test_max_line(project):
    assert project.run('-l', 'SPEC', '--max-line=30').splitlines()[:2] == [
        'SPEC-10 Web pages', '[SPEC-1001] The page lists ...']
    assert '[SPEC-1001] The page lists ...' in project.run('-s', 'rooms', '--max-line=30')
    assert project.run('SPEC-1002', '--max-line', '30').splitlines()[:4] == [
        '[SPEC-1002]', '    The page cancels bookings,',
        '    see the issue. (REQ-0002)', 'location:']


@pytest.mark.trace('SPEC-4255')
@pytest.mark.parametrize('option', [
    ['--max-line=0'], ['--max-line=-1'], ['--max-line', '-1']])
def test_unlimited_line(project, option):
    text = 'The page shows' + ' many words' * 50 + '. (REQ-0001)'
    project.replace(_PAGES_FILE, 'The page shows photos. (REQ-0001)', text)
    assert project.run('-s', 'many', *option).splitlines()[1] == f'[SPEC-1004] {text}'
    assert project.run('SPEC-1004', *option).splitlines()[1] == f'    {text}'


@pytest.mark.trace('SPEC-4255')
@pytest.mark.parametrize('value', ['19', '1', '-2', 'wide'])
def test_invalid_max_line(project, value):
    project.run('-l', f'--max-line={value}', status=1)
    assert '--max-line' in project.err
    assert 'unrecognized' not in project.err


# Both spellings of the key are accepted, like for all settings
@pytest.mark.trace('SPEC-4262')
@pytest.mark.parametrize('key', ['max-line', 'max_line'])
def test_max_line_of_user(project, rbbconf_empty, key):
    text = 'The page shows' + ' many words' * 50 + '. (REQ-0001)'
    project.replace(_PAGES_FILE, 'The page shows photos. (REQ-0001)', text)
    assert len(project.run('-s', 'many').splitlines()[1]) == 80

    rbbconf_empty.run(['-s', f'rbreq.{key}=30'])
    assert len(project.run('-s', 'many').splitlines()[1]) == 30
    rbbconf_empty.run(['-s', f'rbreq.{key}=0'])
    assert project.run('-s', 'many').splitlines()[1] == f'[SPEC-1004] {text}'
    assert project.run('SPEC-1004').splitlines()[1] == f'    {text}'
    assert len(project.run('-s', 'many', '--max-line=40').splitlines()[1]) == 40


def _write_user_max_line(user_home, value):
    config_file = user_home / '.config/rbbuild/rbbuild.toml'
    config_file.parent.mkdir(parents=True)
    config_file.write_text(f'[rbreq]\nmax-line = {value}\n')


@pytest.mark.trace('SPEC-4262')
@pytest.mark.parametrize('value', ['40', "'40'"])
def test_max_line_of_user_as_number_or_string(project, user_home_empty, value):
    _write_user_max_line(user_home_empty, value)
    assert '[SPEC-1001] The page lists the rooms....' in project.run('-l')


@pytest.mark.trace('SPEC-4262')
@pytest.mark.parametrize('value', ['19', '-2', "'19'", "'wide'"])
def test_invalid_max_line_of_user(project, user_home_empty, value):
    _write_user_max_line(user_home_empty, value)
    project.run('-l', status=1)
    assert 'rbreq.max-line' in project.err
    assert project.run('-l', '--max-line=80')


@pytest.mark.trace('SPEC-4262')
def test_max_line_of_repository_is_ignored(project, rbbconf_empty):
    project.write('rbbuild.toml', '[rbreq]\nmax-line = 30\n')
    assert '[SPEC-1001] The page lists the rooms. (REQ-0001)' in project.run('-l')
    rbbconf_empty.run(['-s', 'rbreq.max-line=40'])
    assert '[SPEC-1001] The page lists the rooms....' in project.run('-l')


@pytest.mark.trace('SPEC-4227')
def test_groups_of_a_query_have_headers(project):
    assert project.run('SPEC-1001', 'REQ-0002', '--referenced-by').splitlines() == [
        'items',
        '[SPEC-1002] The page cancels bookings, see the issue. (REQ-0002)',
        '',
        'tests',
        f'{_TESTS_FILE}:4',
    ]


@pytest.mark.trace('SPEC-4228', 'SPEC-4229')
def test_show_json(project):
    assert project.json('SPEC-1002') == [{
        'id': 'SPEC-1002',
        'document': 'specification',
        'status': 'mandatory',
        'text': 'The page cancels bookings, see the issue. (REQ-0002)',
        'location': f'{_PAGES_FILE}:5',
        'references': ['REQ-0002'],
        'refined_by': [],
        'tests': [f'{_TESTS_FILE}:10'],
        'links': ['https://example.com/7'],
    }]


@pytest.mark.trace('SPEC-4229')
def test_show(project):
    out = project.run('REQ-0001', 'SPEC-1001')
    for text in ('Users shall book rooms.', f'{_REQUIREMENTS_FILE}:3',
                 'SPEC-1004', 'The page lists the rooms.',
                 f'{_TESTS_FILE}:4'):
        assert text in out


@pytest.mark.trace('SPEC-4229')
def test_show_wraps_lines(project):
    folder = 'doc/specification/30-' + 'long-name-' * 5
    file = f'{folder}/3000-{"long-name-" * 3}.md'
    text = 'The page ' + 'shows many words ' * 12 + 'at the end.'
    project.write(file, f'# Long\n\n* [SPEC-3001] {text}\n  (REQ-0001)\n')
    project.write(_TESTS_FILE, 'import pytest\n' + ''.join(
        _test(f'number_{n}', 'SPEC-3001') for n in range(9)))
    out = project.run('SPEC-3001')
    lines = out.splitlines()
    assert [line for line in lines if not re.match(r' {4}\S', line)] == [
        '[SPEC-3001]', 'location:', 'references:', 'tests:']
    # The path is too long for a line
    assert [line for line in lines if len(line) > 80] == [f'    {file}:3']
    words = ' '.join(out.split())
    assert f'{text} (REQ-0001) location:' in words
    tests = project.json('SPEC-3001')[0]['tests']
    assert len(tests) == 9
    assert f'tests: {", ".join(tests)}' in words


@pytest.mark.trace('SPEC-4229')
def test_show_layout(project):
    assert project.run('SPEC-1003', 'REQ-0002').splitlines() == [
        '[SPEC-1003] (planned)',
        '    The page shows prices. (REQ-0001)',
        'location:',
        f'    {_PAGES_FILE}:7',
        'references:',
        '    REQ-0001',
        '',
        '[REQ-0002]',
        '    Users shall cancel bookings.',
        'location:',
        f'    {_REQUIREMENTS_FILE}:4',
        'refined by:',
        '    SPEC-1002',
    ]


def test_colors(project, monkeypatch):
    monkeypatch.setattr(term, 'color', ColorSchemeWhiteOnBlack)
    monkeypatch.setenv('RBB_COLOR_ALWAYS_WRITE', '1')
    item = f'[{term.magenta("SPEC-1001")}]'
    assert project.run('-l', 'SPEC').startswith(
        term.bright_white('SPEC-10 Web pages') + '\n' + item
        + f' The page lists the rooms. ({term.magenta("REQ-0001")})\n')
    assert f'{item} The page ...\n' in project.run('-s', 'rooms', '--max-line=24')
    assert project.run('SPEC-1001') == (
        f'{item}\n'
        f'    The page lists the rooms. ({term.magenta("REQ-0001")})\n'
        f'{term.bright_white("location")}:\n'
        f'    {term.cyan(_PAGES_FILE + ":3")}\n'
        f'{term.bright_white("references")}:\n'
        f'    {term.magenta("REQ-0001")}\n'
        f'{term.bright_white("tests")}:\n'
        f'    {term.cyan(_TESTS_FILE + ":4")}\n')


def test_no_colors_in_a_pipe(project, monkeypatch):
    monkeypatch.setattr(term, 'color', ColorSchemeWhiteOnBlack)
    monkeypatch.delenv('RBB_COLOR_ALWAYS_WRITE', raising=False)
    assert '\033' not in project.run('-l')


@pytest.mark.trace('SPEC-4229')
@pytest.mark.parametrize('item, error', [
    ('REQ-0009', 'unknown'),
    ('REQ-0003', 'retired'),
])
def test_show_unknown_item(project, item, error):
    project.run(item, status=1)
    assert item in project.err
    assert error in project.err


@pytest.mark.trace('SPEC-4231')
@pytest.mark.parametrize('words, expected', [
    ('BOOK', ['REQ-0001', 'REQ-0002', 'SPEC-1002']),
    ('rooms page', ['SPEC-1001']),
    ('web photos', ['SPEC-1004']),
    ('room|photo', []),
    ('rooms.', ['REQ-0001', 'SPEC-1001']),
    ('r..ms', []),
])
def test_search(project, words, expected):
    assert project.ids('-s', words) == expected


@pytest.mark.trace('SPEC-4232')
@pytest.mark.parametrize('pattern, expected', [
    ('ROOM|photo', ['REQ-0001', 'SPEC-1001', 'SPEC-1004']),
    ('^the page (lists|shows)', ['SPEC-1001', 'SPEC-1003', 'SPEC-1004']),
    ('web +pages', ['SPEC-1001', 'SPEC-1002', 'SPEC-1003', 'SPEC-1004']),
])
def test_search_with_regex(project, pattern, expected):
    assert project.ids('--regex', pattern) == expected


@pytest.mark.trace('SPEC-4232')
def test_search_with_invalid_regex(project):
    project.run('--regex', '(', status=1)
    assert 'regular expression' in project.err


_ALL_REQUIREMENTS = ['REQ-0001', 'REQ-0002', 'REQ-0004']
_ALL_PAGES = ['SPEC-1001', 'SPEC-1002', 'SPEC-1003', 'SPEC-1004']


@pytest.mark.trace('SPEC-4230')
@pytest.mark.parametrize('selection, expected', [
    ([], [*_ALL_REQUIREMENTS, *_ALL_PAGES, 'SPEC-2001']),
    (['REQ'], _ALL_REQUIREMENTS),
    (['SPEC-10'], _ALL_PAGES),
    (['10'], _ALL_PAGES),
    (['00'], _ALL_REQUIREMENTS),
    (['Requirements'], _ALL_REQUIREMENTS),
    (['pages'], _ALL_PAGES),
    (['mail'], ['SPEC-2001']),
])
def test_list(project, selection, expected):
    project.write('doc/specification/20-messages/2000-mail.md',
                  '# Mail\n\n* [SPEC-2001] Users get an e-mail. (REQ-0001)\n')
    assert project.ids('-l', *selection) == expected


@pytest.mark.trace('SPEC-4230')
@pytest.mark.parametrize('selection', ['SPEC-77', '77', 'nothing'])
def test_list_without_match(project, selection):
    project.run('-l', selection, status=1)
    assert selection in project.err


@pytest.mark.trace('SPEC-4233')
@pytest.mark.parametrize('args, expected', [
    (['--status', 'planned'], ['SPEC-1003']),
    (['-l', 'SPEC-10', '-s', 'shows'], ['SPEC-1003', 'SPEC-1004']),
    (['-l', 'REQ', '--regex', 'pay|book', '-s', 'rooms'], ['REQ-0001']),
    (['-s', 'shows', '--status', 'mandatory'], ['SPEC-1004']),
])
def test_combined_filters(project, args, expected):
    assert project.ids(*args) == expected


@pytest.mark.trace('SPEC-4234')
def test_groups(project):
    assert project.json('--groups') == [
        {'group': 'REQ-00', 'document': 'requirements',
         'file': _REQUIREMENTS_FILE, 'heading': 'General', 'items': 3},
        {'group': 'SPEC-10', 'document': 'specification',
         'file': _PAGES_FILE, 'heading': 'Web pages', 'items': 4},
    ]
    lines = project.run('--groups').splitlines()
    assert len([line for line in lines if _PAGES_FILE in line
                and 'SPEC-10' in line and 'Web pages' in line]) == 1


@pytest.mark.trace('SPEC-4238')
def test_references_in_both_directions(project):
    assert project.ids('SPEC-1002', '--references') == ['REQ-0002']

    reverse = project.json('REQ-0001', '--referenced-by')
    assert [i['id'] for i in reverse['items']] == [
        'SPEC-1001', 'SPEC-1003', 'SPEC-1004']
    assert reverse['tests'] == []

    reverse = project.json('SPEC-1001', '--referenced-by')
    assert reverse == {'items': [], 'tests': [f'{_TESTS_FILE}:4']}

    assert project.ids('SPEC-1001', 'SPEC-1002', '--references') == [
        'REQ-0001', 'REQ-0002']


@pytest.mark.trace('SPEC-4235')
@pytest.mark.parametrize('option', ['-G', '--gaps'])
def test_gaps(project, option):
    gaps = project.json(option)
    assert {key: [i['id'] for i in items] for key, items in gaps.items()} == {
        'not_refined': ['REQ-0004'],
        'no_test': ['SPEC-1004'],
        'planned': ['SPEC-1003'],
    }


@pytest.mark.trace('SPEC-4236')
@pytest.mark.parametrize('file, expected', [
    (_REQUIREMENTS_FILE, ['REQ-0001', 'REQ-0002', 'REQ-0004', 'SPEC-1001',
                          'SPEC-1002', 'SPEC-1003', 'SPEC-1004']),
    (_PAGES_FILE, ['SPEC-1001', 'SPEC-1002', 'SPEC-1003', 'SPEC-1004']),
    (_TESTS_FILE, ['REQ-0001', 'REQ-0002', 'SPEC-1001', 'SPEC-1002']),
])
def test_impact(project, file, expected):
    assert project.ids('--impact', file) == expected


@pytest.mark.trace('SPEC-4236')
def test_impact_of_files_without_items(project):
    project.write('doc/requirements/0100-more.md', '# More\n')
    project.write('test/test_more.py', 'def test_more():\n    pass\n')
    assert project.ids('--impact', 'doc/requirements/0100-more.md') == []
    assert project.ids('--impact', 'test/test_more.py') == []


@pytest.mark.trace('SPEC-4237')
@pytest.mark.parametrize('file', [
    'src/pages.py', 'pyproject.toml', 'doc', 'doc/missing.md', '../outside.md'])
def test_impact_of_other_files(project, file):
    project.write('src/pages.py', 'pages = []\n')
    project.write('../outside.md', '* [REQ-0001] Outside.\n')
    project.run('--impact', file, status=1)
    assert file in project.err


@pytest.mark.trace('SPEC-4242')
@pytest.mark.parametrize('option', ['-c', '--coverage'])
def test_check(project, option):
    files = project.files()
    out = project.run(option)
    assert 'requirements refined: 2/3' in out
    assert 'specification referenced by tests: 2/3' in out
    assert project.files() == files


@pytest.mark.trace('SPEC-4228', 'SPEC-4242')
def test_check_with_finding(project):
    project.replace(_PAGES_FILE, '(REQ-0002)', '(REQ-0009)')
    finding = f'{_PAGES_FILE}:5: SPEC-1002 references unknown item REQ-0009'
    project.run('-c', status=1)
    assert finding in project.err
    assert project.json('-c', status=1)['errors'] == [finding]


@pytest.mark.trace('SPEC-4243')
@pytest.mark.parametrize('items, expected', [
    (['SPEC-1001'], ['list']),
    (['SPEC-1001', 'SPEC-1002'], ['cancel', 'list']),
    (['REQ-0002'], ['cancel']),
])
def test_run_tests_of_items(project, items, expected):
    project.run(*items, '-T')
    assert project.ran() == expected


# Markers of a module, a class, and several markers of a test
@pytest.mark.trace('SPEC-4243')
def test_run_tests_with_other_markers(project):
    project.write('test/test_module.py',
                  f"import pytest\n\npytestmark = {_MARKER[1:]}('SPEC-1004')\n"
                  + _test('module', 'SPEC-1002'))
    project.write('test/test_class.py',
                  f"import pytest\n\n\n{_MARKER}('SPEC-1004')\nclass TestPhotos:\n"
                  "    def test_photos(self):\n"
                  "        with open('ran.txt', 'a') as f:\n"
                  "            f.write('class\\n')\n")
    project.run('SPEC-1004', '-T')
    assert project.ran() == ['class', 'module']


@pytest.mark.trace('SPEC-4243')
def test_run_tests_fails(project):
    project.write('test/test_photos.py', 'import pytest\n'
                  + _test('photos', 'SPEC-1004', body='    assert False\n'))
    project.run('SPEC-1004', '-T', status=1)
    assert project.ran() == ['photos']

    project.run('REQ-0004', '-T', status=1)
    assert 'no test' in project.err


@pytest.mark.trace('SPEC-4244')
def test_run_tests_reports_comments(project):
    project.write('test/CMakeLists.txt',
                  f'{_COMMENT} SPEC-1001\nadd_test(NAME rooms COMMAND rooms)\n')
    out = project.run('SPEC-1001', '-T')
    assert project.ran() == ['list']
    assert 'test/CMakeLists.txt:1' in out + project.err
    assert 'not run' in out + project.err


@pytest.mark.trace('SPEC-4245')
def test_add(project):
    project.run('-a', _PAGES_FILE, '--refines', 'REQ-0001,REQ-0004',
                '--text', 'The page shows the total.')
    text = project.read(_PAGES_FILE)
    # After the last item, before the text that follows it
    assert text.index('SPEC-1004') < text.index('[SPEC-1005]') < text.index('The end.')
    item, = project.json('SPEC-1005')
    assert item['references'] == ['REQ-0001', 'REQ-0004']
    assert item['text'].startswith('The page shows the total.')
    assert '[REQ-0004](../../requirements/0000-general.md)' in text
    project.run('-c')


@pytest.mark.trace('SPEC-4254')
@pytest.mark.parametrize('file', [
    '1000', '1000-pages', '1000-pages.md', '10-pages/1000-pages', _PAGES_FILE])
def test_document_file(project, file):
    project.run('-a', file, '--text', 'More.')
    assert '1000-pages.md' in project.err
    assert project.ids('-s', 'More') == ['SPEC-1005']
    assert len(project.ids('--impact', file)) == 5


@pytest.mark.trace('SPEC-4254')
def test_file_is_ambiguous(project):
    project.write('doc/specification/00-general/0000-general.md', '# General\n')
    files = project.files()
    project.run('-a', '0000', '--text', 'More.', status=1)
    assert _REQUIREMENTS_FILE in project.err
    assert 'doc/specification/00-general/0000-general.md' in project.err
    assert project.files() == files

    project.run('-a', '00-general/0000', '--text', 'More.')
    assert project.ids('-s', 'More') == ['SPEC-0001']


@pytest.mark.trace('SPEC-4254')
def test_test_file(project):
    assert project.ids('--impact', 'test_pages.py') == project.ids('--impact', _TESTS_FILE)


@pytest.mark.trace('SPEC-4245')
def test_add_takes_number_after_retired_items(project):
    project.replace('pyproject.toml', 'tested  = true',
                    "tested  = true\nretired = ['SPEC-1099']")
    project.run('-a', _PAGES_FILE, '--refines', 'REQ-0001', '--text', 'More.')
    assert project.ids('-s', 'More') == ['SPEC-10100']


@pytest.mark.trace('SPEC-4258')
@pytest.mark.parametrize('name, file', [
    # A new group
    ('specification/2000-room-booking', '2000-room-booking.md'),
    ('specification/2000-room-booking.md', '2000-room-booking.md'),
    ('doc/specification/2000-room-booking.md', '2000-room-booking.md'),
    ('specification/20-rooms/2000-room-booking', '20-rooms/2000-room-booking.md'),
    # The folder of an existing group
    ('specification/1010-room-booking', '10-pages/1010-room-booking.md'),
])
def test_add_to_new_file(project, name, file):
    project.run('-a', name, '--refines', 'REQ-0001', '--text', 'Books rooms.')
    group = file.rpartition('/')[2][:2]
    item_id = {'20': 'SPEC-2001', '10': 'SPEC-1005'}[group]
    assert f'doc/specification/{file}' in project.err
    item, = project.json(item_id)
    assert item['location'].startswith(f'doc/specification/{file}:')
    assert item['references'] == ['REQ-0001']
    link = '../../requirements' if '/' in file else '../requirements'
    assert project.read(f'doc/specification/{file}') == (
        f'# Room booking\n\n* [{item_id}] Books rooms. '
        f'([REQ-0001]({link}/0000-general.md))\n')
    project.run('-c')


@pytest.mark.trace('SPEC-4258')
def test_add_to_new_file_of_the_only_document(project):
    project.write('pyproject.toml', _PYPROJECT + '''
[tool.rbbuild.trace.documents.requirements]
path   = 'doc/requirements'
prefix = 'REQ'
''')
    project.run('-a', '1001-myreq', '--text', 'Users shall log in.')
    assert '[REQ-1001] Users' in project.read('doc/requirements/1001-myreq.md')


@pytest.mark.trace('SPEC-4258')
@pytest.mark.parametrize('name, error', [
    # The document is unknown: name the possible files
    ('2000-mail', 'requirements/2000-mail'),
    ('2000-mail', 'specification/2000-mail'),
    ('nothing/2000-mail', 'nothing'),
    # A number needs a name
    ('specification/2000', 'NNNN-description'),
    ('specification/2000-Mail_2', 'NNNN-description'),
    ('specification/20-pages/1010-mail', '20-pages'),
    ('specification/Mails/2000-mail', 'Mails'),
    ('specification/20-a/20-b/2000-mail', '20-a/20-b'),
    ('README.md', 'NNNN-description'),
    ('../2000-mail.md', '2000-mail'),
    # Probably a typo
    ('specification/1000-page', _PAGES_FILE),
])
def test_invalid_new_file(project, name, error):
    files = project.files()
    project.run('-a', name, '--text', 'More.', status=1)
    assert error in project.err
    assert project.files() == files


@pytest.mark.trace('SPEC-4251', 'SPEC-4258')
def test_new_file_in_dry_run(project):
    files = project.files()
    out = project.run('-n', '-a', 'specification/20-mail/2000-mail', '--text', 'More.')
    assert '+++ doc/specification/20-mail/2000-mail.md' in out
    assert '+* [SPEC-2001] More.' in out
    assert project.files() == files
    assert not (project.path / 'doc/specification/20-mail').exists()


@pytest.mark.trace('SPEC-4259')
@pytest.mark.parametrize('option', ['-i', '--input'])
def test_text_from_file(project, option):
    project.write('text.md', 'The page shows\nthe `total` for\n  "all" rooms.\n')
    project.run('-a', '1000', option, 'text.md')
    assert project.json('SPEC-1005')[0]['text'] == (
        'The page shows the `total` for "all" rooms.')


@pytest.mark.trace('SPEC-4259')
def test_several_items_from_file(project):
    project.write('text.md', '''
The page shows
the total.


The page prints.
* The page rotates
  on tablets.
- The page scrolls.

1. The page zooms.
''')
    project.run('-a', '1000', '-i', 'text.md', '--refines', 'REQ-0001')
    assert 'SPEC-1005, SPEC-1006' in project.err
    items = project.json('-l', 'SPEC')[4:]
    assert [(i['id'], i['text']) for i in items] == [
        ('SPEC-1005', 'The page shows the total. (REQ-0001)'),
        ('SPEC-1006', 'The page prints. (REQ-0001)'),
        ('SPEC-1007', 'The page rotates on tablets. (REQ-0001)'),
        ('SPEC-1008', 'The page scrolls. (REQ-0001)'),
        ('SPEC-1009', 'The page zooms. (REQ-0001)'),
    ]
    assert project.read(_PAGES_FILE).endswith('\n\nThe end.\n')


@pytest.mark.trace('SPEC-4258', 'SPEC-4259')
def test_several_items_in_new_file(project):
    project.write('text.md', 'The app rings.\n\nThe app vibrates.\n')
    project.run('-a', 'specification/2000-alarm', '-i', 'text.md')
    assert project.read('doc/specification/2000-alarm.md') == (
        '# Alarm\n\n* [SPEC-2001] The app rings.\n* [SPEC-2002] The app vibrates.\n')


@pytest.mark.trace('SPEC-4261')
@pytest.mark.parametrize('args, title', [
    (['--text', 'Rings.', '--title', 'Alarm & more'], 'Alarm & more'),
    (['-i', 'plain.md', '--title', 'Alarm & more'], 'Alarm & more'),
    (['-i', 'title.md'], 'Alarm (v2)'),
    (['-i', 'title.md', '--title', 'Alarm & more'], 'Alarm & more'),
    (['-i', 'plain.md'], 'Alarm'),
])
def test_title_of_new_file(project, args, title):
    project.write('plain.md', 'Rings.\n')
    project.write('title.md', '\n# Alarm (v2)\nRings.\n')
    project.run('-a', 'specification/2000-alarm', *args)
    assert project.read('doc/specification/2000-alarm.md') == (
        f'# {title}\n\n* [SPEC-2001] Rings.\n')


@pytest.mark.trace('SPEC-4261')
@pytest.mark.parametrize('args', [
    ['--text', 'Rings.', '--title', 'Web pages'],
    ['-i', 'title.md'],
])
def test_title_of_existing_file(project, args):
    project.write('title.md', '# Web pages\n\nRings.\n')
    project.run('-a', '1000', *args)
    assert project.json('SPEC-1005')[0]['text'] == 'Rings.'
    assert project.read(_PAGES_FILE).count('# Web pages') == 1


@pytest.mark.trace('SPEC-4261')
@pytest.mark.parametrize('file, args, error', [
    ('1000', ['--text', 'Rings.', '--title', 'Alarm'], 'Web pages'),
    ('1000', ['-i', 'title.md'], 'Web pages'),
    ('1000', ['-i', 'title.md', '--title', 'Pages'], 'Web pages'),
    ('specification/2000-alarm', ['--text', 'Rings.', '--title', ' '], '--title'),
])
def test_invalid_title(project, file, args, error):
    project.write('title.md', '# Alarm\n\nRings.\n')
    files = project.files()
    project.run('-a', file, *args, status=1)
    assert error in project.err
    assert 'unrecognized' not in project.err
    assert project.files() == files


@pytest.mark.trace('SPEC-4259')
def test_text_from_standard_input(project, monkeypatch):
    monkeypatch.setattr('sys.stdin', io.StringIO('The page shows\nthe total.\n'))
    project.run('-a', '1000', '-i', '-')
    assert project.json('SPEC-1005')[0]['text'] == 'The page shows the total.'


@pytest.mark.trace('SPEC-4259')
@pytest.mark.parametrize('text', [
    None, '', ' \n', '# Web pages\n', '## Web pages\n\nThe page prints.\n',
    '# Web pages\n\n# Web pages\n\nThe page prints.\n',
    'The page prints.\n\n# Web pages\n'])
def test_text_from_invalid_file(project, text):
    if text is not None:
        project.write('text.md', text)
    files = project.files()
    project.run('-a', '1000', '-i', 'text.md', status=1)
    assert project.err
    assert 'usage' not in project.err and 'unrecognized' not in project.err
    assert project.files() == files


@pytest.mark.trace('SPEC-4260')
@pytest.mark.parametrize('args', [
    ['-l'], ['-l', '--json'], ['SPEC-1001'], ['--groups'], ['-G'], ['-c'],
    ['REQ-0001', '--referenced-by', '--json'], ['-n', 'SPEC-1003', '--delete']])
def test_output_file(project, monkeypatch, args):
    expected = project.run(*args)
    assert expected
    monkeypatch.setattr(term, 'color', ColorSchemeWhiteOnBlack)
    monkeypatch.setenv('RBB_COLOR_ALWAYS_WRITE', '1')
    assert project.run(*args, '-o', 'out.txt') == ''
    assert project.read('out.txt') == expected
    # An existing file is replaced
    project.run('SPEC-1001', '--json', '--output', 'out.txt')
    assert [i['id'] for i in json.loads(project.read('out.txt'))] == ['SPEC-1001']


@pytest.mark.trace('SPEC-4260')
def test_output_file_after_error(project):
    project.write('out.txt', 'old')
    project.run('SPEC-1009', '-o', 'out.txt', status=1)
    assert 'SPEC-1009' in project.err
    assert project.read('out.txt') == 'old'

    # The findings are a result
    project.write(_PAGES_FILE, _PAGES.replace('REQ-0002', 'REQ-0009'))
    project.run('-c', '--json', '-o', 'out.txt', status=1)
    assert 'REQ-0009' in json.loads(project.read('out.txt'))['errors'][0]


@pytest.mark.trace('SPEC-4246', 'SPEC-4251', 'SPEC-4252')
def test_retire(project):
    pyproject = project.read('pyproject.toml')
    requirements = project.read(_REQUIREMENTS_FILE)
    project.run('REQ-0002', '--retire')
    assert project.read(_REQUIREMENTS_FILE) == requirements.replace(
        '* [REQ-0002] Users shall cancel bookings.\n', '')
    assert project.read('pyproject.toml') == pyproject.replace(
        "['REQ-0003']", "['REQ-0003', 'REQ-0002']")
    finding = 'SPEC-1002 references retired item REQ-0002'
    assert finding in project.err
    project.run('-c', status=1)
    assert finding in project.err


@pytest.mark.trace('SPEC-4246')
def test_retire_with_rbbuild_toml(project):
    project.write('pyproject.toml', _PYPROJECT)
    project.write('rbbuild.toml', _CONFIG.format(prefix=''))
    project.run('SPEC-1004', 'SPEC-1003', '--retire')
    project.run('SPEC-1003', status=1)
    assert 'retired' in project.err
    project.run('-c')


@pytest.mark.trace('SPEC-4247', 'SPEC-4251')
def test_delete(project):
    pyproject = project.read('pyproject.toml')
    project.run('SPEC-1003', 'SPEC-1004', '--delete')
    assert project.read(_PAGES_FILE) == _PAGES.replace(
        '* [SPEC-1003] (planned) The page shows prices. (REQ-0001)\n'
        '* [SPEC-1004] The page shows photos. (REQ-0001)\n', '')
    assert project.read('pyproject.toml') == pyproject


@pytest.mark.trace('SPEC-4248')
@pytest.mark.parametrize('item, status, old, new', [
    ('SPEC-1003', 'mandatory', '[SPEC-1003] (planned) The', '[SPEC-1003] The'),
    ('SPEC-1003', 'experimental', '(planned)', '(experimental)'),
    ('SPEC-1004', 'planned', '[SPEC-1004] The', '[SPEC-1004] (planned) The'),
])
def test_set_status(project, item, status, old, new):
    project.run(item, '--set-status', status)
    assert project.read(_PAGES_FILE) == _PAGES.replace(old, new)


@pytest.mark.trace('SPEC-4248', 'SPEC-4251')
def test_set_unknown_status(project):
    files = project.files()
    project.run('SPEC-1004', '--set-status', 'draft', status=1)
    assert 'draft' in project.err
    assert project.files() == files


@pytest.mark.trace('SPEC-4249')
def test_renumber(project):
    project.replace(_PAGES_FILE, '\nThe end.',
                    '* [SPEC-1005] New. (REQ-0001)\n'
                    '* [SPEC-1007] See [SPEC-1005](1000-pages.md) and SPEC-10050.\n')
    project.write('test/test_new.py', 'import pytest\n' + _test('new', 'SPEC-1005'))
    project.write('test/CMakeLists.txt', f'{_COMMENT} SPEC-1005\n')

    project.run('SPEC-1005', '--renumber')

    text = project.read(_PAGES_FILE)
    assert '* [SPEC-1008] New. (REQ-0001)\n' in text
    assert 'See [SPEC-1008](1000-pages.md) and SPEC-10050.' in text
    assert "('SPEC-1008')" in project.read('test/test_new.py')
    assert project.read('test/CMakeLists.txt') == f'{_COMMENT} SPEC-1008\n'


@pytest.mark.trace('SPEC-4249')
def test_renumber_with_new_identifier(project):
    project.run('SPEC-1001', '--renumber', 'SPEC-1020')
    assert '* [SPEC-1020] The page lists the rooms.\n' in project.read(_PAGES_FILE)
    assert "('SPEC-1020')" in project.read(_TESTS_FILE)
    project.run('-c')


@pytest.mark.trace('SPEC-4249', 'SPEC-4251')
@pytest.mark.parametrize('item, new', [
    ('SPEC-1004', 'SPEC-1001'),
    ('SPEC-1004', 'SPEC-2001'),
    ('SPEC-1004', 'REQ-0009'),
    ('REQ-0001', 'REQ-0003'),
    ('SPEC-1009', 'SPEC-1010'),
])
def test_renumber_with_invalid_identifier(project, item, new):
    files = project.files()
    project.run(item, '--renumber', new, status=1)
    assert project.files() == files


@pytest.mark.trace('SPEC-4250')
def test_fix(project):
    (project.path / _REQUIREMENTS_FILE).rename(
        project.path / 'doc/requirements/0010-rooms.md')
    project.run('-c', status=1)
    project.run('--fix')
    assert project.read(_PAGES_FILE) == _PAGES.replace('0000-general.md',
                                                       '0010-rooms.md')
    project.run('-c')


@pytest.mark.trace('SPEC-4251')
@pytest.mark.parametrize('args, change', [
    (['-a', _PAGES_FILE, '--refines', 'REQ-0001', '--text', 'More.'], 'More.'),
    (['REQ-0004', '--retire'], 'REQ-0004'),
    (['SPEC-1003', '--set-status', 'mandatory'], 'SPEC-1003'),
])
def test_dry_run(project, args, change):
    files = project.files()
    out = project.run('-n', *args)
    assert change in out + project.err
    assert project.files() == files


@pytest.mark.trace('SPEC-4251')
@pytest.mark.parametrize('args', [
    ['-a', _PAGES_FILE, '--refines', 'REQ-0009', '--text', 'More.'],
    ['-a', 'doc/specification/10-pages/2000-none.md', '--refines', 'REQ-0001', '--text', 'More.'],
    ['REQ-0009', '--retire'],
    ['REQ-0003', '--retire'],
    ['SPEC-1004', 'SPEC-1009', '--delete'],
    ['SPEC-1003', 'SPEC-1004', '--renumber'],
    ['SPEC-1003', 'SPEC-1004', '--renumber', 'SPEC-1020'],
])
def test_failed_edit_changes_no_file(project, args):
    files = project.files()
    project.run(*args, status=1)
    assert project.files() == files
