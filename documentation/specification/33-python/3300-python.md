<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Python packages

Python packages are described in
[rbbuild.toml](../../user-manual/rbbuild.toml.md#packagingpkgname).

* [SPEC-3301] Python packages shall be built as a source distribution and a
  wheel with the metadata of the
  [packaging specifications](https://packaging.python.org/en/latest/specifications/):
  with the build backend of `pyproject.toml`, or from a
  `[packaging.<name>]` section of type `python`. ([REQ-0307](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3302] A wheel shall be tagged `py3-none-any` unless it contains
  compiled code: a library shall get the platform tag, an extension module
  also the tag of the Python version. ([REQ-0307](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3303] The `shared-data` of a wheel shall be stored in its `.data`
  folder, so that installers install it into the prefix of the
  environment. ([REQ-0307](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3304] The build backend `rbbuild.buildsystem.build` shall build the
  source distribution and the wheel of a `pyproject.toml` when a standard build
  frontend calls it, e.g., `uv build` or `pip install`. It shall need neither a
  profile nor the extras of rbbuild.
  ([REQ-0322](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3305] When a build frontend calls the build backend, the version shall
  be that of `PKG-INFO` in an unpacked source distribution, else `version` of
  `[project]` without generated digits.
  ([REQ-0322](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3306] When a build frontend calls the build backend for a project with
  several `[packaging.<name>]` sections of type `python`, the configuration
  setting `component` shall select one, e.g., `uv build -C component=<name>`.
  Without it, the build shall fail and name the sections.
  ([REQ-0322](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3307] When a build frontend calls the build backend for a section with
  `platform-specific = true`, the build shall fail and name `rbbuild -sbp`,
  because the compiled code comes from other build tools.
  ([REQ-0322](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3308] A project with another build backend shall be built in an
  isolated environment, into which uv installs the packages of `requires` of
  `[build-system]`. They need not be installed in the environment of the
  repository.
  ([REQ-0301](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md),
  [REQ-0307](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3309] (planned) For a toolchain with a `manylinux` tag, `rbbuild -p` shall repair
  and tag the wheel with `auditwheel`, and fail if the wheel does not comply.
  ([REQ-0323](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
