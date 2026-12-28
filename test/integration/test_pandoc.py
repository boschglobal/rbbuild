# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import shutil

from types import SimpleNamespace

import pytest

from rbbuild.docsystem.pandoc import PDF_ENGINE, Pandoc

pytestmark = pytest.mark.skipif(
    any(shutil.which(tool) is None
        for tool in ('pandoc', 'pandoc-plantuml', PDF_ENGINE)),
    reason=f'pandoc, pandoc-plantuml or {PDF_ENGINE} not available in PATH',
)

DOCUMENT = '''# Scripts

Latin: Größe, İstanbul. Greek: Ελληνικά. Cyrillic: Русский.

Right-to-left: [العربية]{lang=ar dir=rtl}, [עברית]{lang=he}.

CJK: 中文, 日本語, 한국어.

    code: 中文
'''


def test_document_with_several_scripts(tmp_path):
    (tmp_path / 'doc.md').write_text(DOCUMENT, encoding='utf-8')
    paths = SimpleNamespace(source=tmp_path, documentation=tmp_path / 'doc')
    config = {'manual': {'files': ['doc.md'], 'lang': 'en'}}
    docs = Pandoc(pandoc_config=config, project_config={}, paths=paths,
                  trace_config={})

    outfiles = list(docs.build_documentation({}, None))

    assert outfiles == [tmp_path / 'doc' / 'manual.pdf']
    assert outfiles[0].read_bytes().startswith(b'%PDF')
