<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Packaging, manifest, and SBOM

* [REQ-0501] The rbbuild suite shall create the packages of a repository
  from the results of its build tools, e.g., archives of components, Python
  wheels, and container images. A package may combine the results of several
  build tools.
* [REQ-0502] The components of a package shall be separable by purpose,
  e.g., runtime files and development files, so that consumers can install
  only what they need.
* [REQ-0503] Every package shall contain a manifest in the native format of
  the rbbuild suite, which the rbbuild suite also reads. It shall name
  everything needed to trace the package to its sources and dependencies
  ([REQ-0006](../0000-general.md)) and to reuse it as a dependency.
* [REQ-0504] Every package shall contain an SBOM in a standard format,
  generated from the manifest, for tools outside the rbbuild suite, e.g., to
  meet legal requirements for commercial products such as the EU Cyber
  Resilience Act.
* [REQ-0505] The manifest and the SBOM shall name the licenses and the
  copyright of the package and of its dependencies. The rbbuild suite shall
  list them for a repository.
* [REQ-0506] The manifest and the SBOM shall name the supplier of a package
  and how each dependency is used, e.g., linked statically or dynamically,
  run as a separate program, or embedded as source.
* [REQ-0507] A package that is derived from another one, e.g., a modified
  OSS package, shall name its origin.
* [REQ-0508] Components transferred over a network shall be checked against
  the checksums of the manifest.
* [REQ-0509] The rbbuild suite shall support the clearing of OSS license
  obligations with an OSS scan service: scans of the sources of a package,
  checks that the dependencies of a package are cleared, also for software
  of third-party suppliers, and reports.
* [REQ-0510] Wrong or missing data of a dependency, e.g., its licenses or
  identifiers, shall be correctable in the repository that uses it, in the same
  way for the dependencies of all build tools and package managers.
* [REQ-0511] Third-party software that the rbbuild suite does not install shall
  be declarable as a dependency, so that the manifest and the SBOM are
  complete.
* [REQ-0512] The SBOM shall identify the components so that other tools can
  find their known vulnerabilities.
