#!/usr/bin/env python3

# SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import json
import pytest

from pathlib import Path

# Platform-specific toolchain ID (mirrors what load_cli selects from the profile)
# A repository without C or C++ sources needs no toolchain
_TOOLCHAIN_ID = 'none-any'

_FOSSID_API_URL  = 'https://fossid.example.com/15/api.php'
_PROJECT_ORG     = 'EXAMPLE'
_PKG_NAME        = 'fake_project'
_PKG_VERSION     = '0.0.1.0'
_PROJECT_CODE    = f'{_PROJECT_ORG}_{_PKG_NAME}'
_SCAN_CODE       = f'{_PROJECT_CODE}-{_PKG_VERSION}'
_PROJECT_ID      = 99
_SCAN_ID         = 1055

_MANIFEST = {
    'json_version': 4,
    'package': {
        'version_package': _PKG_NAME,
        'version_string':  _PKG_VERSION,
        'git': {
            'repo':   'ssh://fake_server/fake_project.git',
            'hash':   'abc1234',
            'branch': 'master',
        },
        'toolchain': _TOOLCHAIN_ID,
        'channel':   'example-development',
        'components': [],
    },
    'dependencies': {},
}

_RESP_OK       = {'status': '1'}
_RESP_NOT_FOUND = {'status': '0'}

_RESP_PROJECT_FOUND = {
    'status': '1',
    'data': {
        'description': _PKG_NAME,
        'comment':     'FossID project created with rbbuild',
        'id':          _PROJECT_ID,
    },
}

_RESP_PROJECT_CREATED = {
    'status': '1',
    'data': {'project_id': _PROJECT_ID},
}

_RESP_SCAN_FOUND = {
    'status': '1',
    'data': {
        'description': f'{_PKG_NAME}-{_PKG_VERSION}',
        'comment':     'FossID project created with rbbuild',
        'project_id':  _PROJECT_ID,
        'id':          _SCAN_ID,
        'git_repo_url': 'ssh://fake_server/fake_project.git',
        'git_branch':   'abc1234',
    },
}

_RESP_SCAN_CREATED = {
    'status': '1',
    'data': {'scan_id': _SCAN_ID},
}


def _write_manifest(workdir: Path):
    build_dir = workdir / f'obj/{_TOOLCHAIN_ID}'
    build_dir.mkdir(parents=True)
    (build_dir / 'manifest.json').write_text(json.dumps(_MANIFEST))


# No [profile.oss.*] in the default (standalone) profile → RuntimeError before any HTTP call
def test_rbfoss_no_oss_config(rbfoss_empty):
    with pytest.raises(RuntimeError, match='No OSS configuration found'):
        rbfoss_empty.run([])


# --setup: project and scan are both absent → create both, then add ignore rules
@pytest.mark.trace('SPEC-5302')
def test_rbfoss_setup_creates_project_and_scan(rbfoss, requests_mock):
    _write_manifest(rbfoss.workdir)

    # The profile has ignore_files=['.gitignore','Jenkinsfile'] and ignore_folders=['.git']
    requests_mock.post(
        url=_FOSSID_API_URL,
        response_list=[
            {'json': _RESP_NOT_FOUND},       # get_project → not found
            {'json': _RESP_PROJECT_CREATED}, # create_project
            {'json': _RESP_OK},              # assign_member (testuser)
            {'json': _RESP_NOT_FOUND},       # get_scan → not found
            {'json': _RESP_SCAN_CREATED},    # create_scan
            {'json': _RESP_OK},              # ignore_rules_add (file 1)
            {'json': _RESP_OK},              # ignore_rules_add (file 2)
            {'json': _RESP_OK},              # ignore_rules_add (folder)
        ],
    )

    rbfoss.run(['-s'])

    output = rbfoss.read_console()
    assert 'FossID project created' in output
    assert 'FossID scan created' in output


