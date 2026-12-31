# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import posixpath
import shlex
import uuid

from typing import List, Optional

from rbbuild.container.config_keys import boolean_option
from rbbuild.core.channel import Channel
from rbbuild.librbb.term import term
from rbbuild.package.component import ARCHIVE_SUFFIXES, TAR_SUFFIXES, Component


METHODS = ('archive', 'docker', 'dpkg', 'opkg', 'pip', 'rpm')

# never: no rollback. copy: the folder is copied to <folder>.tmp before the
# installation and restored from it on failure
ROLLBACKS = ('never', 'copy')

# Methods whose installation is contained in the folder
_FOLDER_METHODS = ('archive', 'pip')

_SUFFIXES = {
    'archive': ARCHIVE_SUFFIXES,
    'docker':  TAR_SUFFIXES,
    'dpkg':    ('.deb',),
    'opkg':    ('.ipk',),
    'pip':     ('.whl',),
    'rpm':     ('.rpm',),
}

# Types of packaging that fit a method (other methods: by suffix only)
_TYPES = {
    'archive': ('archive', 'plain'),
    'docker':  ('docker', 'plain'),
    'pip':     ('python', 'plain'),
}

_PACKAGE_INSTALL = {
    'dpkg': 'dpkg -i',
    'opkg': 'opkg install --force-reinstall --force-downgrade',
    'rpm':  'rpm -U --replacepkgs --oldpackage',
}

# Folder of the installation state (installed version of each package)
_STATE = '.rbbuild'


class InstallError(RuntimeError):
    pass


