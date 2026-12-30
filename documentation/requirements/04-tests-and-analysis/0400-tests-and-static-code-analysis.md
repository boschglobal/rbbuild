<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Tests and static code analysis

* [REQ-0401] The rbbuild suite shall run the tests of a repository with the
  test tools of its languages, e.g., CTest for CMake and pytest for Python,
  and fail if a test fails.
* [REQ-0402] Test results and coverage shall be written in standard formats
  that CI and quality tools can read, e.g., JUnit XML and Cobertura XML.
* [REQ-0404] The rbbuild suite shall run static code analysis and fail on
  findings. A profile shall be able to set common rules, which a repository
  can extend or override.
* [REQ-0405] The rbbuild suite shall be able to check that every file of a
  repository has copyright and license information.
* [REQ-0406] The traceability of requirements, specification, and tests
  shall be checked with the tests, and a report shall be available for the
  documents.
* [REQ-0407] (planned) The static code analysis shall also cover C and C++
  code ([#7](https://github.com/boschglobal/rbbuild/issues/7)).
* [REQ-0408] (planned) The results of the static code analysis, the tests,
  and the coverage shall be sent to SonarQube ([#7](https://github.com/boschglobal/rbbuild/issues/7)).
