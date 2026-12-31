<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Configuration

## Repository settings over the profile

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-1004](../../specification/10-repository/1000-repository.md), [SPEC-1005](../../specification/10-repository/1000-repository.md)
* Why: a repository adapts the settings of its profile without replacing
  them. Replacing a list drops what the profile requires, e.g., the folders
  that the OSS scan of every repository ignores.
* How: there is no general rule for all settings; each kind of setting
  defines how the repository overrides it.
  * The ruff settings of the repository are written into a `ruff.toml` in
    the build folder that extends the `ruff.toml` of the profile. A
    repository that sets `extend` itself keeps its own configuration.
  * The lists of `[oss]` are added to those of the profile; other values of
    the repository win. `[tool.rbfoss]` of earlier versions is read like
    `[tool.rbbuild.oss]`, which wins if both exist. Before, rbfoss read only
    `[tool.rbfoss]` and only its ignore lists, with keys that never
    matched the documented spelling.


## Build tools in the manifest

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-1106](../../specification/11-profiles/1100-profiles.md)
* Why: the version of CMake, uv, npm, or the container engine changes the
  result of a build, so the manifest and the SBOM name them.
* How: each build tool lists the programs it ran. Their version is the
  first dotted number of the output of `<program> --version`. A program
  that is not found is left out, one whose version cannot be read is named
  without version; neither fails the build. The
  vendor is set only where it is known, because CycloneDX requires no
  manufacturer.


## Documentation of settings

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-1006](../../specification/10-repository/1000-repository.md), [SPEC-1205](../../specification/12-settings/1200-settings.md)
* Why: the user manual described input variables and a handling of
  dependency files that the code does not implement.
* How: the user manual was changed to match the code: `BUILD_REVISION` is
  not read, `GITHUB_RUN_NUMBER`, `RBB_PACKAGE_NAME`, and
  `RBB_PACKAGE_VERSION` are, and `[dependencies]` together with a
  dependency file is an error.


## Tasks of Visual Studio Code

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-1301](../../specification/13-scaffolding/1300-scaffolding.md)
* Why: the tasks called `rbbuild.py` on Windows, which pip and uv do not
  install: they install `rbbuild.exe`.
* How: all tasks call `rbbuild`; only the problem matcher depends on the
  platform.


## Unknown profiles and toolchains of the user

* Tickets: NOTICKET-0002
* Specification: [SPEC-1206](../../specification/12-settings/1200-settings.md), [SPEC-1207](../../specification/12-settings/1200-settings.md), [SPEC-1208](../../specification/12-settings/1200-settings.md)
* Why: `rbbconf -s` stored any profile and toolchain. With an unknown profile,
  all tools failed, also the call of `rbbconf` that would have corrected it.
* How:
  * Only a profile of the user configuration is replaced by `standalone`. `-P`
    and the `Jenkinsfile` ask for a certain profile, so that another one would
    give a wrong result.
  * An unknown toolchain is not replaced when it is used: the packages could be
    built for a wrong target.
  * `rbbconf -s` checks all settings before it writes the first one. A stored
    toolchain is not checked again if only the profile changes, since a
    `Jenkinsfile` can select another profile anyway.


## Section of the settings of rbbuild

* Tickets: NOTICKET-0004
* Specification: [SPEC-1002](../../specification/10-repository/1000-repository.md), [SPEC-1008](../../specification/10-repository/1000-repository.md)
* Why: the defaults of rbbuild were in `[tool.rbbuild]`, like in a
  `pyproject.toml`, but those of a repository were stored as `[rbbuild]`. Each
  use had to look up both, and treated empty lists differently.
* How:
  * All files are stored as `[rbbuild]`; only the reader of `pyproject.toml`
    knows `[tool.rbbuild]`. The former section is not read anymore.
  * The profile is loaded last, since the repository can select it. The
    `[rbbuild]` sections of the user and of the repository are therefore applied
    again after the profile.


## Configuration of a repository in rbbconf

* Tickets: NOTICKET-0005
* Specification: [SPEC-1210](../../specification/12-settings/1200-settings.md), [SPEC-1202](../../specification/12-settings/1200-settings.md), [SPEC-1007](../../specification/10-repository/1000-repository.md)
* Why: `rbbconf -g` does not show the settings that `rbbuild` uses in a
  repository, since `rbbconf` works in every folder.
* How:
  * The repository is only read with `--source-path`. Reading it in the current
    folder by default would make the result depend on this folder.
  * `-l` and `-s` do not accept the option: they work on the user configuration
    and its profile.
