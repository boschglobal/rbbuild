<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Deployment: channels, publish, promote, and install

* [REQ-0601] The rbbuild suite shall store packages in channels of remote
  services, e.g., Artifactory, Amazon S3 and compatible services, Google
  Drive, a folder on a host reached by SSH, or a local folder. Further
  service types shall be addable by plugins.
* [REQ-0602] Channels shall also be able to hold files that are not built by
  rbbuild, e.g., plain files or a PyPI repository, so that they can be used
  as dependencies. Single files shall be uploadable as a package.
* [REQ-0603] The channel of a build shall be selected by its branch, e.g.,
  for development, test, or release builds in CI, or explicitly by the user.
  Packages published to a development channel shall have development
  versions.
* [REQ-0604] A package shall be published complete: all its components and
  its manifest. A published version shall only be overwritten if the channel
  allows it.
* [REQ-0605] A channel shall be able to restrict what may be done in it,
  e.g., read only, upload, overwrite, or delete.
* [REQ-0606] A build shall be able to publish to several channels at once,
  e.g., a repository and a staging host. It shall read its dependencies from
  one channel, which can fall back to further channels.
* [REQ-0607] Published packages shall be promotable from one channel into
  another without a rebuild, also between different services.
* [REQ-0608] Packages shall be installable on hosts and devices with their
  package managers, e.g., archives, container images, wheels, and DEB, IPK,
  and RPM packages. A failed installation shall be detectable and
  reversible.
* [REQ-0609] A developer shall be able to install on their own device by
  their user configuration, without changes to the repository or the
  profile.
* [REQ-0610] Publishing, promoting, and deleting shall support a dry run
  that shows what would change.
* [REQ-0611] Documents, e.g., HTML, shall be publishable on a web server.
* [REQ-0612] Python packages shall be publishable on PyPI and on other Python
  package indexes.
