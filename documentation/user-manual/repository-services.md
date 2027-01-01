<!--
SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Repository services

Packages are stored in repositories. rbbuild supports these repository service types:

| Type | Storage | Channel types | Authentication (`auth-method`) | Server-side copy by *promote* |
|------|---------|---------------|--------------------------------|-------------------------------|
| `artifactory` | JFrog Artifactory | `rbbuild`, `plain`, `pypi` | `none`, `basic`, `bearer-token` | yes |
| `local_file_service` | Folder in the file system | `rbbuild` | `none` | no (download and upload) |
| `s3` | Amazon S3 and S3-compatible services | `rbbuild`, `plain` | not used (AWS Signature Version 4) | yes |
| `google_drive` | Google Drive (My Drive, Shared Drive) | `rbbuild`, `plain` | `oauth2` | yes |
| `ssh` | Folder on a host reached by SSH | `rbbuild`, `plain` | `none` (keys or agent of the SSH client) | yes (same host and user) |
| `pypi` | PyPI and other Python package indexes, see [Package indexes](#package-indexes) | `pypi` | not used (token) | no |

Three parts configure a repository:

| Part | Location | Content |
|------|----------|---------|
| Remote service | `[profile.services.NAME]` in the profile (`remote-services` folder) | Type, URL and other settings that are not secret |
| Channel | `[profile.channels.NAME]` in the profile | Where in the service the packages are stored |
| Credentials | `[service.NAME]` in the user configuration (`~/.config/rbbuild/rbbuild.toml`) | Everything that identifies the user. Never part of the profile |

NAME of the credentials is the name of the remote service. For general information on profiles,
channels and remote services, see [rbbconf](rbbconf.md).


## Common settings

### Channels

A channel selects a location in a remote service. Its entries in `[profile.channels.NAME]` are:

| Entry | Comment |
|-------|---------|
| `type` | Content of the channel (see below) |
| `remote-service` | Reference to the remote service. `host` is an alias |
| `repository` | Container of the packages, e.g., a repository or bucket. See the service types below |
| `root-path` | (Optional) Path in the repository. Packages are stored in `<root-path>/<name>/<version>/` |
| `redirect-repos` | (Optional, type `rbbuild`) Names of channels that are searched if a package is not found (reading). Install channels are not allowed. The redirect channels' own `redirect-repos` are not followed |
| `publish-also` | (Optional) Names of channels that `rbbuild --publish` publishes to together with this channel (writing), e.g., an install channel of a staging host. Each gets the complete package. A channel listed here must not have `publish-also` itself. All repository channels of a publish must have the same `development` value |
| `permissions` | (Optional) Highest operation that is allowed: `read`, `upload`, `overwrite`, or `delete` (default). Publishing, uploading, and promoting into the channel need at least `upload`, deleting needs `delete`. Currently, `overwrite` is handled like `upload` |
| `publish` | (Optional) `false` disables `rbbuild --publish` and `rbbuild --upload` to the channel, unless `--force` is used. `promote` is not affected, e.g., for a release channel that only gets promoted packages. Default: true |
| `development` | (Optional) `true` marks the channel for development packages, whose versions get a `.devN` suffix, see [Development versions](#development-versions). Default: false |
| `branch-pattern` | (Optional) List of patterns, e.g., `['develop', 'release/*']`. If no channel is selected (`-C`, `RBB_CHANNEL`), the channel whose pattern matches the branch is selected, else the default channel. The branch is `BRANCH_NAME` (set by CI, also to the tag of tag builds), else the branch of the git checkout. At most one channel may match a branch |

The channel types are:

* `rbbuild`: packages built by rbbuild. The files of a package version are stored in
  `<root-path>/<name>/<version>/`: the components
  `<name>-<version>[-<toolchain>]-<component>.<suffix>` and a manifest per toolchain,
  `<name>-<version>[-<toolchain>]-manifest.json`. Packages without toolchain have no
  toolchain in their file names, and plain components keep the name of their file.
* `plain`: arbitrary files. The manifest is generated from the files of the version folder.
* `pypi`: PyPI repository of Artifactory. Like `plain`, the manifest is generated. With a remote
  service of the type `pypi`, a [package index](#package-indexes).
* `install`: installs packages on a host instead of storing them, see
  [Install channels](#install-channels).
* A type provided by a plugin package, see [Plugins](plugins.md).

### Authentication

Credentials are only read from the user configuration (`[service.NAME]`), where they can be set
with `rbbconf` or `RBB_CREDENTIALS` (see [rbbconf](rbbconf.md) and [rbbuild](rbbuild.md)).
The remote service entries `auth-method` and `truststore` are described in
[rbbconf](rbbconf.md#profileremote-services-folder).

### Caching, publishing and promotion

All downloaded manifests and components are cached in the dist path, see
[Artifactory caching and the dist path](rbbuild.md#artifactory-caching-and-the-dist-path).
This works the same for all service types.

Publishing a version that already exists in the channel is a version conflict for all service
types, see the action `publish` of [rbbuild](rbbuild.md#actions).

[promote](promote.md) copies packages inside the service if the source and destination channel
use the same service type and the same account: the same URL for Artifactory, additionally the
same access key, secret key and region for S3, the same OAuth client, refresh token and
Shared Drive for Google Drive, and the same URL and user for SSH. Otherwise, each component is downloaded and uploaded to the
destination.


### Development versions

Packages that are not released yet have a development version, e.g.,
`1.2.3180.0.dev1+main`. It sorts before the version `1.2.3180.0` and names the branch.
There are two ways to get it:

* **The channel decides**, for projects with shared channels, e.g., in CI: `version` is
  "1.2", and the channel selected by `branch-pattern` or `-C` has `development = true`. The
  same commit can then be built as a development version or as a release.
* **The project decides**, for projects whose users have different profiles: `version` is
  "1.2.dev1" until the release, which changes it to "1.2".

If both apply, the suffix is added once, with the number of the project. A project with
`.devN` also gets development versions for channels without `development = true`, e.g.,
release channels.


## Artifactory

A service of type `artifactory` uses the REST API of a JFrog Artifactory server.

Remote service (profile):

```toml
[profile.services.rb_artifactory]
type        = 'artifactory'
auth-method = 'bearer-token'
url         = 'https://artifactory.example.com/artifactory/'
```

Channel (profile):

```toml
[profile.channels.sample-development]
type           = 'rbbuild'
remote-service = 'rb_artifactory'
repository     = 'sample-development-local'
root-path      = 'components'
```

Credentials (user configuration):

```toml
[service.rb_artifactory]
user        = 'jdoe'
credentials = 'AKCp...'
```

| Entry | Where | Comment |
|-------|-------|---------|
| `url` | service | Base URL of Artifactory, including the trailing slash |
| `repository` | channel | Artifactory repository key |
| `user` | user config | (Optional) User ID. With `bearer-token`, credentials are sent as basic authentication if a user is set |
| `credentials` | user config | API key, identity token or password |


## Local file service

A service of type `local_file_service` stores packages in a folder, for example on the local
disk or on a network share. It is used by the `standalone` profile and is handy for offline
work and for tests.

Remote service (profile):

```toml
[profile.services.local]
type        = 'local_file_service'
auth-method = 'none'
url         = 'file:$HOME/.cache/rbbuild'
```

Channel (profile):

```toml
[profile.channels.local]
type           = 'rbbuild'
remote-service = 'local'
repository     = 'default'
root-path      = 'components'
```

| Entry | Where | Comment |
|-------|-------|---------|
| `url` | service | `file:` followed by the base folder. Environment variables are expanded |
| `repository` | channel | Folder below the folder of the service |

The packages of the channel above are stored in
`$HOME/.cache/rbbuild/local/default/components/<name>/<version>/`, i.e., the folder is
`<path of url>/<name of remote service>/<repository>/<root-path>`. It is created on the first
publish. No credentials are needed.


## Amazon S3 and S3-compatible services

A service of type `s3` stores packages in a bucket. Buckets are addressed by path
(`<url>/<bucket>/<key>`), which AWS and S3-compatible services such as MinIO support.

Remote service (profile):

```toml
[profile.services.my_s3]
type   = 's3'
url    = 'https://s3.eu-central-1.amazonaws.com/'
region = 'eu-central-1'
```

Channel (profile):

```toml
[profile.channels.mys3]
type           = 'rbbuild'
remote-service = 'my_s3'
repository     = 'my-bucket'
root-path      = 'rbbuild/components'
```

Credentials (user configuration):

```toml
[service.my_s3]
user        = 'AKIA...'
credentials = 'wJalr...'
```

| Entry | Where | Comment |
|-------|-------|---------|
| `url` | service | Required. Endpoint of AWS or of a compatible service |
| `region` | service | (Optional) Region used to sign requests. Default: `us-east-1`, which most compatible services accept. AWS reports the expected region if it is wrong |
| `repository` | channel | Bucket name |
| `user` | user config | Access key ID. Required |
| `credentials` | user config | Secret access key. Required |

Requests are always signed with AWS Signature Version 4. Neither `~/.aws` nor the environment
variables of the AWS tools are read.


## SSH

A service of type `ssh` stores packages in a folder of a host that is reached by SSH, e.g., a
Linux server or a network storage. rbbuild calls the OpenSSH client programs `ssh`, `sftp` and
`scp` of the system, which must be found in `PATH`. Linux and macOS provide them; on Windows 10
and 11, the *OpenSSH Client* is an optional feature that is installed by default on current
versions.

Remote service (profile):

```toml
[profile.services.my_server]
type = 'ssh'
url  = 'ssh://myserver.example.com/srv/rbbuild'
```

Channel (profile):

```toml
[profile.channels.myserver]
type           = 'rbbuild'
remote-service = 'my_server'
repository     = 'default'
root-path      = 'components'
```

User name (user configuration, optional):

```toml
[service.my_server]
user = 'jdoe'
```

| Entry | Where | Comment |
|-------|-------|---------|
| `url` | service | Required. `ssh://[user@]host[:port][/path]`. The host can also be an alias of `~/.ssh/config`. Paths starting with `/~/` are relative to the login folder of the user |
| `transfer` | service | (Optional) Program used to transfer files: `sftp` (default), `scp` (uses the SCP protocol, `scp -O`) or `cat` (streams the file through `ssh`). Use `scp` or `cat` for hosts without SFTP server, e.g., embedded devices with Dropbear |
| `ssh-options` | service | (Optional) List of additional options passed to `ssh`, `sftp` and `scp`, e.g., `['-o', 'StrictHostKeyChecking=accept-new']` or `['-J', 'jumphost']` |
| `repository` | channel | Folder below the path of the URL |
| `user` | user config | (Optional) User name on the host. Overrides the user of the URL and of `~/.ssh/config` |

With the channel above, a package version is stored in
`/srv/rbbuild/default/components/<name>/<version>/`. The folders are created on the first
publish.

### Authentication

rbbuild does not handle any secrets for SSH: `auth-method` must be `none` (the default), and
`credentials` are ignored. The SSH client authenticates with its own configuration: keys in
`~/.ssh`, an SSH agent, and the settings of `~/.ssh/config` (user, port, identity file, jump
host, etc). rbbuild runs the programs in batch mode, i.e., they never ask for a password or
passphrase, nor to confirm an unknown host key. Before the first use, connect once with
`ssh <host>` to accept the host key, or set `StrictHostKeyChecking=accept-new` in
`ssh-options`.

On Windows, the SSH agent is the Windows service *OpenSSH Authentication Agent*, which is
disabled by default. Enable it once in an administrator PowerShell, then add the key:

```powershell
Get-Service ssh-agent | Set-Service -StartupType Automatic -PassThru | Start-Service
ssh-add $env:USERPROFILE\.ssh\id_ed25519
```

### Requirements of the host

* A POSIX shell (`sh`) and the commands `mkdir`, `cp`, `mv`, `ln`, `rm` and `cat`. BusyBox
  provides all of them.
* An SFTP server for `transfer = 'sftp'`, or the `scp` program for `transfer = 'scp'`.

### Behavior

* Each operation starts its own SSH connection; the Windows SSH client cannot share a
  connection between calls. To make the connection setup faster on Linux and macOS, enable
  `ControlMaster` for the host in `~/.ssh/config`.
* Files are uploaded under a temporary name and then renamed. A file of the same name is
  never replaced: publishing an existing version is a version conflict, also if two publishes
  run at the same time.
* [promote](promote.md) copies files on the host (`cp`) if source and destination channel use
  the same URL and user.


## Install channels

A channel of type `install` installs packages on a host, e.g., a web server or an embedded
Linux device. Publishing to it (`rbbuild --publish`) or promoting into it (`promote`) installs
the package. Its remote service must be of type [`ssh`](#ssh), or
[`local_file_service`](#local-file-service) to install on the local machine (Linux and macOS;
not on Windows). The host needs a POSIX shell (`sh`) and the programs of the method.

Install channels can only be written: fetching dependencies, `pkq`, `--delete`, `redirect-repos`,
and the source of `promote` cannot use them. They are usually listed in `publish-also` of a
repository channel, so that a build publishes to the repository and installs on the host:

```toml
[profile.services.webhost]
type = 'ssh'
url  = 'ssh://web.example.com/srv/www'

[profile.channels.test]
type           = 'rbbuild'
remote-service = 'artifactory'
repository     = 'test'
branch-pattern = ['develop']
publish-also   = ['docs-staging', 'app-staging']

[profile.channels.docs-staging]
type       = 'install'
host       = 'webhost'
method     = 'archive'
repository = 'mywebapp'
root-path  = 'docs'
rollback   = 'copy'

[profile.channels.app-staging]
type         = 'install'
host         = 'webhost'
method       = 'docker'
repository   = 'mywebapp'
root-path    = 'app'
post-install = ['docker compose -f /srv/mywebapp/compose.yaml up -d']
verify       = ['curl -fsS http://localhost:8000/health']
```

| Entry | Comment |
|-------|---------|
| `host` | Remote service of the host (alias of `remote-service`) |
| `method` | `archive`, `docker`, `dpkg`, `opkg`, `pip`, or `rpm`, see below |
| `repository`, `root-path` | Folder of the installation, built like the folder of other channels of the service (see below). `$PACKAGE` in `root-path` is replaced by the package name (like `$OBJ` in `[packaging]`), which gives each package its own folder. Without it, the packages share the folder |
| `rollback` | (Optional) `never` (default): no rollback. `copy`: the folder is copied before the installation and restored on failure (`archive` and `pip`) |
| `toolchains` | (Optional) Toolchains whose packages fit the host, e.g., `['linux-aarch64-gcc-13']`. Packages of other toolchains are skipped, packages without toolchain fit |
| `sudo` | (Optional) Run the commands on the host with `sudo -n`. Default: false |
| `pre-install`, `post-install`, `verify` | (Optional) Lists of commands run in this order on the host. The first error stops the installation |
| `permissions` | Installing the version that is already installed needs `overwrite` or `delete` (default). With `upload`, it is an error |
| `publish` | As for other channels. With `publish = false`, `rbbuild --publish` only installs with `--force` |

`redirect-repos`, `publish-also`, and `development` are not used.

The folder is `<path of url>/<repository>/<root-path>` for `ssh` (relative to the login folder
for URLs without path or with `/~/`) and `<path of url>/<name of service>/<repository>/<root-path>`
for `local_file_service`. The channel above installs the docs in `/srv/www/mywebapp/docs`. The
folder must not be the root or home folder. rbbuild records the installed version of each
package in `<folder>/.rbbuild/<package>`; for `docker`, `dpkg`, `opkg`, and `rpm`, the folder
only holds these records.

### Components

An install channel tries all components of the package and installs those that fit its method.
The others are skipped, and a package without a fitting component is skipped without error.
A component fits by its suffix and by its type of packaging, which rbbuild records in the
manifest:

| Method | Suffixes | Types of packaging |
|--------|----------|--------------------|
| `archive` | `.tar`, `.tar.gz`, `.tgz`, `.tar.bz2`, `.tbz2`, `.tbz`, `.tar.xz`, `.txz`, `.tar.zst`, `.tzst`, `.zip` | `archive`, `plain` |
| `docker` | `.tar`, `.tar.gz`, `.tgz`, `.tar.bz2`, `.tbz2`, `.tbz`, `.tar.xz`, `.txz`, `.tar.zst`, `.tzst` | `docker`, `plain` |
| `pip` | `.whl` | `python`, `plain` |
| `dpkg`, `opkg`, `rpm` | `.deb`, `.ipk`, `.rpm` | any |

The type of packaging says how a file is consumed: `archive` (to extract), `plain` (as is),
`docker` (image), or `python` (wheel or source distribution). The build tool that creates a
component sets it. CMake cannot tell what CPack produced: archives get the type `archive`, other
files (DEB, RPM, custom artifacts) no type. Thus, the `archive` method does not extract the
source distribution of a Python package or a Docker image. Components without type fit by suffix
only, as do those of packages published by earlier versions of rbbuild.

### Sequence

1. The component files are transferred to the host.
2. `pre-install` runs. If it fails, nothing has changed.
3. With `rollback = 'copy'`, the folder is copied to `<folder>.tmp`.
4. The package is installed with the method.
5. `post-install` runs, then `verify`.
6. If step 4 or 5 fails, rbbuild reports the error. With `rollback = 'copy'`, it first restores
   the folder from `<folder>.tmp` (or removes it after a first installation) and runs
   `post-install` again for the previous version. Otherwise, the failed installation stays.
   After a successful installation, `<folder>.tmp` is removed.

A dry run (`rbbuild --publish -n`) only lists the components that fit the channel; nothing
runs on the host.

The commands get the environment variables `RBB_PACKAGE`, `RBB_VERSION`,
`RBB_PREVIOUS_VERSION` (empty for a first installation), `RBB_DIR` (folder of the installation
on the host), and, for `post-install` and `verify` with `docker`, `RBB_IMAGE`.

| Method | Installation |
|--------|--------------|
| `archive` | Extracts the archives into the folder. Files of a previous version that are not in the new one stay |
| `docker` | `docker load` of the image files and `docker tag` as `<image>:installed` (`RBB_IMAGE`) |
| `dpkg` | `dpkg -i` of the `.deb` files |
| `opkg` | `opkg install --force-reinstall --force-downgrade` of the `.ipk` files |
| `pip` | Creates a venv in the folder on the first installation and installs the `.whl` files with pip, which replaces the files of the installed version (dependencies from the index configured for pip on the host) |
| `rpm` | `rpm -U --replacepkgs --oldpackage` of the `.rpm` files |

rbbuild does not start containers: use `post-install`, e.g., with Docker Compose that refers to
`<image>:installed`.

### Channel commands and package scriptlets

The commands of an install channel only run for installations done by rbbuild. They describe
the host, e.g., restarting a service. Scriptlets of RPM, IPK, or DEB packages (e.g., set with
CPack) belong to the package and run whenever it is installed, also by other means. Hence,
put what the package needs into scriptlets and what the host needs into the channel.

### Devices of developers

Install channels are defined in profiles. To install on an own device, e.g., with another IP
address, create a profile in `~/.config/rbbuild/profiles/` that imports the profile of the
product, and select it with `rbbconf -s settings.profile=my-device`:

```toml
# ~/.config/rbbuild/profiles/my-device/my-device.toml
[profile]
import = 'myproduct'

[profile.services.mydevice]
type     = 'ssh'
url      = 'ssh://root@192.168.1.50'
transfer = 'cat'                      # Dropbear without SFTP

[profile.channels.mydevice]
type         = 'install'
host         = 'mydevice'
method       = 'opkg'
repository   = 'rbbuild'              # records in ~/rbbuild/.rbbuild
post-install = ['systemctl restart myapp']

# Also install on the device when publishing to the default channel
[profile.channels.development]
publish-also = ['mydevice']
```

Profiles merge tables, so the imported channel `development` only gets the entry `publish-also`.
On a branch without matching `branch-pattern`, `rbbuild --publish` publishes to `development`
and installs on the device. `rbbuild --publish -C mydevice` (or `RBB_CHANNEL=mydevice`) only
installs on the device, also the same version again; dependencies then come from the default
channel.


## Package indexes

`rbbuild --publish` uploads the wheels and source distributions of a package to PyPI or another
Python package index with [uv](https://docs.astral.sh/uv/guides/package/). The profile
`standalone` has the channel `pypi` for PyPI:

```shell
rbbconf -s service.pypi.credentials=<token>
rbbuild --publish -n -C pypi       # only show the files
rbbuild --publish -C pypi
```

In CI, set `RBB_CREDENTIALS=pypi:<token>`, or use
[trusted publishing](https://docs.pypi.org/trusted-publishers/) without credentials.

The channel `testpypi` uploads to [TestPyPI](https://test.pypi.org), a public copy of PyPI to try
uploads. It has its own accounts and tokens:

```shell
rbbconf -s service.testpypi.credentials=<token>
rbbuild --publish -C testpypi
```

Another index needs a remote service and a channel in the profile:

```toml
[profile.services.my-index]
type      = 'pypi'
url       = 'https://pypi.example.com/legacy/'   # for uploads
index-url = 'https://pypi.example.com/simple/'

[profile.channels.my-index]
type           = 'pypi'
remote-service = 'my-index'
```

* Files that the index already has are skipped. If their content differs, publishing fails: increase
  the version.
* Development versions of rbbuild, e.g., `1.2.3.4.dev1+main`, are refused, as PyPI does not accept
  them.
* Only `rbbuild --publish` and dependencies with a PackageURL, e.g., `pkg:pypi/jinja2
  channel=my-index`, can use the channel, see [Files from PyPI](rbbuild.toml.md#files-from-pypi).
  `pkq` and `promote` cannot.


## Google Drive

A service of type `google_drive` stores packages in folders of My Drive or of a Shared
Drive. Authentication uses OAuth 2.0 (`auth-method = 'oauth2'`, required): rbbuild uses a refresh
token to obtain short-lived access tokens and sends them as bearer token.

Remote service (profile):

```toml
[profile.services.google_mydrive]
type        = 'google_drive'
auth-method = 'oauth2'
# drive-id  = '0AExampleSharedDriveId'   # only for a Shared Drive
```

Channel (profile):

```toml
[profile.channels.mydrive]
type           = 'rbbuild'
remote-service = 'google_mydrive'
repository     = '1AbCdEfGhIjKlMnOpQrStUvWxYz'
root-path      = 'rbbuild/components'
```

Credentials (user configuration):

```toml
[service.google_mydrive]
user          = '1234567890-abc.apps.googleusercontent.com'
credentials   = 'GOCSPX-...'
refresh-token = '1//0g...'
```

| Entry | Where | Comment |
|-------|-------|---------|
| `url` | service | (Optional) Drive API endpoint. Default: `https://www.googleapis.com/` |
| `drive-id` | service | (Optional) ID of the Shared Drive that contains the channel folders. Restricts searches to it |
| `repository` | channel | ID of the root folder (see below) |
| `root-path` | channel | (Optional) Folders below the root folder. They are created on the first upload |
| `user` | user config | OAuth client ID. Required |
| `credentials` | user config | OAuth client secret. Required |
| `refresh-token` | user config | OAuth refresh token. Required |

The channel entry *repository* is the ID of a Drive folder, the last part of the folder URL
`https://drive.google.com/drive/folders/<ID>`. Use `root` for the root of My Drive. For a
Shared Drive, use the ID of the drive itself or of a folder inside it, and set `drive-id`.
With the channel above, a package version is stored in
`<root folder>/rbbuild/components/<name>/<version>/`.

### Setting up Google Drive

#### 1. Create the OAuth credentials

1. In the [Google Cloud console](https://console.cloud.google.com/), select or create a
   project and enable the *Google Drive API*.
2. Configure the OAuth consent screen: user type *External*, publishing status *Testing*,
   and add your Google account as test user.
3. Under [Clients](https://console.cloud.google.com/auth/clients), create an OAuth client of
   type "Desktop app". This gives the client ID and the client secret. If the OAuth
   Playground reports `redirect_uri_mismatch` in the next step, create a client of type
   "Web application" instead and add `https://developers.google.com/oauthplayground` as
   authorized redirect URI.
4. In the [OAuth 2.0 Playground](https://developers.google.com/oauthplayground/), open the
   settings (gear icon), select *Use your own OAuth credentials* and enter the client ID and
   secret. Set *Access type* to offline.
5. Authorize the scope `https://www.googleapis.com/auth/drive` and exchange the
   authorization code for tokens. Copy the *refresh token*.

See [OAuth 2.0 for desktop apps](https://developers.google.com/identity/protocols/oauth2/native-app)
for details. A refresh token is valid until it is revoked. If the consent screen of the
Google Cloud project is in status "Testing", it expires after 7 days.

#### 2. Create the Drive folder

Create a folder in Google Drive for the packages. Its ID is the last part of the folder URL
`https://drive.google.com/drive/folders/<ID>`.

#### 3. Configure rbbuild

Create a profile in the user configuration (see
[Managing Project Profiles](rbbconf.md#managing-project-profiles)). The profile imports the
`standalone` profile and adds the Drive channel.

`~/.config/rbbuild/profiles/gdrive/gdrive.toml`:

```toml
[profile]
import = 'standalone'

[settings]
channel = 'gdrive'

[profile.channels.gdrive]
type           = 'rbbuild'
remote-service = 'google_mydrive'
repository     = '<ID of the folder>'
root-path      = 'rbbuild/components'
```

`~/.config/rbbuild/profiles/gdrive/remote-services/google_mydrive.toml`:

```toml
[profile.services.google_mydrive]
type        = 'google_drive'
auth-method = 'oauth2'
```

Add the credentials of step 1 to the user configuration `~/.config/rbbuild/rbbuild.toml`, as
shown in the example above. Do not add them to a profile or to a repository.
`rbbconf -l profiles` lists the new profile.

#### 4. Test reading and writing

Upload a small file as package `hello` (write), show it (read), and download it as a
dependency of another folder (read):

```shell
echo hello > hello.txt
rbbuild -P gdrive --upload gdrive:hello@1.0.0 hello.txt

pkq -P gdrive --channel gdrive hello@1.0.0 -t none-any --list

mkdir consumer; cd consumer
```

Create `rbbuild.toml` in the folder `consumer`:

```toml
[dependencies]
deps = ['gdrive:hello-1.0.0 toolchain=none-any']
```

```shell
rbbuild -P gdrive -FI
```

The file `hello.txt` is now installed in `staging/none-any`. In Google Drive, the files are in
`<folder>/rbbuild/components/hello/1.0.0/`.

### Permissions and limitations

* The Google account needs permission to add and delete files in the folders. For
  Shared Drives, deleting requires the role Content manager or Manager.
* Google Drive allows several files with the same name in a folder. rbbuild does not create
  duplicates, but the check for existing files is not atomic.
* Service accounts are not supported.
