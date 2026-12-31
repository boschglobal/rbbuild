<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# User manual

## Tools

* [rbbuild](rbbuild.md): build, test, package, and publish a repository, with its
  configuration in [rbbuild.toml](rbbuild.toml.md)
* [pkq](pkq.md): query channels, compare versions, and find reverse dependencies
* [promote](promote.md): copy packages between channels
* [rbbconf](rbbconf.md): profiles, channels, services, and credentials
* [rbreq](rbreq.md): query, test, and edit requirements and specifications
* [rbfoss](rbfoss.md): scan open source software with FossID
* `rbbuild-gui`: browse packages, and edit dependencies and SBOM metadata


## Topics

* [Channels and repository services](repository-services.md)
* [Traceability](traceability.md) of requirements, specification, and tests
* [AI coding assistants](ai-assistants.md)
* [Plugins](plugins.md)
* [Bash completion](bash_completion.md)
* [rbbuild and other tools](comparison.md)
* [deps.json](deps.json.md) (deprecated)


## Installation in a virtual environment

rbbuild needs Python 3.14 or newer. The [README](../../README.md) shows the
installation with `uv tool install`. rbbuild can also be installed into a virtual
environment, e.g., to use several versions.

A *venv* (virtual environment) is a dedicated folder for your rbbuild installation.
Multiple installations with different versions are possible. In this text, it is assumed that
`.cache/rbbuild` is your rbbuild venv path.

**Linux**
```bash
uv venv ~/.cache/rbbuild
source ~/.cache/rbbuild/bin/activate

# To use rbbuild CLI programs outside a venv, update PATH permanently
echo 'export PATH=$HOME/.cache/rbbuild/bin:$PATH' >> ~/.bashrc
source ~/.bashrc
```

**Windows (PowerShell)**
```powershell
uv venv ~/.cache/rbbuild
~/.cache/rbbuild/Scripts/Activate.ps1

# To use rbbuild CLI programs outside a venv, update PATH permanently
[System.Environment]::SetEnvironmentVariable('PATH', "$([System.Environment]::GetEnvironmentVariable('PATH','User'));$env:USERPROFILE\.cache\rbbuild\Scripts", 'User')
$env:PATH += ";$HOME\.cache\rbbuild\Scripts"
```

**Install or upgrade**
```shell
uv pip install --upgrade 'rbbuild[tools]'
```

`rbbuild[tools]` includes uv, CMake, Ninja, Sphinx, and ruff. Always name the extra
when upgrading, otherwise these tools are not upgraded. If you have them already,
`rbbuild` is enough: tools in `PATH` are preferred. `rbbuild[tools,ui]` adds
`rbbuild-gui`.

If your organization provides package mirrors or an installation guide, follow
those instructions. For PDF documents, see
[Pandoc documents](rbbuild.md#pandoc-documents).
