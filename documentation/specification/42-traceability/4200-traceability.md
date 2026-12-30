<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Traceability

The rules for identifiers, file names, checks, and the configuration are
described in [Traceability](../../user-manual/traceability.md).

* [SPEC-4201] With `trace` in `test-tools`, `rbbuild -T` shall check the
  configured documents and the test references, and fail on any finding,
  naming its file and line. ([REQ-0406](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4202] Items shall be defined by identifiers of the form
  `PREFIX-GGII+` in square brackets, in files and folders named
  `NNNN-description.md` and `NN-category`. The item number shall have at
  least two digits, and more only from 100 on. Identifiers in code blocks
  shall be ignored. ([REQ-0406](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4203] An identifier without brackets, or the text of a Markdown
  link, in the text of an item shall be a reference. A reference to an item of a document that the document of
  the item does not refine, to an unknown item, or to a retired item shall
  be a finding. ([REQ-0406](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4204] Test references shall be found by a static scan of the test
  folders for the pytest marker, without importing or running the tests.
  ([REQ-0406](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4205] `(experimental)` or `(planned)` after an identifier shall set
  the status of an item; items without status are mandatory. A test that
  references a planned item shall be a finding. The coverage shall count
  mandatory items only. ([REQ-0406](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4206] In a document with `complete = true`, a mandatory item that is
  not refined, or, with `tested = true`, has no test, shall be a finding.
  ([REQ-0406](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4207] Identifiers listed in `retired` shall not be defined or
  referenced again. ([REQ-0406](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4208] `rbbuild -T` shall write the report as Markdown and JSON to
  `obj/<tcid>/Testing/trace`, naming the package version, and print the
  coverage. ([REQ-0406](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4209] `$GENERATED_TRACE_REPORT` in the files of a pandoc document
  shall add the report. `rbbuild -D` shall write it without failing on
  findings, which the report lists. ([REQ-0406](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md), [REQ-0313](../../requirements/03-build-and-documents/0310-documents.md))
* [SPEC-4210] Tests of other frameworks, e.g., CTest, shall reference
  items with a `#` or `//` comment `trace: <identifiers>`, found by the
  static scan in the files of the test folders that match `test-files`. ([REQ-0406](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4211] A Markdown link to an item shall point to the file that
  defines the item, else it shall be a finding. ([REQ-0406](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4212] The report shall list the web links in the text of each item,
  e.g., to issues. ([REQ-0406](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))

