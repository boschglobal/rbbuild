<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Promote

The options of `promote` are described in
[promote](../../user-manual/promote.md).

* [SPEC-6201] `promote` shall copy a package version and, unless
  `--no-traverse` is given, its dependencies from the source to the
  destination channel of a channel map (`-m`, or a file with `-M`). A
  version that exists in the destination shall be skipped. ([REQ-0607](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6202] If both channels use the same service type and account,
  `promote` shall copy inside the service; otherwise, it shall download each
  component and upload it. The manifest shall name the destination channel.
  ([REQ-0607](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6203] `promote` shall promote a single package, all packages of the
  source channel (`-A`), or the packages of a list (`-i`, created with `-g`,
  optionally restricted with `--range`). With `--ignore-errors`, an error of
  one package shall not stop the others. ([REQ-0607](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6204] Promoting into an install channel shall install the package
  without its dependencies. `-A` and an install channel as source shall be
  refused. ([REQ-0608](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6205] With `-T`, `promote` shall tag the commits of the promoted
  packages in their git repositories on Bitbucket with the version.
  ([REQ-0607](../../requirements/06-deployment/0600-deployment.md))
* [SPEC-6206] (planned) `promote -T` shall also tag commits on GitHub.
  ([REQ-0607](../../requirements/06-deployment/0600-deployment.md))
