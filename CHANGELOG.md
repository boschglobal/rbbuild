<!--
SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Version 6.1 (not yet released)

## Breaking changes

- `version-major` etc. and `[tool.rbbuild.version]` are ignored: use `version` of `[project]`
- Credentials in project files and profiles are an error
- `rbbuild -i`/`--install` is now `--stage`, also in `actions`; unknown actions are an error
- `rbbuild -p` fails if several build tools create the same component
- The files of the CMake component `default` are named `...-default.<suffix>`
- `rbbuild -x` fails if the program fails, `rbfoss -D` if a dependency is not cleared
- Sphinx templates of profiles set `latex_documents` instead of `rinoh_documents`
- Manifests of format version 1 are no longer read
- Removed the tool `concat_files`
- Removed `rbbuild --manifest-only`, which had no effect
- uv, CMake, Ninja, Sphinx, and ruff are no longer installed by default: use `rbbuild[tools]` (#38)

## New features

- Remote services: SSH, Google Drive, Amazon S3, and compatible services
- Install channels: `rbbuild --publish` and `promote` install packages on hosts and devices
- `rbbuild --publish` runs last and also publishes to the channels in `publish-also`
- Channels can be selected by the branch (`branch-pattern`)
- Remote services can use the CA certificates of the system (`truststore = true`)
- `rbbuild -p` builds container images; `rbbuild -g` generates a `Dockerfile`
- CMake projects can be packaged with `[packaging]` sections only, without `RBPackage()`
- `version` accepts up to four digits, e.g., `1.2.3.4`, to pin the revision and the build
- `rbbuild -FI` sets up the project venv like `uv sync`; `rbbuild -T` uses it for pytest
- Dependency attribute `localversion` selects development packages of a branch
- Test tool `trace`: checks the traceability of requirements, specification, and tests (#25, #33)
- SCA tool `reuse`: checks the copyright and license information
- `rbbuild -D` uses lualatex for all documents: any script, `lang`, `metadata`, and diagrams
- The manifest and the SBOM name licenses, copyright, build programs, and the use of dependencies
- `pkq` lists commits and issues of GitHub repositories between two versions
- `rbfoss` reads `[oss]` of the project configuration
- Profiles can provide their own templates for generated files
- Keys in configuration files are written with dashes; underscores are still accepted
- Generated wheels and sdists comply with PEP 639
- `version` accepts `.devN`, e.g., `1.2.dev1`, for versions that are not released yet
- New tool `rbreq`: queries, tests, and edits the items of requirements and specifications (#35)
- Traceability across repositories, with a check of the complete release (#35)
- `--offline` only uses the download cache; changing a channel on a server fails
- `rbbconf -s rbreq.max-line=<n>` sets the default of `rbreq --max-line` (#35)
- `rbbconf -s` rejects unknown profiles and toolchains; a missing profile of the user falls back to `standalone`
- `rbbconf -s` stores numbers and booleans with their type; strings are accepted for booleans, e.g., `publish = 'False'`
- `[rbbuild]` of profiles and the user configuration sets defaults, e.g., `actions`; the repository overrides them
- `rbbconf -g --source-path <folder>` shows the configuration that `rbbuild` uses in a repository
- `rbbuild --publish -C pypi` uploads wheels and source distributions to PyPI (#38)
- Projects with the build backend of rbbuild can be built with `uv build` and `pip install` (#38)
- `rbbuild -p` installs the build backend of a Python project itself, e.g., hatchling (#38)
- rbbuild finds its tools without an activated venv, e.g., after `uv tool install` (#38)


# Version 6.0 (released 2026-10-28)

## Breaking changes

- Python 3.14 or newer is required.
- Updated manifest version (`json_version=5`).
- `rbbuild.toml` and `pyproject.toml` are used to configure rbbuild projects.
  Existing `deps.json`, `deps` and `version.properties` are still supported (legacy).
- Package versions no longer contain the branch name. Legacy wildcards such as
  `pkg::develop` are removed.
- The dependency attributes `foreign_toolchain` and `foreign_platform` are removed.
- Virtual channels `url:` and `bitbucket:` are replaced by plain URL or PackageURL strings.
- Dependency resolution is rewritten: top-level entries always win over nested requirements.
- Removed `rbbuild --param`, `--get` and `--print-all-conf`. Use the new `rbbconf` tool instead.
- `rbbuild -D` now generates documentation, and `pkq --changes/--git/--show-commits` are replaced
  by `--diff-mode`.
- `RBB_DEFAULT_CHANNEL` was renamed to `RBB_CHANNEL`.
- `RBB_PACKAGE_DEPENDENCIES` was removed.
- `RBB_TOOLCHAIN_ID` now holds the canonical ID (e.g., `linux-native`).
- The default toolchain (from the profile, e.g., `linux-native` or `win32-mingw`) is only used
  when the project is built with CMake. Other projects, such as pure Python, use `none-any`.
  `-t` always overrides this.
- Default toolchain set with `rbbconf -s toolchain=<tcid>` is stored as  `toolchain-<platform>` and overrides the default of the profile.
- RBPackage CMake module:
  - RPM packages are no longer built by default
  - `RBPackageSign` is removed
- Removed `clean_artifactory.py`
- `parse_manifest.py` is replaced by the new `rbfossid` tool.
- SonarQube scanner and the C-Family wrapper are no longer supported.
- Revamped user-configuration in `~/.config/rbbuild`.


## New features (highlights)

- rbbuild is distributed as fully-compliant Python wheel package. This means, standard tools
  like uv or pip can be used to install rbbuild.
- rbbuild itself provides a PEP 517 backend to package Python wheel packages:
  - support for multiple wheels per repository (single `rbbuild.toml`/`pyproject.toml`)
  - support for building wheels combined with C/C++ code (with rbbuild/CMake)
- `rbbuild.toml` for per-repository configuration, including default actions. Alternatively,
  projects can provide a `pyproject.toml` with rbbuild-specific entries under `[tool.rbbuild]`
  sections. This is handy for pure Python repositories.
- Automatic build tool detection (CMake, uv/pypa, npm) and custom build scripts.
- `rbbuild --publish` adds a fifth version digit on upload conflicts. New
  actions: `--upload`, `--delete`, `--licenses`.
- CycloneDX 1.6 SBOMs are created beside existing `manifest.json`.
- `rbbuild --sca` runs static code analysis with [ruff](https://docs.astral.sh/ruff/). Profiles
  can provide a common `ruff.toml`; project settings override it.
- `[tool.rbbuild]` has the new keys `test-tools` (`ctest`, `pytest`) and `sca-tools` (`ruff`).
  `pytest` is no longer a value of `build-tools`. Project values of `actions`, `build-tools`,
  `test-tools` and `sca-tools` override the defaults of `rbbuild.toml`.
- New tools:
  - `rbfoss`: OSS tool with FossID backend; replaces `parse_manifest.py`.
  - `rbbconf`: flexible rbbuild configuration tool
  - `rbbuild-gui`: rbbuild Command Center UI; replaces rbbuild GUI (`pkq -g`)
- Introduced profiles concept to rbbuild:
  - Organization- and project-specific configuration items and services are now outsourced
    into dedicated profile packages or user-specific files (in `~/.config/rbbuild/profiles`).
  - Beside configuration files (such as toolchains), profiles can also provide Python plugins
    for repository services.
- rbbuild source code has a new home: <https://github.com/boschglobal/rbbuild/>.
  The material in this repository is published under MIT License.


# Older versions

Changes from older versions are found in [CHANGELOG-rbbuild5.md](documentation/archive/CHANGELOG-rbbuild5.md).
