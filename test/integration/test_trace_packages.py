# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Traceability across repositories that exchange trace.json as a package.

import copy
import json
import os
import shutil
import time

from pathlib import Path

import pytest


_PROFILE = '''
[settings]
channel = 'store'

[profile.supplier]
name = 'Example'

[profile.services.store]
type        = 'local_file_service'
auth-method = 'none'
url         = 'file:{root}/store'

[profile.channels.store]
type           = 'rbbuild'
remote-service = 'store'
repository     = 'store'
'''

_PROJECT = '''
[project]
name    = '{name}'
version = '{version}'

[rbbuild]
test-tools = {tools}

[trace]
{trace}
'''

_PACKAGING = '''
[packaging.trace]
files = ['{file}']
'''

_DEPENDENCY = '''
[[dependencies]]
deps       = ['{name}-{version} components=trace build_only']
installdir = 'trace/{name}'
'''

_REQUIREMENTS = '''
[trace.documents.requirements]
path    = 'doc/requirements'
prefix  = 'REQ'
retired = ['REQ-0009']
'''

_SPECIFICATION = '''
[trace.documents.specification]
path    = 'doc/specification'
prefix  = 'FW'
refines = ['product_requirements:requirements']
tested  = true
'''

_REPORT = '$OBJ/Testing/trace/trace.json'

# Assembled, so that the trace scan of this file does not find them
_MARKER = '@pytest.mark.' + 'trace'
_COMMENT = '# ' + 'trace:'


# Repositories that publish to and install from one local channel
class Repositories:
    def __init__(self, rbbuild, root: Path):
        self.rbbuild = rbbuild
        self.root = root


    def write(self, repo: str, files: dict):
        for name, text in files.items():
            path = self.root / repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8')


    def run(self, repo: str, *args):
        self.rbbuild.workdir = self.root / repo
        self.rbbuild.run(['-P', 'demo', *args])


    def testing(self, repo: str) -> Path:
        return self.root / repo / 'obj/none-any/Testing'


    def trace(self, repo: str) -> dict:
        path = self.testing(repo) / 'trace/trace.json'
        return json.loads(path.read_text(encoding='utf-8'))


    # Runs the check and returns its findings
    def check(self, repo: str) -> list:
        try:
            self.run(repo, '-T')
        except RuntimeError as ex:
            assert 'finding' in str(ex)
        return self.trace(repo)['errors']


    # Publishes a package with the given trace data
    def publish(self, name: str, data: dict, version: str = '1.0.0.0'):
        repo = f'{name}-{version}'
        self.write(repo, {
            'rbbuild.toml': _PROJECT.format(name=name, version=version, tools=[],
                                            trace='')
                            + _PACKAGING.format(file='trace.json'),
            'trace.json': json.dumps({'version': version, **data}),
        })
        self.run(repo, '-sbp')
        self.run(repo, '--publish')


@pytest.fixture
def repos(rbbuild_empty, tmp_path, monkeypatch):
    monkeypatch.delenv('BUILD_NUMBER', raising=False)
    monkeypatch.delenv('GITHUB_RUN_NUMBER', raising=False)
    profile = rbbuild_empty.user_home / '.config/rbbuild/profiles/demo/demo.toml'
    profile.parent.mkdir(parents=True)
    (tmp_path / 'store').mkdir()
    profile.write_text(_PROFILE.format(root=tmp_path))
    return Repositories(rbbuild_empty, tmp_path)


def _item(text: str, checksum: str, status: str = 'mandatory', references=(),
          tests=()) -> dict:
    return {'location': 'doc/file.md:1', 'heading': 'Heading', 'text': text,
            'checksum': checksum, 'status': status, 'references': list(references),
            'refined_by': [], 'tests': list(tests), 'links': []}


