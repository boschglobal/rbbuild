<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Packaging, manifest, SBOM, and OSS clearing

## License and copyright of the package

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-5103](../../specification/51-manifest/5100-manifest.md), [SPEC-5202](../../specification/52-sbom/5200-sbom.md)
* Why: only Python packages named their own license and copyright, taken
  from the wheel metadata, so the manifest and the SBOM of other packages
  did not name them.
* How: the project metadata derives both from `[project]` for all build
  tools: `license` as SPDX expression, or as license name for a table with
  `text`; the copyright from `authors` and `maintainers`.


## Attributes of dependency entries

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-5103](../../specification/51-manifest/5100-manifest.md), [SPEC-5105](../../specification/51-manifest/5100-manifest.md), [SPEC-5106](../../specification/51-manifest/5100-manifest.md)
* Why: the SBOM attributes of an entry, e.g., the licenses of a dependency
  without a manifest of its own, were parsed but lost when the repository
  returned the package of the entry.
* How: the repository manager applies the attributes that an entry sets to
  the package found. They override the manifest of the dependency, because
  the consumer knows best how it uses a dependency. The component type
  defaults to `application` without being set, so that an entry can tell
  whether it overrides it. Nested dependencies need no handling of their
  own: they are read from the manifest of their parent, which already
  contains the attributes.


## Integration of dependencies in the SBOM

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-5203](../../specification/52-sbom/5200-sbom.md), [SPEC-5204](../../specification/52-sbom/5200-sbom.md), [SPEC-5205](../../specification/52-sbom/5200-sbom.md)
* Why: the SBOM listed the dependencies, but not how each one is used, nor
  the sources and the origin of a package. The CycloneDX component type and
  scope do not describe the linkage.
* How: the mapping uses standard CycloneDX structures wherever they exist:
  a dependency linked statically or embedded as source is an assembly, i.e.,
  nested in the `components` of its first parent other than the package
  itself; all edges are in `dependencies`; `compositions` marks the
  dependencies of the package and of rbbuild packages as complete, because
  their manifests list all dependencies; the git repository and the CI job
  are external references `vcs` and `build-meta`; ancestors are in
  `pedigree`. Only the integration type itself has no standard field and is
  the property `rbbuild:integration_type`. The manifest lists all installed
  packages at the top level, without saying which ones the deps file names,
  so the package depends directly only on those that no other dependency
  requires. Component types are written with their CycloneDX names, e.g.,
  `operating-system`.


## Clearing of dependencies

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-5301](../../specification/53-oss/5300-oss.md)
* Why: `rbfoss -D` reported every dependency as cleared: the check was not
  injected, failed for every package, and the failure was not counted. The
  walk through the dependencies also skipped a package without components.
* How: a dependency is cleared by a FossID scan, if it is an rbbuild
  package, else by its licenses: each identifier of the SPDX expression must
  be registered in the license database. Uncleared dependencies fail rbfoss,
  so that a CI cannot release them unnoticed; `--ignore-errors`, which was
  never read, turns the failure into a warning. The walk no longer judges
  the root package and only skips descending into build-only children. The
  check against components cleared in the OSS scan service, for software of
  third-party suppliers, is planned ([SPEC-5306](../../specification/53-oss/5300-oss.md)).


## Documentation of packaging and OSS clearing

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-5104](../../specification/51-manifest/5100-manifest.md), [SPEC-5304](../../specification/53-oss/5300-oss.md)
* Why: the user manual and the code differed.
* How: the user manual follows the code: `rbfoss -g` writes the report of
  the package scan to the build folder and retrieves no reports of
  dependencies; retrieving them is planned ([SPEC-5307](../../specification/53-oss/5300-oss.md)). `rbbuild --licenses` lists a dependency once, also if several
  packages require it. The manifest omits supplier fields without a value.


## File names of CMake components

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-5005](../../specification/50-packaging/5020-cmake.md), [SPEC-5007](../../specification/50-packaging/5020-cmake.md), [SPEC-5010](../../specification/50-packaging/5020-cmake.md)
* Why: rbbuild once derived the components from the file names and removed
  the component `default` from them, by renaming the files of CPack. Since
  the manifest lists the files, the names carry no meaning. The special
  names also caused errors: the DEB files of all components had the same
  name and replaced each other, and the names of `default` in RPM format
  and of the formats `TBZ2`, `TZST`, and `TZ` differed from the manifest,
  which then listed files that did not exist.
