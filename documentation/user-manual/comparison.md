<!--
SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# rbbuild and other tools

A product often needs one tool for its packages, one for its builds, one for the
SBOM, one for its requirements, and scripts between them. rbbuild covers this
whole way with one configuration and the same commands, **also across many
repositories**. It does not replace your build tools: it connects them.

This page compares rbbuild with the tools of each area (as of December 2026).


# At a glance

| Area | Other tools | With rbbuild |
|---|---|---|
| Packages and versions across repositories | Conan | [Channels](repository-services.md) on the storage you have |
| Build of C/C++ and Python | CMake, uv, Hatch, Bazel | Uses CMake and uv, with one set of commands |
| SBOM and licenses | Separate generators | Part of every package |
| Requirements and tests | StrictDoc, OpenFastTrace, Doorstop, Sphinx-Needs | [Checked with the tests](traceability.md) |
| Specifications for AI agents | Spec Kit, OpenSpec | [rbreq](rbreq.md) gives agents single items |
| Release and deployment | Scripts, CI jobs | [promote](promote.md) and install channels |

Each of these tools goes deeper in its own area. rbbuild is for projects that
need several areas to work together.


# Many repositories

This is what rbbuild was made for:

| Problem | rbbuild |
|---|---|
| Repositories need each other's results | Versioned binary packages in channels |
| Two libraries need different versions of a third | One version per package; conflicts are reported |
| "What is in this release?" | Manifest and SBOM with all dependencies |
| "What changed since the last one?" | [pkq](pkq.md) compares versions, down to commits and tickets |
| "Who is affected by this bug?" | `pkq -r` finds the packages that contain a library |
| "Is every requirement tested?" | A release checks the trace data of all its packages |
| Tested packages must not be rebuilt | `promote` copies them to the release channel |
| Each team has its own setup | Shared profiles with toolchains, servers, and channels |


# Packages and builds

| | rbbuild | Conan | Bazel | Hatch |
|---|---|---|---|---|
| Made for | Products from many repositories | C/C++ packages | One large repository | Python projects |
| Languages | C/C++, Python | C/C++ | Many | Python |
| You write | `rbbuild.toml` and your build files | A recipe per package | `BUILD` files | `pyproject.toml` |
| SBOM | For every package | Experimental | With extra rules | No |
| Requirements and tests | Yes | No | No | No |
| Public packages | PyPI; C/C++ from source archives | ConanCenter | Bazel Central Registry | PyPI |

* **Conan** is the better choice if you use many public C/C++ libraries.
* **Bazel** is the better choice if all code is in one repository and fast
  incremental builds matter most.
* **uv or Hatch** is enough for a single Python package. rbbuild builds projects
  with their backends, too, e.g., hatchling, setuptools, or scikit-build-core.


# Requirements and tests

rbbuild checks that requirements, specifications, and tests are linked. The
documents are plain Markdown files in the repository.

| | rbbuild | OpenFastTrace | StrictDoc | Doorstop | Sphinx-Needs |
|---|---|---|---|---|---|
| Format | Markdown | Markdown, reStructuredText | SDoc | YAML or Markdown | Sphinx |
| Checked with | The tests of the build | Own command | Own command | Own command | Sphinx build |
| Test results | Yes, for releases | No | Experimental | No | With an extension |
| Links from source code | No | Yes | Yes | File references | With an extension |
| Editing | Command line | Text editor | Web editor | Command line, GUI | Text editor |

* **With rbbuild**, no further tool is needed: `rbbuild -T` fails if a test or a
  link is missing. Repositories exchange their trace data as versioned
  packages, and a release is checked as a whole.
* **The other tools** are stronger at links from source code. OpenFastTrace and
  Doorstop also report changed items within a repository, and StrictDoc
  exchanges ReqIF files. rbbuild has no tool qualification for regulated
  projects.

## With AI coding agents

[Spec Kit](https://github.com/github/spec-kit) and
[OpenSpec](https://github.com/Fission-AI/OpenSpec) guide an agent from an idea to
the code. rbbuild checks the result: with fixed rules, so the same files always
give the same answer, and CI can fail on it. Both fit together.

[rbreq](rbreq.md) shows an agent only the items it needs instead of whole
documents. See [AI coding assistants](ai-assistants.md) for ready-to-use rules.


# Limits

* There is no public index for C/C++ packages: they come from your own channels.
* Wheels with compiled code are not `manylinux` wheels. For PyPI, use
  [cibuildwheel](https://cibuildwheel.pypa.io/).
* rbbuild does not cache builds across repositories: they exchange packages
  instead.


# Links

[Conan](https://conan.io/), [Bazel](https://bazel.build/),
[Hatch](https://hatch.pypa.io/), [uv](https://docs.astral.sh/uv/),
[OpenFastTrace](https://github.com/itsallcode/openfasttrace),
[StrictDoc](https://github.com/strictdoc-project/strictdoc),
[Doorstop](https://github.com/doorstop-dev/doorstop),
[Sphinx-Needs](https://github.com/useblocks/sphinx-needs)