def _data(name: str, prefix: str, items: dict, refines=(), tested: bool = False,
          retired=(), **other) -> dict:
    return {
        'json_version': 1,
        'documents': {name: {
            'prefix': prefix, 'refines': list(refines), 'tested': tested,
            'complete': False, 'retired': list(retired), 'items': items}},
        'results': {}, 'external': {}, 'errors': [], **other,
    }


_REQUIREMENTS_DATA = _data('requirements', 'REQ', {
    'REQ-0001': _item('Users shall book rooms.', 'c1'),
    'REQ-0002': _item('Users shall cancel bookings.', 'c2'),
    'REQ-0003': _item('Users shall rate rooms.', 'c3', 'planned'),
}, retired=['REQ-0009'])


# A package that refines and tests REQ-0001 and REQ-0002
def _firmware_data(result: str = 'passed', checksum: str = 'c1',
                   reference: str = 'REQ-0001') -> dict:
    tests = ['test/test_a.py:4', 'test/test_b.py:4']
    return _data('specification', 'FW', {
        'FW-1001': _item('Books.', 'f1', references=[reference], tests=tests[:1]),
        'FW-1002': _item('Cancels.', 'f2', references=['REQ-0002'], tests=tests[1:]),
    }, refines=['product_requirements:requirements'], tested=True,
        results={tests[0]: result, tests[1]: 'passed'},
        external={
            reference: {'package': 'product_requirements', 'checksum': checksum,
                        'tests': []},
            'REQ-0002': {'package': 'product_requirements', 'checksum': 'c2',
                         'tests': []}})


_FIRMWARE_ITEMS = '''# Firmware

* [FW-1001] The display lists the rooms. (REQ-0001)
'''


def _test(name: str, item: str, body: str = 'pass') -> str:
    return (f"import pytest\n\n\n{_MARKER}('{item}')\n"
            f'def test_{name}():\n    {body}\n')


# Creates a code repository that uses the requirements package
def _write_firmware(repos, items: str = _FIRMWARE_ITEMS, trace: str = '',
                    tools=('trace',), tests=None):
    repos.write('firmware', {
        'rbbuild.toml': _PROJECT.format(
            name='firmware', version='1.0.0.0', tools=list(tools),
            trace="packages = ['product_requirements']\n" + trace)
            + _SPECIFICATION + _PACKAGING.format(file=_REPORT)
            + _DEPENDENCY.format(name='product_requirements', version='2.3.0.0'),
        'doc/specification/1000-firmware.md': items,
        **(tests or {'test/test_rooms.py': _test('rooms', 'FW-1001')}),
    })


def _publish_requirements(repos, data: dict = _REQUIREMENTS_DATA,
                          version: str = '2.3.0.0'):
    repos.publish('product_requirements', data, version)


# Creates and installs a release repository and returns its findings
def _release(repos, trace: str = '', packages=('firmware',),
             files=None, documents: str = '') -> list:
    names = ['product_requirements', *packages]
    repos.write('release', {
        'rbbuild.toml': _PROJECT.format(
            name='release', version='1.0.0.0', tools=['trace'],
            trace=f'packages = {names}\nconsolidate = true\n' + trace) + documents
            + _DEPENDENCY.format(name='product_requirements', version='2.3.0.0')
            + ''.join(_DEPENDENCY.format(name=n, version='1.0.0.0') for n in packages),
        **(files or {}),
    })
    repos.run('release', '-FI')
    return repos.check('release')


@pytest.mark.trace('SPEC-4213')
def test_trace_data(repos):
    text = '# Booking\n\n* [REQ-0001] Users shall book\n  rooms, see {link}.\n'

    def item(link: str) -> dict:
        repos.write('requirements', {
            'rbbuild.toml': _PROJECT.format(name='product_requirements', version='2.3',
                                            tools=['trace'], trace='') + _REQUIREMENTS,
            'doc/requirements/0000-general.md': text.format(link=link)})
        assert repos.check('requirements') == []
        return repos.trace('requirements')['documents']['requirements']['items']['REQ-0001']

    first = item('[the issue](https://example.com/1)')
    data = repos.trace('requirements')
    assert data['json_version'] == 1
    assert data['documents']['requirements']['retired'] == ['REQ-0009']
    assert first['text'] == 'Users shall book rooms, see the issue.'
    assert first['heading'] == 'Booking'

    assert item('the\n  issue')['checksum'] == first['checksum']
    assert item('the page')['checksum'] != first['checksum']


