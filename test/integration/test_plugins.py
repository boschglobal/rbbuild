# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Plugin packages. The services of a plugin are registered when rbbuild is
# imported, so rbbuild runs in a process of its own with the plugin package
# on PYTHONPATH.

import os
import subprocess
import sys

import pytest


_PLUGIN = '''
from pathlib import Path

from rbbuild.service.repository.local_file_storage import LocalFileService


class MyService(LocalFileService):
    def upload_component(self, **kwargs):
        result = super().upload_component(**kwargs)
        Path(self.url.removeprefix('file:'), 'uploaded-by-plugin').touch()
        return result
'''

_PROFILE = '''
[settings]
channel = 'store'

[profile.services.store]
type        = '{service_type}'
auth-method = 'none'
url         = 'file:{root}'

[profile.channels.store]
type           = 'plain'
remote-service = 'store'
repository     = 'store'
'''


# A package with the entry point of a service type
def _write_plugin(folder, service_type: str):
    (folder / 'myplugin.py').write_text(_PLUGIN)
    dist_info = folder / 'myplugin-1.0.dist-info'
    dist_info.mkdir()
    (dist_info / 'METADATA').write_text('Metadata-Version: 2.1\nName: myplugin\nVersion: 1.0\n')
    (dist_info / 'entry_points.txt').write_text(
        f'[rbbuild.repository]\n{service_type} = myplugin:MyService\n')


# A plugin adds a service type or replaces a built-in one
@pytest.mark.trace('SPEC-6001', 'SPEC-6002', 'SPEC-6017')
@pytest.mark.parametrize('service_type', ['mytype', 'local_file_service'])
def test_service_type_of_plugin(user_home_empty, tmp_path, service_type):
    plugin = tmp_path / 'plugin'
    plugin.mkdir()
    _write_plugin(plugin, service_type)
    store = tmp_path / 'store'
    profile = user_home_empty / '.config/rbbuild/profiles/plug/plug.toml'
    profile.parent.mkdir(parents=True)
    profile.write_text(_PROFILE.format(root=store, service_type=service_type))
    workdir = tmp_path / 'work'
    workdir.mkdir()
    (workdir / 'notes.txt').write_text('notes')
    path = os.pathsep.join(filter(None, [str(plugin), os.environ.get('PYTHONPATH')]))

    subprocess.run(
        [sys.executable, '-m', 'rbbuild', '-P', 'plug', '--upload', 'store:notes-1.0', 'notes.txt'],
        cwd=workdir, env={**os.environ, 'PYTHONPATH': path}, check=True)

    assert (store / 'uploaded-by-plugin').exists()
    version = next(store.rglob('notes/1.0'))
    assert sorted(f.name for f in version.iterdir()) == ['notes-1.0-manifest.json', 'notes.txt']
