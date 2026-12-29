<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Build

The actions and options are described in
[rbbuild.md](../../user-manual/rbbuild.md#actions), the build tools in
[rbbuild.toml](../../user-manual/rbbuild.toml.md#rbbuild).

* [SPEC-3001] `rbbuild -s` and `rbbuild -b` shall set up and build the
  repository with the build tools of `build-tools`, by default with custom
  build scripts, CMake if there is a `CMakeLists.txt`, and the Python build
  backend if there is a `pyproject.toml` with `[build-system]`. ([REQ-0301](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3002] The build tools shall run in the order of `build-tools`, so
  that a later tool can pack the results of an earlier one, e.g., C code
  built by CMake into a wheel or a wheel into a container image. ([REQ-0301](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3003] `rbbuild -p` shall build a container image for every
  `[docker.<name>]` section. ([REQ-0301](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3004] A custom build script `rbbuild-build.*`, or each script of
  `build-scripts`, shall be called in the source folder with `-j <jobs>` and
  the targets of the command line. A failing script shall fail the build.
  ([REQ-0301](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3005] `rbbuild -x <program> [-- <arguments>]` shall run a program of
  the build folder with the build and staging folders added to `PATH` and to
  the library path. A failing program shall fail rbbuild. ([REQ-0306](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3006] With a Visual Studio toolchain, `rbbuild -s` shall generate a
  Visual Studio solution in the build folder, with the architecture x64 for
  toolchains ending with `-x64`, else Win32. The tasks of Visual Studio Code
  are created by `rbbuild -g` ([SPEC-1301](../13-scaffolding/1300-scaffolding.md)). ([REQ-0308](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3007] (experimental) `rbbuild -b` shall build a repository with a
  `package.json` with npm. ([REQ-0317](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
* [SPEC-3008] `-d` shall select a debug build and `-j` the number of
  parallel jobs. `rbbuild -c` shall remove the build folder, with `-t` only
  that of the toolchain, and with `-f` also the staging folder. ([REQ-0309](../../requirements/03-build-and-documents/0300-build-toolchains-and-versions.md))