# The data of version 1 in this file must stay readable, also after the version
# was increased: do not change it, but add data of the new version
@pytest.mark.trace('SPEC-4253')
def test_trace_data_of_version_1(repos):
    _publish_requirements(repos)
    _write_firmware(repos)
    repos.run('firmware', '-FI')
    assert repos.check('firmware') == []
    assert repos.trace('firmware')['external']['REQ-0001']['checksum'] == 'c1'


@pytest.mark.trace('SPEC-4253')
@pytest.mark.parametrize('version', [999, None])
def test_trace_data_of_unknown_version(repos, version):
    _publish_requirements(repos, {**_REQUIREMENTS_DATA, 'json_version': version})
    _write_firmware(repos)
    repos.run('firmware', '-FI')
    with pytest.raises(Exception, match='json_version'):
        repos.run('firmware', '-T')


@pytest.mark.trace('SPEC-4214', 'SPEC-4217', 'SPEC-4218')
def test_code_repository(repos):
    _publish_requirements(repos)
    _write_firmware(repos, tests={
        'test/test_rooms.py': _test('rooms', 'FW-1001'),
        'test/test_system.py': _test('system', 'REQ-0002')})
    repos.run('firmware', '-FI')
    assert repos.check('firmware') == []

    data = repos.trace('firmware')
    assert list(data['documents']) == ['specification']
    assert data['documents']['specification']['items']['FW-1001']['references'] == [
        'REQ-0001']
    assert data['external'] == {
        'REQ-0001': {'package': 'product_requirements', 'checksum': 'c1', 'tests': []},
        'REQ-0002': {'package': 'product_requirements', 'checksum': 'c2',
                     'tests': ['test/test_system.py:4']}}


@pytest.mark.trace('SPEC-4217')
def test_package_is_not_installed(repos):
    _publish_requirements(repos)
    _write_firmware(repos)
    with pytest.raises(Exception, match='product_requirements'):
        repos.run('firmware', '-T')


@pytest.mark.trace('SPEC-4217')
@pytest.mark.parametrize('suffix', [' components=trace', '>=1.0'])
def test_packages_are_names(repos, suffix):
    _publish_requirements(repos)
    _write_firmware(repos)
    path = repos.root / 'firmware/rbbuild.toml'
    text = path.read_text(encoding='utf-8')
    entry = "packages = ['product_requirements"
    assert entry in text
    path.write_text(text.replace(entry, entry + suffix), encoding='utf-8')
    repos.run('firmware', '-FI')
    with pytest.raises(Exception, match='only package names'):
        repos.run('firmware', '-T')


@pytest.mark.trace('SPEC-4217')
def test_prefix_is_used_twice(repos):
    _publish_requirements(repos, _data('other', 'FW', {}))
    _write_firmware(repos)
    repos.run('firmware', '-FI')
    with pytest.raises(Exception, match='prefix FW'):
        repos.run('firmware', '-T')


@pytest.mark.trace('SPEC-4218')
@pytest.mark.parametrize('reference, finding', [
    ('REQ-0008', 'unknown item REQ-0008'),
    ('REQ-0009', 'retired item REQ-0009'),
    ('[REQ-0001](../requirements.md)', 'REQ-0001'),
])
def test_invalid_reference_to_package(repos, reference, finding):
    _publish_requirements(repos)
    _write_firmware(repos, _FIRMWARE_ITEMS.replace('REQ-0001', reference))
    repos.run('firmware', '-FI')
    errors = repos.check('firmware')
    assert len(errors) == 1
    assert finding in errors[0]


