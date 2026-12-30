<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Manifest

The attributes of dependency entries are described in
[deps.json](../../user-manual/deps.json.md#sbom-attributes), the fields of
`[project]` in [rbbuild.toml](../../user-manual/rbbuild.toml.md#project),
and the supplier and the CI service of a profile in
[rbbconf](../../user-manual/rbbconf.md).

* [SPEC-5101] `rbbuild -p` shall write the manifest `manifest.json` to the
  build folder. It shall name the package, its version, toolchain, and
  channel, its components with their SHA-1 checksums, the build tools with
  their versions, and the manifests of the installed dependencies. rbbuild
  shall publish it as `<package>-<version>[-<toolchain>]-manifest.json`.
  ([REQ-0503](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5102] The manifest shall name the git repository, the commit, and
  the branch of the sources, and the URL of the CI job. ([REQ-0503](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5103] The manifest shall name the licenses and the copyright of the
  package, taken from `license`, `authors`, and `maintainers` of
  `[project]` for all build tools, and those of each dependency, taken from
  its manifest or from the attributes of its entry. The attributes of an
  entry override the manifest of the dependency. ([REQ-0505](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5104] `rbbuild --licenses` shall list the licenses and the copyright
  of the package and of each dependency once. ([REQ-0505](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5105] The manifest shall name the supplier of the package, taken
  from the profile, and the supplier, the component type, the CPE, and the
  integration type of each dependency, taken from its manifest or from the
  attributes of its entry. ([REQ-0506](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5106] The manifest shall name the ancestors of a package, given as
  PackageURLs or package entries. ([REQ-0507](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5107] Components downloaded from a remote service shall be checked
  against the checksums of the manifest; a mismatch shall fail rbbuild.
  Components of local file services are not checked. ([REQ-0508](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5108] The manifest shall name the version of its format as
  `json_version`. A change that earlier versions of rbbuild would misread
  shall increase it. ([REQ-0503](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
* [SPEC-5109] rbbuild shall read manifests of all earlier format versions from
  2 on, so that packages published with an earlier version of rbbuild remain
  usable as dependencies. A manifest of version 1 shall be skipped, and one of
  a later version than that of rbbuild shall be read, both with a warning.
  ([REQ-0503](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
