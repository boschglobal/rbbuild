<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Open issues

Known problems and open questions that are not resolved yet and have no GitHub
issue. A resolved entry is removed here. If it needed a decision, the decision
is recorded in [implementation](implementation/0000-implementation.md) with the
identifier of the entry. Numbers are never reused.

Next number: OI-011


## OI-001: `--ignore-errors` of pkq and rbbconf has no effect

* `pkq` and `rbbconf` accept the option, but never read it. The
  [user manual](user-manual/pkq.md) recommends it for `pkq --tree`.
* To be decided: implement it, or remove the option and the text.


## OI-002: The manifest does not list npm packages

* Affects: [REQ-0215](requirements/02-dependencies/0200-dependencies.md),
  [REQ-0510](requirements/05-packaging/0500-packaging-manifest-and-sbom.md)
* npm packages are installed, but missing in the manifest and the SBOM.
  Therefore, `update-metadata` cannot correct them.


## OI-003: Packages of rbbuild have no PackageURL

* Affects: [SPEC-5203](specification/52-sbom/5200-sbom.md),
  [SPEC-5301](specification/53-oss/5300-oss.md)
* The manifest contains no `pkg:rbbuild/...` for packages from channels, but
  other code expects it:
  * `rbfoss -D` reads the type of the PackageURL to find packages of rbbuild.
  * The SBOM does not mark the dependencies of such a package as complete.
* The existing tests use manifests with a PackageURL, so they do not notice it.


## OI-004: Merging entries of the same package loses data

* Affects: [SPEC-2102](specification/21-resolution/2100-resolution.md)
* With `b components=x` and `b components=y`, only the component `x` is
  installed. `cpe` and `copyright` of the second entry are lost as well.


## OI-005: The dependency editor loses the PackageURL of fetched packages

* An entry such as `pkg:pypi/b@1.0 package_install_action=copy` is written back
  as `b-1.0 package_install_action=copy`.


## OI-006: SBOMs inside of Python packages are not read

* Wheels may contain SBOMs of embedded software, e.g., Rust libraries, in
  `*.dist-info/sboms` ([PEP 770](https://peps.python.org/pep-0770/)). Their
  components are missing in the SBOM of rbbuild.


## OI-007: Fetching a package with its dependencies

* `package_install_action=copy` only applies to the entry itself: its
  dependencies are extracted. An entry `pkg:pypi/...` does not fetch the packages
  that the file requires. Both are needed, e.g., to ship OSS packages with a
  product.
* Postponed, as it is not needed now.


## OI-009: Unpacking of Python files

* Affects: [SPEC-2304](specification/23-language-packages/2300-language-packages.md)
* A source distribution from PyPI is extracted by default, e.g., to inspect,
  change, or copy its content, and kept with `package_install_action=copy`. A
  wheel is always copied, and cannot be extracted.
* To be decided: whether the default should be the same for both, and whether an
  explicit action, e.g., `extract`, is added.


## OI-010: Empty folders stay in the staging folder

* Affects: [SPEC-2203](specification/22-installation/2200-installation.md)
* If another version of an archive is installed, the files of the old version
  are removed, but its folders stay: `StagingFolder._uninstall_archive` compares
  a list with `0`, which is never true.
