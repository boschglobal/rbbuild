<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Static code analysis

The static code analysis is described in
[rbbuild.md](../../user-manual/rbbuild.md#static-code-analysis).

* [SPEC-4101] `rbbuild --sca` shall run the tools of `sca-tools`, by
  default ruff, and fail on findings. Without a tool, it shall warn.
  ([REQ-0404](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4102] ruff shall check repositories with a `pyproject.toml` or a
  ruff configuration, with the `ruff.toml` of the profile as common rules,
  which the settings of the repository extend or override ([SPEC-1004](../10-repository/1000-repository.md)). With
  the rules of the profile, the target version shall be derived from
  `requires-python`. ([REQ-0404](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4103] With `reuse` in `sca-tools`, `rbbuild --sca` shall check that
  every file has copyright and license information according to the
  [REUSE specification](https://reuse.software/spec/), and fail on findings
  or if reuse is not installed. ([REQ-0405](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4104] (planned) The static code analysis shall also check C and C++
  code. ([REQ-0407](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
* [SPEC-4105] (planned) The results of the static code analysis, the tests,
  and the coverage shall be sent to SonarQube. ([REQ-0408](../../requirements/04-tests-and-analysis/0400-tests-and-static-code-analysis.md))
