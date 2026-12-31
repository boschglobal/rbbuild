<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Traceability across repositories

A project can keep requirements, specifications, code, and tests in one
repository, or split them:

* A requirements repository contains the requirements and shared
  specifications.
* A code repository contains its detailed specifications, code, and tests. It
  depends on the package of the requirements repository.
* A release repository depends on the packages of all other repositories and
  checks the overall result.

The repositories exchange `trace.json` of the
[trace report](../../user-manual/traceability.md#trace-report) as a package
component. Tests that verify requirements directly, e.g., system tests, are
part of the release repository or of a repository of their own, which works
like a code repository.

The packages built from the main branch of a requirements repository contain
the approved requirements; development versions contain drafts. Whether an
approved requirement is implemented is the result of the release check, not a
status of the requirement.


## Trace data

* [SPEC-4213] `trace.json` shall contain all data that other repositories need:
  the version of its format (`json_version`), the retired identifiers of each
  document (`retired`), and for each item its text (`text`), the heading of its
  file (`heading`), and a checksum of its text (`checksum`). The checksum shall
  not depend on line breaks and link targets.
  ([REQ-0411](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4253] The version shall be increased by a change that earlier versions
  of rbbuild would misread. rbbuild shall read the trace data of all earlier
  versions, so that packages published with an earlier version of rbbuild
  remain usable. Trace data of a later version, or without version, shall be an
  error, because a check that misreads it could miss findings.
  ([REQ-0411](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4214] `trace.json` shall contain only the items of the own documents.
  For each item of a package that own items or tests reference, `external`
  shall contain the package, the checksum of the text at the time of the check,
  and the tests.
  ([REQ-0411](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4215] `results` in `trace.json` shall contain the result of each test
  that references an item: `passed`, `failed`, or `skipped`, from the last run
  of pytest. A marker that applies to several tests, e.g., of a class or with
  parameters, shall be `failed` if one of them failed, else `passed` if one of
  them passed. The result shall be `unknown` if the test did not run, or if its
  file was changed after the run.
  ([REQ-0412](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4216] The result of a test with a `trace:` comment shall be the result
  of the whole test run, since the comment does not name the test: of pytest
  for Python files, else of CTest.
  ([REQ-0412](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))


## Code repositories

* [SPEC-4217] `packages` in `[trace]` shall list dependencies whose documents
  are used in the trace check. They shall be read from the component `trace`
  that `rbbuild -I` installed. A package that is not installed, or a prefix
  that is used twice, shall be an error. A document of a package shall be named
  `<package>:<document>`, e.g., in `refines`.
  ([REQ-0411](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4218] References to items of packages shall be checked like references
  to own items ([SPEC-4203](4200-traceability.md)), but shall be written as
  identifiers without link. Tests shall be able to reference the items of any
  document of a package.
  ([REQ-0411](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4219] Without `consolidate`, the coverage and `complete` shall only
  consider the own documents, so that a code repository does not need to cover
  all requirements.
  ([REQ-0411](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))


## Release repositories

* [SPEC-4220] With `consolidate = true` in `[trace]`, `rbbuild -T` shall check
  the items of all packages and of the own documents together. A mandatory item
  shall be a finding if it is neither refined nor has a passed test, or if its
  document has `tested = true` and it has no passed test. A failed test shall
  be a finding, also if another test of the item passed.
  ([REQ-0412](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4221] With `consolidate = true`, a reference of a package shall be a
  finding if the item is unknown or retired in the installed packages, or if
  its text has another checksum than the one the package was checked with.
  ([REQ-0412](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4222] `accepted-gaps` in `[trace]` shall map identifiers to the reason
  why the release accepts that the item is not refined or has no passed test.
  The report shall list them with their reasons. An entry for an unknown item
  or without a gap shall be a finding, so that the list stays correct. Failed
  tests and outdated references cannot be accepted.
  ([REQ-0412](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4223] With `consolidate = true`, the report shall name the versions of
  the packages, and list the refining items and the tests of all packages with
  their results.
  ([REQ-0412](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
