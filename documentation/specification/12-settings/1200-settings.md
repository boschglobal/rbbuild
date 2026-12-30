<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Settings of the user and the environment

`rbbconf` is described in [rbbconf](../../user-manual/rbbconf.md), the
environment variables in [rbbuild](../../user-manual/rbbuild.md#input-variables).

* [SPEC-1201] `rbbconf -s [<section>.]<key>=<value>` shall write settings of
  the user configuration, with `settings` as default section and several
  settings separated by commas. ([REQ-0107](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1202] `rbbconf -g [<filter>]` shall show the configuration, filtered
  by keys with wildcards, as valid TOML or JSON, with the types of the values,
  e.g., numbers without quotes. Credentials shall be shown as `********` unless
  written to a file with `-o`. ([REQ-0107](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1203] `rbbconf -l` shall list the profiles, channels, services, or
  toolchains, and mark the selected profile. ([REQ-0107](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1204] `toolchain-<platform>` of the user configuration shall
  override the default toolchain of the profile. ([REQ-0107](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1205] `RBB_TOOLCHAIN_ID` shall select the toolchain unless `-t` is
  given. `RBB_PACKAGE_NAME` and `RBB_PACKAGE_VERSION` shall override `name`
  and `version` of `[project]`. ([REQ-0109](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1206] If `settings.profile` of the user configuration selects the
  profile ([SPEC-1003](../10-repository/1000-repository.md)), but this profile
  is not found ([SPEC-1101](../11-profiles/1100-profiles.md)), the tools shall
  print a warning that names it, and use `standalone`. An unknown profile of
  `-P` or of the `Jenkinsfile` shall be an error.
  ([REQ-0105](../../requirements/01-configuration/0100-configuration-and-scaffolding.md),
  [REQ-0107](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1207] `rbbconf -s profile=<name>` shall fail if this profile is not
  found ([SPEC-1101](../11-profiles/1100-profiles.md)), and list the available
  profiles. No setting of this call shall be written then.
  ([REQ-0107](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1208] `rbbconf -s toolchain-<platform>=<toolchain>` shall fail if the
  profile has no such toolchain, and list the available ones of the profile.
  The profile shall be the one that the same call sets, else the selected one
  ([SPEC-1003](../10-repository/1000-repository.md)). No setting of this call
  shall be written then.
  ([REQ-0107](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1209] `rbbconf -s` shall store a setting that has a default in the
  `rbbuild.toml` of rbbuild with the type of this default: an integer, a
  string, or a list, which gets the value as its only entry. It shall store
  `truststore` of a service, and `publish`, `development`, and `sudo` of a
  channel as a boolean, and accept the same values as for profiles
  ([SPEC-1107](../11-profiles/1100-profiles.md)). Any other value for these types
  shall be an error that names the setting, and no setting of this call shall be
  written. All other settings shall be stored as strings.
  ([REQ-0107](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1210] `rbbconf -g --source-path <folder>` shall show the configuration
  that `rbbuild` uses in the repository in this folder, i.e., with the files of
  the repository ([SPEC-1001](../10-repository/1000-repository.md)) and the
  profile of its `Jenkinsfile`
  ([SPEC-1003](../10-repository/1000-repository.md)). Names of the repository,
  e.g., of components, shall be shown as `rbbuild` uses them. A folder that
  does not exist, and `--source-path` without `-g`, shall be an error.
  ([REQ-0101](../../requirements/01-configuration/0100-configuration-and-scaffolding.md),
  [REQ-0107](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
