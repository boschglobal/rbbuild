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
