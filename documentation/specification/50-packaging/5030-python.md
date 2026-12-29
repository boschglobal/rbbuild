<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Packaging with Python

The sections of type `python` are described in
[rbbuild.toml](../../user-manual/rbbuild.toml.md#packagingpkgname), the
contents and tags of wheels and source distributions in
[Python packages](../33-python/3300-python.md).

* [SPEC-5013] Each `[packaging.<name>]` section of type `python` shall create
  two components: `<name>` with the wheel and `<name>_sdist` with the source
  distribution. With several of these sections, `_<name>` shall be appended to
  the name of the Python package. ([REQ-0501](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5014] A project with another build backend than that of rbbuild in
  `pyproject.toml` shall create the components `wheel` and `sdist`.
  ([REQ-0501](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
