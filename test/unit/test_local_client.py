# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import sys

import pytest

from rbbuild.service.local_client import LocalClient


@pytest.mark.skipif(sys.platform == 'win32', reason='needs a POSIX shell')
def test_run_lines_and_failure():
    client = LocalClient()
    assert client.run_lines('echo a; echo; echo b') == ['a', 'b']
    with pytest.raises(RuntimeError, match=r'\(3\): oops'):
        client.run('echo oops >&2; exit 3')
    assert client.run('exit 3', ok_codes=None).returncode == 3


def test_put_copies_file(tmp_path):
    (tmp_path / 'a').write_text('x')
    LocalClient().put(tmp_path / 'a', str(tmp_path / 'b'))
    assert (tmp_path / 'b').read_text() == 'x'


def test_missing_shell():
    def runner(*args, **kwargs):
        raise FileNotFoundError('sh')

    with pytest.raises(RuntimeError, match='POSIX shell'):
        LocalClient(runner=runner).run('true')
