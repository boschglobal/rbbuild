<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Dependencies of language package managers

Python projects are described in
[deps.json](../../user-manual/deps.json.md#staging-folder-and-python).

* [SPEC-2301] For a `pyproject.toml`, `rbbuild -FI` shall create
  `staging/<toolchain>/.venv` with uv and install the dependencies, all
  dependency groups, and the project in edit mode, but no extras. They shall
  not be fetched from channels. ([REQ-0208](../../requirements/02-dependencies/0200-dependencies.md), [REQ-0209](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2302] The manifest shall list the dependencies and the group
  `build-only` with the packages they need, but not other groups or the
  project itself. ([REQ-0208](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2303] (experimental) For a `package.json`, `rbbuild -FI` shall
  install the dependencies with `npm install`. ([REQ-0215](../../requirements/02-dependencies/0200-dependencies.md))
