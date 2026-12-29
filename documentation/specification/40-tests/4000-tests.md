<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Tests

Tests are described in
[rbbuild.md](../../user-manual/rbbuild.md#rbbuild-test-framework), the test
tools in [rbbuild.toml](../../user-manual/rbbuild.toml.md#rbbuild).

* [SPEC-4001] `rbbuild -T` shall run the tools of `test-tools`, by default
  CTest with CMake and pytest with the Python build backend. A failing test
  shall fail rbbuild; a repository without tests shall not. ([REQ-0401](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4002] pytest shall run the tests of the source folder without the
  build and staging folders, with the selected toolchain in
  `RBB_TOOLCHAIN_ID`. ([REQ-0401](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4003] CTest and pytest shall write the results as JUnit XML to
  `obj/<toolchain>/Testing/ctest` and `obj/<toolchain>/Testing/pytest`,
  and pytest the coverage of the source folder as Cobertura XML. ([REQ-0402](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4004] If `RBB_DISABLE_TEST` is set, `rbbuild -T` shall skip all
  test tools with a warning. ([REQ-0401](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4005] (planned) The coverage of C and C++ code shall be written as
  Cobertura XML. ([REQ-0402](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
