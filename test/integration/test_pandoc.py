# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import base64
import shutil

from types import SimpleNamespace

import pytest

from rbbuild.docsystem.pandoc import PDF_ENGINE, Pandoc

pytestmark = pytest.mark.skipif(
    any(shutil.which(tool) is None
        for tool in ('pandoc', 'pandoc-plantuml', 'plantuml', PDF_ENGINE)),
    reason=f'pandoc, pandoc-plantuml, plantuml, or {PDF_ENGINE} not available in PATH',
)

DOCUMENT = '''# Scripts

Latin: Größe, İstanbul. Greek: Ελληνικά. Cyrillic: Русский.

Right-to-left: [العربية]{lang=ar dir=rtl}, [עברית]{lang=he}.

CJK: 中文, 日本語, 한국어.

    code: 中文
'''


@pytest.mark.trace('SPEC-3403')
def test_document_with_several_scripts(tmp_path):
    (tmp_path / 'doc.md').write_text(DOCUMENT, encoding='utf-8')
    paths = SimpleNamespace(source=tmp_path, documentation=tmp_path / 'doc')
    config = {'manual': {'files': ['doc.md'], 'lang': 'en'}}
    docs = Pandoc(pandoc_config=config, project_config={}, paths=paths,
                  trace_config={})

    outfiles = list(docs.build_documentation({}, None))

    assert outfiles == [tmp_path / 'doc' / 'manual.pdf']
    assert outfiles[0].read_bytes().startswith(b'%PDF')


# A PNG image of one pixel
PNG = ('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA'
       '60e6kgAAAABJRU5ErkJggg==')

DIAGRAM = '''# Design

```plantuml
package "demo" as demo
package "zlib" as zlib
demo ..> zlib
```
'''


@pytest.mark.trace('SPEC-3401', 'SPEC-3407')
def test_document_with_diagram(rbbuild):
    (rbbuild.workdir / 'rbbuild.toml').write_text(
        "[project]\nname = 'demo'\nversion = '1.2.3.4'\n\n"
        "[rbbuild]\ndocumentation-tools = ['pandoc']\n\n"
        "[pandoc.design]\nfiles = ['design.md']\n")
    # An image with a path relative to the source folder
    (rbbuild.workdir / 'images').mkdir()
    (rbbuild.workdir / 'images/dot.png').write_bytes(base64.b64decode(PNG))
    (rbbuild.workdir / 'design.md').write_text(DIAGRAM + '\n![Dot](images/dot.png)\n')

    rbbuild.run(['-D'])

    pdf = rbbuild.workdir / 'obj/documentation/design.pdf'
    assert pdf.read_bytes().startswith(b'%PDF')
    assert [*(rbbuild.workdir / 'obj/documentation/plantuml-images').iterdir()]
    assert not (rbbuild.workdir / 'plantuml-images').exists()
