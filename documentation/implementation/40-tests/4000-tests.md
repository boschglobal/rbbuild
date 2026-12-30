<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Tests and static code analysis

## Results of CTest

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-4003](../../specification/40-tests/4000-tests.md)
* Why: CI and quality tools read JUnit XML, which pytest wrote, but CTest
  only wrote its XML for CDash.
* How: CTest is called with `--output-junit`, which needs CMake 3.21, and
  writes `obj/<toolchain>/Testing/ctest/Test.xml` next to the results of
  pytest. The XML for CDash is kept, because existing CI jobs may read it.


## Disabled tests

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-4004](../../specification/40-tests/4000-tests.md)
* Why: `RBB_DISABLE_TEST` lets a CI keep building a component with broken
  tests for a while. It only skipped pytest, so CTest still failed the
  build.
* How: the action `-T` checks the variable once and skips all test tools,
  including future ones and the trace check, with a warning, so that the
  skipped tests stay visible in the log.


## Documentation of tests

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-4001](../../specification/40-tests/4000-tests.md), [SPEC-4003](../../specification/40-tests/4000-tests.md)
* Why: the user manual and the code differed.
* How: the user manual follows the code: `rbbuild -T pytest` or
  `rbbuild -T ctest` never selected a test tool, so the manual no longer
  describes it; the test tools are selected with `test-tools` only. The
  manual names the files of the results.


## SonarQube

* Tickets: [#7](https://github.com/boschglobal/rbbuild/issues/7), [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: none; [REQ-0408](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md) is planned
* Why: the SonarQube scan of former versions, with the build wrapper and
  the scanner as bundled packages, had been commented out and no longer
  worked.
* How: its code, the package `rbbuild.bundled`, and the `[profile.sonar]`
  section of the test profile are removed. An implementation of REQ-0408
  starts anew, e.g., as a test or analysis tool that sends the results of
  `rbbuild -T` and `rbbuild --sca`. `RBPACKAGE_SOURCE_DIRS` stays for
  Doxygen.
