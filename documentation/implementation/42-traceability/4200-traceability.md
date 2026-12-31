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
  * The report of a single repository lists the tests that reference an item,
    not their results; see [Test results](#test-results) for releases.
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
  investigated: a template of `AGENTS.md` for `rbbuild -g`, and how
  spec-driven development frameworks, e.g., GitHub Spec Kit, relate to
  `PREFIX-GGII+` documents.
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
  as in `AGENTS.md` of rbbuild, and `rbbuild -T` checks the result. `rbreq`
  saves assistants from reading and editing whole documents. Spec Kit numbers
  requirements per feature, e.g., `FR-001`, which does not fit `PREFIX-GGII+`;
  its documents are not supported. The user manual compares
  [traceability tools](../../user-manual/comparison.md#requirements-and-tests).


## Items on the command line

* Tickets: [#35](https://github.com/boschglobal/rbbuild/issues/35)
* Specification: [SPEC-1007](../../specification/10-repository/1000-repository.md), [SPEC-4224](../../specification/42-traceability/4220-rbreq.md), [SPEC-4225](../../specification/42-traceability/4220-rbreq.md), [SPEC-4226](../../specification/42-traceability/4220-rbreq.md), [SPEC-4231](../../specification/42-traceability/4220-rbreq.md), [SPEC-4237](../../specification/42-traceability/4220-rbreq.md), [SPEC-4238](../../specification/42-traceability/4220-rbreq.md), [SPEC-4254](../../specification/42-traceability/4220-rbreq.md), [SPEC-4262](../../specification/42-traceability/4220-rbreq.md)
* Why: finding or changing one item needed reading and editing whole files,
  which is slow for developers and expensive for AI coding assistants.
* How:
  * A tool of its own, `rbreq`, since `rbbuild` runs actions of the build. The
    names `trace` and `rbtrace` are used by other tools.
  * `rbreq` reads the `Jenkinsfile` like `rbbuild`, and unlike `pkq`, although
    both query packages: `rbreq` works on a repository, which knows the profile
    with the channels of its packages. The price is that every call fails if
    this profile is not installed, also a call that needs no channel.
  * The arguments are always identifiers, and an option selects the operation.
    Packages need `-p`, because `REQ-0101` could also be a package `REQ` of
    version `0101`.
  * The search takes plain words; regular expressions are an extra option,
    since they are hard to use for occasional users.
  * `--impact` refuses files without trace links. An empty list would say that
    a change of source code affects no item.
  * Document files are given by their number or name, since paths are long and
    easily mistyped. An ambiguous number is an error, not a guess.
  * Lists are sorted by file first, because the numbers of a group can be spread
    over its files, which would repeat the headers.
  * A comparison of two package versions only reports items as renumbered if their
    texts are identical and unique. A guess by similarity could hide that a
    requirement was replaced. An item that moved to another file of its group is
    not reported, since no reference to it has to change.
  * All lists shorten the items, also those of a search: they only show which
    items match, and `rbreq <ID>` shows the details. Locations of tests are not
    shortened, so that they can be copied.
  * The default line length is a setting of the user, who knows the terminal. It
    is read before the configuration of the repository and the profile, which
    could replace it otherwise.
  * `rbreq` checks the standard output for colors, not the standard error like
    `term`: its results are often piped to `grep`.


## Edits

* Tickets: [#35](https://github.com/boschglobal/rbbuild/issues/35)
* Specification: [SPEC-4245](../../specification/42-traceability/4220-rbreq.md), [SPEC-4246](../../specification/42-traceability/4220-rbreq.md), [SPEC-4247](../../specification/42-traceability/4220-rbreq.md), [SPEC-4249](../../specification/42-traceability/4220-rbreq.md), [SPEC-4251](../../specification/42-traceability/4220-rbreq.md), [SPEC-4252](../../specification/42-traceability/4220-rbreq.md)
* Why: an edit must not damage documents that are written by hand.
* How:
  * `rbbuild/buildsystem/trace_edit.py` changes the lines of the item only, and
    does not wrap existing text again. All new texts are collected before the
    first file is written, so that an error changes nothing.
  * `retired` is changed with tomlkit, which keeps comments and format.
  * A new file needs its document, unless there is only one. The group is no
    hint: documents can use the same groups for different topics. A file number
    that is already used is most likely a typo, and thus an error.
  * The title in an input file must be a Markdown heading. If a plain first line
    was the title, an item would silently become the title if it is missing.
  * An edit does not change the heading of an existing file, and reports a
    different title instead of ignoring it.
  * New files get no license header, since `rbreq` cannot know the copyright
    holder. `rbbuild --sca` reports them.
  * New numbers follow the highest number of the group. A gap may be a deleted
    item whose identifier is still used elsewhere.
  * Findings after an edit are warnings: the edit succeeded, and a script that
    repeats it on an error would fail.
  * A comparison with the main branch, to find identifiers that were deleted or
    used twice, was rejected: the result would depend on the state of the git
    clone, and CI jobs would need more than a shallow clone.


## Exchange between repositories

* Tickets: [#35](https://github.com/boschglobal/rbbuild/issues/35)
* Specification: [SPEC-4213](../../specification/42-traceability/4210-repositories.md), [SPEC-4214](../../specification/42-traceability/4210-repositories.md), [SPEC-4217](../../specification/42-traceability/4210-repositories.md), [SPEC-4218](../../specification/42-traceability/4210-repositories.md), [SPEC-4219](../../specification/42-traceability/4210-repositories.md), [SPEC-4253](../../specification/42-traceability/4210-repositories.md)
* Why: a project can keep requirements in a repository of their own, which
  several code repositories use.
* How:
  * Repositories exchange packages, not git references, like all dependencies
    of rbbuild. The version of the requirements is thus part of the manifest,
    and an update is a decision of the code repository.
  * `trace.json` is the interface. It contains the texts and the retired
    identifiers, so that the documents and the configuration of the other
    repository are not needed.
  * A trace data version that is newer than rbbuild is an error, while such a
    manifest is only a warning: trace data that is misread could hide findings
    of a release.
  * `packages` contains names only. Version and components belong to the
    dependencies, so that they are not defined twice.
  * The names of documents start with the package, because several code
    repositories have a document `specification`.
  * Items of packages are referenced without link, because their files are not
    part of the repository.


## Release check

* Tickets: [#35](https://github.com/boschglobal/rbbuild/issues/35)
* Specification: [SPEC-4220](../../specification/42-traceability/4210-repositories.md), [SPEC-4221](../../specification/42-traceability/4210-repositories.md), [SPEC-4222](../../specification/42-traceability/4210-repositories.md), [SPEC-4223](../../specification/42-traceability/4210-repositories.md)
* Why: no code repository covers all requirements, so only a repository that
  depends on all packages can check the complete coverage.
* How:
  * Each package records the checksum of the texts it was checked with. The
    release finds references to an outdated text, and packages that do not use
    a changed item need no new version.
  * Whether a requirement is implemented is a result of this check. A status in
    the requirements repository would have to be kept up to date by hand.
  * Requirements for later releases are listed in `accepted-gaps` of the release
    with a reason. Failed tests cannot be accepted, and entries without a gap
    are findings, so that the list stays short.


## Test results

* Tickets: [#35](https://github.com/boschglobal/rbbuild/issues/35)
* Specification: [SPEC-4215](../../specification/42-traceability/4210-repositories.md), [SPEC-4216](../../specification/42-traceability/4210-repositories.md)
* Why: a reference does not show that the test passed; it may be skipped.
* How:
  * The results come from the JUnit files that pytest and CTest already write.
    `rbbuild/buildsystem/trace_tests.py` finds the tests of a marker in the
    syntax tree, since JUnit files do not contain markers.
  * A file that changed after the run has the result `unknown`, because
    `rbbuild -D` can run without `rbbuild -T`.
  * A `trace:` comment does not name its test. It gets the result of the whole
    run, which is less exact: a skipped CTest test goes unnoticed.
