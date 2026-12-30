<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Traceability across repositories

This example is a blueprint for projects that keep requirements, code, and
releases in separate repositories. It shows how to

* write requirements once and use them in several code repositories,
* check each repository on its own, and
* prove for a release that every requirement is implemented and tested.

If one repository is enough for your project, use the simpler example
[traceability](../traceability/README.md) instead. The rules for documents and
identifiers are the same and are described in
[traceability.md](../../user-manual/traceability.md).


# Overview

The example is a small room booking system. Each folder stands for a
repository of its own:

| Folder | Package | Contains | Items |
|---|---|---|---|
| [requirements](requirements) | `booking_requirements` | Requirements and shared interfaces | `REQ`, `IF` |
| [server](server) | `booking_server` | Specification, code, and tests of the server | `SRV` |
| [app](app) | `booking_app` | Specification, code, and tests of the app | `APP` |
| [release](release) | `booking` | Versions of all packages, system tests, accepted gaps | |

The repositories do not know each other's sources. Each one is built with
rbbuild and publishes a package to a channel, e.g., on Artifactory. Other
repositories depend on the package, like on any other package:

```
            requirements
           /     |      \
          v      |       v
       server    |      app
          \      |      /
           v     v     v
              release
```

The packages contain the component `trace`, the file `trace.json`. It lists
the items of the repository, their references, and the results of the tests.
rbbuild creates it with `rbbuild -T`.


# Try it

The example needs no server: the default profile `standalone` publishes to a
folder on your computer. Run the commands in this order:

```shell
(cd requirements && rbbuild -Tp --publish)
(cd server       && rbbuild -FITp --publish)
(cd app          && rbbuild -FITp --publish)
(cd release      && rbbuild -FITp)
```

The options are: install the dependencies (`-FI`), run the tests and the trace
check (`-T`), create the package (`-p`), and publish it.

The result is `release/obj/none-any/Testing/trace/trace.md`. This report lists
every requirement with the items that refine it, the tests, and their results.


# What each repository checks

`rbbuild -T` fails if there is a finding.

| Repository | Checks |
|---|---|
| requirements | The documents are correct, e.g., no identifier is used twice |
| server, app | The own tests pass; references to requirements exist and are not retired |
| release | Every requirement is refined or tested, all tests passed, and no reference is outdated |

A code repository does not need to cover all requirements. For example, the app
does not refine `REQ-0002`, because the server does. Only the release sees all
packages, so only the release can check the complete coverage.

A specification item without a test is no finding in a code repository, so that
the specification can be reviewed and merged before the code. The release
reports it.


# Configuration

## Requirements

[requirements/rbbuild.toml](requirements/rbbuild.toml) lists the documents, and
publishes `trace.json`:

```toml
[packaging.trace]
files = ['$OBJ/Testing/trace/trace.json']
```

Interfaces between components belong here, too, because several repositories
need them: `IF-1001` is implemented by the server and the app.

## Code

[server/rbbuild.toml](server/rbbuild.toml) depends on the requirements and uses
them in its own specification:

```toml
[[dependencies]]
deps       = ['booking_requirements components=trace build_only']
installdir = 'requirements'

[trace]
packages = ['booking_requirements']

[trace.documents.specification]
path    = 'doc/specification'
prefix  = 'SRV'
refines = ['booking_requirements:requirements', 'booking_requirements:interfaces']
tested  = true
```

* `build_only`: the requirements are not passed on to the users of the server
  package.
* `prefix`: each repository needs a prefix of its own, so that identifiers are
  unique in the release.
* Items of packages are referenced by their identifier only, e.g.,
  `(REQ-0002)`, without a link.

The example always uses the latest version of a package. In a real project,
select a version, e.g., `booking_requirements>=1.0,<2`.

## Release

[release/rbbuild.toml](release/rbbuild.toml) depends on all packages and checks
them together:

```toml
[trace]
packages    = ['booking_requirements', 'booking_server', 'booking_app']
consolidate = true

[trace.accepted-gaps]
REQ-0004 = 'Payment is planned for version 2.0'
```

`REQ-0004` is approved, but not implemented yet. Without the entry, the release
check fails. The entry makes this a visible decision, and the report shows it
with its reason. As soon as the requirement is implemented, rbbuild asks you to
remove the entry.

The system test in [release/test](release/test/test_system.py) uses the
published server and app together, and references requirements directly.


# Daily work

## Add a requirement

1. Add the requirement in the requirements repository, and have it reviewed:

   ```shell
   cd requirements
   rbreq -a 0000-booking --text "Users shall cancel a booking."
   ```

2. After the merge, the CI job publishes a new version of the package.
   Everything that is published from the main branch is approved.
3. In the code repository, update the dependency. Then add the specification
   and have it reviewed, before the code and the tests follow:

   ```shell
   cd server
   rbbuild -FI
   rbreq -a 1000-server --refines REQ-0005 --text "The server shall delete a booking."
   ```

4. The release fails until the requirement is implemented and tested, or listed
   in `accepted-gaps`.

## Try a requirement that is not approved yet

Publish a development version from the branch of the requirements repository,
and select it in the branch of the code repository with
[`localversion`](../../user-manual/rbbuild.toml.md). Do not merge this
dependency.

## Change a requirement

Assume that `REQ-0002` changes after the server was tested. The release then
reports that `SRV-1002` refers to an outdated text, even though all tests
passed: they verified the old requirement.

1. Show what changed, and which items and tests of the server are affected:

   ```shell
   cd server
   pkq booking_requirements --list    # the published versions
   rbreq -p booking_requirements-1.0.3180.0..1.1.3185.0
   ```

2. Install the new version with `rbbuild -FI`, adapt the specification, the
   code, and the tests, and publish the server.

The app does not refer to `REQ-0002`, so it needs no new version.

## Drop a requirement

Retire it in the requirements repository with `rbreq REQ-0003 --retire`. Each
code repository gets a finding for its references when it updates the
dependency.

## Find something

```shell
rbreq -s "free rooms"              # search in this repository and its packages
rbreq REQ-0003 --referenced-by     # what implements this requirement?
rbreq -G                           # what is missing?
rbreq -p booking_requirements      # list the items of a published package
```


# Use it in your project

1. Create the repositories. Start with the requirements and one code
   repository; the release repository can follow later.
2. Choose a prefix for each document, and never change it.
3. Set up a profile with your channel, see
   [repository services](../../user-manual/repository-services.md).
4. Let the CI job of each repository run the commands of [Try it](#try-it).
   Publish only from the main branch, so that a published version is a reviewed
   version.
5. Select the versions of all packages in the release repository. Its report is
   the proof for the release, and is published as component `report`.