# --setup: project and scan already exist → retrieve only, no create/ignore calls
@pytest.mark.trace('SPEC-5302')
def test_rbfoss_setup_finds_existing(rbfoss, requests_mock):
    _write_manifest(rbfoss.workdir)

    requests_mock.post(
        url=_FOSSID_API_URL,
        response_list=[
            {'json': _RESP_PROJECT_FOUND}, # get_project → found
            {'json': _RESP_OK},            # assign_member (testuser)
            {'json': _RESP_SCAN_FOUND},    # get_scan → found
        ],
    )

    rbfoss.run(['-s'])

    output = rbfoss.read_console()
    assert 'FossID project information retrieved' in output
    assert 'FossID scan information retrieved' in output


# --clean: project not found → warning logged, no error raised
@pytest.mark.trace('SPEC-5305')
def test_rbfoss_clean_project_not_found(rbfoss, requests_mock):
    _write_manifest(rbfoss.workdir)

    requests_mock.post(
        url=_FOSSID_API_URL,
        response_list=[
            {'json': _RESP_NOT_FOUND}, # get_project → not found
        ],
    )

    rbfoss.run(['-c'])

    output = rbfoss.read_console()
    assert 'not found' in output.lower()


# --clean: project and scan found → cancel run, delete scan; console confirms deletion
@pytest.mark.trace('SPEC-5305')
def test_rbfoss_clean(rbfoss, requests_mock):
    _write_manifest(rbfoss.workdir)

    requests_mock.post(
        url=_FOSSID_API_URL,
        response_list=[
            {'json': _RESP_PROJECT_FOUND}, # get_project → found
            {'json': _RESP_SCAN_FOUND},    # get_scan → found
            {'json': _RESP_OK},            # cancel_run
            {'json': _RESP_OK},            # delete_scan
        ],
    )

    rbfoss.run(['-c'])

    output = rbfoss.read_console()
    assert 'Deleted FossID scan' in output


# --clean --force: after scan deletion, also delete the project
@pytest.mark.trace('SPEC-5305')
def test_rbfoss_clean_force(rbfoss, requests_mock):
    _write_manifest(rbfoss.workdir)

    requests_mock.post(
        url=_FOSSID_API_URL,
        response_list=[
            {'json': _RESP_PROJECT_FOUND}, # get_project → found
            {'json': _RESP_SCAN_FOUND},    # get_scan → found
            {'json': _RESP_OK},            # cancel_run
            {'json': _RESP_OK},            # delete_scan
            # delete_project calls get_all_scans first, then delete
            {'json': {'status': '1', 'data': []}},  # get_all_scans → empty
            {'json': _RESP_OK},                     # delete project
        ],
    )

    rbfoss.run(['-c', '-f'])

    output = rbfoss.read_console()
    assert 'Deleted FossID scan' in output
    assert 'Deleted FossID project' in output


# --setup --upload: git source is transferred to FossID
@pytest.mark.trace('SPEC-5303')
def test_rbfoss_upload(rbfoss, requests_mock):
    _write_manifest(rbfoss.workdir)

    requests_mock.post(
        url=_FOSSID_API_URL,
        response_list=[
            {'json': _RESP_PROJECT_FOUND},                           # get_project → found (setup)
            {'json': _RESP_OK},                                      # assign_member (setup)
            {'json': _RESP_SCAN_FOUND},                              # get_scan → found (setup)
            {'json': {'status': '1', 'data': 'NOT STARTED'}},       # check_status_download → not started
            {'json': _RESP_OK},                                      # download_content_from_git (initiate)
            {'json': {'status': '1', 'data': 'FINISHED'}},          # check_status_download → finished
        ],
    )

    rbfoss.run(['-s', '-u'])

    output = rbfoss.read_console()
    assert 'Checking git upload status' in output


