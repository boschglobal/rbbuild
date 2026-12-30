# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# The commands of documentation/examples/traceability-multi-repo/README.md.

import json
import re
import shutil

from pathlib import Path

import pytest


_EXAMPLE = (Path(__file__).resolve().parents[2]
            / 'documentation' / 'examples' / 'traceability-multi-repo')
_REQUIREMENTS = 'requirements/doc/requirements/0000-booking.md'


class Example:
    def __init__(self, rbbuild, run_rbreq, root: Path):
        self.rbbuild = rbbuild
        self.run_rbreq = run_rbreq
        self.root = root


    def build(self, repo: str, *args):
        self.rbbuild.workdir = self.root / repo
        self.rbbuild.run(list(args))


    def rbreq(self, repo: str, *args):
        status, out, err = self.run_rbreq(self.root / repo, '--json', *args)
        assert status == 0, err
        return json.loads(out) if out else None


    def replace(self, name: str, old: str, new: str):
        path = self.root / name
        text = path.read_text(encoding='utf-8')
        assert old in text
        path.write_text(text.replace(old, new), encoding='utf-8')


    def trace(self, repo: str, name: str = 'trace.json') -> str:
        path = self.root / repo / 'obj/none-any/Testing/trace' / name
        return path.read_text(encoding='utf-8')


    # Returns the findings of the release
    def release(self) -> list:
        try:
            self.build('release', '-FITp')
        except RuntimeError as ex:
            assert 'finding' in str(ex)
        return json.loads(self.trace('release'))['errors']


@pytest.fixture
def example(rbbuild_empty, run_rbreq, tmp_path):
    root = tmp_path / 'example'
    shutil.copytree(_EXAMPLE, root, ignore=shutil.ignore_patterns(
        'obj', 'staging', '__pycache__'))
    example = Example(rbbuild_empty, run_rbreq, root)
    example.build('requirements', '-Tp', '--publish')
    return example


@pytest.fixture
def published(example):
    example.build('server', '-FITp', '--publish')
    example.build('app', '-FITp', '--publish')
    return example


@pytest.mark.trace('SPEC-4213')
def test_requirements(example):
    items = json.loads(example.trace('requirements'))['documents']
    assert list(items) == ['requirements', 'interfaces']


@pytest.mark.trace('SPEC-4219', 'SPEC-4220', 'SPEC-4222', 'SPEC-4223')
def test_release(published):
    assert published.release() == []
    report = published.trace('release', 'trace.md')
    assert 'Payment is planned for version 2.0' in report
    for item in ('REQ-0001', 'IF-1001', 'SRV-1001', 'APP-1001'):
        assert f'| {item} ' in report


@pytest.mark.trace('SPEC-4222')
def test_release_without_accepted_gap(published):
    published.replace('release/rbbuild.toml',
                      "REQ-0004 = 'Payment is planned for version 2.0'\n", '')
    error, = published.release()
    assert 'REQ-0004' in error


@pytest.mark.trace('SPEC-4220', 'SPEC-4245')
def test_add_requirement(published):
    published.rbreq('requirements', '-a', 'doc/requirements/0000-booking.md',
                    '--text', 'Users shall cancel a booking.')
    published.replace('requirements/rbbuild.toml', "'1.0'", "'1.1'")
    published.build('requirements', '-Tp', '--publish')
    error, = published.release()
    assert 'REQ-0005' in error

    published.build('server', '-FI')
    published.rbreq('server', '-a', 'doc/specification/1000-server.md',
                    '--refines', 'REQ-0005',
                    '--text', 'The server shall delete a booking.')
    item, = published.rbreq('server', 'SRV-1004')
    assert item['references'] == ['REQ-0005']


# Only the server refers to the changed requirement
@pytest.mark.trace('SPEC-4221', 'SPEC-4240')
def test_change_requirement(published):
    published.replace(_REQUIREMENTS, 'for the same time.',
                      'for the same time, not even by the same user.')
    published.replace('requirements/rbbuild.toml', "'1.0'", "'1.1'")
    published.build('requirements', '-Tp', '--publish')
    error, = published.release()
    assert 'SRV-1002' in error
    assert 'REQ-0002' in error

    old, new = sorted({p.name for p in published.rbbuild.user_home.glob(
        '**/components/booking_requirements/*')})
    diff = published.rbreq('server', '-p', f'booking_requirements-{old}..{new}')
    assert [i['id'] for i in diff['changed']] == ['REQ-0002']
    assert [i['id'] for i in diff['affected']] == ['SRV-1002']

    published.replace('server/rbbuild.toml', "'1.0'", "'1.1'")
    published.build('server', '-FITp', '--publish')
    assert published.release() == []


@pytest.mark.trace('SPEC-4231', 'SPEC-4235', 'SPEC-4238', 'SPEC-4239')
def test_find(published):
    assert 'APP-1002' in [i['id'] for i in published.rbreq('app', '-s', 'free rooms')]
    items = published.rbreq('server', 'REQ-0003', '--referenced-by')['items']
    assert [i['id'] for i in items] == ['SRV-1003']
    published.rbreq('server', '-G')
    assert len(published.rbreq('app', '-p', 'booking_requirements')) == 5


# The README shows the configuration of the example
def test_readme_matches_configuration():
    configuration = ''.join(p.read_text(encoding='utf-8')
                            for p in _EXAMPLE.glob('*/rbbuild.toml'))
    lines = {' '.join(line.split()) for line in configuration.splitlines()}
    readme = (_EXAMPLE / 'README.md').read_text(encoding='utf-8')
    blocks = re.findall(r'```toml\n(.*?)```', readme, re.S)
    assert blocks
    for line in ''.join(blocks).splitlines():
        assert ' '.join(line.split()) in lines
