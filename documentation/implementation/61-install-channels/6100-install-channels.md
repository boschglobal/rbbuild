<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Install channels

## Installing is publishing

* Tickets: [#17](https://github.com/boschglobal/rbbuild/issues/17)
* Specification: [SPEC-6101](../../specification/61-install-channels/6100-install-channels.md), [SPEC-6204](../../specification/62-promote/6200-promote.md), [SPEC-6111](../../specification/61-install-channels/6100-install-channels.md)
* Why: installing on a web server, a Docker host, or an embedded device is
  the last step of a build, done by the same commands.
* How:
  * Installing is publishing to, or promoting into, a channel of the type
    `install`. No action, e.g., `--deploy`, is needed.
  * The remote service is named with `host`, an alias of
    `remote-service`.
  * The folder is built from `repository` and `root-path` of the remote
    service, like the folder of other channels; a `path` entry was rejected.
  * Devices of developers are a property of the profile: an own profile
    imports the profile of the product and adds the device.
  * `promote` does not install the dependencies of a package; installing
    them may be a later ticket. `promote -A` is refused.


## Fit of components

* Tickets: [#17](https://github.com/boschglobal/rbbuild/issues/17)
* Specification: [SPEC-6103](../../specification/61-install-channels/6100-install-channels.md)
* Why: a package is published complete, e.g., with an RPM and a wheel, and
  each channel installs what its method can use.
* How:
  * The manifest records the type of packaging of each component (`type`):
    how the file is consumed (`archive`, `plain`, `docker`, `python`), set
    by the build tool that creates it. CMake cannot tell what CPack
    produced: it sets `archive` by suffix and no type otherwise.
  * Without the type, the method `archive` would extract a Python source
    distribution, a Docker image, or an npm tarball. Components without
    type fit by suffix only, e.g., those of manifests of earlier versions.


## Sequence and rollback

* Tickets: [#17](https://github.com/boschglobal/rbbuild/issues/17)
* Specification: [SPEC-6105](../../specification/61-install-channels/6100-install-channels.md), [SPEC-6106](../../specification/61-install-channels/6100-install-channels.md), [SPEC-6109](../../specification/61-install-channels/6100-install-channels.md)
* Why: an installation can fail on the host, and folders may be shared by
  several packages.
* How:
  * Packages without `$PACKAGE` in `root-path` share a folder, so a
    rollback cannot replace the folder with a release of one package.
    `rollback = 'copy'` copies the whole folder before the installation;
    it applies to `archive` and `pip` only, because the other methods
    install outside the folder.
  * Possible later strategies: a list of the files of each package, so
    that only these are copied and stale files of a previous version are
    removed; rollback for `docker`, `dpkg`, `opkg`, and `rpm`.
  * rbbuild does not start containers; `post-install` does, e.g., with
    Docker Compose.
  * The commands of a channel describe the host, e.g., restarting a
    service. Scriptlets of RPM, IPK, and DEB packages belong to the package
    and also run if it is installed by other means.
