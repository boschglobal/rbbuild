<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Build, toolchains, and versions

* [REQ-0301] The rbbuild suite shall build repositories with CMake, with
  Python build backends, with custom build scripts, and into container
  images, also several of them in one repository, e.g., C code packed into a
  Python wheel.
* [REQ-0302] A repository shall be buildable for several target platforms
  with the same commands, by selecting a toolchain, e.g., the toolchain of a
  Yocto SDK or BSP. The available toolchains shall be listable.
* [REQ-0303] The build files of each toolchain shall be kept apart, so that
  builds for several toolchains of one repository coexist.
* [REQ-0304] Every package shall have a unique version that orders its
  builds. The user sets the major and minor numbers; the rest is set
  automatically, also in CI.
* [REQ-0321] A project shall be able to declare that its version is not
  released yet. All packages built from it shall then have development
  versions, which sort before the release, independent of the profile and
  the channel of the user.
* [REQ-0305] The code being built shall be able to use its own version,
  e.g., in generated header files.
* [REQ-0306] Programs that were built shall be executable with the
  environment of their dependencies, e.g., the paths of shared libraries.
* [REQ-0307] Python packages shall comply with the Python packaging
  standards, so that standard installers can install them.
* [REQ-0308] The build shall be usable from IDEs, e.g., Visual Studio on
  Windows and Visual Studio Code.
* [REQ-0309] The build shall support the common needs of development, e.g.,
  debug builds, parallel jobs, and the removal of build results.
* [REQ-0319] Repositories with a standard `CMakeLists.txt` shall be buildable
  without changes, e.g., the sources of a third-party library.
* [REQ-0320] A CMake project shall get access to the features of the rbbuild
  suite, e.g., the version, the dependencies, and the packaging, with a few
  instructions in its `CMakeLists.txt`.
* [REQ-0317] (experimental) The rbbuild suite shall build repositories with
  npm.
* [REQ-0322] Python repositories that use the build backend of rbbuild shall be
  buildable with the standard Python tools, e.g., pip and uv, without calling
  rbbuild.
* [REQ-0323] (planned) Python wheels with compiled code shall be buildable so that they
  run on common Linux distributions and can be published on PyPI.
