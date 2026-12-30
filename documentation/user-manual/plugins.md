<!--
SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Plugins

Installed Python packages can extend rbbuild with remote service types and
with profiles. Both are registered as
[entry points](https://packaging.python.org/en/latest/specifications/entry-points/).


## Repository services

Repository services such as Artifactory are selected by the `type` of a profile's
remote service (`[profile.services.<name>]`). Further service types can be provided by
installed packages via the entry-point group
`rbbuild.repository`:

```toml
[project.entry-points.'rbbuild.repository']
mytype = 'mypackage.myrepo:MyRepository'
```

* The entry-point name is the service `type` (e.g., `mytype`).
* The target must be a subclass of `rbbuild.service.repository.repository.Repository`.
  It is created with the keyword arguments `channel`, `cache`, `manifest`, `temp_folder`,
  `url`, `auth_method` (from `auth-method` of the remote service, `none` if undefined),
  `user`, `credentials`, `op_mode`, and `truststore` (from `truststore` of the remote
  service, `False` if undefined). Plugins must accept `truststore` and pass it to
  `Repository.__init__`; HTTP requests must be sent with `self.session` to honor it.
* If `__init__` declares an `options` parameter, it also receives the entries of the
  `[profile.services.<name>]` table (e.g., `region`). If it declares `user_options`, it
  receives the entries of `[service.<name>]` in the user configuration (e.g., `refresh-token`),
  which also contain `user` and `credentials`.
* Optionally, the class attribute `display_name` is shown in the GUI.
* If a profile refers to a service type that no installed package provides, rbbuild
  reports that the service type is not available.
* A plugin with the name of a built-in type (`artifactory`, `local_file_service`, `s3`,
  `google_drive`, `ssh`, `url`) replaces the built-in type, e.g., to patch a service.

### Minimal example

`mypackage/myrepo.py` (all abstract methods of `Repository` must be implemented;
here they are stubs):

```python
from pathlib import Path
from typing import Iterator, List

from rbbuild.core.channel import Channel
from rbbuild.core.runtime_settings import OperationMode
from rbbuild.core.temp_folder import TempFolder
from rbbuild.package.component import Component
from rbbuild.package.manifest import Manifest
from rbbuild.package.package import Package
from rbbuild.service.repository.local_file_storage import LocalFileStorage
from rbbuild.service.repository.repository import AuthMethod, Repository


class MyRepository(Repository):
    display_name = 'My Repository'


    def __init__(
        self,
        channel: Channel,
        cache: LocalFileStorage,
        manifest: Manifest,
        temp_folder: TempFolder,
        url: str,
        auth_method: AuthMethod,
        user: str,
        credentials: str,
        op_mode: OperationMode,
        truststore: bool,
    ):
        Repository.__init__(
            self,
            channel=channel,
            cache=cache,
            manifest=manifest,
            url=url,
            auth_method=auth_method,
            user=user,
            credentials=credentials,
            truststore=truststore,
        )
        self.temp_folder = temp_folder
        self.op_mode = op_mode


    def get_versions(self, name: str) -> List[str]:
        return []


    def get_package(self, pkg: Package) -> Path:
        raise LookupError(str(pkg))


    def get_component(self, pkg: Package, component: Component) -> Path:
        raise LookupError(component.filename)


    def upload_component(self, name: str, version: str, component: Component):
        raise NotImplementedError


    def delete(self, name: str, version: str) -> bool:
        return False


    def list_package_names(self, pattern: str) -> Iterator[str]:
        return iter(())


    def list_manifest_names(self, name: str, version: str) -> List[str]:
        return []


    def resource_url(self, pkg: Package) -> str:
        return f'{self.url}{pkg.name}/{pkg.version}'
```

Registration in the pyproject.toml of the providing package. For a multi-wheel
project, use the `entry-points` key of the wheel's
`[tool.rbbuild.packaging.<name>]` entry instead, see
[rbbuild.toml](rbbuild.toml.md):

```toml
[project.entry-points.'rbbuild.repository']
mytype = 'mypackage.myrepo:MyRepository'
```

A profile can then select the service by its type:

```toml
[profile.services.my_service]
type = 'mytype'
url  = 'https://myrepo.example.com/'
```


## Profile packages

Profiles and remote services can be provided by installed Python packages via
the entry-point group `rbbuild.config`. Each entry points to a package
(the *configuration root*), which keeps its data inside the package folder:

```toml
[tool.rbbuild.packaging.mywheel]
type  = 'python'
files = ['mypackage']
entry-points = [
    {group = 'rbbuild.config', name = 'mypackage', value = 'mypackage'},
]
```

```
mypackage/
    |
    +- __init__.py
    |
    +- profiles/
    |    |
    |    +- *profile*/*profile*.toml, toolchains/, remote-services/
    |
    +- remote-services/
         |
         +- *service-name*.toml
```

* Profiles are collected from the system configuration (`share/rbbuild/config/profiles`), then
  the configuration roots, then the user configuration (`~/.config/rbbuild/profiles`). If a
  profile name is found more than once, the later source wins.
* Configuration roots are processed in the alphabetical order of their entry-point names.
* The `remote-services` folder of a configuration root is shared by all profiles. The profile's
  own `remote-services` folder is loaded afterwards and may override a shared service.
* The package folder is located without importing the package.
* Because the data lives inside the package, an editable installation (`pip install -e .`) uses
  the files of the source checkout directly. Data outside of packages (wheel `shared-data`)
  cannot be made editable; see the limitations of PEP 660.

