<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Traceability

## Integration

* Tickets: [#25](https://github.com/boschglobal/rbbuild/issues/25)
* Specification: [SPEC-4201](../../specification/42-traceability/4200-traceability.md), [SPEC-4204](../../specification/42-traceability/4200-traceability.md), [SPEC-4208](../../specification/42-traceability/4200-traceability.md), [SPEC-4209](../../specification/42-traceability/4200-traceability.md)
* Why: the check must run where the tests run, in every CI pipeline,
  without a new action.
* How:
  * `trace` is a test tool of `rbbuild -T`, implemented in
    `rbbuild/buildsystem/trace.py` with the Python standard library only.
  * The tests are found by a static scan for the pytest marker; they are not
    imported or run. Markers that are computed at run time are not found;
    `pytestmark = pytest.mark.trace(...)` on module level is found.
  * The report lists the tests that reference an item, not their results.
    A published report is still backed by passing tests, because
    `rbbuild --publish` follows a passed `rbbuild -T` in the pipeline.
  * `rbbuild -D` writes the report to the same folder as `rbbuild -T`, not
    to the documentation folder, so that the PDF does not depend on the
    order of `-D` and `-T` and always matches the sources.
  * The report names the package version, not a commit.


## Identifiers and status

* Tickets: [#25](https://github.com/boschglobal/rbbuild/issues/25), [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-4202](../../specification/42-traceability/4200-traceability.md), [SPEC-4205](../../specification/42-traceability/4200-traceability.md), [SPEC-4206](../../specification/42-traceability/4200-traceability.md), [SPEC-4207](../../specification/42-traceability/4200-traceability.md)
* Why: identifiers must stay stable, so that tests, commits, and reviews
  can refer to them.
* How:
  * The identifier scheme `PREFIX-GGII+` and the file names are fixed, not
    configurable, so that an identifier leads to its file. Therefore, an
    item that moves to another group gets a new identifier.
  * The group always has two digits, so item numbers can grow beyond 99
    without ambiguity: `SPEC-20100` is item 100 of group 20. `SPEC-20001` is
    an error, so that each item has one spelling. Reports sort by number.
  * Retired identifiers are listed in the configuration, not derived from
    the git history.
  * The status of an item follows its identifier, so that it is next to
    the text it qualifies and visible in the PDF. A list in the
    configuration, like `retired`, was rejected for this reason.
  * Planned items must not be referenced by tests, since what they describe
    does not exist yet.
  * Items without refinement or test are no error, so that the coverage can
    grow with a project; `complete = true` makes them an error once the
    coverage is complete.


## Open issues

* Tickets: [#25](https://github.com/boschglobal/rbbuild/issues/25)
* External references: many projects keep requirements or work items in
  an issue tracker. Open questions: a syntax that tells tracker keys, e.g.,
  `ABC-123`, apart from identifiers; the direction of the reference; an
  optional check that a referenced issue exists, which needs network
  access; references from tests; a column in the report.
* AI coding assistants: stable identifiers make documents usable as
  instructions, e.g., "implement [SPEC-2001](../../specification/20-declaration/2000-declaration.md) and mark its tests". To be
  investigated: a template of `AGENTS.md` for `rbbuild -g`, whether
  `trace.json` is enough for an assistant, and how spec-driven development
  frameworks, e.g., GitHub Spec Kit, relate to `PREFIX-GGII+` documents.
* Other test frameworks: see [SPEC-4210](../../specification/42-traceability/4200-traceability.md). Comments need no test framework and
  no test run; like markers, they are not checked against the test they
  precede. Identifiers in test names, e.g., `TEST(Layout, SPEC_2001)`, were
  rejected, because `-` is not allowed in C and C++ names.


## Links to items

* Tickets: [#25](https://github.com/boschglobal/rbbuild/issues/25), [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-4203](../../specification/42-traceability/4200-traceability.md), [SPEC-4211](../../specification/42-traceability/4200-traceability.md)
* Why: readers of the rendered documents, e.g., on GitHub, want to follow
  references, and plain identifiers cannot be followed.
* How: the link text is the identifier, which keeps the syntax of
  definitions, `[ID]` without a link target, unambiguous. The target is
  the file that defines the item; list items have no anchors in Markdown,
  so an anchor is allowed but not checked. The trace tool checks the target,
  so that links do not go stale when items move. Tickets link to the GitHub
  issues; the implementation documents are no trace documents, so their
  links are not checked.


## Tests without pytest markers

* Tickets: [#25](https://github.com/boschglobal/rbbuild/issues/25), [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-4210](../../specification/42-traceability/4200-traceability.md)
* Why: CTest and other frameworks have no markers, but their tests verify
  specification items as well.
* How: a comment `trace:` with the identifiers, after `#` or `//`, which
  covers CMake, Python, C, and C++. The scan stays static and reads the
  files of the test folders that match `test-files`; only words that look
  like identifiers count, so a comment may go on with text.


## External links in the report

* Tickets: [#25](https://github.com/boschglobal/rbbuild/issues/25), [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-4212](../../specification/42-traceability/4200-traceability.md)
* Why: items are traced to issues, e.g., in Jira or GitHub, which the
  documents already link.
* How: the report lists the web links of each item. Ticket keys with URL
  templates were rejected: links need no configuration and work for any
  tracker. Links are not checked, because the check would need the
  network.


## AI coding assistants and spec-driven frameworks

* Tickets: [#25](https://github.com/boschglobal/rbbuild/issues/25), [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-4201](../../specification/42-traceability/4200-traceability.md)
* Why: AI coding assistants change documents and tests as well, and
  frameworks such as Spec Kit write specifications of their own.
* How: the user manual lists rules for the instructions of assistants,
  as in `AGENTS.md` of rbbuild; no tool support is needed, because
  `rbbuild -T` checks the result. Spec Kit numbers requirements per
  feature, e.g., `FR-001`, which does not fit `PREFIX-GGII+`; its documents
  are not supported. The user manual compares
  [traceability tools](../../user-manual/comparison.md#traceability-tools).
