<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Resolution of dependencies

The rules are described in
[rbbuild.toml](../../user-manual/rbbuild.toml.md#dependency-resolution).

* [SPEC-2101] The entries of the repository and the dependencies in the
  manifests of their packages shall be resolved recursively to one version
  per package. ([REQ-0202](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2102] An entry of the repository shall win over a nested
  requirement, with a warning if they differ. An entry without version shall
  take the highest nested requirement. Different nested versions without an
  entry of the repository shall be an error. Entries of the repository for
  the same package shall be merged; with different versions, they shall be
  an error. ([REQ-0202](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2103] A `build_only` package and its dependencies shall be
  installed for the repository, but not for its consumers, unless a path
  without `build_only` leads to it. ([REQ-0203](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2104] With `traverse=0`, the dependencies of a package shall be
  neither installed nor passed on to consumers. ([REQ-0203](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2105] A package shall be resolved for the toolchain given by the
  flag `toolchain`, else for the toolchain of the repository, else for the
  default toolchain of the profile. The latest version that exists for this
  toolchain or without toolchain shall be selected. ([REQ-0205](../../requirements/02-dependencies/0200-dependencies.md), [REQ-0206](../../requirements/02-dependencies/0200-dependencies.md))
