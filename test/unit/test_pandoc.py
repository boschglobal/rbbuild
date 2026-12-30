# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import os
import shutil
import subprocess

from pathlib import Path
from types import SimpleNamespace

import pytest

from rbbuild.docsystem import pandoc
from rbbuild.docsystem.pandoc import Pandoc


@pytest.fixture(autouse=True)
def clear_font_cache():
    pandoc.font_installed.cache_clear()
    yield
    pandoc.font_installed.cache_clear()


def _pandoc(tmp_path, config):
    (tmp_path / 'doc.md').write_text('# Title\n', encoding='utf-8')
    paths = SimpleNamespace(source=tmp_path, documentation=tmp_path / 'doc')
    return Pandoc(pandoc_config=config, project_config={}, paths=paths,
                  trace_config={})


def _luaotfload_tool(monkeypatch, installed):
    def run(argv, **kwargs):
        name = argv[1].removeprefix('--find=')
        if name in installed:
            out = f'luaotfload | resolve : Font "{name}" found!\n'
        else:
            out = f'luaotfload | resolve : Cannot find "{name}" in index.\n'
        return subprocess.CompletedProcess(argv, 0, stdout='', stderr=out)

    monkeypatch.setattr(shutil, 'which', lambda name: f'/usr/bin/{name}')
    monkeypatch.setattr(subprocess, 'run', run)


def test_font_installed(monkeypatch):
    _luaotfload_tool(monkeypatch, ['Noto Serif'])
    assert pandoc.font_installed('Noto Serif') is True
    assert pandoc.font_installed('Noto Serif CJK SC') is False


def test_font_installed_without_luaotfload_tool(monkeypatch):
    monkeypatch.setattr(shutil, 'which', lambda name: None)
    assert pandoc.font_installed('Noto Serif') is False


def test_font_fallback_args_only_installed_fonts(monkeypatch):
    _luaotfload_tool(monkeypatch, ['Noto Serif', 'Noto Serif CJK SC'])
    assert pandoc.font_fallback_args() == [
        '-V', 'mainfontfallback=Noto Serif:mode=harf',
        '-V', 'mainfontfallback=Noto Serif CJK SC:mode=harf',
    ]


def test_font_fallback_args_keep_order(monkeypatch):
    _luaotfload_tool(monkeypatch, pandoc.FONT_FALLBACKS['monofontfallback'])
    fonts = [arg.split('=', 1)[1] for arg in pandoc.font_fallback_args()
             if arg.startswith('monofontfallback=')]
    assert [font.split(':')[0] for font in fonts] == (
        pandoc.FONT_FALLBACKS['monofontfallback'])


def test_font_fallback_args_script_of_arabic_and_hebrew(monkeypatch):
    _luaotfload_tool(monkeypatch, ['Noto Naskh Arabic', 'Noto Serif Hebrew'])
    assert pandoc.font_fallback_args() == [
        '-V', 'mainfontfallback=Noto Naskh Arabic:mode=harf;script=arab',
        '-V', 'mainfontfallback=Noto Serif Hebrew:mode=harf;script=hebr',
    ]


def test_metadata_args():
    config = {'lang': 'de', 'metadata': {'title': 'Manual', 'lang': 'en'}}
    assert pandoc.metadata_args(config) == [
        '-M', 'title=Manual', '-M', 'lang=de',
    ]
    assert pandoc.metadata_args({'files': ['*.md']}) == []


def test_defaults_file_and_header_exist(tmp_path, monkeypatch):
    _luaotfload_tool(monkeypatch, [])
    options = _pandoc(tmp_path, {}).options({})
    defaults = Path(options[options.index('--defaults') + 1])
    assert defaults.is_file()
    assert '${.}/rtl.tex' in defaults.read_text(encoding='utf-8')
    assert '  papersize: a4\n' in defaults.read_text(encoding='utf-8')
    assert (defaults.parent / 'rtl.tex').is_file()
    assert options[options.index('--pdf-engine') + 1] == 'lualatex'


def test_build_documentation_without_pdf_engine(tmp_path, monkeypatch):
    monkeypatch.setattr(shutil, 'which', lambda name: None)
    docs = _pandoc(tmp_path, {'manual': {'files': ['doc.md']}})
    with pytest.raises(FileNotFoundError, match='lualatex'):
        list(docs.build_documentation({}, None))


def test_build_documentation_without_documents(tmp_path, monkeypatch):
    monkeypatch.setattr(shutil, 'which', lambda name: None)
    assert list(_pandoc(tmp_path, {}).build_documentation({}, None)) == []


def test_build_documentation_passes_options(tmp_path, monkeypatch):
    _luaotfload_tool(monkeypatch, ['Noto Serif'])
    calls = []
    font_lookup = subprocess.run

    def run(argv, **kwargs):
        if argv[0] != 'pandoc':
            return font_lookup(argv, **kwargs)
        calls.append((argv, kwargs))
        return subprocess.CompletedProcess(argv, 0)

    monkeypatch.setattr(subprocess, 'run', run)
    docs = _pandoc(tmp_path, {'manual': {'files': ['doc.md'], 'lang': 'de'}})
    outfiles = list(docs.build_documentation({}, None))

    assert outfiles == [tmp_path / 'doc' / 'manual.pdf']
    argv, kwargs = calls[0]
    assert argv[:7] == ['pandoc', '-o', str(outfiles[0]),
                        '--filter', 'pandoc-plantuml', '--resource-path',
                        f'.{os.pathsep}{tmp_path}']
    assert kwargs['cwd'] == tmp_path / 'doc'
    assert ['--pdf-engine', 'lualatex'] == argv[9:11]
    assert 'mainfontfallback=Noto Serif:mode=harf' in argv
    assert 'lang=de' in argv
    assert argv[-1] == str(tmp_path / 'doc.md')


def test_latex_escape():
    assert pandoc.latex_escape('my_doc 1.0 & 50% #1') == (
        r'my\_doc 1.0 \& 50\% \#1')
    assert pandoc.latex_escape('a~b^c\\') == (
        r'a\textasciitilde{}b\textasciicircum{}c\textbackslash{}')


def test_version_footer():
    footer = pandoc.version_footer('user_manual', '1.2.3.4')
    assert r'\fancyfoot[L]{\small user\_manual 1.2.3.4}' in footer
    assert r'\pagestyle{plain}' in footer


def test_build_documentation_with_version(tmp_path, monkeypatch):
    _luaotfload_tool(monkeypatch, [])
    calls = []
    font_lookup = subprocess.run

    def run(argv, **kwargs):
        if argv[0] != 'pandoc':
            return font_lookup(argv, **kwargs)
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0)

    monkeypatch.setattr(subprocess, 'run', run)
    docs = _pandoc(tmp_path, {'manual': {'files': ['doc.md']}})
    mypkg = SimpleNamespace(version='1.2.3.4')
    list(docs.build_documentation({}, mypkg))

    argv = calls[0]
    header = Path(argv[argv.index('--include-in-header') + 1])
    assert header == tmp_path / 'doc' / 'manual-version.tex'
    assert 'manual 1.2.3.4' in header.read_text(encoding='utf-8')
