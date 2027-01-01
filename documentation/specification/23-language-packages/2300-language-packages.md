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
* [SPEC-2304] An entry `pkg:pypi/<name>[@<version>]` shall fetch a file of this
  package from a Python package index and install it into the staging folder
  like other files, not into the venv. Without version, it shall be the latest
  version that is neither withdrawn (yanked) nor a pre-release. The packages
  that it requires shall not be fetched.
  ([REQ-0216](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2305] The index shall be the default index of uv in the profile, else
  PyPI. `channel=<name>` shall select the package index of a channel; a channel
  of another type shall be an error. The index may answer in the JSON or the
  HTML format of the simple repository API.
  ([REQ-0216](../../requirements/02-dependencies/0200-dependencies.md),
  [REQ-0110](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-2306] The file shall be the wheel that fits best to the Python and the
  platform for which uv installs the packages of the toolchain, else the source
  distribution. `suffix=whl` and `suffix=tar.gz` shall allow only this type of
  file. If no file fits, it shall be an error that names the package.
  ([REQ-0216](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2307] The file shall be checked against the SHA-256 checksum of the
  index; a mismatch shall fail rbbuild.
  ([REQ-0216](../../requirements/02-dependencies/0200-dependencies.md),
  [REQ-0508](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-2308] If an entry passes the file on to the users of the package with
  `traverse=1` ([SPEC-2013](../20-declaration/2000-declaration.md)), they shall
  fetch it from the index of their own profile.
  ([REQ-0216](../../requirements/02-dependencies/0200-dependencies.md))
