# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

from unittest.mock import MagicMock

import pytest

from rbbuild.buildsystem.cmake import CMake
from rbbuild.package.component import ARCHIVE_SUFFIXES, archive_type

# Components of CMake packages (cmake.properties written by RBPackage.cmake)
# and their type, which CMake can only tell by the suffix.


def _components(tmp_path, entries):
    cmake = CMake.__new__(CMake)
    cmake.paths = MagicMock(source=tmp_path, build=tmp_path / 'obj')
    properties = tmp_path / 'obj' / 'generated' / 'cmake.properties'
    properties.parent.mkdir(parents=True)
    lines = []
    for subcomp, suffix, filename in entries:
        (tmp_path / 'obj' / filename).write_text(filename)
        lines.append(f'subcomponent.{subcomp}.{suffix}=obj/{filename}\n')
    properties.write_text(''.join(lines))
    return {c.filename: c.type for c in cmake._package_components()}


def test_cpack_archives_are_archives(tmp_path):
    assert _components(tmp_path, [
        ('prod', 'tar.xz', 'mypkg-1.0-prod.tar.xz'),
        ('prod', 'tbz2', 'mypkg-1.0-prod.tbz2'),
        ('prod', 'zip', 'mypkg-1.0-prod.zip'),
    ]) == {
        'mypkg-1.0-prod.tar.xz': 'archive',
        'mypkg-1.0-prod.tbz2': 'archive',
        'mypkg-1.0-prod.zip': 'archive',
    }


# DEB, RPM and custom artifacts that are no archives fit by suffix only
def test_other_cpack_files_have_no_type(tmp_path):
    assert _components(tmp_path, [
        ('prod', 'deb', 'mypkg_1.0_amd64.deb'),
        ('prod', 'rpm', 'mypkg-1.0.x86_64.rpm'),
        ('prod', 'bin', 'firmware.bin'),
    ]) == {
        'mypkg_1.0_amd64.deb': None,
        'mypkg-1.0.x86_64.rpm': None,
        'firmware.bin': None,
    }


def _make_unknown_target(tmp_path, target):
    cmake = CMake.__new__(CMake)
    cmake.paths = MagicMock(build=tmp_path)
    (tmp_path / 'CMakeFiles').mkdir()
    cmake.maketool = MagicMock(available_targets=['all', 'help'])
    cmake.maketool.executable.name = 'ninja'
    with pytest.raises(RuntimeError) as excinfo:
        cmake.make(target)
    return str(excinfo.value)


def test_unknown_doc_target_names_doxygen(tmp_path):
    message = _make_unknown_target(tmp_path, 'doc')
    assert 'Unknown build target "doc"' in message
    assert 'Doxygen and Graphviz' in message


def test_unknown_target_has_no_doxygen_hint(tmp_path):
    message = _make_unknown_target(tmp_path, 'foo')
    assert 'Unknown build target "foo"' in message
    assert 'Doxygen' not in message


@pytest.mark.parametrize('suffix', ARCHIVE_SUFFIXES)
def test_archive_type_of_archive_suffixes(suffix):
    assert archive_type(f'mypkg-1.0{suffix}') == 'archive'


@pytest.mark.parametrize('filename', ['mypkg.7z', 'mypkg.tar.Z', 'mypkg.whl', 'mypkg.ipk'])
def test_archive_type_of_other_files(filename):
    assert archive_type(filename) is None
