<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Channels, actions, and linked channels

Status: implemented. Ticket: [#17](https://github.com/boschglobal/rbbuild/issues/17).
Builds on [install channels](install-channels.md).

## Problem

The selected channel controls several actions and tools:

| Action or tool | Role of the selected channel |
|---|---|
| `rbbuild -F` (fetch) | Source of dependencies, extended by `redirect-repos` |
| `rbbuild -p` (package) | `development = true` gives the version a `.devN` suffix |
| `rbbuild --publish` | Destination of the package |
| `rbbuild --delete` | Channel that a package is deleted from |
| `pkq` | Channel that is queried and downloaded from |
| `promote` | Source and destination are named explicitly |

A channel is a named place in a remote service (`repository` and
`root-path`, or a folder on a host) with rules for its use (permissions,
development versions, and branch patterns). A development, test, or release
build has one source of dependencies but may have several destinations,
e.g., a repository and a staging host. Today, a build reads from and
publishes to the same single channel. This needs:

- one channel as source for reading,
- further channels for publishing,
- a definition of what each channel type does in each action, in particular
  for install channels, which can only be written.

## Context

rbbuild serves products of dozens or hundreds of repositories. A setting
that each repository must carry is expensive to introduce and to keep
consistent. Settings that apply to a product therefore belong in its
profile, not in the project files of each repository.

## Principles

| # | Principle |
|---|---|
| P1 | A package is published complete. Repository channels get all components; components are never split over channels |
| P2 | An install channel tries all components and installs those that fit its method. The others are skipped, e.g., an RPM on a `pip` channel |
| P3 | An install channel is a sink: it can be published or promoted to, but never read. Later, installations may record metadata (e.g., manifests) or be queried with the package manager (e.g., pip), which may relax this |
| P4 | Product-wide configuration is in the profile |
| P5 | Deployments that need more than a channel offers (e.g., approvals, or an order across packages) are done by a repository of their own that consumes the packages of other builds |

## Use cases

| # | Use case | Example |
|---|---|---|
| U1 | Development builds | Feature branches: dependencies from and publishing to the development repository, version `.devN` |
| U2 | Test builds with staging | `develop`, `release/*`: test repository, package installed on a staging host |
| U3 | Release builds | `main` or a tag: release repository without overwrite |
| U4 | Repository and host | Documentation is published to Artifactory (complete package) and installed on a web server |
| U5 | Device of a developer | A plain `rbbuild --publish` also installs on the own device; the device is configured per user |
| U6 | Explicit selection | CI or a user selects the channel: `-C test`, `RBB_CHANNEL=release` |
| U7 | Deployment repository | A repository consumes released packages and installs them on production hosts with `promote` |
| U8 | Profile of a product | Hundreds of repositories use the same profile |

## Channel types and actions

| Action | Repository channel (`rbbuild`, `plain`, `pypi`) | Install channel |
|---|---|---|
| Source of dependencies (fetch) | yes | error |
| Target of `redirect-repos` | yes | error |
| Prefix of a dependency (`channel:package`) | yes | error |
| `.devN` versions (`development`) | yes | not applicable |
| `rbbuild --publish` | uploads the complete package | installs the fitting components |
| `rbbuild --delete` | yes | error |
| `promote` source | yes | error |
| `promote` destination | copies the complete package | installs the fitting components |
| `pkq` (list, query, download) | yes | error |

An error means that the action is not supported by install channels yet
(P3). Methods may implement actions later, e.g., `--delete` on a `pip`
channel with `pip uninstall`.

A selection (`-C`, `RBB_CHANNEL`, `branch-pattern`, or the default channel)
that names only install channels takes dependencies from the default
channel. All other reads of an install channel are errors. Before, `pkq` and
`redirect-repos` silently used the default channel instead.

## Options

### A. Flat channels

Each destination is a channel with the same `branch-pattern`.

- No new entry.
- Selecting all destinations of a build explicitly needs all names
  (`-C test,docs-staging`).
- Every destination repeats the branch patterns.

### B. Publish rules

A new table maps branches to channels:

```toml
[[profile.publish]]
branch   = ['develop', 'release/*']
channels = ['test', 'docs-staging']
```

- One place shows the routing.
- Applies to the branch only. `-C`, `RBB_CHANNEL`, and the default channel
  bypass it, unless rules get names, which would be a second namespace
  next to channels.

### C1. Linked channels

A channel lists channels that are published together with it:

```toml
[profile.channels.test]
type           = 'rbbuild'
remote-service = 'artifactory'
repository     = 'test'
branch-pattern = ['develop', 'release/*']
redirect-repos = ['release']        # read: searched if a package is not found
publish-also   = ['docs-staging']   # write: published together with this channel
```

- All selection paths keep their meaning, because they name one channel:
  `-C test`, `RBB_CHANNEL=test`, `branch-pattern`, and the default channel.
- The channel stays the source for reading; existing channel names stay
  valid.
- Mirrors `redirect-repos`: a list of channel names on the channel, one for
  reading and one for writing.

### C2. Group channels

A channel type `group` lists channels and has no repository.

- Same coverage for publishing as C1.
- A group cannot be read. Fetch, `pkq`, and `promote` need a repository
  channel, so a build needs two names (`release` and the group), or groups
  need rules to resolve one member.

### Not considered: configuration in each repository

Mapping components or channels in the project files contradicts P1 (no
split) and P4 (product-wide settings in the profile).

### Evaluation

| | A | B | C1 | C2 |
|---|---|---|---|---|
| U1 development builds | ✓ | ✓ | ✓ | ✓ |
| U2 test builds with staging | ✓ | ✓ | ✓ | ✓ |
| U4 repository and host | ✓ | ✓ | ✓ | ✓ |
| U5 device with plain publish | lists | ✗ | ✓ | ✓ |
| U6 explicit selection | lists | ✗ | ✓ | ✓ |
| One name for reading and writing | ✗ | ✗ | ✓ | ✗ |
| New concepts | none | rule table | one entry | channel type |

## Specification

C1 with the entry `publish-also`, the channel types and actions as specified
above, and a reworked `branch-pattern`.

### Linked channels, aligned with `redirect-repos`

| | `redirect-repos` (exists) | `publish-also` (new) |
|---|---|---|
| Purpose | Read: channels searched if a package is not found | Write: channels published together with this channel |
| Used by | fetch, `pkq` | `rbbuild --publish` |
| Allowed targets | repository channels | repository and install channels |
| Depth | one level: the redirect targets' own redirects are not followed | one level: a target with its own `publish-also` is an error, which also rules out cycles |
| Not used by | `rbbuild --publish`, `promote` | fetch, `pkq`, `promote` |

`redirect-repos` contains channel names, despite its name; the documentation
states this.

### Rules

1. **Selection.** The selected channel is chosen as before: `-C`,
   `RBB_CHANNEL`, the channel whose `branch-pattern` matches, else the
   default channel. It is used by all actions as described in
   [Problem](#problem).
2. **Expansion.** `rbbuild --publish` publishes to the selected channel and
   its `publish-also` channels. With `-C a,b`, to the channels of all named
   channels; duplicates are removed.
3. **`branch-pattern`.**
   - Patterns match the project branch: `BRANCH_NAME` (CI checkouts, and the
     tag of tag builds in Jenkins), else the branch of the git checkout.
   - At most one channel may match a branch; several matches are an error.
     Several destinations use `publish-also` instead. This replaces "all
     matching channels" (an incompatible change, accepted because
     `branch-pattern` is new).
4. **Components.**
   - Repository channels get the complete package (P1). `--components`
     selects what is fetched; it does not restrict publishing.
   - Install channels try all components and skip those that do not fit
     the method (P2). The fit uses the suffix and the type of packaging of
     each component, which the manifest records (`type`: `archive`, `plain`,
     `python`, or `docker`), see
     [install channels](install-channels.md#components).
   - Channels have no `components` entry.
5. **Version.** The first repository channel determines the version
   (`development`, and the bump on a version conflict). All repository
   channels of a publish must have the same `development` value.
6. **Order.** Repository channels first, in the order of the expansion, then
   install channels. All permissions are checked first. The first error
   stops; finished channels stay (no rollback across channels).
7. **Install channels are sinks** (P3), see
   [Channel types and actions](#channel-types-and-actions).
8. **`promote` is unchanged.** It copies packages from one channel to
   another, ignores `publish-also`, and installs if its destination is an
   install channel.

### Example

```toml
[settings]
channel = 'development'

[profile.channels.development]
type           = 'rbbuild'
remote-service = 'artifactory'
repository     = 'dev'
development    = true
redirect-repos = ['release']

[profile.channels.test]
type           = 'rbbuild'
remote-service = 'artifactory'
repository     = 'test'
branch-pattern = ['develop', 'release/*']
redirect-repos = ['release']
publish-also   = ['docs-staging']

[profile.channels.release]
type           = 'rbbuild'
remote-service = 'artifactory'
repository     = 'release'
permissions    = 'upload'
branch-pattern = ['main', 'v*']

[profile.channels.docs-staging]
type      = 'install'
host      = 'staging'
method    = 'archive'
root-path = '$PACKAGE'
```

| Build | Command | Dependencies from | Published to |
|---|---|---|---|
| Feature branch | `rbbuild --publish` | `development`, `release` | `development` (`.devN`) |
| `develop` | `rbbuild --publish` | `test`, `release` | `test`; archives installed on staging |
| `main` or tag `v1.2.3` | `rbbuild --publish` | `release` | `release` |
| Any branch | `rbbuild --publish -C test` | `test`, `release` | as for `develop` |
| Device | `rbbuild --publish -C mydevice` | default channel | install only |

### Device of a developer (U5)

The user selects an own profile (`rbbconf -s settings.profile=my-device`)
that imports the profile of the product, defines the device, and links it to
the default channel. Profiles merge tables, so the imported channel only
gets the additional entry:

```toml
# ~/.config/rbbuild/profiles/my-device/my-device.toml
[profile]
import = 'myproduct'

[profile.channels.development]
publish-also = ['mydevice']

[profile.channels.mydevice]
type   = 'install'
host   = 'mydevice'
method = 'opkg'
```

On a feature branch, `rbbuild --publish` then publishes to `development`
and installs on the device. Without an own profile, `RBB_CHANNEL=mydevice`
or `-C development,mydevice` selects the device.

### Deployment repository (U7)

Installing on production hosts often needs a selection of packages and
versions, approvals, or an order across packages (P5). A repository of its
own handles this: its CI installs released packages with
`promote -m release:production mywebapp-1.2.3`. The repositories of the
product stay unaware of production hosts.

`publish-also` with an install channel installs every package published to
the channel that has fitting components. In a profile used by many
repositories (U8), link install channels only where this is intended, e.g.,
a staging host with `root-path = '$PACKAGE'`; else use a deployment
repository.

## Changes to the previous behavior

| Topic | Before | Now |
|---|---|---|
| Several matching `branch-pattern` | all channels are used | error |
| Branch for `branch-pattern` | git checkout | `BRANCH_NAME`, else git checkout |
| Several destinations | `-C a,b` or several matches | `publish-also` (`-C a,b` stays) |
| `--components` with publish | restricted the published components | not applied to publishing |
| Fit of a component | file suffix | suffix and type of packaging (manifest) |
| `pkq`, `redirect-repos`, and dependency prefixes with install channels | silent fallback to the default channel | error |
| `rbbuild --delete` on install channels | deleted in the folder of the remote service | error |
| Keys in configuration files | mixed (`remote_service`, `auth-method`) | dashes (`remote-service`); underscores accepted |

## Decisions

| # | Question | Decision |
|---|---|---|
| Q1 | Name of the entry | `publish-also` |
| Q2 | `branch-pattern` on channels or a central table branch → channel | On channels |
| Q3 | Tag builds outside CI (detached HEAD without `BRANCH_NAME`) | Default channel; CI sets `BRANCH_NAME` or `RBB_CHANNEL` |
| Q4 | Keep `-C a,b` | Yes, for explicit combinations, e.g., `-C release,mydevice` |
| Q5 | Type of a component in the manifest | Field `type`: how the file is consumed (`archive`, `plain`, `python`, `docker`), set by the build tool; CMake sets `archive` by suffix |
| Q6 | Spelling of keys | Dashes in all configuration files; underscores accepted as aliases |

## Tests

- `publish-also` is one level deep, which rules out cycles: `a → b → a` and
  `a → b → c` are errors (`test_install_channels.py`).
- Several matching `branch-pattern` entries are an error; `BRANCH_NAME` is
  honored.
- Reads of install channels (`pkq`, `redirect-repos`, dependency prefixes,
  `--delete`) are errors.
