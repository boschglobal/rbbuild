<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Packaging with rbbuild

The sections are described in
[rbbuild.toml](../../user-manual/rbbuild.toml.md#packagingpkgname).

* [SPEC-5002] Each `[packaging.<name>]` section of another type than
  `python` shall create the component
  `<name>`: `plain` of a single file, `archive` of all matched files, and
  `auto` as `plain` for a single file, else as `archive`. `files` selects the
  files, with `strip` and `dest` for the paths in the archive, and the
  variables `$OBJ`, `$STAGING`, and `$DOCUMENTATION`; `exclude` removes
  files; `suffix` selects the archive format. An invalid section shall fail
  rbbuild. ([REQ-0501](../../requirements/05-packaging/0500-packaging-manifest-and-sbom.md))
