---
# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT
name: prepare-release
description: Prepare, build, or follow up a release of rbbuild according to the release checklist in CONTRIBUTING.md.
disable-model-invocation: true
argument-hint: "[prepare | build | next <version>]"
---

# Release of rbbuild

Follow the section "Releases" of [CONTRIBUTING.md](../../../CONTRIBUTING.md).
It is the only source of the steps: read it first, and do not work from memory.
The argument selects its part: `prepare`, `build`, or `next`. Without an
argument, determine the part from the changelog, the tags, and `main`, and
confirm it with the user.

## Rules

- Never publish: do not push tags, create GitHub releases, or upload to PyPI.
  Show these commands with the actual version and file names, and let the user
  run them. A version on PyPI cannot be replaced.
- Show commits before creating them. Changes reach `main` by pull request.
- Stop at the first failing step and report its output. Do not skip or weaken
  a check.
- Do not delete or move an existing tag.

## prepare

- Compare the changelog with `git log <last tag>..HEAD`. Report changes for
  users that are missing, and entries without a matching change. Propose the
  text; do not add minor fixes.
- Check that the changelog, `version` in `pyproject.toml`, and versions named in
  the documentation agree, and that `version` has no suffix `.devN` anymore.

## build

- Stop if `version` in `pyproject.toml` still has a suffix `.devN`:
  `RBB_PACKAGE_VERSION` would hide it.
- Work in a new temporary folder, never in the working tree of the user.
- Report the version, the commit, the file names, and their SHA-256 checksums,
  followed by the commands of "Publish".

## next

- Ask for the next version if it is not given. Add the suffix `.dev1` to it.
