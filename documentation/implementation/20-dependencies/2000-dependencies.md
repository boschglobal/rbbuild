<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Dependencies

## Sections of dependencies

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-2005](../../specification/20-declaration/2000-declaration.md), [SPEC-2201](../../specification/22-installation/2200-installation.md)
* Why: `[[dependencies]]` and `deps.json` describe the same sections and
  shall behave alike.
* How:
  * The keys of each section of `[[dependencies]]` are normalized like those
    of `[dependencies]`, so `restrict-platform` and `build-only` work in
    both.
  * A leading `/` of a namespace is dropped, as for the namespaces of
    `deps.json`.
  * A pattern of `restrict-toolchain` matches the toolchain with or without
    its platform, because the user manual writes them without platform,
    e.g., `yocto-armhf-4.?`.


## Resolution algorithm

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-2101](../../specification/21-resolution/2100-resolution.md), [SPEC-2102](../../specification/21-resolution/2100-resolution.md), [SPEC-2103](../../specification/21-resolution/2100-resolution.md), [SPEC-2104](../../specification/21-resolution/2100-resolution.md)
* Why: packages built together depend on each other in fixed versions, so
  pinning one package decides the versions of others. For example, if
  `nng_cxx-1.1.1334.72` depends on `nng-1.1.1334.34`, pinning that `nng`
  resolves `nng_cxx` to this older version, and the other way round.
* How: a depth-first walk collects the tree into a flat list of packages,
  identified by `[<installdir>/]<name>[@<toolchain>]` without version, so
  that each package has one version:
  1. Pinned entries are searched and registered first. They are top-level
     packages, which nested requirements cannot replace.
  2. The tree of each pinned entry is collected. A nested package of
     another version than a top-level package is dropped with its subtree,
     with a warning. A package collected on a runtime path replaces one
     collected on a build-only path (`build_only` or `traverse=0` on the
     path), so that the result does not depend on the order of the entries.
     Two runtime paths with different versions are a conflict; build-only
     paths never are, and the first package is kept.
  3. Entries without version follow, see "Order of unpinned entries": a
     requested version is adopted, else the versions are tried from the
     newest to the oldest until one does not conflict.
  4. Packages reached only on build-only paths are returned with all
     components marked build-only. Packages with `traverse=0` are returned
     without their dependencies, so that the manifest of the package being
     built does not pass the cut subtree on; `traverse` is therefore not
     stored in the manifest. `build_only` is stored per component, because
     a package may have build-only and runtime components.


## Variables in entries

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-2007](../../specification/20-declaration/2000-declaration.md)
* Why: the user manual described `$PACKAGE_*` variables, but their
  implementation had been commented out, so such entries could not be
  resolved.
* How: the entries of the repository are expanded before they are parsed,
  with the values of the package metadata. The metadata is only read if an
  entry contains a variable, because computing the version may need git.


## Order of unpinned entries

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-2102](../../specification/21-resolution/2100-resolution.md)
* Why: entries without version were resolved one after the other, so an
  entry resolved early took a version that a later one could not accept,
  e.g., `a, b, c` failed while `c, a, b` worked.
* How: before the second pass, the latest version of each undecided entry
  without version is searched, and the versions that its subtree requests
  of other such entries are recorded. An entry requested this way adopts
  the highest requested version in the second pass, as one requested by a
  pinned entry. The search goes on in the third pass, so no channel is
  searched twice.


## Staging folders

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-2201](../../specification/22-installation/2200-installation.md), [SPEC-2203](../../specification/22-installation/2200-installation.md)
* Why: all toolchains of a repository share `staging/staging-indexdb.json`,
  and a package of a channel decides where its files go.
