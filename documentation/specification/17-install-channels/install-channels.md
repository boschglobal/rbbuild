<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Installing packages on hosts and devices

Status: implemented. Ticket: [#17](https://github.com/boschglobal/rbbuild/issues/17).
The selection of channels and `publish-also` are specified in
[Channels, actions, and linked channels](publish-targets.md).

## Use cases

| # | Use case | Example |
|---|---|---|
| U1 | Install static files (documentation, HTML) on a web server | Docs archive extracted to `/srv/www/mywebapp/docs` |
| U2 | Install a web application as Docker image | Image built by `rbbuild -p`, loaded and started on a Docker host |
| U3 | Install packages on embedded Linux devices | RPM, IPK, or archive on a device reached by SSH (also Dropbear) |
| U4 | Development cycle on a device | Code, package, install, test, and repeat with the same version |
| U5 | CI without arguments | `rbbuild --publish` uploads to the repository and installs on a staging host |
| U6 | Install an already published version | Version 1.2.3 from the release channel on the production host |

## Overview

Installing is publishing to, or promoting into, a channel of the type
`install`. No new action or option is needed:

| Use case | Command | Mechanism |
|---|---|---|
| U1–U3, U5 | `rbbuild --publish` | Publishes to the selected channel and its `publish-also` channels |
| U4 | `rbbuild --publish -C mydevice` | Installs on one device only |
| U6 | `promote -m release:production mywebapp-1.2.3` | Promotes from a repository channel into an install channel |

## Configuration (profile)

```toml
[profile.services.webhost]
type = 'ssh'
url  = 'ssh://web.example.com/srv/www'

[profile.channels.docs-staging]
type       = 'install'
host       = 'webhost'
method     = 'archive'
repository = 'mywebapp'
root-path  = 'docs'
rollback   = 'copy'

[profile.channels.app-staging]
type         = 'install'
host         = 'webhost'
method       = 'docker'
repository   = 'mywebapp'
root-path    = 'app'
post-install = ['docker compose -f /srv/mywebapp/compose.yaml up -d']
verify       = ['curl -fsS http://localhost:8000/health']
```

### Entries

| Entry | Comment |
|---|---|
| `type` | `install` |
| `host` | Remote service that reaches the host: type `ssh`, or `local_file_service` for the local machine. Alias of `remote-service`, which is also accepted |
| `method` | `archive`, `docker`, `dpkg`, `opkg`, `pip`, or `rpm` |
| `repository`, `root-path` | Folder of the installation, built as for other channels of the service: `<path of url>/<repository>/<root-path>` (`ssh`), `<path of url>/<service>/<repository>/<root-path>` (`local_file_service`). `$PACKAGE` in `root-path` is replaced by the package name (like `$OBJ`, `$STAGING`, and `$DOCUMENTATION` in `[packaging]`). Without it, packages share the folder |
| `rollback` | (Optional) `never` (default) or `copy`, see [Rollback](#rollback) |
| `toolchains` | (Optional) Toolchains whose packages fit the host, e.g., `['linux-aarch64-gcc-13']` |
| `sudo` | (Optional) Runs all commands on the host (method and channel commands) with `sudo -n`. Default: false |
| `pre-install`, `post-install`, `verify` | (Optional) Lists of commands run in this order on the host. The first error stops the installation |
| `permissions` | Installing the same version again needs `overwrite` (U4). With `upload`, the same version is a conflict, as in repository channels |
| `publish` | As for other channels |

`redirect-repos`, `publish-also`, and `development` do not apply to install
channels. A `path` entry was rejected: other channels do not have it, and
the folder of the remote service with `repository` and `root-path` serves
the same purpose.

The folder must not be the root or home folder. The installed version of each
package is recorded in `<folder>/.rbbuild/<package>`. For `docker`, `dpkg`,
`opkg`, and `rpm`, the folder only holds these records.

## Components

Packages are published complete. An install channel tries all components of
the package and installs those that fit its method; it skips the others.
A package without a fitting component is skipped, which is no error.

A component fits by its suffix and, where the method needs it, by its type
of packaging, which the manifest records (`type` of each component):

| Method | Suffixes | Types |
|---|---|---|
| `archive` | `.tar`, `.tar.gz`, `.tgz`, `.tar.bz2`, `.tbz2`, `.tbz`, `.tar.xz`, `.txz`, `.tar.zst`, `.tzst`, `.zip` | `archive`, `plain` |
| `docker` | `.tar`, `.tar.gz`, `.tgz`, `.tar.bz2`, `.tbz2`, `.tbz`, `.tar.xz`, `.txz`, `.tar.zst`, `.tzst` | `docker`, `plain` |
| `pip` | `.whl` | `python`, `plain` |
| `dpkg`, `opkg`, `rpm` | `.deb`, `.ipk`, `.rpm` | any |

The type says how the file is consumed, not which tool produced it, and it
is set by the build tool that knows it: `archive` (to extract), `plain` (as
is), `docker` (image), `python` (wheel or source distribution), and later
types of other ecosystems, e.g., `npm` or `cargo`. CMake cannot tell what
CPack produced, so it sets `archive` by suffix and no type otherwise (DEB,
RPM, custom artifacts). Thus, the `archive` method does not extract the
source distribution of a Python package, a Docker image, or an npm tarball
(`.tgz`). Components without type fit by their suffix only, e.g., those of
manifests of earlier versions.

## Sequence

1. Transfer the component files to the host.
2. Run `pre-install`. On error, stop: nothing has changed.
3. `rollback = 'copy'`: copy the folder to `<folder>.tmp`.
4. Install with the method.
5. Run `post-install`, then `verify`.
6. On error in step 4 or 5: with `copy`, restore the folder from
   `<folder>.tmp` (remove it after a first installation) and run
   `post-install` again for the previous version; with `never`, keep the
   failed installation. Report the error. On success, remove
   `<folder>.tmp`.

The commands get the environment variables `RBB_PACKAGE`, `RBB_VERSION`,
`RBB_PREVIOUS_VERSION`, and `RBB_DIR` (folder of the installation on the
host). `post-install` and `verify` with `docker` also get `RBB_IMAGE`
(`<image>:installed`).

| Method | Installation |
|---|---|
| `archive` | Extract into the folder; files of the previous version that are not in the new one stay |
| `docker` | `docker load`, tag as `<image>:installed` |
| `dpkg` | `dpkg -i` |
| `opkg` | `opkg install --force-reinstall --force-downgrade` |
| `pip` | Create a venv in the folder on the first installation, then `pip install --force-reinstall` of the wheels; pip replaces the files of the installed version |
| `rpm` | `rpm -U --replacepkgs --oldpackage` |

rbbuild does not start containers: `docker` only loads and tags the image.
Starting it is done by `post-install`, e.g., with Docker Compose or systemd.

## Rollback

Folders can be shared by several packages (no `$PACKAGE`), so a rollback
cannot replace a folder with a release of one package. `rollback` selects the
strategy:

| Value | Behavior |
|---|---|
| `never` | Default. No rollback |
| `copy` | Copy of the whole folder before the installation, restored on failure. `archive` and `pip` only: for the other methods, the installation is outside the folder |

Possible later strategies: a list of the files of each package, so that only
these are copied and stale files of a previous version are removed;
rollback for `docker`, `dpkg`, `opkg`, and `rpm` (previous image or package
files).

## Channel commands vs. package scriptlets

- `pre-install` and `post-install` of a channel apply to installations done
  by rbbuild. They describe the host, e.g., restarting a service.
- RPM, IPK, and DEB scriptlets belong to the package and also run if the
  package is installed by other means. They are defined in the project
  (e.g., with CPack) and run within step 4.

Rule: what the package needs goes into scriptlets; what the host needs goes
into the channel.

## Promote into install channels

`promote -m release:production mywebapp-1.2.3` downloads the package from
`release` and installs it on `production` as described above. Dependencies
are not installed (as with `--no-traverse`); `promote.md` states this.
`promote -A` is refused for install channels, and an install channel cannot
be a source channel.

## Devices of developers

Devices are a property of the profile. A developer with an own device creates
a profile in `~/.config/rbbuild/profiles/` that imports the profile of the
product:

```toml
[profile]
import = 'myproduct'

[profile.services.mydevice]
type     = 'ssh'
url      = 'ssh://root@192.168.1.50'
transfer = 'cat'                      # Dropbear without SFTP

[profile.channels.mydevice]
type         = 'install'
host         = 'mydevice'
method       = 'opkg'
repository   = 'rbbuild'              # records in ~/rbbuild/.rbbuild
post-install = ['systemctl restart myapp']
```

`rbbuild --publish -C mydevice` installs the package that `rbbuild -p`
created. The default permissions (`delete`) allow installing the same version
again (U4). To install with a plain `rbbuild --publish`, see
[U5 of the channel specification](publish-targets.md#use-cases).

## Decisions

| Topic | Decision |
|---|---|
| Name of the channel type | `install` |
| Dependencies with promote into install channels | not installed; possibly a later ticket |
| Starting containers | done by `post-install`, not by rbbuild |
| `promote -A` into install channels | refused |
| Entry for the remote service | `host`, alias of `remote-service` |
| `--deploy` action | not needed |
| Folder of the installation | `repository` and `root-path` of the remote service, no `path` |
| Rollback | `rollback`: `never` (default) or `copy`; more strategies later |
| Components | all are tried; those that do not fit the method are skipped |
| Fit of a component | suffix and type of packaging (manifest) |
