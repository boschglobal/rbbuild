<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Traceability of documents and tests

Status: implemented, except the open issues. Ticket: [#25](https://github.com/boschglobal/rbbuild/issues/25).
User documentation: [traceability.md](../../user-manual/traceability.md),
which defines the rules for identifiers, file names, and the configuration;
they are not repeated here.

## Use cases

| # | Use case | Example |
|---|---|---|
| U1 | Check documents and test references in CI | `rbbuild -T` fails on a duplicate identifier |
| U2 | Show reviewers the coverage | Trace report as part of the specification PDF |
| U3 | Find gaps during development | Requirements without specification items, items without tests |
| U4 | Several document levels | Requirements, specification, and design, each refining the level above |

## Overview

| Part | Behavior |
|---|---|
| Activation | `trace` in `test-tools`; runs with `rbbuild -T` |
| Input | Markdown files of the configured documents, Python files of the test folders |
| Test references | Found by a static scan for the pytest marker; the tests are not imported or run |
| Findings | Each finding is a failed check of `rbbuild -T`, with file and line |
| Output | `obj/<tcid>/Testing/trace/trace.md` and `trace.json`, with the package version |
| PDF | `$GENERATED_TRACE_REPORT` in `files` of `[pandoc.<document-name>]` |
| Dependencies | None beyond the Python standard library |

## Sequence

1. Read `[trace]` and check the configuration: unique prefixes, known
   documents in `refines`, and well-formed `retired` identifiers.
2. Check the file and folder names of each document.
3. Parse each Markdown file line by line: define items, collect the
   references of the current item.
4. Check the references against the defined items, `refines`, and
   `retired`.
5. Scan the test folders for markers and check the named items.
6. Check that the mandatory items of complete documents are refined and
   tested.
7. Write the report and print the coverage.

`rbbuild -D` runs steps 1 to 7 without failing on findings if a document
lists `$GENERATED_TRACE_REPORT`. It writes the report to the same folder as
`rbbuild -T` and adds it to the document; nothing is written to the
documentation folder. Hence, the PDF does not depend on the order of `-D`
and `-T` in a CI pipeline, and the report always matches the sources.

## Limitations

* Markers that are computed at run time, e.g., built from variables, are
  not found by the static scan. `pytestmark = pytest.mark.trace(...)` on
  module level is found.
* Only pytest markers are supported as test references.

## Decisions

| Topic | Decision |
|---|---|
| Integration | Test tool `trace` of `rbbuild -T`, no new action |
| Identifier scheme | Fixed (`PREFIX-GGII`) and file names `NNNN-description.md`; not configurable |
| Marker | `trace` by default, configurable with `marker` |
| Items without refinement or tests | Reported, not an error, unless the document is `complete` |
| Status | `(experimental)` or `(planned)` after the identifier, visible in the PDF; mandatory without status. A list in the configuration, like `retired`, was rejected: the status belongs next to the text it qualifies |
| Planned items | Must not be referenced by tests, since what they describe does not exist yet |
| Coverage | Counts mandatory items only |
| Order of the documents | Order of `[trace.documents.*]` in the configuration |
| Version | The report names the package version; no commit |
| Test results | Not in the report: it lists the tests that reference an item. A published report is backed by passing tests, because `--publish` follows a passed `rbbuild -T` |
| Retired identifiers | Listed in `retired` of the document; not derived from the git history |

## Open issues

### O1: External references

Many projects already keep requirements or work items in an issue tracker,
e.g., Jira or GitHub issues. Questions:

* **Syntax:** tracker keys such as `ABC-123` look like item identifiers.
  References to trackers need their own syntax or configured key patterns,
  e.g., `[trace.external.jira] pattern = 'ABC-\d+'`.
* **Direction:** do items reference tracker issues (an item implements
  `ABC-123`), do tracker issues reference items, or both?
* **Verification:** rbbuild already has issue tracker services (used by the
  Sphinx changelog). The check could confirm that a referenced issue exists
  and report its status. This needs network access, so it must be optional,
  e.g., only with a configured service.
* **Tests:** may tests reference tracker issues directly, or only items?
* **Report:** a column with the external references of each item.

### O2: AI coding assistants

Stable identifiers make documents usable as instructions for AI coding
assistants: an assistant implements specification item `SPEC-2001`, marks
its tests with it, and `rbbuild -T` checks the result. To be investigated
and documented:

* **Instructions for assistants:** a template for `AGENTS.md` (`rbbuild -g`)
  with the rules for identifiers, markers, and the separation of document
  and code changes.
* **Machine-readable report:** whether `trace.json` is enough for an
  assistant to find untested items, or whether a command such as
  `rbbuild -T --trace-only` is needed.
* **Spec-driven development frameworks:**
  [GitHub Spec Kit](https://github.github.com/spec-kit/) organizes the work
  in steps (constitution, specify, clarify, plan, tasks, implement) with
  templates for specification, plan, and tasks in `.specify/`. Its
  requirements appear to be numbered `FR-###` (to be verified). To be
  investigated: how its feature-oriented specifications relate to
  documents with `PREFIX-GGII` items, whether trace can check Spec Kit
  artifacts (this would need a configurable identifier scheme, see the
  decision above), and other tools with spec-driven workflows.

### O3: Other test frameworks

CTest and other test frameworks have no markers. Proposal: a comment
`trace: <identifiers>` in the test sources, e.g., in a C++ test:

```cpp
// trace: SPEC-2001, SPEC-2002
TEST(Layout, AdaptsToWidth) { ... }
```

* rbbuild scans the files of the test folders that match `test-files`,
  e.g., `test-files = ['*.py', '*.cpp', '*.c']` (default: `['*.py']`).
* In Python files, the pytest marker is used as before; the comment is
  accepted in all files, after `#`, `//`, or `--`.
* The finding and the report name the line of the comment.

Comments do not depend on a test framework and need no test run. Like the
marker, a comment is not checked against the test it precedes. Rejected
alternative: identifiers in test names, e.g., `TEST(Layout, SPEC_2001)`,
because `-` is not allowed in C and C++ names and the names become
unreadable.
