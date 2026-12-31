<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Tools and environment

## Credentials

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-0007](../../specification/00-suite/0000-suite.md)
* Why: repositories and profiles are shared, e.g., in git or as installed
  packages, so credentials in them are disclosed. CI jobs pass their
  secrets in the environment and often have no user configuration.
* How:
  * `[service.<name>]` and `[profile.services.<name>]` with `credentials`
    are an error in all files except the user configuration. An error
    instead of a warning, so that the secret is noticed and removed.
  * `RBB_CREDENTIALS` is read also without user configuration. Its names are
    checked against the remote services of the profile once the profile is
    loaded, because a typo would otherwise go unnoticed. Before, a name
    needed a `[service.<name>]` section in the user configuration, and the
    variable was ignored without user configuration.


## CI services

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-0006](../../specification/00-suite/0000-suite.md)
* Why: the class for GitHub Actions existed, but its type was not
  registered, so a profile could only name Jenkins jobs.
* How: the type `github_actions` is registered. The job URL is built from
  the variables that GitHub Actions sets; the URL of the remote service is
  not used.


## Platforms

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-0012](../../specification/00-suite/0000-suite.md) to [SPEC-0015](../../specification/00-suite/0000-suite.md)
* Why: the test suite runs regularly on Ubuntu 26.04 with Python 3.14 only.
* How: only these are mandatory; Ubuntu 24.04, Windows 11, and macOS are
  experimental until the suite runs on them regularly. The installation is
  tested editable, as in the developer setup, because the test must not need
  the network.


## Tools as an extra

* Tickets: [#38](https://github.com/boschglobal/rbbuild/issues/38)
* Specification: [SPEC-0020](../../specification/00-suite/0000-suite.md) to [SPEC-0022](../../specification/00-suite/0000-suite.md)
* Why: uv, CMake, Ninja, Sphinx, and ruff are nine tenths of an installation
  of rbbuild. They are often installed already, and a project that only uses
  the build backend of rbbuild needs none of them.
* How:
  * One extra `tools`, not one per language: they are only installed in the
    environment of rbbuild, not in that of a project, so unused ones do no
    harm.
  * `PATH` comes first, as before, so that the user decides which program is
    used. The versions of programs in `PATH` are not checked.
  * The group `dev` repeats the extra, because `rbbuild -FI` installs groups,
    but no extras.


## Licenses of dependencies

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-0016](../../specification/00-suite/0000-suite.md)
* Why: rinohtype, which built the PDFs of Sphinx documents, is under the
  AGPL-3.0, whose obligations conflict with the MIT license of rbbuild.
* How:
  * Sphinx documents are built with the LaTeX builder of Sphinx and
    `lualatex`, which pandoc documents already need, with the same fonts
    and paper size. rbbuild runs `lualatex` and `makeindex` itself, because
    `latexmk` and `xindy` are often not installed.
  * A test checks the license metadata of all installed dependencies,
    including the extra `ui`, against a list of permissive licenses and the
    LGPL (PySide6). docutils is an exception: its GPL only covers its Emacs
    mode, which is not installed.
