<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Profiles

Profiles are described in [rbbconf](../../user-manual/rbbconf.md#profiles).

* [SPEC-1101] A profile shall be a folder `<name>` with the file
  `<name>.toml`. Profiles shall be found, from lowest to highest
  precedence, in the configuration path of rbbuild, in installed packages
  that register a configuration root in the entry-point group
  `rbbuild.config`, and in `~/.config/rbbuild/profiles`, e.g., as a link to
  the sources of a profile. ([REQ-0004](../../requirements/0000-general.md), [REQ-0102](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1102] `[profile] import = '<name>'` shall import a profile, which
  may import another one. The tables shall be merged, and the entries of the
  importing profile shall win. A circular import shall be an error.
  ([REQ-0103](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1103] A profile shall contain the default channel and toolchains,
  the supplier, remote services, channels, toolchains, CI, issue tracker,
  and OSS services, template variables, templates, and `ruff.toml`. The
  folder `remote-services` of a configuration root shall be shared by its
  profiles; a service of the same name in a profile shall win. ([REQ-0104](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1104] rbbuild shall only contain the profiles `standalone` and
  `test`. ([REQ-0004](../../requirements/0000-general.md))
* [SPEC-1105] The profile `standalone` shall be the default. Its channel
  `local` shall store packages in `~/.cache/rbbuild/local`, and its install
  channels `local-install-pip` and `local-install-archive` shall install
  on the local machine. ([REQ-0105](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1106] The manifest and the SBOM shall name as tools rbbuild, the
  profile, and the programs of the build tools that ran, e.g., CMake, uv,
  npm, and the container engine, each with its version. The profile shall
  be named by its package and its version; a profile of the user by its
  name and `profile-version`, and a profile of rbbuild with the version of
  rbbuild. ([REQ-0106](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1107] The on/off settings of profiles and of the user configuration
  shall be `true` or `false`. A string with one of these words in upper or
  lower case, e.g., `'False'`, and `1` or `0`, also as a string, shall be
  accepted as well, since published profiles may contain them. Any other value
  shall be an error that names the setting. `rbbconf -s` shall still be able to
  correct such a value of the user configuration.
  ([REQ-0102](../../requirements/01-configuration/0100-configuration-and-scaffolding.md),
  [REQ-0104](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
