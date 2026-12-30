<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Packaging with CMake

The packaging with `RBPackage()` is described in
[rbbuild.md](../../user-manual/rbbuild.md#rbpackage-create-installer-packages),
the integration into `CMakeLists.txt` in
[CMake projects](../35-cmake/3500-cmake.md).

* [SPEC-5005] Files that a CMake project installs without `COMPONENT` after
  `include(RBBuild)` shall form the component `default`. ([REQ-0502](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5007] `RBPackage()` shall create a file of each install component for
  each CPack generator of `RBPACKAGE_GENERATOR`, by default `TXZ`, named as
  in [SPEC-5001](5000-packaging.md). The suffix is `tar.xz` for `TXZ`,
  `tar.gz` for `TGZ`, `tar.bz2` for `TBZ2`, `tar.zst` for `TZST`, `tar.Z` for
  `TZ`, `7z` for all variants of `7Z`, and `ipk` for `DEB`. For `TAR`, `ZIP`,
  and `RPM`, it is the name in lower case. ([REQ-0501](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5008] `RBPACKAGE_COMPONENTS` shall restrict the packaging to the
  listed install components. ([REQ-0502](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5009] The files of `RBPACKAGE_CUSTOM_ARTIFACTS_<component>` shall be
  added to the component, whose name is converted to lower case, with their
  own names and suffixes. A file outside of the repository or without suffix
  shall fail rbbuild. ([REQ-0501](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5010] `rbbuild -p` shall fail if a file of a CMake component was not
  created. ([REQ-0501](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5011] RPM packages shall contain `RBPACKAGE_DESCRIPTION`, or
  `RBPACKAGE_DESCRIPTION_<component>` if set, as description, and
  `RBPACKAGE_REQUIRES` as requirements. ([REQ-0501](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5012] A CMake project that does not call `RBPackage()` shall create no
  components, also if it uses CPack itself. Its files can be packaged by
  `[packaging.<name>]` sections, without changing the project. If no build
  tool creates a component, `rbbuild -p` shall fail for such a project and
  name both ways to package it. ([REQ-0319](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
