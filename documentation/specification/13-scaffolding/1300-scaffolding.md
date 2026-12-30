<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Files of a new repository

`rbbuild -g` and the templates are described in
[rbbuild](../../user-manual/rbbuild.md#single-shot-actions).

* [SPEC-1301] `rbbuild -g <path>` shall create `rbbuild.toml`,
  `Jenkinsfile`, and `tasks.json`, `CMakeLists.txt` if the folder has C or
  C++ sources, and `pyproject.toml` instead of `rbbuild.toml` if it has
  Python files. `--generate-files` shall select among these, `.gitignore`,
  and `Dockerfile`. Existing files shall not be overwritten. ([REQ-0108](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1302] A repository with C or C++ sources shall build and package
  with the created files. ([REQ-0108](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1303] `Dockerfile` shall add the image `[docker.app]` to the
  configuration of the repository, unless it defines an image. If the
  repository has no configuration, `rbbuild.toml` shall be created, too. ([REQ-0108](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
* [SPEC-1304] The files shall be created from Jinja2 templates, taken from
  the folder `templates` of the profile, then of the profiles it imports,
  then of rbbuild. An undefined variable shall be an error. The variables
  shall include `[profile.template-variables]` of the profile. ([REQ-0108](../../requirements/01-configuration/0100-configuration-and-scaffolding.md))