# Installs packages on a host as described by an install channel. Runs the
# commands with the client (SSHClient or compatible: run, run_lines, put).
# The folder is given by the remote service, repository and root_path of the
# channel; relative folders are below the home folder of the host.
class Installer:
    def __init__(self, channel: Channel, client, folder: str):
        cfg = channel.config
        section = f'[profile.channels.{channel.name}]'
        self.channel = channel
        self.client = client
        self.folder = folder
        self.method = cfg.get('method')
        if self.method not in METHODS:
            raise SyntaxError(f'{section}: method must be one of {", ".join(METHODS)}')
        self.rollback = cfg.get('rollback', 'never')
        if self.rollback not in ROLLBACKS:
            raise SyntaxError(f'{section}: rollback must be one of {", ".join(ROLLBACKS)}')
        if self.rollback == 'copy' and self.method not in _FOLDER_METHODS:
            raise SyntaxError(
                f'{section}: rollback copy is supported by the methods {", ".join(_FOLDER_METHODS)}'
            )
        self.toolchains: Optional[List[str]] = cfg.get('toolchains')
        self.sudo = boolean_option(cfg, 'sudo', False, section)
        self.commands = {
            key: _command_list(cfg.get(key), section, key)
            for key in ('pre_install', 'post_install', 'verify')
        }


    def fits(self, toolchain) -> bool:
        return not self.toolchains or toolchain is None or str(toolchain) in self.toolchains


    # Components that fit the method: by suffix and, if known, by the type of
    # packaging, e.g., the source distribution of a Python package is no
    # archive to extract
    def files(self, components: List[Component]) -> List[Component]:
        types = _TYPES.get(self.method)
        return [
            c for c in components
            if c.filename.endswith(_SUFFIXES[self.method])
            and (types is None or c.type is None or c.type in types)
        ]


    def install(self, name: str, version: str, components: List[Component]) -> List[Component]:
        files = self.files(components)
        if not files:
            term.info(f'[{term.yellow("skipped")}]', f'{self.channel}: no component of {name} fits method {self.method}')
            return []

        home = self.client.run_lines('printf "%s\\n" "$HOME"')[0]
        target = self._target(home, name)
        state = posixpath.join(target, _STATE, name)
        lines = self.client.run_lines(f'cat {shlex.quote(state)} 2>/dev/null || true')
        previous = lines[0] if lines else ''
        if previous == version and self.channel.permissions == 'upload':
            raise InstallError(
                f'{name}-{version} is already installed on {self.channel}. '
                f'Set permissions = "overwrite" to install it again'
            )

        env = {
            'RBB_PACKAGE': name,
            'RBB_VERSION': version,
            'RBB_PREVIOUS_VERSION': previous,
            'RBB_DIR': target,
        }
        incoming = f'{home}/.cache/rbbuild/incoming/{uuid.uuid4().hex}'
        self.client.run(f'mkdir -p {shlex.quote(incoming)}')
        try:
            for component in files:
                term.info(f'Transferring {component.filename} ...')
                self.client.put(component.localpath, f'{incoming}/{component.filename}')
            self._hooks('pre_install', env)
            backup = self._backup(target)
            try:
                env.update(self._install(target, incoming))
                self._run(
                    f'mkdir -p {shlex.quote(posixpath.dirname(state))} && '
                    f'printf "%s\\n" {shlex.quote(version)} > {shlex.quote(state)}'
                )
                self._hooks('post_install', env)
                self._hooks('verify', env)
            except Exception as ex:
                if backup is None:
                    raise InstallError(f'Installation on {self.channel} failed (rollback = never): {ex}') from ex
                self._restore(target, backup, previous, env)
                result = f'rolled back to {previous}' if previous else 'rolled back'
                raise InstallError(f'Installation on {self.channel} failed, {result}: {ex}') from ex
            if backup:
                self._run(f'rm -rf {shlex.quote(backup)}')
        finally:
            self.client.run(f'rm -rf {shlex.quote(incoming)}', ok_codes=None)
        return files


    # Folder of the installation: $PACKAGE is the name of the package
    def _target(self, home: str, name: str) -> str:
        folder = self.folder.replace('$PACKAGE', name).rstrip('/')
        if not folder.startswith('/'):
            folder = posixpath.join(home, folder) if folder else ''
        folder = posixpath.normpath(folder) if folder else ''
        if folder in ('', '/', posixpath.normpath(home)):
            raise SyntaxError(
                f'[profile.channels.{self.channel.name}]: the folder of an install channel '
                f'must not be the root or home folder (set repository and root_path)'
            )
        return folder


    def _run(self, script: str, env: Optional[dict] = None, capture: bool = False):
        exports = ''.join(f'export {k}={shlex.quote(v)}; ' for k, v in (env or {}).items())
        script = exports + script
        if self.sudo:
            script = f'sudo -n sh -c {shlex.quote(script)}'
        if capture:
            return self.client.run_lines(script)
        return self.client.run(script)


    def _hooks(self, key: str, env: dict):
        for command in self.commands[key]:
            term.info(f'{key.replace("_", "-")}: {command}')
            self._run(command, env)


    # Copies the folder to <folder>.tmp (rollback = copy). Returns the copy
    # ('' if the folder does not exist yet), or None without rollback
    def _backup(self, target: str) -> Optional[str]:
        if self.rollback == 'never':
            return None
        backup = target + '.tmp'
        qtarget, qbackup = shlex.quote(target), shlex.quote(backup)
        lines = self._run(
            f'rm -rf {qbackup} && if [ -d {qtarget} ]; then cp -a {qtarget} {qbackup} && echo {qbackup}; fi',
            capture=True,
        )
        return backup if lines else ''


    # Restores the copy, or removes the folder of a first installation
    def _restore(self, target: str, backup: str, previous: str, env: dict):
        term.warning('rollback', f'{self.channel}: restoring {target}')
        try:
            restore = f' && mv {shlex.quote(backup)} {shlex.quote(target)}' if backup else ''
            self._run(f'rm -rf {shlex.quote(target)}{restore}')
            if previous:
                rollback_env = dict(env, RBB_VERSION=previous, RBB_PREVIOUS_VERSION=env['RBB_VERSION'])
                self._hooks('post_install', rollback_env)
        except Exception as ex:
            term.error('rollback', f'{self.channel}: rollback failed: {ex}')


    def _install(self, target: str, incoming: str) -> dict:
        qtarget, src = shlex.quote(target), shlex.quote(incoming)
        if self.method == 'pip':
            # The venv is created on the first installation; pip replaces the
            # files of the installed version
            self._run(
                f'{{ [ -x {qtarget}/bin/python ] || python -m venv {qtarget}; }} && '
                f'{qtarget}/bin/pip install --no-cache-dir --quiet --force-reinstall {src}/*.whl'
            )
        elif self.method == 'archive':
            self._run(
                f'mkdir -p {qtarget} && for f in {src}/*; do case "$f" in '
                f'*.zip) unzip -qo "$f" -d {qtarget} ;; '
                f'*) tar -xf "$f" -C {qtarget} ;; esac || exit 1; done'
            )
        elif self.method == 'docker':
            return {'RBB_IMAGE': self._docker_load(incoming)}
        else:
            self._run(f'{_PACKAGE_INSTALL[self.method]} {src}/*')
        return {}


    def _docker_load(self, folder: str) -> str:
        images = []
        for line in self._run(f'for f in {shlex.quote(folder)}/*; do docker load -i "$f" || exit 1; done', capture=True):
            if not line.startswith('Loaded image: '):
                continue
            ref = line[len('Loaded image: '):].strip()
            installed = f'{_image_repository(ref)}:installed'
            self._run(f'docker tag {shlex.quote(ref)} {shlex.quote(installed)}')
            images.append(installed)
        if not images:
            raise InstallError(f'{self.channel}: docker load did not report a tagged image')
        return ' '.join(images)


def _command_list(value, section: str, key: str) -> List[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise SyntaxError(f'{section}: {key.replace("_", "-")} must be a list of commands')
    return value


# Repository of an image reference: registry:5000/name:tag -> registry:5000/name
def _image_repository(ref: str) -> str:
    name, sep, tag = ref.rpartition(':')
    if sep and '/' not in tag:
        return name
    return ref