* How:
  * A package without toolchain is recorded with the toolchain of the
    staging folder, e.g., `site@linux-native`, so that it is installed once
    per toolchain and removed with its staging folder. Packages with a
    toolchain keep their key, so existing staging folders stay valid.
  * The keys are `[<installdir>/]<pkg>[@<toolchain>]`, without version, so
    that an update finds the version it replaces. A key is unique, as a
    folder has one version of a package per toolchain.
  * The folder is read back from the key, and `package_install_action=copy`
    is recorded as `install_action`. Without them, an update would leave
    the replaced files in `installdir`, and a package would count as
    installed after its staging folder was removed.
  * An `installdir` that leaves the staging folder, e.g., `../x` or an
    absolute path, is an error.


## Keys of dependencies in the manifest

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-2101](../../specification/21-resolution/2100-resolution.md), [SPEC-2302](../../specification/23-language-packages/2300-language-packages.md)
* Why: `rbbuild -FIp` recorded each dependency twice, once while installing
  and once while packaging, with different keys.
* How: each build tool uses one key for all steps: the package and its
  version, with the namespace and the toolchain if any, for packages of
  channels, e.g., `lib-1.0@linux-native` or `my-lib@1.0@linux-native`, and
  the PackageURL for Python packages. Dependencies of dependencies have no
  version in their key. The keys are only unique identifiers: rbbuild reads
  nothing but the namespace from them, and the name, the version, and the
  toolchain from the `package` section of the entry.


## Suffixes of plain components

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-2004](../../specification/20-declaration/2000-declaration.md)
* Why: `suffix=tar.gz` shall select a component `data.tar.gz`, as for the
  components that rbbuild archives itself.
* How: the suffix of a plain component is the longest known archive suffix
  of its file name, e.g., `tar.gz`, else its last extension. Installing
  accepts both, so packages published before keep working.


## Reverse search

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-2405](../../specification/24-queries/2400-queries.md)
* Why: the search compared only versions, so packages of the same version
  were listed, and a package contained itself.
* How: a dependency matches by name and version; the package itself is
  skipped.


## Documentation of dependencies

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-2102](../../specification/21-resolution/2100-resolution.md), [SPEC-2204](../../specification/22-installation/2200-installation.md)
* Why: the user manual and the code differed.
* How: the user manual follows the code: entries of the same package are
  merged unless their versions differ, and the download cache holds the
  files of all services, including local file services.


## Files from a Python package index

* Tickets: [#41](https://github.com/boschglobal/rbbuild/issues/41)
* Specification: [SPEC-2008](../../specification/20-declaration/2000-declaration.md), [SPEC-2304](../../specification/23-language-packages/2300-language-packages.md) to
  [SPEC-2308](../../specification/23-language-packages/2300-language-packages.md)
* Why: the type of a PackageURL was ignored, so `pkg:pypi/b` fetched any package
  `b` of the channel. It would have been named `pkg:pypi/b` in the SBOM, and
  tools would have searched vulnerabilities of other software.
* How:
  * rbbuild reads the index itself, because uv has no command that only
    downloads files.
  * The wheels that fit are found with the tags that the Python of the toolchain
    reports, like in uv. It runs with the path of `packaging`, as it may have no
    packages.
  * The built-in channel `python-index` stands for the index of the profile.
    Manifests name it, so that the users of a package use their own index.
  * In a manifest, the channel tells the packages that rbbuild fetched from those
    that uv installed: both have a PackageURL `pkg:pypi`.
  * The list of files of a version is cached like a manifest, so a pinned
    version needs no connection later.
  * Files on another host than the index do not get its credentials.


## Files of other sources are not passed on

* Tickets: [#41](https://github.com/boschglobal/rbbuild/issues/41)
* Specification: [SPEC-2013](../../specification/20-declaration/2000-declaration.md)
* Why: a file from a URL or a package index is usually an input of the
  repository, e.g., to package it again. Its users got it nevertheless, and
  `traverse=0` and `build_only` had no effect on such entries.
* How: the parser sets `traverse=0`, unless the entry or its section sets it.
  The rule names `rbbuild` instead of the other types, so that it also holds
  for types that are supported later. The flags are stored in the manifest, so
  packages that are already published behave as before.
