<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Channels and publishing

## Principles of channels

* Tickets: [#17](https://github.com/boschglobal/rbbuild/issues/17)
* Specification: [SPEC-6005](../../specification/60-channels/6000-channels.md), [SPEC-6007](../../specification/60-channels/6000-channels.md), [SPEC-6012](../../specification/60-channels/6000-channels.md)
* Why: rbbuild serves products of dozens or hundreds of repositories. A
  setting that each repository must carry is expensive to introduce and to
  keep consistent.
* How:
  * Settings that apply to a product are in its profile, not in the project
    files of each repository. Mapping components or channels in the project
    files was rejected for this reason.
  * A package is published complete; its components are never split over
    channels.
  * An install channel is a sink: it is published or promoted to, but never
    read. Installations may record metadata later, e.g., manifests, or be
    queried with the package manager, which may relax this.
  * Deployments that need more than a channel offers, e.g., approvals or an
    order across packages, are done by a repository of their own. Its CI
    installs released packages with `promote`, so the repositories of the
    product stay unaware of production hosts.


## Several destinations: `publish-also`

* Tickets: [#17](https://github.com/boschglobal/rbbuild/issues/17)
* Specification: [SPEC-6003](../../specification/60-channels/6000-channels.md), [SPEC-6005](../../specification/60-channels/6000-channels.md), [SPEC-6006](../../specification/60-channels/6000-channels.md), [SPEC-6011](../../specification/60-channels/6000-channels.md)
* Why: a build has one source of dependencies, but may have several
  destinations, e.g., a repository and a staging host. Before, a build read
  from and published to the same single channel.
* How:
  * A channel lists the channels that are published together with it
    (`publish-also`), as it lists the channels that are read after it
    (`redirect-repos`). All ways of selecting a channel (`-C`,
    `RBB_CHANNEL`, `branch-pattern`, and the default channel) keep their
    meaning, because they name one channel, which stays the source of
    dependencies.
  * Rejected alternatives:
    * Flat channels with the same `branch-pattern` for each destination:
      every destination repeats the patterns, and `-C` needs all names.
    * A table that maps branches to channels: `-C`, `RBB_CHANNEL`, and the
      default channel bypass it.
    * A channel type `group`: a group cannot be read, so a build needs two
      names, one to read and one to write.
  * `publish-also` is one level deep, which rules out cycles.
  * At most one channel may match a branch: several destinations use
    `publish-also`. This replaced "all matching channels", an incompatible
    change, accepted because `branch-pattern` was new.
  * The branch is `BRANCH_NAME` first, because CI checkouts are detached.
    Tag builds outside CI (detached, without `BRANCH_NAME`) use the default
    channel.
  * `-C a,b` stays for explicit combinations, e.g., `-C release,mydevice`.
  * Repository channels are published first and determine the version, so
    that a version conflict also changes the version for install channels.
    There is no rollback across channels.


## Development versions

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-6004](../../specification/60-channels/6000-channels.md), [SPEC-6017](../../specification/60-channels/6000-channels.md)
* Why: packages built from branches must not be taken for releases, and
  their versions shall name the branch. Versions follow
  [PEP 440](https://peps.python.org/pep-0440/), so that rbbuild and Python
  tools sort them alike.
* How: a channel with `development = true` adds `.dev1` and the branch as
  local version. The branch is abbreviated to its ticket key, e.g.,
  `RBBUILD-1234-my-ticket` to `RBBUILD-1234`; other characters than letters
  and digits become dots, and PEP 440 writes the local version in lower
  case, e.g., `1.2.3.4.dev1+rbbuild.1234`. The version folder of a channel
  is the version.


## Development versions of a project

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-3207](../../specification/32-versions/3200-versions.md), [SPEC-3208](../../specification/32-versions/3200-versions.md), [SPEC-6004](../../specification/60-channels/6000-channels.md)
* Why: channels belong to the profile of the user. Without a development
  channel, builds of unreleased code looked like releases, and
  `rbbuild --version`, which knows no channel, could not show the
  difference.
* How: `version` accepts `.devN` of PEP 440 instead of a key of rbbuild, so
  that other Python tools understand it, too.
  * A build is a development build if the project or the channel says so. A
    channel cannot remove the suffix, not even with `development = false`:
    a profile must not turn unreleased code into a release, and a suffix
    that was forgotten for a release is visible.
  * An installed rbbuild shows the version of its package as it is. Deriving
    it again would drop the suffix.
  * `--version` ignores `RBB_PACKAGE_VERSION`, which belongs to the project
    that is built.


## Version conflicts

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-6008](../../specification/60-channels/6000-channels.md)
* Why: a CI build may run again for the same commit and build number.
* How: on a conflict, a fifth version number is added (`.1`) or
  incremented, and the package is built again with `rbbuild -p`. The file
  names of CMake, pypa, and npm components and the version in generated C
  and C++ headers still carry the four-number version, which is set when
  CMake configures the build. This is accepted: the first four numbers
  identify the build, the fifth only tells the uploads apart.


## Components outside the build folder

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-6017](../../specification/60-channels/6000-channels.md)
* Why: `rbbuild --publish` runs in another call than `rbbuild -p` and
  reads the components from the folder of the manifest. A plain component
  outside the build folder, e.g., `files = ['image.tar']`, could be
  packaged, but not published.
* How: packaging copies such a file into the build folder. Its name is kept,
  because plain components keep the name of their file.


## Existing versions in promote

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-6201](../../specification/62-promote/6200-promote.md)
* Why: promoting a version that exists in the destination failed with a
  version conflict when the manifest was uploaded, although the documented
  behavior is to skip it.
* How: `promote` checks the names of the manifests of the version in the
  destination first and skips the package if its manifest exists. This
  works for all remote services, also when the components are copied inside
  a service.


## Keys of configuration files

* Tickets: [#17](https://github.com/boschglobal/rbbuild/issues/17)
* Specification: [SPEC-6001](../../specification/60-channels/6000-channels.md)
* Why: keys were spelled with underscores and dashes, e.g., `remote_service`
  and `auth-method`.
* How: all keys are written with dashes; the spelling with underscores is
  accepted as an alias.


## Permissions of every write

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-6010](../../specification/60-channels/6000-channels.md)
* Why: only `rbbuild --publish` and promoting into an install channel
  checked the permissions, so `rbbuild --upload` and `promote` wrote into
  a channel with `permissions = 'read'`.
* How: the repository manager checks the permission before every upload,
  promote, and installation; `rbbuild --publish` still checks all channels
  first ([SPEC-6011](../../specification/60-channels/6000-channels.md)). `publish = false` stays a setting of publishing and
  uploading only: a release channel is typically fed by `promote` alone.


## File names of uploaded files

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-6014](../../specification/60-channels/6000-channels.md), [SPEC-6017](../../specification/60-channels/6000-channels.md)
* Why: `rbbuild --upload` gave packages without toolchain the toolchain
  `none-any`, so their manifest was named `<name>-<version>-none-any-manifest.json`,
  unlike the packages of `rbbuild -p`.
* How: `--upload` sets only a toolchain that is not `none-any`, as
  `rbbuild -p` does.


## Plugins with the name of a built-in service type

* Tickets: [#33](https://github.com/boschglobal/rbbuild/issues/33)
* Specification: [SPEC-6002](../../specification/60-channels/6000-channels.md)
* Why: the code let plugins replace built-in service types, the developer
  manual said they cannot.
* How: plugins replace built-in types, so that an installed package can
  patch a service, e.g., for a server with a nonstandard API. Plugins are
  installed packages that run with the rights of rbbuild anyway.