# REQ-0002 is not refined, which only matters for a release
@pytest.mark.trace('SPEC-4219')
def test_coverage_of_own_documents(repos):
    _publish_requirements(repos)
    _write_firmware(repos)
    path = repos.root / 'firmware/rbbuild.toml'
    path.write_text(path.read_text().replace('tested  = true',
                                             'tested  = true\ncomplete = true'))
    repos.run('firmware', '-FI')
    assert repos.check('firmware') == []
    console = repos.rbbuild.read_console()
    assert 'specification referenced by tests: 1/1' in console
    assert 'requirements refined' not in console


_RESULT_TESTS = f'''import pytest


{_MARKER}('FW-1001')
def test_passed():
    pass


{_MARKER}('FW-1001')
def test_skipped():
    pytest.skip('no display')


{_MARKER}('FW-1001')
@pytest.mark.parametrize('value', [1, 2])
def test_parameters(value):
    if value == 2:
        pytest.skip('no display')


{_MARKER}('FW-1001')
class TestDisplay:
    def test_skipped(self):
        pytest.skip('no display')
'''


@pytest.mark.trace('SPEC-4215')
def test_results_of_pytest(repos):
    _publish_requirements(repos)
    _write_firmware(repos, tools=['pytest', 'trace'],
                    tests={'test/test_rooms.py': _RESULT_TESTS})
    repos.run('firmware', '-FI')
    assert repos.check('firmware') == []
    results = {'test/test_rooms.py:4': 'passed', 'test/test_rooms.py:9': 'skipped',
               'test/test_rooms.py:14': 'passed', 'test/test_rooms.py:21': 'skipped'}
    assert repos.trace('firmware')['results'] == results

    # Without another run of pytest
    config = repos.root / 'firmware/rbbuild.toml'
    config.write_text(config.read_text().replace("'pytest', ", ''))
    assert repos.check('firmware') == []
    assert repos.trace('firmware')['results'] == results

    later = time.time() + 60
    os.utime(repos.root / 'firmware/test/test_rooms.py', (later, later))
    assert repos.check('firmware') == []
    assert set(repos.trace('firmware')['results'].values()) == {'unknown'}


@pytest.mark.trace('SPEC-4216')
@pytest.mark.parametrize('failure, result', [
    (None, 'unknown'),
    ('', 'passed'),
    ('<failure message="failed"/>', 'failed'),
])
def test_results_of_ctest(repos, failure, result):
    _publish_requirements(repos)
    _write_firmware(repos, tests={
        'test/CMakeLists.txt': f'{_COMMENT} FW-1001\nadd_test(NAME a COMMAND a)\n'})
    repos.run('firmware', '-FI')
    if failure is not None:
        junit = repos.testing('firmware') / 'ctest/Test.xml'
        junit.parent.mkdir(parents=True)
        junit.write_text(
            f'<testsuite name="t" tests="2" failures="{int(bool(failure))}">'
            f'<testcase name="a" classname="a" status="run">{failure}</testcase>'
            '<testcase name="b" classname="b" status="run"/></testsuite>')
    assert repos.check('firmware') == []
    assert repos.trace('firmware')['results'] == {'test/CMakeLists.txt:1': result}


@pytest.mark.trace('SPEC-4220', 'SPEC-4223')
def test_release(repos):
    _publish_requirements(repos)
    repos.publish('firmware', _firmware_data())
    assert _release(repos) == []

    report = (repos.testing('release') / 'trace/trace.md').read_text(encoding='utf-8')
    for text in ('product_requirements', '2.3.0.0', 'firmware', '1.0.0.0'):
        assert text in report
    line, = [x for x in report.splitlines() if x.startswith('| FW-1001 ')]
    assert 'test/test_a.py:4' in line
    assert 'passed' in line
    line, = [x for x in report.splitlines() if x.startswith('| REQ-0001 ')]
    assert 'FW-1001' in line


