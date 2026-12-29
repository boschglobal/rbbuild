<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Toolchains

Toolchains are defined in the profile, see
[rbbconf.md](../../user-manual/rbbconf.md) and
[CMake toolchain files](../../user-manual/rbbuild.md#cmake-toolchain-files).

* [SPEC-3101] `-t` shall select a toolchain by name or ID, else
  `RBB_TOOLCHAIN_ID`, else the default toolchain of the settings. A
  repository that needs no toolchain, e.g., without CMake, shall use
  `none-any` unless a toolchain is selected. ([REQ-0302](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3102] `rbbuild -l` shall list the toolchains of the target platform
  and mark the selected one. ([REQ-0302](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3103] CMake shall be set up with the CMake toolchain file of the
  selected toolchain. ([REQ-0302](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3104] The build files shall be kept in `obj/<toolchain>` and the
  installed dependencies in `staging/<toolchain>`. ([REQ-0303](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
