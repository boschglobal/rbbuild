# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import pytest

from rbbuild.package import cpe


@pytest.mark.parametrize('name', [
    'cpe:2.3:a:zlib:zlib:1.3.1:*:*:*:*:*:*:*',
    'cpe:2.3:a:zlib:zlib:-:*:*:*:*:*:*:*',
    'cpe:2.3:o:linux:linux_kernel:6.1:rc1:*:*:*:*:x64:*',
    r'cpe:2.3:a:gnu:libstdc\+\+:14.2:*:*:en-us:*:*:*:*',
    'cpe:/a:zlib:zlib:1.3.1',
])
def test_valid(name):
    assert cpe.is_valid(name)


@pytest.mark.parametrize('name', [
    '', 'nonsense', ['cpe:/a:zlib:zlib'],
    'cpe:2.3:a:zlib:zlib',
    'cpe:2.3:x:zlib:zlib:1.3.1:*:*:*:*:*:*:*',
    'cpe:2.3:a:gnu:libstdc++:14.2:*:*:*:*:*:*:*',
    'cpe:2.3:a:zlib:zlib:1.3.1:*:*:*:*:*:*:*:*',
])
def test_invalid(name):
    assert not cpe.is_valid(name)


@pytest.mark.parametrize('version, expected', [
    ('1.3.1', '1.3.1'), ('1.0.dev1+main', r'1.0.dev1\+main'),
    ('1:2.3~rc1', r'1\:2.3\~rc1'), (None, '*')])
def test_with_version(version, expected):
    name = cpe.with_version('cpe:2.3:a:b:c:*:*:*:*:*:*:*:*', version)

    assert name == f'cpe:2.3:a:b:c:{expected}:*:*:*:*:*:*:*'
    assert cpe.is_valid(name)


@pytest.mark.parametrize('name', [
    'cpe:2.3:a:b:c:1.0:*:*:*:*:*:*:*', 'cpe:/a:b:c'])
def test_with_version_keeps_others(name):
    assert cpe.with_version(name, '2.0') == name