@pytest.mark.trace('SPEC-4220')
@pytest.mark.parametrize('result', ['failed', 'skipped', 'unknown'])
def test_release_without_passed_test(repos, result):
    _publish_requirements(repos)
    repos.publish('firmware', _firmware_data(result))
    errors = _release(repos)
    assert errors
    assert all('FW-1001' in e for e in errors)
    assert result != 'failed' or 'failed' in errors[0]


@pytest.mark.trace('SPEC-4220')
def test_release_with_requirement_that_is_not_refined(repos):
    _publish_requirements(repos)
    data = _firmware_data()
    del data['documents']['specification']['items']['FW-1002']
    del data['external']['REQ-0002']
    repos.publish('firmware', data)
    error, = _release(repos)
    assert 'REQ-0002' in error


# A system test verifies REQ-0002 directly
@pytest.mark.trace('SPEC-4218', 'SPEC-4220')
def test_release_with_system_test(repos):
    _publish_requirements(repos)
    data = _firmware_data()
    del data['documents']['specification']['items']['FW-1002']
    data['external']['REQ-0002']['tests'] = ['test/test_b.py:4']
    repos.publish('firmware', data)
    assert _release(repos) == []


@pytest.mark.trace('SPEC-4221')
@pytest.mark.parametrize('change, finding', [
    ({'checksum': 'old'}, 'REQ-0001'),
    ({'reference': 'REQ-0009'}, 'REQ-0009'),
    ({'reference': 'REQ-0008'}, 'REQ-0008'),
])
def test_release_with_outdated_reference(repos, change, finding):
    _publish_requirements(repos)
    repos.publish('firmware', _firmware_data(**change))
    errors = _release(repos)
    assert any('FW-1001' in e and finding in e for e in errors), errors


@pytest.mark.trace('SPEC-4222')
def test_accepted_gaps(repos):
    _publish_requirements(repos)
    data = _firmware_data('skipped')
    del data['documents']['specification']['items']['FW-1002']
    del data['external']['REQ-0002']
    repos.publish('firmware', data)
    gaps = ("accepted-gaps = {REQ-0002 = 'Planned for 2.0', "
            "FW-1001 = 'No display in CI'}\n")
    assert _release(repos, gaps) == []
    report = (repos.testing('release') / 'trace/trace.md').read_text(encoding='utf-8')
    assert 'Planned for 2.0' in report
    assert 'No display in CI' in report


@pytest.mark.trace('SPEC-4222')
@pytest.mark.parametrize('data, gap', [
    (_firmware_data(), 'REQ-0001'),
    (_firmware_data(), 'REQ-0008'),
    (_firmware_data('failed'), 'FW-1001'),
    (_firmware_data(checksum='old'), 'FW-1001'),
])
def test_gap_that_cannot_be_accepted(repos, data, gap):
    _publish_requirements(repos)
    repos.publish('firmware', data)
    errors = _release(repos, f"accepted-gaps = {{{gap} = 'Reason'}}\n")
    assert any(gap in e for e in errors), errors


# All repositories are built, published, and installed with rbbuild
@pytest.mark.trace('SPEC-4214', 'SPEC-4215', 'SPEC-4217', 'SPEC-4220', 'SPEC-4221')
def test_three_repositories(repos):
    requirement = '# General\n\n* [REQ-0001] Users shall book rooms.\n'

    def publish(repo: str):
        assert repos.check(repo) == []
        repos.run(repo, '-p')
        repos.run(repo, '--publish')

    repos.write('requirements', {
        'rbbuild.toml': _PROJECT.format(name='product_requirements', version='2.3.0.0',
                                        tools=['trace'], trace='')
                        + _REQUIREMENTS + _PACKAGING.format(file=_REPORT),
        'doc/requirements/0000-general.md': requirement})
    publish('requirements')
    _write_firmware(repos, tools=['pytest', 'trace'])
    repos.run('firmware', '-FI')
    publish('firmware')
    assert _release(repos) == []

    # The requirement changes after the firmware was tested
    repos.write('requirements', {
        'doc/requirements/0000-general.md': requirement.replace('rooms', 'two rooms')})
    path = repos.root / 'requirements/rbbuild.toml'
    path.write_text(path.read_text().replace('2.3.0.0', '2.4.0.0'))
    publish('requirements')
    path = repos.root / 'release/rbbuild.toml'
    path.write_text(path.read_text().replace('2.3.0.0', '2.4.0.0'))
    repos.run('release', '-FI')
    error, = repos.check('release')
    assert 'FW-1001' in error
    assert 'REQ-0001' in error


