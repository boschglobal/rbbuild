<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Channels and publishing

The entries of channels and remote services are described in
[Repository services](../../user-manual/repository-services.md).

* [SPEC-6001] A channel shall have one of the types `rbbuild` (packages with
  a manifest per toolchain), `plain` (any files; the manifest is generated
  from the files of a version), `pypi` (a PyPI repository of Artifactory, or a
  package index, see [SPEC-6018](6000-channels.md)),
  `install` (see [install channels](../61-install-channels/6100-install-channels.md)),
  or a type of a plugin. ([REQ-0601](../../requirements/06-deployment/0600-deployment.md), [REQ-0602](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6002] A channel shall be stored in a remote service of the type
  `artifactory`, `s3` (also S3-compatible services), `google_drive`, `ssh`,
  `local_file_service`, `pypi`, or a type that a plugin package registers. A plugin
  type with the name of a built-in type shall replace it. ([REQ-0601](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6003] The selected channel shall be, in this order: the channels of
  `-C` (also `-C a,b`), of `RBB_CHANNEL`, the channel whose `branch-pattern`
  matches the branch, or the default channel `settings.channel`. The branch
  is `BRANCH_NAME` (set by CI, also to the tag of tag builds), else the
  branch of the git checkout. If several channels match the branch, the
  build shall stop with an error. ([REQ-0603](../../requirements/06-deployment/0600-deployment.md), [REQ-0109](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-6004] A channel with `development = true` shall give the versions of
  the packages built for it the suffix `.devN` and the abbreviated branch as
  local version, e.g., `1.2.3.4.dev1+rbbuild.1234`. If `version` of the
  project already has a suffix `.devN`
  ([SPEC-3207](../32-versions/3200-versions.md)), it shall be kept and not
  added again. ([REQ-0603](../../requirements/06-deployment/0600-deployment.md), [REQ-0210](../../requirements/02-dependencies/0200-dependencies.md))
* [SPEC-6005] `rbbuild --publish` shall publish to the selected channels and
  their `publish-also` channels, without duplicates. A channel listed in
  `publish-also` must not have `publish-also` itself. ([REQ-0606](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6006] Dependencies shall be read from the first selected repository
  channel, or from the default channel if only install channels are
  selected. If a package is not found, the channels of its `redirect-repos`
  shall be searched, without following their own `redirect-repos`.
  ([REQ-0606](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6007] A repository channel shall get the complete package: all
  components and the manifest. `--components` shall not restrict
  publishing. ([REQ-0604](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6008] If the version already exists in a repository channel,
  `rbbuild --publish` shall add or increment a fifth version number,
  package again, and publish the new version. ([REQ-0604](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6009] (planned) A repository channel with the permission
  `overwrite` shall replace a version that exists. ([REQ-0604](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6010] The permissions of a channel shall be, from lowest to highest,
  `read`, `upload`, `overwrite`, and `delete` (default). Publishing,
  uploading, and promoting into a channel shall need `upload` or higher,
  deleting `delete`. A channel with `publish = false` shall only be
  published or uploaded to with `--force`; promoting is not affected.
  ([REQ-0605](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6011] `rbbuild --publish` shall check the permissions of all
  channels first, then publish to the repository channels, then to the
  install channels. The first repository channel shall determine the
  version; all repository channels of a publish must have the same
  `development` value. The first error shall stop the publish; channels
  that are done stay. ([REQ-0606](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6012] Install channels shall only be written: using one to fetch
  dependencies, in `redirect-repos`, as prefix of a dependency, with `pkq`,
  with `--delete`, or as the source of `promote` shall be an error.
  ([REQ-0606](../../requirements/06-deployment/0600-deployment.md), [REQ-0608](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6013] `rbbuild --publish` shall run after all other actions of the
  same call, so that `rbbuild -p --publish` publishes the new package.
  ([REQ-0604](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6014] `rbbuild --upload [<channel>:]<pkg>-<version> <files>` shall
  publish the files as components of a package. ([REQ-0602](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6015] `rbbuild --delete` shall delete a version of a package from a
  repository channel. ([REQ-0605](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6016] With `-n`, `rbbuild --publish`, `rbbuild --delete`, and
  `promote` shall only show what they would change. ([REQ-0610](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6017] A repository channel shall store the files of a package
  version in `<root-path>/<name>/<version>/`, named
  `<name>-<version>[-<toolchain>]-<component>.<suffix>`, with the manifest
  `<name>-<version>[-<toolchain>]-manifest.json`. Packages without toolchain
  shall have no toolchain in their file names. Plain components shall keep
  the name of their file. ([REQ-0601](../../requirements/06-deployment/0600-deployment.md), [REQ-0503](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-6018] A channel of the type `pypi` whose remote service has the type
  `pypi` shall be a package index: `url` of the service is its upload URL, and
  `index-url` the URL of its simple index. `rbbuild --publish` shall upload the
  wheels and source distributions of the package to it with `uv publish`, but
  no other components and no manifest. A package without wheels and source
  distributions shall be an error.
  ([REQ-0612](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6019] The credentials of a package index shall be passed to uv in the
  environment, not as arguments. Without credentials, uv shall be able to use
  trusted publishing.
  ([REQ-0612](../../requirements/06-deployment/0600-deployment.md),
  [REQ-0005](../../requirements/0000-general.md))
* [SPEC-6020] Files that a package index already has shall be skipped if they
  are identical, else be an error. Unlike in [SPEC-6008](6000-channels.md), the
  version shall not be changed.
  ([REQ-0612](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6021] Publishing a version with a local part, e.g.,
  `1.2.3.4.dev1+main`, to a package index shall be an error before any channel
  is changed. ([REQ-0612](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6022] A package index shall only be written, like an install channel
  ([SPEC-6012](6000-channels.md)), except for entries with `pkg:pypi`
  ([SPEC-2304](../23-language-packages/2300-language-packages.md)). `rbbuild --publish` shall publish to it
  after the repository channels and before the install channels.
  ([REQ-0612](../../requirements/06-deployment/0600-deployment.md),
  [REQ-0606](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6023] The profile `standalone` shall contain the channel `pypi` for
  PyPI, and `testpypi` for [TestPyPI](https://test.pypi.org), where uploads can
  be tried. They shall only be used if they are selected.
  ([REQ-0612](../../requirements/06-deployment/0600-deployment.md))
