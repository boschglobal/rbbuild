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
  by keys with wildcards, as TOML or JSON. Credentials shall be shown as
  `********` unless written to a file with `-o`. ([REQ-0107](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1203] `rbbconf -l` shall list the profiles, channels, services, or
  toolchains, and mark the selected profile. ([REQ-0107](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1204] `toolchain-<platform>` of the user configuration shall
  override the default toolchain of the profile. ([REQ-0107](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1205] `RBB_TOOLCHAIN_ID` shall select the toolchain unless `-t` is
  given. `RBB_PACKAGE_NAME` and `RBB_PACKAGE_VERSION` shall override `name`
  and `version` of `[project]`. ([REQ-0109](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
