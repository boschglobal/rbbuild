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
* [SPEC-2008] The type of a PackageURL shall name the source of an entry:
  `pkg:rbbuild` a channel, `pkg:generic` with `download_url` a URL, and
  `pkg:pypi` a Python package index
  ([SPEC-2304](../23-language-packages/2300-language-packages.md)). Any other
  PackageURL shall be an error that names the entry, and the name shall not be
  looked up in a channel. Entries that are not fetched
  ([SPEC-2009](2000-declaration.md), [SPEC-2011](2000-declaration.md)) may have
  every type.
  ([REQ-0201](../../requirements/02-dependencies/0200-dependencies.md),
  [REQ-0216](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2009] With `package_install_action=update-metadata`, an entry with a
  PackageURL shall only correct the data of a package that a package manager
  installs, also if only another dependency needs the package. rbbuild shall
  not fetch the package, and the entry shall not change which version is
  installed.
  ([REQ-0208](../../requirements/02-dependencies/0200-dependencies.md),
  [REQ-0510](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-2010] The version of an entry with `update-metadata` shall be optional:
  without it, the entry applies to whichever version is installed. If the
  package is not installed, or not in the version of the entry, `rbbuild -p`
  shall fail with an error that names the entry, so that outdated corrections
  are noticed. With `--ignore-errors`, the entry shall be ignored.
  ([REQ-0510](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-2011] With `package_install_action=metadata-only`, an entry with a
  PackageURL shall declare software that rbbuild does not install. Neither the
  repository nor the users of its package shall fetch it. If the entry has no
  exact version, or if a package manager installed the package, `rbbuild -p`
  shall fail with an error that names the entry. With `--ignore-errors`, the
  entry shall be ignored.
  ([REQ-0511](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-2012] An entry with an invalid CPE, or with a license that is not a
  valid SPDX expression, shall fail `rbbuild -p` with an error that names the
  entry. With `--ignore-errors`, only the invalid attribute shall be ignored.
  ([REQ-0510](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md),
  [REQ-0512](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-2013] Only packages of rbbuild shall be passed on to the users of a
  package by default. Any other entry that is fetched, i.e., a URL or a
  PackageURL of another type than `rbbuild`, shall have `traverse=0` by default,
  which implies `build_only`: the repository gets the file, but the users of its
  package do not. With `traverse=1`, they shall get it, too. The manifest and the
  SBOM shall list it in both cases.
  ([REQ-0203](../../requirements/02-dependencies/0200-dependencies.md),
  [REQ-0216](../../requirements/02-dependencies/0200-dependencies.md))
