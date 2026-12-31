<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Configuration of a repository

The entries are described in [rbbuild.toml](../../user-manual/rbbuild.toml.md).

* [SPEC-1001] A repository shall be configured in `rbbuild.toml` or in the
  sections `[tool.rbbuild.*]` of `pyproject.toml`. `[project]` of
  `pyproject.toml` shall be used as is. With both files, the entries of
  `rbbuild.toml` shall be merged over those of `pyproject.toml`.
  ([REQ-0003](../../requirements/0000-general.md), [REQ-0101](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1002] `actions`, `build-tools`, `test-tools`, `sca-tools`, and
  `documentation-tools` shall be taken from the first of these that sets them:
  the repository, the configuration of the user, the profile, and the defaults
  of rbbuild. An empty list shall also replace the others: rbbuild then runs no
  action or no tool, and needs no toolchain for the build tools. Actions on the
  command line shall replace `actions`. ([REQ-0101](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1003] The profile shall be, in this order: `-P`, `profile` of the
  `rbbuild` block of `Jenkinsfile.rbbuild` or `Jenkinsfile`, `settings.profile`
  of the user configuration, else `standalone`. ([REQ-0110](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1004] The ruff settings of the repository shall extend the
  `ruff.toml` of the profile and override its entries. ([REQ-0110](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1005] The lists of `[oss]` shall be added to those of the OSS
  settings of the profile. ([REQ-0110](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1006] Without `[dependencies]`, the dependencies shall be read from
  `deps.json`, else from the files `deps` and `deps.<suffix>` of earlier
  versions of rbbuild. `[dependencies]` together with such a file shall be
  an error. ([REQ-0111](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1007] `rbbuild`, `rbfoss`, and `rbreq` work on a repository. They shall
  read its configuration ([SPEC-1001](1000-repository.md)) and, if present, the
  profile of its `Jenkinsfile.rbbuild` or `Jenkinsfile`
  ([SPEC-1003](1000-repository.md)). `pkq`, `promote`, and `rbbconf` work
  anywhere. They shall not read these two files, but take the profile from `-P`
  or the user configuration, except for `rbbconf -g --source-path`
  ([SPEC-1210](../12-settings/1200-settings.md)).
  `pkq` shall only read the dependencies of a repository, e.g., with `-R`.
  ([REQ-0112](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1008] The settings of rbbuild, e.g., `actions`, shall be read from
  the section `[rbbuild]` of all `rbbuild.toml` files, i.e., the defaults of
  rbbuild, the configuration of the user, and the repository, and of the files
  of profiles. Only `pyproject.toml` shall use `[tool.rbbuild]` instead
  ([SPEC-1001](1000-repository.md)). In the other files, `[tool.rbbuild]` shall
  be ignored like any unknown section.
  ([REQ-0101](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