* How: the files have the default names of CPack, so `default` is a component
  like any other. The exception is `DEB`, whose files are named `.ipk`,
  because consumers and the installer `opkg` select them by this suffix.
  A listed file that does not exist is an error.


## Components of several build tools

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-5006](../../specification/50-packaging/5000-packaging.md)
* Why: a `[packaging]` section and a CMake component of the same name wrote
  the same file, so the files of the section were lost, and the manifest
  listed the component twice.
* How: name and suffix identify a component for its consumers, so the
  components of each build tool are compared with those of the previous
  tools. Merging the files was rejected: CPack and the `[packaging]` section
  create complete archives. One build tool may still create several files of
  a component, e.g., with `RBPACKAGE_CUSTOM_ARTIFACTS`.


## CMake projects without `RBPackage()`

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-5012](../../specification/50-packaging/5020-cmake.md)
* Why: an existing CMake project can be wrapped by adding only
  `rbbuild.toml`, whose `[packaging]` sections select the files. Requiring
  `RBPackage()` as well meant a `CMakeLists.txt` that nests the project.
* How:
  * Only `RBPackage()` writes `generated/cmake.properties` when CMake sets up
    the build. Without this file, CMake is skipped. The target `package` is no
    indication, because projects that use CPack themselves have it, too; their
    packages follow neither the version nor the components of rbbuild. The
    file is removed before each setup, so that a removed `RBPackage()` takes
    effect.
  * Skipping CMake is the intended use with `[packaging]`, so there is no
    warning. If no build tool creates a component, a missing `RBPackage()` or
    `[packaging]` section is the likely reason, so this is an error. Other
    projects may have no components, e.g., a package that only has
    dependencies.


## Format versions of manifests

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-5108](../../specification/51-manifest/5100-manifest.md), [SPEC-5109](../../specification/51-manifest/5100-manifest.md)
* Why: the dependencies of manifests of version 1 were dropped silently, and
  manifests of later versions were read as if they had the current version.
* How:
  * Version 1 is no longer supported. Its manifests are skipped with a
    warning like other unreadable manifests, because an error would also
    abort queries that only list the package.
  * A later version is read with a warning. Refusing it would make a package
    unusable even if the change does not concern the reader.


## Entries that only change the metadata

* Tickets: [#41](https://github.com/boschglobal/rbbuild/issues/41)
* Specification: [SPEC-0024](../../specification/00-suite/0000-suite.md),
  [SPEC-2008](../../specification/20-declaration/2000-declaration.md) to [SPEC-2012](../../specification/20-declaration/2000-declaration.md), [SPEC-5110](../../specification/51-manifest/5100-manifest.md) to
  [SPEC-5114](../../specification/51-manifest/5100-manifest.md)
* Why: the data of packages that uv installs could not be corrected, and
  software that rbbuild does not install was missing in the SBOM.
* How:
  * The action is always explicit, as a value of `package_install_action`.
    Deciding it by the type of the PackageURL was rejected: an entry such as
    `pkg:pypi/jinja2 package_install_action=copy` fetches a file.
  * One value for both cases was rejected: a mistyped or outdated correction
    would silently declare a component that does not exist.
  * The entries are applied when the manifest is written, after all build
    tools. So they work for every build tool that lists its packages.
  * A package of a package manager is recognized by a PackageURL without a
    channel. Corrections also apply to such packages in the manifests of
    dependencies, as they are part of the same SBOM.
  * Consumers do not fetch a nested package with a PackageURL but no channel.
    Before, this was decided by the type `pypi`.
  * The name of a license, `{name = '...'}`, is free text and not checked.


## Dependencies among Python packages

* Tickets: [#41](https://github.com/boschglobal/rbbuild/issues/41)
* Specification: [SPEC-5203](../../specification/52-sbom/5200-sbom.md)
* Why: the SBOM listed all Python packages as direct dependencies.
* How: the manifest still lists them flat, with the PackageURLs of the packages
  they need in the new field `requires`. Nesting them was rejected: Python
  packages may need each other, and shared dependencies would be repeated.
  Earlier versions of rbbuild ignore the field.
