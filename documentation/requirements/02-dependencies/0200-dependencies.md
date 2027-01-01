<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Dependencies

* [REQ-0201] A repository shall declare its dependencies on packages from
  channels or from plain URLs, with exact versions or version ranges.
* [REQ-0202] The dependencies, including the dependencies of dependencies,
  shall be resolved to exactly one version per package. The declarations of
  the repository shall decide over the requirements of its dependencies, and
  conflicts shall be reported.
* [REQ-0203] A dependency shall be markable as needed only for the build, so
  that it is not passed on to the consumers of the package. Its own
  dependencies shall be excludable.
* [REQ-0204] A repository shall be able to select parts of a dependency,
  e.g., single components or file types.
* [REQ-0205] Dependencies shall be installed into the repository, apart for
  each toolchain.
* [REQ-0206] Dependencies shall be restrictable to a platform or a
  toolchain.
* [REQ-0207] Downloaded packages shall be cached and reused by all
  repositories of the user.
* [REQ-0208] Dependencies managed by the package manager of a language,
  e.g., Python, shall be installed with that package manager. They shall be
  listed in the manifest, but not fetched from channels.
* [REQ-0209] A Python repository shall be set up in an isolated environment
  with all its dependencies, as with the standard tools of Python.
* [REQ-0210] Development packages built from a ticket branch shall be
  selectable as dependencies.
* [REQ-0211] The version of a dependency shall be able to follow the version
  of the repository, e.g., for packages that are released together.
* [REQ-0212] The rbbuild suite shall query channels: it lists the packages
  and the versions of a package, and shows the details of a version and its
  dependency tree.
* [REQ-0213] Two versions of a package shall be comparable: the dependencies
  that were added, removed, or changed, recursively. The manifest names the
  git repository and the commit of the sources, so the comparison shall also
  list the commits in between and their tickets.
* [REQ-0214] A reverse search shall find the packages whose versions contain
  a given package as a dependency.
* [REQ-0215] (experimental) Dependencies managed by npm shall be installed
  with npm.
* [REQ-0216] The files of a Python package on a package index, e.g., PyPI,
  shall be declarable as a dependency, e.g., to include them in a product.
