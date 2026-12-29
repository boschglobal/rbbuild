<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Packaging

These rules hold for the components of all build tools:
[`[packaging]` sections](5010-rbbuild.md), [CMake](5020-cmake.md),
[Python](5030-python.md), and container images
([SPEC-3003](../30-build/3000-build.md)).

* [SPEC-5001] `rbbuild -p` shall create the components of the package in the
  build folder: a single file keeps its name, an archive is named
  `<package>-<version>[-<toolchain>]-<component>.<suffix>`. ([REQ-0501](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5003] Each `[packaging]` section and each CMake install `COMPONENT`
  shall be a component of its own, so that consumers can select components
  ([SPEC-2004](../20-declaration/2000-declaration.md)). ([REQ-0502](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5004] The components of all build tools of a repository shall form
  one package. ([REQ-0501](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5006] `rbbuild -p` shall fail if several build tools create a
  component of the same name and suffix, e.g., `[packaging.dev]` and the
  CMake install component `dev`, and name the component. ([REQ-0502](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
