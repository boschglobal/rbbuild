<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Tools and environment

The actions of rbbuild are described in [rbbuild](../../user-manual/rbbuild.md),
the installation in the [user manual](../../user-manual/README.md).


## Tools

* [SPEC-0001] The suite shall consist of the command line tools `rbbuild`
  (actions of the life cycle), `pkq` (queries of channels and packages),
  `promote` (copying packages between channels), `rbbconf` (configuration),
  `rbfoss` (scans of open source software), and `rbreq` (items of the trace
  documents), and the graphical tool `rbbuild-gui`. ([REQ-0001](../../requirements/0000-general.md))
* [SPEC-0002] `rbbuild` shall run the actions of one call in a fixed order:
  clean, fetch, install-deps, setup, build, sca, stage, test, execute,
  documentation, package, and publish. Without action, it shall run the
  actions of `actions` in the project configuration, by default setup and
  build. ([REQ-0001](../../requirements/0000-general.md), [REQ-0002](../../requirements/0000-general.md))
* [SPEC-0003] An action that has nothing to do in a repository, e.g., build
  without build files or fetch without dependencies, shall succeed without
  creating files, so that the same call works in every repository.
  ([REQ-0001](../../requirements/0000-general.md), [REQ-0002](../../requirements/0000-general.md))
* [SPEC-0004] A tool shall report an error with a message and exit with
  status 1. ([REQ-0002](../../requirements/0000-general.md))


## Continuous integration

* [SPEC-0005] The build number of the version shall be `BUILD_NUMBER`
  (Jenkins), else `GITHUB_RUN_NUMBER` (GitHub Actions). The branch shall be
  `BRANCH_NAME`, else the branch of the git checkout. ([REQ-0002](../../requirements/0000-general.md), [REQ-0006](../../requirements/0000-general.md))
* [SPEC-0006] With a CI service of the profile selected in `settings.ci`,
  the manifest shall name the URL of the CI job that built the package, for
  Jenkins and GitHub Actions. ([REQ-0002](../../requirements/0000-general.md), [REQ-0006](../../requirements/0000-general.md))


## Environment

* [SPEC-0007] Credentials shall be read from `[service.<name>]` of the user
  configuration, or from `RBB_CREDENTIALS`
  (`<service>:<credentials>[:<user>]`, separated by `;`), which takes
  precedence and needs no user configuration. A name in `RBB_CREDENTIALS`
  that is no remote service of the profile, and credentials in the files of
  a repository or in profiles, shall be an error. ([REQ-0005](../../requirements/0000-general.md))
* [SPEC-0008] With `--offline`, `rbbuild`, `pkq`, `promote`, and `rbreq` shall
  not connect to a server, and shall take packages, their versions, and the
  lists of packages from the download cache. The cache shall not be changed by a
  search. ([REQ-0009](../../requirements/0000-general.md))
* [SPEC-0009] Bash completion shall complete the options of `rbbuild`,
  `pkq`, `rbbconf`, `promote`, `rbfoss`, and `rbreq`, and the values of
  options, e.g., profiles, toolchains, channels, configuration keys, and the
  identifiers of items. ([REQ-0012](../../requirements/0000-general.md))
* [SPEC-0010] (planned) PowerShell completion shall complete the same
  options and values. ([REQ-0014](../../requirements/0000-general.md))
* [SPEC-0011] (experimental) `rbbuild-gui` shall browse the packages of
  channels and edit `deps.json`, the SBOM metadata, and the configuration
  of a repository. ([REQ-0011](../../requirements/0000-general.md))


## Platforms and installation

* [SPEC-0012] The suite shall require Python 3.14 or newer, be installable
  with uv and pip into a virtual environment, and run on Ubuntu 26.04.
  ([REQ-0007](../../requirements/0000-general.md), [REQ-0008](../../requirements/0000-general.md))
* [SPEC-0013] (experimental) The suite shall run on Ubuntu 24.04.
  ([REQ-0007](../../requirements/0000-general.md))
* [SPEC-0014] (experimental) The suite shall run on Windows 11. ([REQ-0007](../../requirements/0000-general.md))
* [SPEC-0015] (experimental) The suite shall run on macOS. ([REQ-0013](../../requirements/0000-general.md))
* [SPEC-0016] The packages that the suite and its extras depend on
  shall be under permissive open source licenses (e.g., MIT, BSD,
  Apache-2.0, ISC, PSF, MPL-2.0) or the LGPL. A test
  shall check the license metadata of the installed packages. ([REQ-0010](../../requirements/0000-general.md))
* [SPEC-0017] With `--offline`, a package or file that is not in the download
  cache shall be an error that names it and the option.
  ([REQ-0009](../../requirements/0000-general.md))
* [SPEC-0018] With `--offline`, publishing, uploading, deleting, and promoting
  to a channel on a server shall be an error. Channels of a local file service
  shall stay usable. ([REQ-0009](../../requirements/0000-general.md))
* [SPEC-0019] With `--offline`, the package managers that rbbuild calls, e.g.,
  uv and npm, shall run in their offline mode.
  ([REQ-0009](../../requirements/0000-general.md))
* [SPEC-0020] The package `rbbuild` shall only depend on Python libraries. The
  extra `tools` shall add the programs that rbbuild calls: uv, CMake, Ninja,
  Sphinx, and ruff. The extra `ui` shall add the libraries of `rbbuild-gui`.
  ([REQ-0015](../../requirements/0000-general.md))
* [SPEC-0021] A program shall be taken from `PATH`, else from the environment
  in which rbbuild is installed, so that this environment does not need to be
  activated. This includes the Python executable of a toolchain. ([REQ-0015](../../requirements/0000-general.md))
* [SPEC-0022] If a program of the extra `tools` is not found, the action that
  needs it shall fail with an error that names the program and
  `rbbuild[tools]`. Other actions shall not need the program.
  ([REQ-0015](../../requirements/0000-general.md))
* [SPEC-0023] (planned) A GitHub Action shall install a given version of rbbuild, restore
  the download cache, and run `rbbuild` with given arguments.
  ([REQ-0002](../../requirements/0000-general.md))
* [SPEC-0024] With `--ignore-errors`, `rbbuild` shall print an error as a
  warning and continue, if the specification of the error names this option.
  All other errors shall remain errors, e.g., dependencies that cannot be
  resolved. ([REQ-0002](../../requirements/0000-general.md))
