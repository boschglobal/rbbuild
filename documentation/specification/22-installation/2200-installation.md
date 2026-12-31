<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Installation of dependencies

Installation is described in
[deps.json](../../user-manual/deps.json.md#installation-of-dependencies-into-the-staging-folder).

* [SPEC-2201] `rbbuild -F` shall download the resolved packages, `rbbuild
  -I` shall install them into `staging/<toolchain>`, in the folder
  `installdir` or else the namespace of the entry. ([REQ-0205](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2202] Archives shall be extracted and other files copied;
  `package_install_action=copy` shall copy archives, too. ([REQ-0205](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2203] A new installation shall remove the files of the versions it
  replaces. `staging/staging-indexdb.json` shall record the installed
  packages of all toolchains. ([REQ-0205](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2204] Downloaded files of all services shall be stored in
  `~/.cache/rbbuild/dist`, or `RBB_DIST_PATH`, and reused by all
  repositories of the user. ([REQ-0207](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-2205] `rbbuild -F --force` shall download the manifests and files of
  the dependencies again, also those that are in the download cache, and
  replace them there. Without `-F`, `--force` shall not change the use of the
  cache. ([REQ-0207](../../requirements/02-dependencies/0200-dependencies.md))
