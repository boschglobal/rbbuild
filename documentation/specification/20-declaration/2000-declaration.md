<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Declaration of dependencies

The entries and their flags are described in
[rbbuild.toml](../../user-manual/rbbuild.toml.md#dependencies-and-dependencies).

* [SPEC-2001] An entry shall name a package as
  `[<channel>:]<pkg>[-<version>|@<version>|@] [<flag> ...]`, as a PackageURL,
  or as a URL. The version shall be exact or a PEP 508 constraint; without a
  version, the latest version shall be selected. ([REQ-0201](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2002] A package without channel shall be searched in the selected
  channel and the repositories it redirects to. ([REQ-0201](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2003] A URL shall be downloaded as a package, with name, version,
  and suffix taken from the file name unless given as flags. ([REQ-0201](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2004] `components` and `suffix` shall select the components and
  file types of a package; without them, all components shall be selected.
  ([REQ-0204](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2005] `restrict-platform` and `restrict-toolchain` of a section
  of `[[dependencies]]` and the keys `deps.<platform>` and
  `deps.<toolchain>` of `deps.json` shall restrict their entries to a
  platform or to toolchains matching a wildcard pattern. ([REQ-0206](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2006] `localversion=<local>` shall select only versions with this
  local segment, e.g., the development packages of a ticket branch.
  ([REQ-0210](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2007] `$PACKAGE_VERSION`, `$PACKAGE_NAME`, `$PACKAGE_MAJOR`,
  `$PACKAGE_MINOR`, `$PACKAGE_REVISION`, and `$PACKAGE_BUILD` in an
  entry shall be replaced by the values of the repository. ([REQ-0211](../../requirements/02-dependencies/0200-dependencies.md))
