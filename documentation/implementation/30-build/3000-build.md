<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Build, versions, and documents

## Parts of the version

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-3201](../../specification/32-versions/3200-versions.md), [SPEC-3202](../../specification/32-versions/3200-versions.md)
* Why: a `version` with three or four parts, e.g., "1.2.3.4", lost its
  fourth part, and the build number of the CI replaced a fourth part. A
  version that the user pins shall stay as it is, also in CI.
* How: the parts of `version` decide which parts are derived:
  * No `version`, `'1'`, or `'1.2'`: the revision and the build number are
    derived; a missing major or minor number is 0.
  * `'1.2.3'`: the revision is pinned, the build number is derived.
  * `'1.2.3.4'`: both are pinned.

  A pinned part wins over the build number of the CI.
  `RBB_PACKAGE_VERSION` replaces `version` before these rules apply.


## Isolated build of other build backends

* Tickets: [#38](https://github.com/boschglobal/rbbuild/issues/38)
* Specification: [SPEC-3308](../../specification/33-python/3300-python.md)
* Why: `rbbuild -p` built with `--no-build-isolation`, so the build backend
  had to be a dependency of the repository, although `[build-system]` names
  it.
* How: `uv build` creates the build environment. It takes a few tenths of a
  second longer with a filled cache of uv; `rbbuild -FI` already built the
  editable wheel this way. `--offline` works if the packages are in this cache.


## Build backend for other build frontends

* Tickets: [#38](https://github.com/boschglobal/rbbuild/issues/38)
* Specification: [SPEC-3304](../../specification/33-python/3300-python.md) to [SPEC-3307](../../specification/33-python/3300-python.md)
* Why: `pip install` and `uv build` failed for projects with the build backend
  of rbbuild, also for its own source distribution, which had no
  `pyproject.toml`.
* How:
  * `_Frontend` stands in for `PyPA` and only reads `pyproject.toml`, so both
    ways share the code that writes the files. A profile is not needed.
  * The generated digits of the version depend on the day and the CI. Standard
    tools expect the static version of `pyproject.toml`, so it is used as it
    is. A source distribution keeps its version, so that its wheel fits it.
  * A separate package for the backend was rejected: without the tools,
    rbbuild itself is small enough.


## Files of other versions in the build folder

* Tickets: [#38](https://github.com/boschglobal/rbbuild/issues/38)
* Specification: [SPEC-5014](../../specification/50-packaging/5030-python.md)
* Why: the wheel was the last file by name, so after building 1.9.0, the
  manifest of 1.10.0 listed the wheel of 1.9.0.
* How: the newest file is the one that uv just built. The name is not
  predicted, because each backend normalizes the name and the version itself.


## Packages without toolchain

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-3101](../../specification/31-toolchains/3100-toolchains.md), [SPEC-2105](../../specification/21-resolution/2100-resolution.md), [SPEC-6017](../../specification/60-channels/6000-channels.md)
* Why: many packages, e.g., Python packages and documents, do not depend on a
  toolchain. Built for each toolchain, they were published several times.
* How:
  * A toolchain is only selected by default if a build tool needs one,
    currently CMake. Otherwise, the toolchain is `none-any`: the folders are
    `obj/none-any` and `staging/none-any`, and neither the file names nor
    the manifest name a toolchain. A CI job that builds for each toolchain
    selects `none-any` explicitly.
  * A dependency without `toolchain=` is searched for the selected
    toolchain, else for the default toolchain of the profile, also in a
    project with `none-any`. The manifest of the toolchain is searched
    first, the manifest without toolchain is the fallback. An explicit
    `none-any` searches only manifests without toolchain.
  * Packages without toolchain fit every toolchain, so the resolver
    traverses them for any toolchain.


## Keys of the former `version.properties`

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-3206](../../specification/32-versions/3200-versions.md)
* Why: `version-major`, `version-minor`, `version-revision`, and
  `version-build` of `[project]`, and `[tool.rbbuild.version]`, come from
  the former `version.properties`. Since `version` takes one to four
  digits, they only added rules of precedence. The reading of
  `[tool.rbbuild.version]` also dropped the other keys of `[tool.rbbuild]`.
* How: only `version` of `[project]` and the environment set the version.
  The keys are removed from the configuration with a warning when it is
  loaded, so they cannot reach the metadata. The build number of the CI is
  still stored internally as `version-build`, after the keys are removed.
  The project editor of the GUI no longer shows the keys.


## Programs started with `-x`

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-3005](../../specification/30-build/3000-build.md)
* Why: the build and staging folders were appended to `PATH` without a
  separator, which corrupted its last entry, and a failing program ended
  rbbuild with exit code 0.
* How: the folders are appended with a separator, and a program that exits
  with an error raises an error, as a failing build script does.


## Diagrams of dependencies

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-3405](../../specification/34-documents/3400-documents.md)
* Why: the placeholders `$GENERATED_DEPS_DIAGRAM` and
  `$GENERATED_MANIFEST_DIAGRAM` produced nothing: the dependencies were
  never passed to pandoc, and the manifest diagram read the dependencies of
  the package, which only `-F` or `-p` set.
* How:
  * The documentation runner gets a function that resolves the dependencies
    of the repository like `rbbuild -p`, without fetching them. It is
    called at most once, and only if a document lists a diagram, because
    the resolution may access channels.
  * The dependency diagram shows the package, its entries, and the
    dependencies among all resolved packages. The manifest diagram shows
    the package and its entries, which are the dependencies of its
    manifest.
  * A package is a PlantUML `package` with its name and version. Its
    identifier is derived from name and version, because PlantUML does not
    accept every character of a name as an identifier.


## Documentation of the build

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-3201](../../specification/32-versions/3200-versions.md), [SPEC-3401](../../specification/34-documents/3400-documents.md)
* Why: the user manual and the code differed.
* How: the user manual follows the code: the documentation folder is
  `obj/documentation`, the file `build_info.properties` does not exist, and
  the revision counts 2018-04-16 as day 1.


## Working folder of pandoc

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-3401](../../specification/34-documents/3400-documents.md), [SPEC-3407](../../specification/34-documents/3400-documents.md)
* Why: `pandoc-plantuml` writes its images to `plantuml-images` in the
  working folder, which was the source folder, so the images ended up in
  the repository.
* How: pandoc runs in `obj/documentation`, where the images stay as a cache
  and `rbbuild -c` removes them. The source folder is a resource path, so
  that the paths of images stay relative to the repository root.
  `PANDOCFILTER_CLEANUP` was rejected: it removes the images when the filter
  ends, before pandoc builds the PDF.
