<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Traceability of requirements, specification, and tests

rbbuild checks that the documents of a project and its tests are linked:
every requirement is refined by specification items, and every specification
item is verified by tests. The documents are Markdown files in the
repository, the same files that `rbbuild -D` renders to PDF.

`rbbuild -T` runs the check if `trace` is listed in `test-tools`. It reports
errors like a failed test, writes a trace report, and prints the coverage:

```
requirements refined: 15/24
specification referenced by tests: 20/44
```

[rbreq](rbreq.md) shows, searches, tests, and edits single items on the command
line.


## Example

A complete project is in
[examples/traceability](../examples/traceability).

```
doc/
  requirements/
    0000-general.md
    01-user-interface/
      0100-devices.md
  specification/
    10-technology/
      1000-stack.md
    20-web-ui/
      2000-pages.md
test/
  unit/
    test_pages.py
```

`doc/requirements/01-user-interface/0100-devices.md`:

```markdown
# Devices

* [REQ-0101] The application shall be usable on PCs, tablets, and phones.
* [REQ-0102] The layout shall adapt to the screen size and orientation.
```

`doc/specification/20-web-ui/2000-pages.md`:

```markdown
# Pages

* [SPEC-2001] The layout shall adapt to screen widths from 320 pixels to
  desktop screens. (REQ-0101, REQ-0102)
```

`test/unit/test_pages.py`:

```python
@pytest.mark.trace('SPEC-2001')
def test_layout_has_viewport_meta(client):
    ...
```

`pyproject.toml` (or `rbbuild.toml` without the `tool.rbbuild` prefix):

```toml
[tool.rbbuild]
test-tools = ['pytest', 'trace']

[tool.rbbuild.trace.documents.requirements]
path   = 'doc/requirements'
prefix = 'REQ'

[tool.rbbuild.trace.documents.specification]
path    = 'doc/specification'
prefix  = 'SPEC'
refines = ['requirements']
tested  = true
```


## Items and identifiers

An item is a requirement, a specification item, or any other statement that
is traced. Each item has a unique identifier of the form `PREFIX-GGII+`:

* `PREFIX`: the prefix of the document, e.g., `REQ` or `SPEC`.
* `GG`: the first two digits of the number of the file that defines the
  item, e.g., `20` for `2000-pages.md`.
* `II+`: the item number, unique among the files of the same `GG`: `01` to
  `99`, then `100` and so on, e.g., `SPEC-20100` for item 100 of `20`. A new
  item gets the next free number.

An identifier in square brackets defines an item. It stands at the start of
a list item or paragraph: `* [SPEC-2001] The layout shall ...`. The text of
the item ends at the next list item, heading, or blank line. Text without an
identifier, such as introductions, is not an item.

An identifier without brackets references an item. An item refines the
items of other documents that it references, e.g., `(REQ-0101, REQ-0102)`
at the end of `SPEC-2001`. An item may also reference items of its own
document, e.g., `SPEC-2002` in the text of `SPEC-2003`.

A reference can also be a Markdown link to the file that defines the item,
e.g., `[REQ-0101](../../requirements/01-ui/0100-devices.md)`, so that readers
can follow it. A link must point to that file; an anchor after `#` is not
checked. The trace documents of rbbuild use links for all references.

