<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Packaging

Packaging is described in
[rbbuild.toml](../../user-manual/rbbuild.toml.md#packagingpkgname), the
packaging of CMake projects in [rbbuild.md](../../user-manual/rbbuild.md).

* [SPEC-5001] `rbbuild -p` shall create the components of the package in the
  build folder: a single file keeps its name, an archive is named
  `<package>-<version>[-<toolchain>]-<component>.<suffix>`. ([REQ-0501](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5002] Each `[packaging.<name>]` section shall create the component
  `<name>`: `plain` of a single file, `archive` of all matched files, and
  `auto` as `plain` for a single file, else as `archive`. `files` selects the
  files, with `strip` and `dest` for the paths in the archive, and the
  variables `$OBJ`, `$STAGING`, and `$DOCUMENTATION`; `exclude` removes
  files; `suffix` selects the archive format. An invalid section shall fail
  rbbuild. ([REQ-0501](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5003] Each `[packaging]` section and each CMake install `COMPONENT`
  shall be a component of its own, so that consumers can select components
  ([SPEC-2004](../20-declaration/2000-declaration.md)). ([REQ-0502](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5004] The components of all build tools of a repository shall form
  one package. ([REQ-0501](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5005] Files that a CMake project installs without `COMPONENT` after
  `include(RBBuild)` shall form the component `default`. Other than in
  [SPEC-5001](5000-packaging.md), its archive shall be named without the
  component: `<package>-<version>[-<toolchain>].<suffix>`. ([REQ-0502](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
