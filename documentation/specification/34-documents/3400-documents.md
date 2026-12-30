<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Documents

Documents are described in
[rbbuild.md](../../user-manual/rbbuild.md#pandoc-documents) and
[rbbuild.toml](../../user-manual/rbbuild.toml.md#pandocdocument-name).

* [SPEC-3401] `rbbuild -D` shall build a PDF file in `obj/documentation`
  with pandoc for every `[pandoc.<document>]` section, from the files and
  globs of `files` in this order. It shall fail if no file matches.
  ([REQ-0310](../../requirements/03-build-and-documents/0310-documents.md))
* [SPEC-3402] `rbbuild -D` shall build a PDF file with Sphinx for every
  `[sphinx.<document>]` section. ([REQ-0310](../../requirements/03-build-and-documents/0310-documents.md))
* [SPEC-3403] Documents shall be set with fonts for Latin, Greek, Cyrillic,
  Arabic, Hebrew, and CJK scripts, and with the typography of the languages
  marked in the document and of `lang`. ([REQ-0311](../../requirements/03-build-and-documents/0310-documents.md))
* [SPEC-3404] The footer of each page of a pandoc document shall show the
  document name and the package version. ([REQ-0312](../../requirements/03-build-and-documents/0310-documents.md))
* [SPEC-3405] `$GENERATED_DEPS_DIAGRAM` in `files` shall be replaced with a
  diagram of the resolved dependencies of the repository, and
  `$GENERATED_MANIFEST_DIAGRAM` with a diagram of the direct dependencies of
  the package. ([REQ-0313](../../requirements/03-build-and-documents/0310-documents.md))
* [SPEC-3406] `generate_changelog` of a Sphinx document shall generate a
  table of the issues of a Jira project and fix version. ([REQ-0313](../../requirements/03-build-and-documents/0310-documents.md))
* [SPEC-3407] PlantUML code blocks of pandoc documents shall be rendered as
  diagrams. ([REQ-0314](../../requirements/03-build-and-documents/0310-documents.md))
* [SPEC-3408] `rbbuild doc` shall generate the HTML documentation of the
  sources of `RBPACKAGE_SOURCE_DIRS` with Doxygen. ([REQ-0315](../../requirements/03-build-and-documents/0310-documents.md))
* [SPEC-3409] (planned) A profile shall be able to set the templates and
  fonts of documents. ([REQ-0316](../../requirements/03-build-and-documents/0310-documents.md))
* [SPEC-3410] (planned) Change logs shall also be generated from the issues
  of GitHub. ([REQ-0318](../../requirements/03-build-and-documents/0310-documents.md))
