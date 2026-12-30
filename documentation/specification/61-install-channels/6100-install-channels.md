<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Install channels

The entries, methods, and the sequence of an installation are described in
[Install channels](../../user-manual/repository-services.md#install-channels).

* [SPEC-6101] Publishing or promoting to a channel of the type `install`
  shall install the package on a host. The remote service of the channel
  shall be of the type `ssh`, or `local_file_service` for the local machine
  (Linux and macOS). The host needs a POSIX shell. ([REQ-0608](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6102] The method of an install channel shall be `archive`, `docker`,
  `dpkg`, `opkg`, `pip`, or `rpm`. `archive` shall extract archives, e.g.,
  of HTML documents on a web server. ([REQ-0608](../../requirements/06-deployment/0600-deployment.md), [REQ-0611](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6103] An install channel shall install the components that fit its
  method by their suffix and type of packaging, and skip the others. A
  package without a fitting component, or of a toolchain that is not in
  `toolchains` of the channel, shall be skipped without error. Packages
  without toolchain shall fit every channel. ([REQ-0608](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6104] The folder of an installation shall be built from
  `repository` and `root-path` like the folder of other channels of the
  remote service; `$PACKAGE` in `root-path` shall be replaced by the package
  name. The root and the home folder shall be refused. The installed version
  of each package shall be recorded in `<folder>/.rbbuild/<package>`.
  ([REQ-0608](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6105] An installation shall transfer the components, run
  `pre-install`, install with the method, and run `post-install` and
  `verify`. A failed `pre-install` shall change nothing. ([REQ-0608](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6106] With `rollback = 'copy'` (methods `archive` and `pip`), a
  failed installation shall restore the folder and run `post-install` for
  the previous version; after a first installation, the folder shall be
  removed. With `rollback = 'never'` (default), the failed installation
  shall stay. Both shall report the error. ([REQ-0608](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6107] Installing the version that is installed already shall need
  the permission `overwrite` or `delete`. ([REQ-0604](../../requirements/06-deployment/0600-deployment.md), [REQ-0605](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6108] The commands of a channel shall get `RBB_PACKAGE`,
  `RBB_VERSION`, `RBB_PREVIOUS_VERSION`, and `RBB_DIR`, and with `docker`
  also `RBB_IMAGE`. With `sudo = true`, all commands on the host shall run
  with `sudo -n`. ([REQ-0608](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6109] `docker` shall load and tag the image as `<image>:installed`,
  but not start a container. ([REQ-0608](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6110] With `-n`, an install channel shall only list the components
  that fit; nothing shall run on the host. ([REQ-0610](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6111] A profile in the configuration of the user shall be able to
  import the profile of the product, add install channels, and add them to
  `publish-also` of an imported channel. ([REQ-0609](../../requirements/06-deployment/0600-deployment.md))
