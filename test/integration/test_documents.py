# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Documents built with rbbuild -D. The tests replace pandoc and Sphinx by
# stubs; test_pandoc.py builds real PDF files.

import shutil
import sys

from pathlib import Path
from urllib.parse import unquote_plus

import pytest

from rbbuild.docsystem.sphinx import Sphinx


def _write_project(rbbuild, sections: str):
    (rbbuild.workdir / 'rbbuild.toml').write_text(
        "[project]\nname = 'demo'\nversion = '1.2.3.4'\n\n" + sections)


@pytest.mark.trace('SPEC-3401', 'SPEC-3404')
def test_pandoc_document(rbbuild, pandoc_calls):
    _write_project(rbbuild, (
        "[rbbuild]\ndocumentation-tools = ['pandoc']\n\n"
        "[pandoc.manual]\nfiles = ['docs/*.md']\nlang = 'de'\n"))
    (rbbuild.workdir / 'docs').mkdir()
    for name in ('b.md', 'a.md'):
        (rbbuild.workdir / 'docs' / name).write_text(f'# {name}\n')

    rbbuild.run(['-D'])

    argv = pandoc_calls[0]
    documentation = rbbuild.workdir / 'obj/documentation'
    assert argv[argv.index('-o') + 1] == str(documentation / 'manual.pdf')
    assert argv[-2:] == [str(rbbuild.workdir / 'docs' / name) for name in ('a.md', 'b.md')]
    assert 'lang=de' in argv
    header = Path(argv[argv.index('--include-in-header') + 1])
    assert 'manual 1.2.3.4' in header.read_text()


@pytest.mark.trace('SPEC-3401')
def test_pandoc_document_without_files(rbbuild, pandoc_calls):
    _write_project(rbbuild, (
        "[rbbuild]\ndocumentation-tools = ['pandoc']\n\n"
        "[pandoc.manual]\nfiles = ['docs/*.md']\n"))

    with pytest.raises(FileNotFoundError, match='No files match'):
        rbbuild.run(['-D'])


@pytest.mark.trace('SPEC-3406')
def test_sphinx_changelog_from_jira(rbbuild, requests_mock, monkeypatch):
    monkeypatch.setenv('RBB_CREDENTIALS', 'jira_service:token')
    monkeypatch.setattr(Sphinx, '_run', lambda self, argv, cwd=None: None)
    _write_project(rbbuild, (
        "[rbbuild]\ndocumentation-tools = ['sphinx']\n\n"
        "[sphinx.manual]\nsourcedir = 'docs'\ntitle = 'Manual'\n"
        "generate_changelog = ['PROJECT:1.2']\n"))
    (rbbuild.workdir / 'docs').mkdir()
    search = requests_mock.get(
        'https://jira.example.com/tracker/rest/api/2/search',
        json={'issues': [{'key': 'PROJECT-7', 'fields': {'summary': 'Fix the parser'}}]})

    rbbuild.run(['-D'])

    assert 'fixVersion=1.2' in unquote_plus(search.last_request.url)
    changelog = (rbbuild.workdir / 'obj/documentation/sphinx/manual/changelog_0.rst').read_text()
    assert '.. table:: 1.2' in changelog
    assert '`PROJECT-7 <https://jira.example.com/tracker/browse/PROJECT-7>`_' in changelog
    assert 'Fix the parser' in changelog


_CMAKELISTS = '''cmake_minimum_required(VERSION 3.25)
project($ENV{RBB_PACKAGE_NAME} C)
include(RBBuild)
set(RBPACKAGE_SOURCE_DIRS ${CMAKE_SOURCE_DIR}/src)
add_library(demo src/demo.c)
RBPackage()
'''


@pytest.mark.skipif(sys.platform == 'win32' or any(
    shutil.which(tool) is None for tool in ('cmake', 'cc', 'doxygen')),
    reason='cmake, a C compiler, and doxygen are required')
@pytest.mark.trace('SPEC-3408')
def test_doxygen(rbbuild):
    _write_project(rbbuild, '')
    (rbbuild.workdir / 'CMakeLists.txt').write_text(_CMAKELISTS)
    (rbbuild.workdir / 'src').mkdir()
    (rbbuild.workdir / 'src/demo.c').write_text(
        '/** @file\n * @brief Demo library */\n\n/** Adds two numbers */\n'
        'int demo_add(int a, int b) { return a + b; }\n')

    rbbuild.run(['-s', '-t', 'linux-native'])
    rbbuild.run(['-t', 'linux-native', 'doc'])

    html = rbbuild.workdir / 'obj/linux-native/generated/doc/html'
    assert (html / 'index.html').exists()
    assert 'demo_add' in ''.join(p.read_text(errors='ignore') for p in html.glob('*.html'))