_REQUIREMENTS_DATA_2 = _data('requirements', 'REQ', {
    'REQ-0001': _item('Users shall book two rooms.', 'c9'),
    'REQ-0003': _item('Users shall rate rooms.', 'c3'),
    'REQ-0004': _item('Users shall pay.', 'c4'),
}, retired=['REQ-0002', 'REQ-0009'])


# Any request to the server fails, since requests_mock has no answer for it
@pytest.mark.trace('SPEC-0008', 'SPEC-4239')
def test_offline(repos, run_rbreq, requests_mock):
    _publish_requirements(repos)
    _publish_requirements(repos, _REQUIREMENTS_DATA_2, '2.4.0.0')
    home = repos.rbbuild.user_home
    profile = home / '.config/rbbuild/profiles/demo/demo.toml'
    profile.write_text(
        profile.read_text()
        .replace('local_file_service', 'artifactory')
        .replace(f'file:{repos.root}/store', 'https://store.example.com/'))
    _write_firmware(repos)

    query = ['-P', 'demo', '--json', '--offline', '-p', 'product_requirements']
    code, _, err = run_rbreq(repos.root, *query)
    assert code == 1
    assert 'product_requirements in the download cache (--offline)' in err
    with pytest.raises(RuntimeError, match=r'in the download cache \(--offline\)'):
        repos.run('firmware', '-FI', '--offline')

    shutil.copytree(repos.root / 'store', home / '.cache/rbbuild/dist')
    code, out, err = run_rbreq(repos.root, *query)
    assert code == 0, err
    assert [i['id'] for i in json.loads(out)] == ['REQ-0001', 'REQ-0003', 'REQ-0004']
    repos.run('firmware', '-FI', '--offline')
    assert repos.check('firmware') == []
    assert requests_mock.call_count == 0


# The profile is the default of the user, so that rbreq needs no option
@pytest.fixture
def rbreq(repos, run_rbreq):
    config = repos.rbbuild.user_home / '.config/rbbuild/rbbuild.toml'
    config.write_text("[settings]\nprofile = 'demo'\n")

    def run(*args, repo: str = '', status: int = 0):
        code, out, err = run_rbreq(repos.root / repo, '--json', *args)
        assert code == status, out + err
        return json.loads(out) if status == 0 else err
    return run


@pytest.mark.trace('SPEC-4239')
def test_query_package(repos, rbreq):
    _publish_requirements(repos)
    _publish_requirements(repos, _REQUIREMENTS_DATA_2, '2.4.0.0')

    def ids(*args) -> list:
        return [item['id'] for item in rbreq(*args)]

    assert ids('-p', 'product_requirements') == ['REQ-0001', 'REQ-0003', 'REQ-0004']
    assert ids('-p', 'product_requirements-2.3.0.0') == ['REQ-0001', 'REQ-0002', 'REQ-0003']
    assert ids('-s', 'book', '-p', 'store:product_requirements-2.4.0.0') == ['REQ-0001']
    assert ids('REQ-0002', '-p', 'product_requirements-2.3.0.0') == ['REQ-0002']
    # The packages are in the download cache now
    assert ids('--offline', '--status', 'planned',
               '-p', 'product_requirements-2.3.0.0') == ['REQ-0003']

    error = rbreq('-p', 'product_requirements', 'REQ-0001', '--delete', status=1)
    assert '-p' in error