# --setup --run: FossID scan is executed
@pytest.mark.trace('SPEC-5303')
def test_rbfoss_run_scan(rbfoss, requests_mock):
    _write_manifest(rbfoss.workdir)

    requests_mock.post(
        url=_FOSSID_API_URL,
        response_list=[
            {'json': _RESP_PROJECT_FOUND},                                  # get_project → found (setup)
            {'json': _RESP_OK},                                             # assign_member (setup)
            {'json': _RESP_SCAN_FOUND},                                     # get_scan → found (setup)
            {'json': {'status': '1', 'data': {'status': 'NEW'}}},          # check_status SCAN → NEW (run)
            {'json': {'status': '1', 'data': []}},                         # get_all_scans → empty (run new)
            {'json': _RESP_OK},                                             # run → ok (run new)
            {'json': {'status': '1', 'data': {'status': 'FINISHED'}}},    # check_status SCAN → finished
        ],
    )

    rbfoss.run(['-s', '-r'])

    output = rbfoss.read_console()
    assert 'Checking FossID scan run status' in output


# --setup --generate-report --report-type=html: FossID scan report is written to the build directory
@pytest.mark.trace('SPEC-5304')
def test_rbfoss_generate_report(rbfoss, requests_mock):
    _write_manifest(rbfoss.workdir)

    requests_mock.post(
        url=_FOSSID_API_URL,
        response_list=[
            {'json': _RESP_PROJECT_FOUND},          # get_project → found (setup)
            {'json': _RESP_OK},                     # assign_member (setup)
            {'json': _RESP_SCAN_FOUND},             # get_scan → found (setup)
            {'text': '<html>scan report</html>'},   # generate_report → HTML response
        ],
    )

    rbfoss.run(['-s', '-g', '--report-type=html'])

    output = rbfoss.read_console()
    assert 'Generating FossID scan report' in output
    report_path = rbfoss.workdir / f'obj/{_TOOLCHAIN_ID}/fossid_scan_report.html'
    assert report_path.exists()
    assert 'scan report' in report_path.read_text()


# --cancel-run: sends a request to abort an ongoing FossID scan
@pytest.mark.trace('SPEC-5303')
def test_rbfoss_cancel_run(rbfoss, requests_mock):
    _write_manifest(rbfoss.workdir)

    requests_mock.post(
        url=_FOSSID_API_URL,
        response_list=[
            {'json': _RESP_PROJECT_FOUND},  # get_project → found
            {'json': _RESP_SCAN_FOUND},     # get_scan → found
            {'json': _RESP_OK},             # cancel_run
        ],
    )

    rbfoss.run(['--cancel-run'])

    output = rbfoss.read_console()
    assert 'cancel FossID Scan' in output


# -D --dependencies: walks the dependency tree; no FossID calls when deps list is empty
@pytest.mark.trace('SPEC-5301')
def test_rbfoss_dependencies_check(rbfoss, requests_mock):
    _write_manifest(rbfoss.workdir)

    # manifest has no dependencies → dependency loop is empty → no FossID API calls
    rbfoss.run(['-D'])


# The lists of [oss] of the repository are added to those of the profile
@pytest.mark.trace('SPEC-1005')
@pytest.mark.parametrize('config_file, content', [
    ('rbbuild.toml', "[oss]\nignore-files = ['notes.txt']\nignore-extensions = ['ism']\n"),
    ('pyproject.toml', "[tool.rbbuild.oss]\nignore-files = ['notes.txt']\nignore-extensions = ['ism']\n"),
    ('pyproject.toml', "[tool.rbfoss]\nignore-files = ['notes.txt']\nignore-extensions = ['ism']\n"),
])
@pytest.mark.trace('SPEC-5302')
def test_rbfoss_setup_adds_ignore_rules_of_repository(rbfoss, requests_mock, config_file, content):
    _write_manifest(rbfoss.workdir)
    (rbfoss.workdir / config_file).write_text(content)
    requests_mock.post(
        url=_FOSSID_API_URL,
        response_list=[
            {'json': _RESP_NOT_FOUND},       # get_project → not found
            {'json': _RESP_PROJECT_CREATED}, # create_project
            {'json': _RESP_OK},              # assign_member (testuser)
            {'json': _RESP_NOT_FOUND},       # get_scan → not found
            {'json': _RESP_SCAN_CREATED},    # create_scan
            {'json': _RESP_OK},              # ignore_rules_add, repeated
        ],
    )

    rbfoss.run(['-s'])

    output = rbfoss.read_console()
    for kind, rule in [('file', '.gitignore'), ('file', 'Jenkinsfile'), ('file', 'notes.txt'),
                       ('folder', '.git'), ('extension', 'ism')]:
        assert f'Added {kind} ignore rule {rule}' in output


