<!--
SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# rbbuild Command-Line Interface


## Files and folders

Conceptually, **rbbuild** maps one-to-one relations between components, git
repositories, and Artifactory locations. This is not a strict
requirement, but eases the understanding of how rbbuild works.

The following files and folders are used by **rbbuild** in the
top-level folder of a git repository:
* [rbbuild.toml](rbbuild.toml.md): rbbuild configuration of a repository and
  specification of dependencies is defined in this file.
* `pyproject.toml`: Only for Python projects: includes content
  of rbbuild.toml. If this file is present, entries in rbbuild.toml have precendence.
* obj: build output folder. A subfolder for the selected toolchain will be
  created, e.g., *obj/yocto-armhf-4.0*.
* staging: intermediate folder to store dependencies. A subfolder for the
  selected toolchain will be created, e.g., *staging/yocto-armhf-4.0*
* `Jenkinsfile`: Interface file to Jenkins. If *Jenkinsfile.rbbuild*
  exists, it will be used instead of Jenkinsfile. This allows concurrent Jenkins jobs.
* CMakeLists.txt: build and packaging information. Note: rbbuild builds projects with
  plain CMakeLists.txt. Packaging requires extra instructions, see [CMake Integration](#cmake-integration).


### Deprecated files

* [deps.json](deps.json.md): JSON-formatted file with package dependencies
* [deps](deps.json.md): line-based text format that was used before `deps.json`.
  Deprecated since rbbuild 5.
* `version.properties`: File to set component name,
  major and minor revision. Deprecated since rbbuild 6.


### Artifactory caching and the dist path

To improve performance and speed-up development time, a sophisticated caching
mechanism is realized in **rbbuild** and **pkq**.

*rbbuild -F* downloads and caches files into the so-called **dist** path (e.g., `$HOME/.cache/rbbuild/dist`).
This folder caches files as follows:
* Any manifest.json file that has been queried will be cached and stored in the
  same folder structure as on the Artifactory server, e.g.,
  `sample-development/components/boost/1.79.1825-master.80/manifest.json`.
  Since these manifest.json files are supposed to never change, they will be
  reused from cache on version matches.
* Any file that has been actually downloaded will be stored in this structure
  if the download was successful and the file integrity is verified.
  Like manifest.json handling, subsequent requests to the same file will result
  in cached downloads rather than actual networking file transfer from
  Artifactory.

`rbbuild -f -F` downloads the manifest.json and the files of all dependencies
again and replaces them in the cache.

With `--offline`, `rbbuild`, `pkq`, `promote`, and `rbreq` only use the packages,
versions, and package lists of this cache:

* A package or file that is not in the cache is an error. Run `rbbuild -FI` with a
  connection before.
* Channels on a server cannot be changed, e.g., with `--publish`. Channels of a
  [local file service](repository-services.md) can still be used.
* `pkq` cannot query Jira or a git service.
* uv and npm also run offline and use their own caches. Container engines may
  still download base images.


## Actions

The functions **rbbuild** provides are called *actions* and they can be
combined in a single rbbuild call. The order of execution corresponds to
the order listed below:

* **clean** (`rbbuild -c`): delete obj folder.
** If combined with `-f`, the staging folder will be cleaned as well.
** If combined with `-t <tcid>`, only the selected toolchain folder will be deleted.
* **fetch** (`rbbuild -F`): download dependencies that are specified in a file
  called [deps.json](deps.json.md).
* **install-deps** (`rbbuild -I`): install downloaded dependencies into a
  staging folder (under `staging/<tcid>` relative to the deps.json file)
* **setup** (`rbbuild -s`): setup and generate the build files
* **build** (`rbbuild -b`): build project
* **sca** (`rbbuild --sca`): static code analysis
* **stage** (`rbbuild --stage`): install the build artifacts of CMake into the
  staging folder (`staging/<tcid>`, or the path of `-S`), e.g., for `-x` or for
  `$STAGING/` in `[packaging]`. `-i` and `--install` are deprecated names. To
  install a package on a host, publish it to an
  [install channel](repository-services.md#install-channels) instead.
* **test** (`rbbuild -T`): if available and configured, execute CTest
  and then PyTest
* **execute** (`rbbuild -x`): execute a built program with environment
  variables set (PATH, LD_LIBRARY_PATH, etc)
* **documentation** (`rbbuild -D`): execute the `documentation` action and
  run the configured documentation tools (for example, Pandoc and/or Sphinx)
* **package** (`rbbuild -p`): create distribution package as
  configured in CMakeLists.txt, `[packaging]` entries, and container images of
  `[docker]` entries (see [rbbuild.toml](rbbuild.toml.md))
* **publish** (`rbbuild --publish`): upload the package to the selected channel
  (`-C`, `RBB_CHANNEL`), else to the channel whose `branch-pattern` matches the
  branch, else to the default channel, and to the channels in its `publish-also`
  entry (see [Channels](repository-services.md#channels)). `-C a,b` selects several
  channels. Packages are published complete; install channels install the
  components that fit them, see [Install channels](repository-services.md#install-channels).
  On a version conflict, a 5th version digit is appended/incremented and
  publish is retried automatically.

`rbbuild --upload` and `rbbuild --delete` run alone, without the actions above:

* **upload** (`rbbuild --upload`): like publish, but used to upload non-rbbuild files
* **delete** (`rbbuild --delete`): delete a file from a channel

For CMake/pypa/npm-based packages, a version-conflict retry repackages using
the bumped (5-digit) version, but component filenames and any version baked
into generated C/C++ headers still show the original 4-digit version. This
is not a problem: `manifest.json` still references those files correctly,
and the first 4 digits already identify the build uniquely.

Without any parameters, **rbbuild** will execute the actions *setup* and
*build* by default.


## Static code analysis

`rbbuild --sca` runs the tools listed in `sca-tools` (default: `ruff`, see
[rbbuild.toml.md](rbbuild.toml.md)). [ruff by Astral](https://docs.astral.sh/ruff/)
checks projects that have a `pyproject.toml`, `ruff.toml` or `.ruff.toml`.
Without any SCA tool, rbbuild prints a warning. If ruff reports findings,
rbbuild ends with a non-zero error-code. The ruff configuration can come from two sources:

* the project: `ruff.toml`, `.ruff.toml` or `[tool.ruff]` in `pyproject.toml`
* the profile: `ruff.toml` in the profile folder, with common rules for all
  projects (if the profile has none, the one of an imported profile is used)

| Project configuration | Profile `ruff.toml` | ruff is called with |
|---|---|---|
| any | no | ruff's normal config discovery |
| none | yes | `--config <profile ruff.toml>` |
| yes, without `extend` | yes | `--config obj/<tcid>/ruff.toml` (generated) |
| yes, with `extend` | yes | ruff's normal config discovery (profile ignored) |

The generated `obj/<tcid>/ruff.toml` contains the project settings and
`extend = <profile ruff.toml>`. Hence, project settings take precedence, with
the semantics of ruff: for example, `select` in the project replaces the profile
rules, while `extend-select` adds to them.

ruff does not infer `target-version` from `requires-python` if `--config` is
used. In that case, rbbuild derives it from `requires-python` in
`pyproject.toml`, unless the project or the profile sets `target-version`.

[reuse](https://reuse.software/) checks that every file of the project has
copyright and license information as defined by the REUSE specification. It is
not run by default: add it to `sca-tools`, e.g.,
`sca-tools = ['ruff', 'reuse']`. ruff is part of `rbbuild[tools]`, reuse is not: install it
in the venv of rbbuild (`uv pip install reuse`). If it is listed but missing,
or if it reports findings, rbbuild ends with a non-zero error-code.


## Single-shot Actions

Single-shot actions will execute and cannot be chained:
* **list** (`rbbuild -l`): list available toolchains.
* **generate** (`rbbuild -g <path>`): generate project scaffold files in *path* and exit.
  By default, `rbbuild.toml` and `Jenkinsfile` are generated.  The source
  directory is also inspected: if C/C++ files are found, `CMakeLists.txt` is
  added; if Python files are found, `pyproject.toml` is added.
  Pass `--generate-files` to select specific files explicitly:

  ```
  rbbuild -g myproject --generate-files rbbuild.toml Jenkinsfile CMakeLists.txt
  ```

  Supported file names: `rbbuild.toml`, `Jenkinsfile`, `CMakeLists.txt`,
  `pyproject.toml`, `.gitignore`, `tasks.json`, `Dockerfile`. Existing files are never
  overwritten.

  `Dockerfile` creates a container image definition for the build tool `docker` (see
  [rbbuild.toml](rbbuild.toml.md)) and adds the entry `[docker.app]` (or
  `[tool.rbbuild.docker.app]`) to the project configuration, unless the project already
  defines an image. If the project has neither `rbbuild.toml` nor `pyproject.toml`,
  `rbbuild.toml` is created as well. For Python projects, the image installs the wheels of the `python`
  packaging entries and runs the first script of `[project.scripts]`:

  ```
  rbbuild -g . --generate-files Dockerfile
  ```

  The files are created from [Jinja2](https://jinja.palletsprojects.com/) templates. A profile
  can replace any of them by a file of the same name in its folder `templates` (see
  [Templates of profiles](#templates-of-profiles)).


## Templates of profiles

`rbbuild -g` and the Sphinx documentation (`rbbuild -D`) look up each template in the following
folders and take the first one found:

1. `templates/` of the selected profile
2. `templates/` of the profiles it imports (`[profile] import`), the closest one first
3. the templates of rbbuild (`share/rbbuild/templates` in the rbbuild environment)

| Template | Generated file |
|----------|----------------|
| `rbbuild.toml.in` | `rbbuild.toml` |
| `pyproject.toml.in` | `pyproject.toml` |
| `Jenkinsfile.in` | `Jenkinsfile` |
| `CMakeLists.txt.in`, `CMakeLists.txt_with_sources.in` | `CMakeLists.txt` without and with C/C++ sources |
| `Dockerfile.in` | `Dockerfile` |
| `sphinx-conf.py.in` | `obj/documentation/sphinx/<document>/conf.py` of `[sphinx.<document>]` |
| `.gitignore`, `vscode/tasks.json` | copied as-is |

Templates use the [Jinja2](https://jinja.palletsprojects.com/en/stable/templates/) syntax.
Undefined variables are an error. The following variables are available in all templates (except
`sphinx-conf.py.in`, which only has `project_name` and `variables` of them):

| Variable | Content |
|----------|---------|
| `project_name` | Name of the package |
| `user_name`, `user_email` | User of `~/.gitconfig` |
| `profile` | Name of the selected profile |
| `platform`, `toolchain_id` | Selected toolchain, e.g., `linux` and `native` |
| `python_version` | Python version of rbbuild, e.g., `3.14` |
| `variables` | Entries of `[profile.template-variables]` of the profile (see [rbbconf](rbbconf.md)) |

Some templates have additional variables:

| Template | Variable | Content |
|----------|----------|---------|
| `pyproject.toml.in` | `python_sources` | Folders with Python files |
| `CMakeLists.txt*.in` | `sources`, `include_dir` | C/C++ source files, and `include` if the folder exists |
| `Dockerfile.in` | `python_packages` | Names of the `type = 'python'` packaging entries |
| `Dockerfile.in` | `scripts` | Names of the `[project.scripts]` entries |
| `Dockerfile.in` | `docker_entry` | Name of the `[docker.<name>]` entry (`app`) |
| `sphinx-conf.py.in` | `document_name`, `document_title`, `author_names`, `version`, `logo` | Name of `[sphinx.<document>]`, title and logo of the document (`logo` is `None` if not set), authors of `[project]`, package version |

Example: a profile whose images are based on Ubuntu, with Python installed from the
distribution. `profiles/myprofile/myprofile.toml`:

```toml
[profile.template-variables]
base-image = 'ubuntu:26.04'
```

`profiles/myprofile/templates/Dockerfile.in`:

```dockerfile
FROM {{ variables.base_image }}
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-venv \
 && rm -rf /var/lib/apt/lists/*
{% if python_packages %}
COPY components/*.whl /tmp/wheels/
RUN python3 -m venv /opt/{{ project_name }} \
 && /opt/{{ project_name }}/bin/pip install --no-cache-dir /tmp/wheels/*.whl
{% endif %}
```

Without its own `Dockerfile.in`, the profile could also only set `base-image`, which is used by
the template of rbbuild. Its default is `python:<python_version>-slim`.


## Using rbbuild generated Visual Studio project files

Visual Studio project files are generated by calling `rbbuild -s`. Afterwards, the solution
can be opened under `obj\<tcid>\myproject.sln`, where `tcid` is the toolchain ID
(e.g., `win32-visualstudio-2022-x64`).


# CMake Integration

To enable certain features of **rbbuild**, `CMakeLists.txt` needs to contain
certain calls. A minimal example looks as follows:

```
cmake_minimum_required(VERSION 3.25)
project($ENV{RBB_PACKAGE_NAME})         # Derived from version.properties or git.

include(RBBuild)                        # Main include to make rbbuild
                                        # variables available

# 1. CMake build rules, e.g., add_executable, target_link_libraries, etc
# 2. CMake packaging rules using install()

RBPackage()                             # Finalizes packaging. Must be at the end of the file.
```

A project with a standard `CMakeLists.txt`, i.e., without these calls, can be
(cross-) compiled with `rbbuild -sb`, too. To package an existing project without
changing it, add an `rbbuild.toml` that selects the files with
[`[packaging]` sections](rbbuild.toml.md#packagingpkgname):

```toml
[project]
name    = 'zlib'
version = '1.3'

[packaging.runtime]
type  = 'archive'
files = [{src = '$OBJ/libz.so*', strip = '$OBJ/', dest = 'usr/lib'}]
```

`rbbuild -p` fails if there is neither a `[packaging]` section nor `RBPackage()`.
Alternatively, nest the project in a `CMakeLists.txt` of your own to use `install()`
and `RBPackage()`, see the example [zlib](../examples/zlib/README.md).

rbbuild calls CMake with these settings:

* `CMAKE_TOOLCHAIN_FILE`: the [toolchain file](#cmake-toolchain-files) of the
  selected toolchain
* `CMAKE_STAGING_PREFIX`: the staging folder with the installed dependencies
* `CMAKE_MODULE_PATH`: the CMake modules of rbbuild and the folder `cmake` of the
  staging folder, i.e., dependencies can provide CMake modules
* `CMAKE_BUILD_TYPE`: `RELEASE`, or `DEBUG` with `rbbuild -d`
* the `cmake-defines` of [rbbuild.toml](rbbuild.toml.md#cmake)

`include(RBBuild)` appends the environment variables `RBB_EXTRA_C_FLAGS` and
`RBB_EXTRA_CXX_FLAGS` to the compiler flags, e.g., `RBB_EXTRA_C_FLAGS=-O0 rbbuild -sb`.


## Version variables available in CMakeLists.txt

After `include(RBBuild)`, the output files and packages will contain the
standard rbbuild versioning scheme:
```
<PACKAGE>-<MAJOR>.<MINOR>.<REVISION>.<BUILD>
```

Furthermore, the following variables are accessible in CMakeLists.txt:

| Variable name     | Description                                       |
|-------------------|---------------------------------------------------|
| VERSION_PACKAGE   | Package string derived from project name.         |
| VERSION_MAJOR     | Major number (defaults to 0)                      |
| VERSION_MINOR     | Minor number (defaults to 0)                      |
| VERSION_REVISION  | Revision number is the day since 2018-04-16       |
| VERSION_BRANCH    | Name of the GIT branch: <br> * Auto detected from git or environment<br> * Uses BRANCH_NAME environment variable if available<br> * Defaults to "local" |
| VERSION_BUILD     | Build number: <br> * Auto detected from environment<br> * uses BUILD_NUMBER environment variable if available<br> * Defaults to 0 |
| VERSION_SOURCES   | Generated version source files for the current package (see below) |
| VERSION_HEADERS   | Generated version header files for the current package (see below) |

## Revision Determination

The REVISION counts the days in UTC, starting with 1 on 2018-04-16. For
example, all builds on 2018-05-02 have the REVISION 17, i.e., `9.0.17.8`.


## Versioning Code Generation

Beside providing the above mentioned variables, the RBBuild CMake Module will
generate a C header and source file which exposes two API's for the application
to use (`<package_name>_version.h`):

```C
const rb_version_info* <package>_get_version_info(void);
const char* <package>_get_version_string(void);

```

The `struct rb_version_info` is defined in `rbversioninfo.h` as follows:
```C
typedef struct {
    int major;
    int minor;
    int revision;
    int build;
}
rb_version_info;
```

To make use of these generated files in CMakeLists.txt, the following solution can be used:

```
add_executable(target ${SOURCES} ${VERSION_SOURCES})
install(
    FILES ${VERSION_HEADERS}
    DESTINATION include
)
```

Example Code for a `helloworld` package:

```C
#include <stdio.h>
#include <helloworld_version.h>

int main(int argc, const char* argv[])
{
    const rb_version_info* vinfo = helloworld_get_version_info();

    printf( "Major: %d Minor: %d Rev: %d Build: %d\n", vinfo->major,
                                                       vinfo->minor,
                                                       vinfo->revision,
                                                       vinfo->build );
    return 0;
}
```

And the corresponding CMakeLists.txt:

```
cmake_minimum_required(VERSION 3.25)
project($ENV{RBB_PACKAGE_NAME})

include(RBBuild)

file(GLOB SOURCES src/*.c)
add_executable(helloworld ${SOURCES} ${VERSION_SOURCES})

RBPackage()
```


## CMake toolchain files

**rbbuild** tools operate with
[CMake toolchain files](https://gitlab.kitware.com/cmake/community/wikis/doc/cmake/CrossCompiling)
for cross-compilation.
The selection of a toolchain is done on the command-line with the parameters
`--toolchain` and `--platform`.

As of now, there are no special requirements on the content of toolchain files --
**rbbuild** works with any regular CMake toolchain file.
Each toolchain file is referenced by a toolchain definition (TOML file) of the
profile, see [rbbconf](rbbconf.md).


# Environment Variables


## Output environment variables

The following environment variables are exported by **rbbuild** when invoking
programs (e.g., cmake):

| Environment variable       | Description                           |
|----------------------------|---------------------------------------|
| RBB_ROOT                   | root path of the rbbuild installation |
| RBB_DIST_PATH              | Download path for cached Artifactory objects |
| RBB_TOOLCHAIN_ID           | The toolchain ID that has been used (e.g., yocto-armhf-4.0) |
| RBB_PACKAGE_NAME           | Package name                          |
| RBB_PACKAGE_MAJOR          | Package major version                 |
| RBB_PACKAGE_MINOR          | Package minor version                 |
| RBB_PACKAGE_REVISION       | Package revision                      |
| RBB_PACKAGE_BRANCH         | Package branch                        |
| RBB_PACKAGE_BUILD          | Package build number (from Jenkins)   |
| RBB_PACKAGE_VERSION        | Assembled package version string      |
| RBB_GIT_REPO               | Current git repository, if available  |
| RBB_GIT_HASH               | Current git hash, if available        |
| RBB_SOURCE_PATH            | Top-level source directory            |
| RBB_BUILD_PATH             | Build path, e.g., obj/linux-native/   |

All other environment variables from the calling context (e.g., console) will
be passed to **rbbuild** and the underlying subprocesses.


## Input variables

If defined, the following environment variables override the behavior of
**rbbuild**. This mechanism is primarily required to ease the Jenkins CI
interfacing:

| Environment variable       | Description                                    |
|----------------------------|------------------------------------------------|
| BRANCH_NAME                | Override branch name                           |
| BUILD_NUMBER               | Override build number                          |
| GITHUB_RUN_NUMBER          | Build number if `BUILD_NUMBER` is not set (GitHub Actions) |
| RBB_DISABLE_FETCH_PROGRESS | Suppress CLI progress output                   |
| RBB_DISABLE_TEST           | Skip all tests of `rbbuild -T`                 |
| RBB_PACKAGE_NAME           | Override `name` of `[project]`                 |
| RBB_PACKAGE_VERSION        | Override `version` of `[project]`, e.g., `2.3`; a suffix `.devN` of `version` is replaced, too |
| RBB_CREDENTIALS            | Credentials of remote services of the profile: `<service>:<credentials>[:<user>]`, separated by `;`. Override the user configuration |
| RBB_CHANNEL                | Select the channel or channels (`-C` has precedence) |
| RBB_DEFAULT_CHANNEL        | (ignored)                                      |
| RBB_TOOLCHAIN_ID           | Select the toolchain (`-t` has precedence)     |


# RBPackage: create installer packages

Using `rbbuild -p` allows to create installer packages. To do so, the
`CMakeLists.txt` needs to invoke `RBPackage()` at the bottom of the file.
Note that `RBBuild` must be included and called before in order to
set the package version correctly.

The following variables may be set in CMakeLists.txt:
* `RBPACKAGE_GENERATOR`: governs the set of deployed generator types
                         (default: "TXZ")
* `RBPACKAGE_COMPONENTS`: which install components to deploy
                          (default: all installed components)
* `RBPACKAGE_CUSTOM_ARTIFACTS_<cmp>`: add custom packages to deployment that
                                      are not "installed" via CMake.
                                      `<cmp>` is the subcomponent name (case is ignored).
* `RBPACKAGE_REQUIRES`: set package dependencies (e.g., "zlib >= 1.2.8", RPM only)
* `RBPACKAGE_DESCRIPTION`: text field to describe the package itself (RPM only).
                           Append `_<cmp>` to define per subcomponent descriptions.
* `RBPACKAGE_SOURCE_DIRS`: Package source directories for Doxygen
                           (CMake list or semi-colon separated string).
                           Note that the paths must be absolute, e.g.,
                           `${CMAKE_SOURCE_DIR}/source`
* `RBPACKAGE_DOXYGEN_DOXYFILE`: Specifies the Doxyfile to employ. If not
                                defined, generate from rbbuild template.


## Create a simple package

The [CMake install](https://cmake.org/cmake/help/v3.7/command/install.html)
mechanism is employed to select the files and targets to install.
The easiest way to create a package is to install the files that is previously
compiled with CMake:

```
add_executable(MyExecutable ${SOURCES})
install( TARGETS MyExecutable
         RUNTIME DESTINATION usr/bin )
```

Notice that the destination path is a relative path rather than an absolute path (/usr/bin).
It is possible to deploy non-targets, e.g., using `install(FILES ...)` or
`install(DIRECTORY ...)`.


## Installing Components

By default, `RBPackage` picks up all files that are installed for the target
package. However, sometimes it is necessary to distinguish between files that
are installed on the target device (such as executables and libraries) and the
staging area (e.g., library header files for local usage).
This is done using install components:

```
include(RBBuild)

install(
    TARGETS example-target
    COMPONENT prod
    RUNTIME DESTINATION usr/lib
)
# use COMPONENT dev to install headers which are only used locally
install(
    FILES ${API_HEADERS} ${VERSION_HEADERS}
    COMPONENT dev
    DESTINATION usr/include
)

RBPackage()
```

In this case, `rbbuild --stage` will install all files as specified by `install()`.
`rbbuild -p` creates an archive for each component, here `prod` and `dev`, or only
for the components listed in `RBPACKAGE_COMPONENTS`.

Files installed without `COMPONENT` form the component `default`. This requires
`include(RBBuild)` before `install()`; otherwise, CMake names the component
`Unspecified`.


## Package files

`RBPackage` creates a file for each component and each
[CPack generator](https://cmake.org/cmake/help/latest/manual/cpack-generators.7.html)
of `RBPACKAGE_GENERATOR`, e.g., `set(RBPACKAGE_GENERATOR TXZ RPM)`. The files are
named `<package>-<version>-<toolchain>-<component>.<suffix>`, e.g.,
`demo-1.2.3.4-linux-native-dev.tar.xz`:

| Generator            | Suffix                                    |
|----------------------|-------------------------------------------|
| `TXZ` (default)      | `tar.xz`                                  |
| `TGZ`, `TBZ2`, `TZST`, `TZ` | `tar.gz`, `tar.bz2`, `tar.zst`, `tar.Z` |
| `TAR`, `ZIP`, `7Z`   | `tar`, `zip`, `7z`                        |
| `DEB`                | `ipk`                                     |
| `RPM`                | `rpm` (requires `rpmbuild`)               |

The files of `RBPACKAGE_CUSTOM_ARTIFACTS_<cmp>` keep their names. They must have a
suffix and be located in the repository, e.g., in the build folder.

A component must not be created by several build tools with the same suffix, e.g.,
by `[packaging.dev]` and `COMPONENT dev`.


# Custom build scripts with rbbuild

Users can choose to build custom build scripts instead of CMake or other buildsystems.
To do so, they user has to provide a script file in the top-level source folder.
By default, script files starting with `rbbuild-build.` are selected. Otherwise, the user
can configure a list of scripts in rbbuild.toml as follows:

```
[rbbuild]
build-scripts = ['custom_script1.py', 'custom_script2.py]
```

For the remainder this section, we will use `rbbuild-build.sh`, but any suffix will be
accepted.
For cross-platform build scripts, it is recommended to implement the build script in Python.


## Interface specification

The custom build script is called as follows:

```
`rbbuild-build.sh` -j N target
```

Where `target` is the (optional) build target that allows to pass specific arguments from
rbbuild to the build script. The option `-j N` passes the maximum number of parallel jobs.
All arguments may be ignored by the build script.

The script is from the top-level source path (where the script itself resides).

In addition, Environment variables, such as `RBB_PACKAGE_VERSION` or `RBB_TOOLCHAIN_ID`
are accessible from the script when executed via rbbuild.


## Example

Example `rbbuild-build.sh` script:

```shell
#!/bin/bash

OUTFILE="$RBB_BUILD_PATH/my_component"

echo "Custom build script $@ ..."                 > $OUTFILE
echo "RBB_TOOLCHAIN_ID: $RBB_TOOLCHAIN_ID"       >> $OUTFILE
echo "RBB_PACKAGE_VERSION: $RBB_PACKAGE_VERSION" >> $OUTFILE
echo "OUTFILE=$OUTFILE"
```

```shell
rbbuild -sb        # This will call rbbuild-build.sh
```

To package the outcome of the build script with `rbbuild -p`, add the following
configuration to rbbuild.toml:

```
[packaging.my_component]
files = ['$OBJ/my_component']
```


# Python projects with other tools

rbbuild builds projects with any build backend, e.g., hatchling. uv installs the
backend from `requires` of `[build-system]` for the build.

The other way round, pip and uv can build projects that use the backend of
rbbuild:

```toml
[build-system]
requires      = ['rbbuild']
build-backend = 'rbbuild.buildsystem.build'
```

```shell
uv build
uv build -C component=<name>    # if there are several [packaging] sections of type python
```

* The version is `version` of `pyproject.toml` as it is, without the digits that
  rbbuild generates.
* The packages are read from `pyproject.toml`, not from `rbbuild.toml`.
* Wheels with compiled code need `rbbuild -sbp`.


# Pandoc documents

`rbbuild -D` builds a PDF file for every `[pandoc.<document-name>]` section
(see [rbbuild.toml.md](rbbuild.toml.md#pandocdocument-name)) if `pandoc` is
listed in `documentation-tools`. The output is in the documentation folder,
e.g., `obj/documentation/<document-name>.pdf`.

All documents are built with the same settings, which rbbuild provides in
`share/rbbuild/pandoc/defaults.yaml`:

* The PDF engine is `lualatex`, which supports Unicode and OpenType fonts.
* The paper size is A4.
* The fonts are Latin Modern. For other scripts, rbbuild adds the installed
  Noto fonts as fallbacks: Greek and Cyrillic (Noto Serif, Noto Sans, Noto
  Sans Mono), Arabic, Hebrew, and Chinese, Japanese, and Korean (Noto CJK).
  Fonts that are not installed are left out: a document in a Latin script
  needs no Noto font at all.
* Text in another language is marked in Markdown, e.g.,
  `[العربية]{lang=ar dir=rtl}`. Right-to-left text is set right to left.
* The footer of each page shows the document name and the package version,
  e.g., `user-manual 6.1.1234.0`, so that reviewers know which version they
  read.
* Paths of images are relative to the repository root. PlantUML diagrams
  (`plantuml` code blocks) are rendered by `pandoc-plantuml`, whose images
  are kept in `obj/documentation/plantuml-images`.

Set the main language of a document with `lang`, e.g., `lang = 'de'`, to get
the hyphenation and typography of that language.

## Generated content

The `files` of a document may list placeholders, which rbbuild replaces with
Markdown files that it generates in the documentation folder:

* `$GENERATED_DEPS_DIAGRAM`: a PlantUML diagram of all dependencies of the
  repository and the dependencies among them (`deps_diagram.md`).
* `$GENERATED_MANIFEST_DIAGRAM`: a PlantUML diagram of the direct dependencies
  of the package (`manifest_diagram.md`).
* `$GENERATED_TRACE_REPORT`: the trace report, see
  [traceability.md](traceability.md).

For the diagrams, `rbbuild -D` resolves the dependencies like `rbbuild -F`
(see [rbbuild.toml.md](rbbuild.toml.md#dependency-resolution)), but does not
fetch them.


## Installation of the tools

The tools are not installed with rbbuild. On Debian and Ubuntu:

```bash
sudo apt install pandoc pandoc-plantuml-filter librsvg2-bin \
    texlive-luatex texlive-latex-recommended texlive-latex-extra \
    fonts-noto-core fonts-noto-mono fonts-noto-cjk
```

Add the TeX Live language packages of the document languages that are
selected with `lang` or a `lang` attribute, e.g., `texlive-lang-german`,
`texlive-lang-french`, or `texlive-lang-european` (e.g., Turkish, Dutch).
Without it, pandoc stops with `Package babel Error: Unknown option`. English,
Arabic, Hebrew, Chinese, Japanese, and Korean need no language package with
lualatex. `texlive-full` contains all language packages, but needs several
gigabytes and does not contain the Noto fonts.

`pandoc-plantuml-filter` and `librsvg2-bin` are needed for PlantUML diagrams
and SVG images only.

On Windows (not tested):

```powershell
winget install JohnMacFarlane.Pandoc
winget install MiKTeX.MiKTeX
```

* In the MiKTeX Console, set "Install missing packages on-the-fly" to "Yes".
  MiKTeX then installs the language packages when a document needs them.
* Install the Noto fonts from [Google Fonts](https://fonts.google.com/noto)
  for all users, and run `luaotfload-tool --update` afterwards.
* For PlantUML diagrams, install PlantUML and the filter with
  `uv pip install pandoc-plantuml-filter`.

rbbuild stops with an error if `lualatex` is not found. It looks up the fonts
with `luaotfload-tool`, which is part of TeX Live and MiKTeX.


# Doxygen integration

**rbbuild** provides a facility to generate Doxygen HTML output:
* In CMakeLists.txt set the variable `RBPACKAGE_SOURCE_DIRS` to the source directories
  that need to be scanned (see above).
* Call `rbbuild doc` The output is in obj/<tcid>/generated/doc.

Doxygen and Graphviz are not installed with rbbuild. `RBPackage()` defines
the target `doc` only if CMake finds Doxygen at setup; otherwise,
`rbbuild doc` stops with `Unknown build target "doc"`. After installing
Doxygen, run `rbbuild -s` again. On Debian and Ubuntu:

```bash
sudo apt install doxygen graphviz
```

On Windows (not tested):

```powershell
winget install DimitriVanHeesch.Doxygen
winget install Graphviz.Graphviz
```


# Enable bash-completion for rbbuild

Bash-completion for **rbbuild** and the other command line tools is described
in [bash_completion.md](bash_completion.md).


# rbbuild test framework

`rbbuild -T` executes tests of a component:
* CTest (part of CMake) will be executed if any tests were defined in the `CMakeLists.txt`
* If there are any tests defined in Python, they will be executed with `pytest`
Both tests will be invoked in order for all components in the Jenkins after
compilation. If there is no test defined, **rbbuild** will still return with return code 0.
If a test is defined but the test fails, **rbbuild** will also fail.
The tools are selected with `test-tools` (see [rbbuild.toml.md](rbbuild.toml.md)).
Without it, CTest runs for CMake projects and `pytest` for projects built with `pypa`;
to run `pytest` in a CMake project, set `test-tools = ['ctest', 'pytest']`.
The results are written to `obj/<tcid>/Testing` in formats that CI and
quality tools read:

* CTest: JUnit XML in `ctest/Test.xml`, and the XML of CTest for CDash in
  `<timestamp>/Test.xml`.
* pytest: JUnit XML in `pytest/Test.xml` and the coverage of the source
  folder as Cobertura XML in `pytest/Coverage.xml`. In GitHub Actions, the
  coverage is also added to the job summary.


## Unittests with CTest

In order to use CTest, the CMakeLists.txt needs to be extended:

* Add `enable_testing()` in the upper parts of the CMakeLists.txt (which
  essentially adds the "test" target).
* Add targets to compile unittests with `add_executable()` (preferrably
  with Google Test).
* Enable the test with `add_test()`.

The tests should be separated from the normal source code in a dedicated folder
with CMakeLists.txt. The folder should be named `unit_tests` (this is not a
must, but helps to understand the structure of a component better).

Unittests can only be executed on native toolchains, e.g., `linux-native` or
`win32-visualstudio-2022-x64`. Thus, the CMakeLists.txt should be configured this
way to avoid failures on cross-builds:

```
if ("$ENV{RBB_TOOLCHAIN_ID}" STREQUAL "linux-native")
    enable_testing()
endif()
```

## Component testing with pytest

While `pytest` is the de facto standard tool for unittests under Python,
`pytest` is also an excellent choice for platform independent black-box tests
(aka component test). To use `pytest` with rbbuild, the following needs to be
considered:
* `pytest` will scan all folders of the component for the presence of Python
  tests, e.g., all files starting with `test_*.py` will be collected and
  executed.
* `pytest` will also include unittests within regular .py files, e.g., methods
  starting with `test_` and classes starting with `Test`.
* To add fixtures and test configurations, the file conftest.py will be
  included before executing the tests.
* To avoid that the unittest is being executed for all toolchains that are
  defined in the Jenkinsfile, the environment variable `RBB_TOOLCHAIN_ID` is
  made available for the tests. This variable contains the toolchain string,
  e.g., "linux-native" or "linux-yocto-armhf-4.0".
* For Python projects with a venv (`staging/<tcid>/.venv/`, created by
  `rbbuild -FI`), the tests can import the packages installed in it:
  * If the venv contains `pytest` and `pytest-cov`, e.g., from the `dev`
    group, rbbuild runs the pytest of the venv.
  * Otherwise, the `pytest` of rbbuild runs with the packages of the venv on
    `PYTHONPATH`. This requires the same Python version for rbbuild and the
    venv. If the venv contains pytest without pytest-cov, rbbuild warns: the
    pytest of the venv then takes precedence over the pytest of rbbuild.
  * `VIRTUAL_ENV` names the venv and its `bin` folder comes first in `PATH`,
    so tests that start `python` get the Python of the venv.
Blackbox tests should be separated from the normal source code in a dedicated
folder with CMakeLists.txt.
The folder should be named `component_tests` (again, this is not a must, but
helps to understand the structure of a component better).

Often, component tests only make sense when using the native or visualstudio
toolchain because the generated executables are not runnable on ARM.
To address this problem,
[test modules can be skipped completely](https://docs.pytest.org/en/latest/skipping.html):

```python
import pytest
import os

if os.environ['RBB_TOOLCHAIN_ID'] != 'linux-native':
    pytest.skip("Test with selected toolchain is not supported", allow_module_level=True)

def test_mytest():
    # test implementation
```

Alternatively, individual tests can be disabled conditionally

```python
import pytest
import os

supported_tc = pytest.mark.skipif( os.environ['RBB_TOOLCHAIN_ID'] != 'linux-native', reason="Test with selected toolchain is not supported" )

@supported_tc
def test_mytest():
    # test implementation
```


## Running tests with rbbuild

The specifics of the **rbbuild** test implementation will be outlined in this
section.

* **rbbuild** adds the parameter `-T` as "action", which means that it
  can be easily combined with other rbbuild parameters.
  Consider for example:
  ```
  rbbuild -sbT -t native
  ```
  This call will `setup`, `build`, and then `execute` the tests for the "native"
  toolchain (the order of the parameters are as usual irrelevant).
* `rbbuild -T` requires that the `obj/<tcid>` directory has been initialized
  with `rbbuild -s` before.
* Some tests also require that the test executable or the unit under test has
  been built before (with `rbbuild -b`).
* The test tools are selected with `test-tools` only. Names on the command
  line are build targets, e.g., `rbbuild -b my_target`.
* If the environment variable `RBB_DISABLE_TEST` is set, `rbbuild -T` skips
  all test tools with a warning, e.g., to keep a CI build of a component
  with broken tests going for a while.

