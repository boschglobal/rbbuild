<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# CMake projects

The integration of rbbuild into `CMakeLists.txt` is described in
[rbbuild.md](../../user-manual/rbbuild.md#cmake-integration), the files that
are packaged in [Packaging with CMake](../50-packaging/5020-cmake.md).

* [SPEC-3501] `rbbuild -s` and `rbbuild -b` shall set up and build a project
  whose `CMakeLists.txt` contains no instructions of rbbuild.
  ([REQ-0319](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3502] CMake shall be called with the staging folder of the toolchain
  as `CMAKE_STAGING_PREFIX`, with the build type `RELEASE`, or `DEBUG` with
  `-d`, and with the `cmake-defines` of `[cmake]`. `CMAKE_MODULE_PATH` shall
  contain the CMake modules of rbbuild and the folder `cmake` of the staging
  folder. ([REQ-0320](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3503] `include(RBBuild)` shall provide the version
  ([SPEC-3205](../32-versions/3200-versions.md)), the toolchain ID as
  `RBB_TOOLCHAIN_ID`, and the function `RBPackage()`, which enables the
  packaging and is called at the end of `CMakeLists.txt`.
  ([REQ-0320](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3504] `include(RBBuild)` shall append the environment variables
  `RBB_EXTRA_C_FLAGS` and `RBB_EXTRA_CXX_FLAGS` to the compiler flags of C
  and C++. ([REQ-0320](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