_LICENSEDB_URL = 'https://licensedb.example.com/api/v2/licenses'


def _write_manifest_with_dependencies(workdir: Path, licenses):
    zlib = {'version_package': 'zlib', 'version_string': '1.3.1', 'purl': 'pkg:generic/zlib@1.3.1'}
    if licenses:
        zlib['licenses'] = licenses
    manifest = {**_MANIFEST, 'dependencies': {
        'lib': {'package': {'version_package': 'lib', 'version_string': '1.0.0.1',
                            'purl': 'pkg:rbbuild/lib@1.0.0.1', 'components': []}},
        'zlib': {'package': zlib},
    }}
    build_dir = workdir / f'obj/{_TOOLCHAIN_ID}'
    build_dir.mkdir(parents=True)
    (build_dir / 'manifest.json').write_text(json.dumps(manifest))


def _mock_fossid_scan_found(requests_mock):
    requests_mock.post(url=_FOSSID_API_URL, response_list=[
        {'json': _RESP_PROJECT_FOUND},
        {'json': _RESP_SCAN_FOUND},
    ])


# An rbbuild package needs a FossID scan, any other dependency registered licenses
@pytest.mark.trace('SPEC-5301')
def test_rbfoss_dependencies_are_cleared(rbfoss, requests_mock):
    _write_manifest_with_dependencies(rbfoss.workdir, [{'expression': 'Zlib OR (MIT AND BSD-3-Clause)'}])
    _mock_fossid_scan_found(requests_mock)
    requests_mock.get(_LICENSEDB_URL, json=[
        {'spdx_short_identifier': identifier, 'category': 'Permissive'}
        for identifier in ('Zlib', 'MIT', 'BSD-3-Clause')])

    rbfoss.run(['-D'])

    output = rbfoss.read_console()
    assert 'FossID scan found' in output
    assert '[Zlib, MIT, BSD-3-Clause] (permissive license)' in output


@pytest.mark.trace('SPEC-5301')
@pytest.mark.parametrize('licenses, reason', [
    ([{'expression': 'Zlib OR MIT'}], 'License MIT is not registered'),
    (None, 'No license'),
    ([{'license': {'name': 'Custom'}}], 'License Custom has no SPDX identifier'),
])
def test_rbfoss_dependencies_are_not_cleared(rbfoss, requests_mock, licenses, reason):
    _write_manifest_with_dependencies(rbfoss.workdir, licenses)
    _mock_fossid_scan_found(requests_mock)
    requests_mock.get(_LICENSEDB_URL, json=[{'spdx_short_identifier': 'Zlib', 'category': 'Permissive'}])

    with pytest.raises(RuntimeError, match='1 dependencies are not cleared'):
        rbfoss.run(['-D'])

    output = rbfoss.read_console()
    assert reason in output
    assert 'FossID scan found' in output


@pytest.mark.trace('SPEC-5301')
def test_rbfoss_dependencies_ignore_errors(rbfoss, requests_mock):
    _write_manifest_with_dependencies(rbfoss.workdir, None)
    _mock_fossid_scan_found(requests_mock)
    requests_mock.get(_LICENSEDB_URL, json=[])

    rbfoss.run(['-D', '--ignore-errors'])

    assert '1 dependencies are not cleared' in rbfoss.read_console()
