<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Queries

pkq is described in [pkq](../../user-manual/pkq.md).

* [SPEC-2401] `pkq -l` shall list the packages of a channel, `pkq <entry>
  -l` the versions of a package, newest first and at most
  `--max-query-items`, and `pkq <pkg>-<version> -l` the channel, URL, git
  repository, commit, and toolchains of a version. ([REQ-0212](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2402] `pkq <entry> --tree` shall show the resolved dependency tree
  with flags such as `build_only`. ([REQ-0212](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2403] `pkq <pkg>-<version>..<version>` shall compare two versions
  recursively and list dependencies that were added, removed, changed, or
  moved, filtered by `--filter-changes`. ([REQ-0213](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2404] `--diff-mode commits` shall list the commits between the two
  commits of the manifests, with their tickets, from the git service of the
  profile for the repository, e.g., Bitbucket or GitHub. ([REQ-0213](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2405] `pkq -r <entry> [<pkg> ...]` shall list the versions of the
  given packages, or of all packages of the channel, that contain the
  package as a dependency. ([REQ-0214](../../requirements/02-dependencies/0200-dependencies.md))