def _jenkinsfile(profile: str) -> str:
    return f'rbbuild() {{\n    profile = "{profile}"\n}}\n'


# The channel of the package is only in the profile demo
@pytest.mark.trace('SPEC-1007')
@pytest.mark.parametrize('files, args, is_found', [
    ({}, [], False),
    ({'Jenkinsfile': 'demo'}, [], True),
    ({'Jenkinsfile.rbbuild': 'demo'}, [], True),
    ({'Jenkinsfile.rbbuild': 'demo', 'Jenkinsfile': 'standalone'}, [], True),
    ({'Jenkinsfile': 'demo'}, ['-P', 'standalone'], False),
    ({'Jenkinsfile': 'standalone'}, ['-P', 'demo'], True),
])
def test_profile_of_repository(repos, run_rbreq, files, args, is_found):
    _publish_requirements(repos)
    _write_firmware(repos)
    firmware = repos.root / 'firmware'
    for name, profile in files.items():
        (firmware / name).write_text(_jenkinsfile(profile))

    query = ['--json', '-p', 'product_requirements', *args]
    for cwd, path in [(firmware, []), (repos.root, ['--source-path', str(firmware)])]:
        code, out, err = run_rbreq(cwd, *query, *path)
        assert code == (0 if is_found else 1), out + err
        if is_found:
            assert [i['id'] for i in json.loads(out)] == ['REQ-0001', 'REQ-0002', 'REQ-0003']
        else:
            assert 'Could not find package product_requirements' in err


# The profile of the user is selected in the fixture rbreq
@pytest.mark.trace('SPEC-1007')
def test_profile_of_user(repos, rbreq):
    _publish_requirements(repos)
    _write_firmware(repos)

    assert rbreq('-p', 'product_requirements')
    assert rbreq('-p', 'product_requirements', repo='firmware')
    (repos.root / 'firmware/Jenkinsfile').write_text(_jenkinsfile('standalone'))
    assert 'Could not find package' in rbreq(
        '-p', 'product_requirements', repo='firmware', status=1)


@pytest.mark.trace('SPEC-4240')
def test_compare_packages(repos, rbreq):
    _publish_requirements(repos)
    _publish_requirements(repos, _REQUIREMENTS_DATA_2, '2.4.0.0')
    _write_firmware(repos)
    repos.run('firmware', '-FI')

    diff = rbreq('-p', 'product_requirements-2.3.0.0..2.4.0.0', repo='firmware')
    assert [i['id'] for i in diff['added']] == ['REQ-0004']
    assert [i['id'] for i in diff['changed']] == ['REQ-0001', 'REQ-0003']
    assert [(i['old_text'], i['old_status']) for i in diff['changed']] == [
        ('Users shall book rooms.', 'mandatory'),
        ('Users shall rate rooms.', 'planned')]
    assert [(i['id'], i['text']) for i in diff['retired']] == [
        ('REQ-0002', 'Users shall cancel bookings.')]
    assert diff['removed'] == []
    assert [i['id'] for i in diff['affected']] == ['FW-1001']
    assert diff['tests'] == ['test/test_rooms.py:4']


@pytest.mark.trace('SPEC-4240', 'SPEC-4256')
def test_layout_of_comparison(repos, rbreq, run_rbreq):
    data = copy.deepcopy(_REQUIREMENTS_DATA_2)
    data['documents']['requirements']['items']['REQ-0101'] = {
        **_item('Users shall see pages.', 'c5'),
        'location': 'doc/pages.md:1', 'heading': 'Pages'}
    _publish_requirements(repos)
    _publish_requirements(repos, data, '2.4.0.0')
    _write_firmware(repos)
    repos.run('firmware', '-FI')

    _, out, _ = run_rbreq(repos.root / 'firmware', '-p',
                          'product_requirements-2.3.0.0..2.4.0.0')
    assert out == '''added (2)
REQ-00 Heading
[REQ-0004] Users shall pay.

REQ-01 Pages
[REQ-0101] Users shall see pages.

changed (2)
REQ-00 Heading
[REQ-0001]
old:
    Users shall book rooms.
new:
    Users shall book two rooms.

[REQ-0003]
old: (planned)
    Users shall rate rooms.
new:
    Users shall rate rooms.

retired (1)
REQ-00 Heading
[REQ-0002] Users shall cancel bookings.

affected (1)
FW-10 Firmware
[FW-1001] The display lists the rooms. (REQ-0001)

tests (1)
test/test_rooms.py:4
'''


