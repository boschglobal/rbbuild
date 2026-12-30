<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Versions

The version scheme is described in
[rbbuild.toml](../../user-manual/rbbuild.toml.md#project) and
[rbbuild.md](../../user-manual/rbbuild.md#version-variables-available-in-cmakeliststxt).

* [SPEC-3201] The version of a package shall consist of four digits,
  `<major>.<minor>.<revision>.<build>`. Major and minor are set by the
  user and default to `0.0`. Revision and build are generated: the
  revision counts the days in UTC from 1 on 2018-04-16, and the build is
  `BUILD_NUMBER`, else `GITHUB_RUN_NUMBER`, else 0. ([REQ-0304](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3202] `version` of `[project]` shall override these defaults with
  one to four digits, e.g., `'1'`, `'1.2'`, `'1.2.3'`, or `'1.2.3.4'`. The
  digits it omits keep their defaults; the digits it gives are never
  overridden by generated values. ([REQ-0304](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3203] `RBB_PACKAGE_NAME` and `RBB_PACKAGE_VERSION` shall replace
  `name` and `version` of the configuration files. ([REQ-0304](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3204] The build tools and scripts shall get the package, its
  version, the toolchain, and the paths as variables `RBB_*`. ([REQ-0305](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3205] CMake shall provide the version as variables `VERSION_*` and
  as generated C sources with the functions
  `<package>_get_version_string()` and `<package>_get_version_info()`.
  ([REQ-0305](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3206] The keys of the former `version.properties`, i.e.,
  `version-major`, `version-minor`, `version-revision`, and `version-build`
  of `[project]`, and the section `[tool.rbbuild.version]`, shall be
  ignored with a warning. ([REQ-0304](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3207] `version` of `[project]` shall accept the suffix `.devN` of
  [PEP 440](https://peps.python.org/pep-0440/) after its digits, e.g.,
  `'1.2.dev1'`. The digits it omits keep their defaults, also if it has no
  digits, i.e., `'.dev1'`. The version of the package shall then have the suffix
  `.devN` and the abbreviated branch as local version, as in
  [SPEC-6004](../60-channels/6000-channels.md), e.g.,
  `1.2.3.4.dev1+rbbuild.1234`, for every channel. Other suffixes, e.g.,
  `'1.2rc1'`, shall be an error. ([REQ-0321](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3208] `--version` shall show the version of the rbbuild suite: in a
  source checkout, the version of its `pyproject.toml` by the rules of
  [SPEC-3201](3200-versions.md), [SPEC-3202](3200-versions.md), and
  [SPEC-3207](3200-versions.md); for an installed package, the complete
  version of the package, including `.devN` and the local version. ([REQ-0304](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md), [REQ-0321](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
