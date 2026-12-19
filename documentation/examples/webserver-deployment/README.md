<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Summary

This example installs a minimal web project on a server with two
[install channels](../../user-manual/repository-services.md#install-channels):
the static files as archive, the Python application as wheel.


# Description

## Files

* **pyproject.toml**: project file with two components:
  * `mywebapp`: wheel of the folder `mywebapp`, with the script `mywebapp`
  * `site`: archive of the folder `site`
* **site/index.html**: static page that calls `/api/hello`
* **mywebapp/server.py**: web server on port 8000 that serves the static files
  of the folder given as argument and the endpoints `/api/hello` and `/health`
  (Python standard library only)

## Host

The host is reached by SSH and has Python 3.14 or newer. No administrator
rights are needed: everything is installed in the home folder of the SSH user.

## Profile

A profile of the application imports the `standalone` profile, defines the
host and two install channels, and links them to the default channel `local`
with `publish-also`:

```toml
# ~/.config/rbbuild/profiles/mywebapp/mywebapp.toml
[profile]
import = 'standalone'

[profile.services.webserver]
type = 'ssh'
url  = 'ssh://webserver.example.com/~/'

[profile.channels.local]
publish-also = ['mywebapp-site', 'mywebapp-app']

[profile.channels.mywebapp-site]
type       = 'install'
host       = 'webserver'
method     = 'archive'
repository = 'mywebapp'
root-path  = 'site'

[profile.channels.mywebapp-app]
type         = 'install'
host         = 'webserver'
method       = 'pip'
repository   = 'mywebapp'
root-path    = 'app'
post-install = [
    '[ -f ~/mywebapp/app.pid ] && kill "$(cat ~/mywebapp/app.pid)" || true',
    'nohup "$RBB_DIR/bin/mywebapp" ~/mywebapp/site > ~/mywebapp/app.log 2>&1 < /dev/null & echo $! > ~/mywebapp/app.pid',
]
verify = [
    'sleep 1',
    '"$RBB_DIR/bin/python" -c "import urllib.request; urllib.request.urlopen(\"http://127.0.0.1:8000/health\")"',
]
```

Each channel installs the components that fit its method: `mywebapp-site`
extracts the archive `site` to `~/mywebapp/site`, and `mywebapp-app` installs
the wheel in a venv at `~/mywebapp/app` (`RBB_DIR`). The source distribution
of the package is not extracted, as it is no archive of type `archive`.
`mywebapp-app` then stops the running application, starts the installed one,
and checks that it answers.

## Using rbbuild

```
rbbuild -P mywebapp -sbp         # build the package
rbbuild -P mywebapp --publish    # publish to local and install on the host
```

Then open `http://webserver.example.com:8000/`. To select the profile
permanently, call `rbbconf -s settings.profile=mywebapp`.

To try the installation locally without a profile, use the install channels
of the `standalone` profile, then start the application:

```
rbbuild --publish -C local-install-archive,local-install-pip
~/.cache/rbbuild/local/install/pip/mywebapp/bin/mywebapp ~/.cache/rbbuild/local/install/archive/mywebapp
```

Then open <http://localhost:8000/>.