@pytest.mark.trace('SPEC-4257')
@pytest.mark.parametrize('retired', [[], ['REQ-0001']])
def test_renumbered_item(repos, rbreq, run_rbreq, retired):
    old = _data('requirements', 'REQ', {
        'REQ-0001': _item('Users shall book rooms.', 'c1')})
    new = _data('requirements', 'REQ', {
        'REQ-0101': _item('Users shall book rooms.', 'c1')}, retired=retired)
    _publish_requirements(repos, old)
    _publish_requirements(repos, new, '2.4.0.0')
    _write_firmware(repos)
    repos.run('firmware', '-FI')

    versions = 'product_requirements-2.3.0.0..2.4.0.0'
    diff = rbreq('-p', versions, repo='firmware')
    assert [(i['old_id'], i['id']) for i in diff['renumbered']] == [
        ('REQ-0001', 'REQ-0101')]
    assert diff['added'] == diff['retired'] == diff['removed'] == []
    assert [i['id'] for i in diff['affected']] == ['FW-1001']
    assert diff['tests'] == ['test/test_rooms.py:4']

    _, out, _ = run_rbreq(repos.root / 'firmware', '-p', versions)
    assert out.splitlines()[:3] == [
        'renumbered (1)', 'REQ-01 Heading',
        '[REQ-0001] -> [REQ-0101] Users shall book rooms.']


@pytest.mark.trace('SPEC-4257')
def test_renumbered_item_is_ambiguous(repos, rbreq):
    text = 'Users shall book rooms.'
    _publish_requirements(repos, _data('requirements', 'REQ', {
        'REQ-0001': _item(text, 'c1')}))
    _publish_requirements(repos, _data('requirements', 'REQ', {
        'REQ-0101': _item(text, 'c1'), 'REQ-0102': _item(text, 'c1')}), '2.4.0.0')
    diff = rbreq('-p', 'product_requirements-2.3.0.0..2.4.0.0')
    assert diff['renumbered'] == []
    assert [i['id'] for i in diff['added']] == ['REQ-0101', 'REQ-0102']
    assert [i['id'] for i in diff['removed']] == ['REQ-0001']


@pytest.mark.trace('SPEC-4241')
def test_query_project_with_packages(repos, rbreq):
    _publish_requirements(repos)
    _write_firmware(repos)
    repos.run('firmware', '-FI')

    item, = rbreq('REQ-0001', repo='firmware')
    assert item['text'] == 'Users shall book rooms.'
    assert item['refined_by'] == ['FW-1001']
    assert [i['id'] for i in rbreq('-s', 'rooms', repo='firmware')] == [
        'REQ-0001', 'REQ-0003', 'FW-1001']

    for args in (['--retire'], ['--set-status', 'planned'], ['--renumber'], ['--delete']):
        assert 'product_requirements' in rbreq('REQ-0001', *args, repo='firmware',
                                               status=1)


# Publishing and installing trace data needs no special support
def test_exchange_of_trace_data(repos):
    _publish_requirements(repos)
    _write_firmware(repos)
    repos.run('firmware', '-FI')
    path = repos.root / 'firmware/staging/none-any/trace/product_requirements/trace.json'
    assert json.loads(path.read_text())['documents'] == _REQUIREMENTS_DATA['documents']