Items of [packages](#several-repositories) are referenced without link.

Identifiers in code blocks are ignored, so that documents can show
examples.

An item is mandatory, unless a status follows its identifier:

```markdown
* [REQ-0102] (experimental) The layout may change in the next versions.
* [REQ-0103] (planned) The application shall be usable on watches.
```

* `experimental`: implemented, but may change.
* `planned`: not implemented yet. Tests must not reference it.

Items with a status are listed in the report, but not counted in the
coverage, and a complete document (see Configuration) does not require
their refinement or tests.

Identifiers are never renumbered or reused. When an item is dropped, its
identifier is listed in `retired` of the document (see Configuration).
`rbreq <ID> --retire` does both.


## File and folder names

The files of a document are in its folder and at most one subfolder level
below it:

* Subfolders are named `NN-category`, e.g., `20-web-ui`: two digits and
  `a-z` and `-`.
* Files are named `NNNN-description.md`, e.g., `2000-pages.md`: four digits
  and `a-z` and `-`. The first two digits of a file in a subfolder are the
  number of the subfolder.

`rbbuild -D` renders the files in the order of their names, so the numbers
also define the order in the PDF.


## Tests

A test references the items it verifies with the pytest marker `trace`. A
marker can name several items, and an item can be verified by several
tests:

```python
@pytest.mark.trace('SPEC-2001', 'SPEC-2002')
def test_layout(client):
    ...
```

rbbuild finds the markers in the Python files of the test folders (default:
`test`). It does not run the tests for this: whether the tests pass is
checked by `pytest` in the same `rbbuild -T` run.

Register the marker in `pyproject.toml`, so that pytest accepts it also
without rbbuild:

```toml
[tool.pytest.ini_options]
markers = ['trace(*ids): items of the documents that the test verifies']
```

Tests of other frameworks, e.g., CTest, reference items with a comment
`trace:` followed by the identifiers, in `#` or `//` comments:

```cmake
# trace: SPEC-2003
add_test(NAME booking COMMAND test_booking)
```

```cpp
// trace: SPEC-2001, SPEC-2002
TEST(Pages, Layout) { ... }
```

rbbuild reads the comments in the files of the test folders that match
`test-files` (see Configuration), including Python files.


## Checks

`rbbuild -T` reports each finding with file and line, and fails if there is
any:

* A file or folder name does not follow the rules above.
* An identifier is malformed, e.g., `SPEC-20-01`, or `SPEC-20001` instead of
  `SPEC-2001`.
* An identifier has the wrong prefix for its document, or its `GG` does not
  match the file number, or its item number is `00`.
* An identifier is defined twice.
* An item references an unknown identifier.
* A retired identifier is defined or referenced.
* A link to an item points to another file than the one that defines it, or
  to an unknown item.
* An item references an item of a document that it does not refine, e.g., a
  requirement that references a specification item.
* A test marker names an unknown, retired, or planned identifier, or an
  item of a document without `tested = true`.
* An item has an unknown status.
* A mandatory item of a document with `complete = true` is not refined (if
  another document refines it) or has no test (if `tested = true`).

In other documents, items that are not refined or have no test are no
error: they appear in the report, so that the coverage grows with the
project. Set `complete` once the coverage is complete, so that it stays
complete.


## Trace report

`rbbuild -T` writes the report to
`obj/<tcid>/Testing/trace/trace.md` (Markdown) and
`obj/<tcid>/Testing/trace/trace.json` (for CI tools and
[other repositories](#several-repositories)). It names the package
version and has a table per document:

```
# Trace report

Version: 1.2.3.4

Tests: the tests that reference an item. Whether they pass is checked by
`rbbuild -T`; a package is only published after `rbbuild -T` passed.

* requirements refined: 2/3
* specification referenced by tests: 1/2

## requirements

| Item | Refined by |
|---|---|
| REQ-0101 | SPEC-2001 |
| REQ-0102 | SPEC-2001 |
| REQ-0103 | (not refined) |

## specification

| Item | Tests |
|---|---|
| SPEC-2001 | test/unit/test_pages.py:12 |
| SPEC-2002 | (no test) |
```

To add the report to a PDF document, list `$GENERATED_TRACE_REPORT` in the
`files` of a `[pandoc.<document-name>]` section. `rbbuild -D` writes the
report to the same folder as `rbbuild -T`, also if there are findings, and
lists them in the report. Hence, `-D` and `-T` can run in any order.

Items can link external sources, e.g., issues: the report lists the web
links (`https://` or `http://`) in the text of each item in a column
`Links`, if a document has any.

### Test results

The report `trace.md` lists the tests that reference an item, not their
results: the trace check does not run the tests, and `rbbuild -D` may run
before `rbbuild -T`. A report in a published package is still backed by passing
tests, because `rbbuild --publish` runs only after `rbbuild -T` passed in
the same pipeline. This holds if:

* `trace` and the test tool, e.g., `pytest`, are listed in `test-tools`;
* the documents are distributed with the package only. A PDF of a local
  `rbbuild -D`, e.g., for a review, shows the references of the sources,
  whether their tests pass or not.

`trace.json` contains the results of the last test run in `results`: `passed`,
`failed`, `skipped`, or `unknown`, e.g., if the test file was changed after the
run. List `trace` after `pytest` and `ctest` in `test-tools`, so that the
results are up to date. A test with a `trace:` comment gets the result of the
whole run, because the comment does not name its test.


## Several repositories

Requirements, code, and tests can be in separate repositories. Each repository
publishes `trace.json` as the component `trace` of its package, and other
repositories depend on this package. The example
[traceability-multi-repo](../examples/traceability-multi-repo/README.md)
explains the workflow and the configuration of all repositories.

* A code repository lists the packages in `packages`. Its items and tests can
  then reference the items of the packages.
* A release repository also sets `consolidate = true`. `rbbuild -T` then fails
  if
  * a mandatory item is neither refined nor verified by a passed test, or has no
    passed test although its document has `tested = true`;
  * a test of any package failed;
  * a package was checked with another text of an item than the one in the
    release, or references an unknown or retired item.


## Configuration

`[trace]` in `rbbuild.toml`, `[tool.rbbuild.trace]` in `pyproject.toml`:

* `tests`: list of folders with tests that reference items (default:
  `['test']`).
* `marker`: name of the pytest marker (default: `trace`).
* `packages`: list of dependencies whose documents are used, e.g.,
  `['booking_requirements']`. These are names only: the version and
  `components=trace` belong to the entry in
  [dependencies](rbbuild.toml.md#dependencies-and-dependencies). In `refines`,
  a document of a package is named `<package>:<document>`.
* `consolidate`: if `true`, the items of all packages are checked together, for
  a release (default: `false`).
* `accepted-gaps`: table of the items that a release accepts without refinement
  or passed test, with the reason, e.g., `REQ-0004 = 'Planned for 2.0'`. Entries
  that are not needed are a finding.
* `test-files`: list of file name patterns of tests with `trace:` comments
  (default: `['*.py', 'CMakeLists.txt', '*.cmake', '*.c', '*.cc', '*.cpp',
  '*.cxx', '*.h', '*.hh', '*.hpp']`).

`[trace.documents.<name>]`, one section per document:

* `path`: folder of the document, relative to the project root.
* `prefix`: prefix of the identifiers: upper-case letters and digits,
  e.g., `REQ`. Each document has its own prefix.
* `refines`: list of the documents whose items the items of this document
  refine. References to other documents are an error.
* `tested`: if `true`, tests reference the items of this document and the
  report shows their test coverage (default: `false`).
* `complete`: if `true`, every mandatory item must be refined by the
  documents that refine this one and, with `tested = true`, be referenced
  by a test (default: `false`).
* `retired`: list of the identifiers of dropped items, e.g.,
  `['REQ-0104']`.

The order of the documents is the order of the trace report.


## AI coding assistants

For rules that keep the documents traceable, see
[AI coding assistants](ai-assistants.md#requirements-and-specification).

Spec-driven development
frameworks such as [Spec Kit](https://github.com/github/spec-kit) number
their requirements per feature, e.g., `FR-001`, which does not follow the
identifiers of rbbuild; their documents are not supported. For a comparison
with Spec Kit and requirements tools, see
[Traceability tools](comparison.md#requirements-and-tests).

