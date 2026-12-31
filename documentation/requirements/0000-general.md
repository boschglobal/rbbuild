<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Requirements

This document lists the requirements of the rbbuild suite: what it shall
do and why. The specification refines them; the README and the user manual
describe how to use the tools.


## Terms

* Repository: a version-controlled source tree, e.g., a git repository,
  that the rbbuild suite builds with one configuration. A repository can
  produce several packages.
* Package: a versioned set of files that a repository produces, e.g., wheels,
  archives, or container images, together with its manifest and SBOM.
* Component: a file of a package, e.g., the archive with the runtime files
  or the one with the development files.
* Manifest: a file of each package that names its version, its components,
  its sources, the tools of the build, and its dependencies.
* SBOM: the software bill of materials of a package, in a standard format.
* Dependency: a package that a repository or another package requires.
  The consumers of a package are the repositories and packages that require
  it.
* Channel: a named location where packages are stored or installed, e.g., a
  folder of a package repository server or a host.
* Toolchain: the compilers and settings for building for a target platform.
* Profile: the settings of an organization or a group of repositories.


## General

* [REQ-0001] The rbbuild suite shall cover the life cycle of software
  products: dependencies, build, tests, static analysis, documents,
  packaging, and deployment, with the same commands for every supported
  language and build system.
* [REQ-0002] The same commands shall work on a developer's machine and in
  CI, and CI shall need no arguments beyond the configuration in the
  repository. The primary CI system is Jenkins; other CI systems, e.g.,
  GitHub Actions, shall be possible.
* [REQ-0003] The configuration of the build shall be stored in the
  repository.
* [REQ-0004] Settings of an organization, e.g., servers, channels, and
  toolchains, shall come from installable profiles, so that the rbbuild
  suite contains no settings of a particular organization.
* [REQ-0005] Credentials shall only come from the configuration of the user
  or from the environment of the process, e.g., the secrets of a CI job,
  never from the files of the repository or from profiles.
* [REQ-0006] Every package shall be traceable to its sources: its version
  with a build number, the commit it was built from, and the versions of all
  its dependencies.
* [REQ-0007] The rbbuild suite shall run on Ubuntu Linux 24.04 or newer and
  on Windows 11 or newer.
* [REQ-0008] The rbbuild suite shall require Python 3.14 or newer and shall
  be installable with standard Python package installers, e.g., pip and uv.
* [REQ-0009] The rbbuild suite shall be able to work without a network
  connection, using the packages it downloaded before.
* [REQ-0010] Third-party components of the rbbuild suite shall be under open
  source licenses. Their obligations shall not conflict with the MIT license
  of the rbbuild suite.
* [REQ-0011] (experimental) A graphical user interface shall browse packages
  and edit the dependencies, the SBOM metadata, and the configuration of a
  repository.
* [REQ-0012] The command line tools shall support shell completion in bash.
* [REQ-0013] (experimental) The rbbuild suite shall run on macOS.
* [REQ-0014] (planned) The command line tools shall support shell completion
  in PowerShell.
* [REQ-0015] The rbbuild suite shall be installable without the programs that
  only some repositories need, e.g., CMake, Sphinx, or uv.
