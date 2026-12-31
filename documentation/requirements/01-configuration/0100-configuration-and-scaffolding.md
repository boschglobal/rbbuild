<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Configuration and scaffolding

* [REQ-0101] A repository shall be configured in one file. Where the
  language has a standard project file, e.g., for Python, the configuration
  shall be part of it and reuse its metadata.
* [REQ-0102] Profiles shall be distributed and versioned independently of
  the rbbuild suite and the repositories. A developer shall be able to use a
  profile from its sources.
* [REQ-0103] A profile shall be able to import another profile and override
  its settings.
* [REQ-0104] A profile shall contain all settings that are specific to an
  organization or a group of repositories.
* [REQ-0105] The rbbuild suite shall contain a profile that works without
  any organization, with channels on the local machine.
* [REQ-0106] The manifest and the SBOM of every package shall name the tools
  used for its build, including the profile, with their versions.
* [REQ-0107] A tool shall read and write the settings of the user and list
  the profiles. It shall hide credentials in its output by default.
* [REQ-0108] The rbbuild suite shall create the configuration files of a new
  repository, e.g., for the build, CI, and container images, so that it
  starts with a working configuration. Profiles shall be able to adapt these
  files to an organization.
* [REQ-0109] CI shall be able to override settings with environment
  variables, e.g., the channel and the toolchain.
* [REQ-0110] The configuration of a repository shall be able to override the
  settings of the profile.
* [REQ-0111] Repositories that declare their dependencies in the files of
  earlier versions of rbbuild, e.g., `deps.json`, shall keep working.
* [REQ-0112] The tools that work on a repository shall take their settings from
  the repository, so that every developer and CI use the same ones without
  options. The tools that work on channels, packages, or the settings of the
  user shall work in every folder, and a repository in this folder shall not
  change their settings.
