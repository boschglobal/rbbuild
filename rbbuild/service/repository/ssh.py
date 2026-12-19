# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import shlex
import uuid

from fnmatch import fnmatch
from pathlib import Path
from typing import Iterator, List

from rbbuild.container.config_keys import Options
from rbbuild.core.channel import Channel
from rbbuild.core.runtime_settings import OperationMode
from rbbuild.core.temp_folder import TempFolder
from rbbuild.librbb.term import term
from rbbuild.package.component import Component
from rbbuild.package.manifest import Manifest
from rbbuild.package.package import Package
from rbbuild.service.remote_service import AuthMethod
from rbbuild.service.ssh_client import EXISTS_EXIT_CODE, SSHClient, parse_ssh_url
from rbbuild.service.utility import build_path

from .local_file_storage import LocalFileStorage
from .repository import Repository, VersionConflictError


# Moves tmp to target, or fails with EXISTS_EXIT_CODE if target exists.
# ln is atomic and never replaces a file; mv is the fallback for file systems
# without hard links.
_FINALIZE = (
    'if ln {tmp} {target} 2>/dev/null; then rm -f {tmp}; '
    'elif [ -e {target} ]; then rm -f {tmp}; exit {exists}; '
    'else mv {tmp} {target}; fi'
)


# Folders of a remote file system, reached with the OpenSSH client
class SSH(Repository):
    display_name = 'SSH'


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
        options: dict = None,
    ):
        service = f'[profile.services.{channel.remote_service}]'
        if not url:
            raise SyntaxError(f'{service}: url is required for type ssh')
        if auth_method != AuthMethod.NONE:
            raise SyntaxError(
                f'{service}: type ssh supports auth-method none only. '
                f'Authentication is done by the SSH client (keys, agent)'
            )
        if credentials:
            term.warning(
                f'[service.{channel.remote_service}]',
                'credentials are not used by type ssh (use SSH keys or an agent)',
            )

        Repository.__init__(
            self,
            channel=channel,
            cache=cache,
            manifest=manifest,
            url=url,
            auth_method=AuthMethod.NONE,
            user=user,
            credentials=None,
            truststore=truststore,
        )

        options = Options(options or {})
        host, port, url_user, self._root = parse_ssh_url(url)
        self.client = SSHClient(
            host=host,
            port=port,
            user=user or url_user,
            options=options.get('ssh-options'),
            transfer=options.get('transfer', 'sftp'),
        )
        self.temp_folder = temp_folder
        self.op_mode = op_mode


    @property
    def tmpdir(self):
        return self.temp_folder.path


    # A server-side copy runs as the user of this service on the same host
    def can_copy_to(self, other: Repository) -> bool:
        return super().can_copy_to(other) and self.client.user == other.client.user


    def _path(self, channel: Channel, *parts: str) -> str:
        return build_path(self._root, channel.repository, channel.root_path, *parts)


    # Folder of an install channel: <path of url>/<repository>/<root_path>
    def install_folder(self) -> str:
        return self._path(self.channel)


    def _url(self, name: str, version: str) -> str:
        return build_path(
            self.url.rstrip('/'),
            self.channel.repository,
            self.channel.root_path,
            name,
            version,
        )


    def resource_url(self, pkg: Package) -> str:
        return self._url(pkg.name, pkg.version)


    # Lists the entries of a remote folder that pass "test -<kind>"
    def _list(self, path: str, kind: str) -> List[str]:
        script = (
            f'cd {shlex.quote(path or ".")} 2>/dev/null || exit 0; '
            f'for f in *; do [ -{kind} "$f" ] && printf "%s\\n" "$f"; done; exit 0'
        )
        return sorted(self.client.run_lines(script))


    def list_files(self, name: str, version: str) -> List[str]:
        return self._list(self._path(self.channel, name, version), 'f')


    def list_manifest_names(self, name: str, version: str) -> List[str]:
        suffix = '-manifest.json'
        return [f for f in self.list_files(name, version) if f.endswith(suffix)]


    def get_versions(self, name: str) -> List[str]:
        return self._list(self._path(self.channel, name), 'd')


    def list_package_names(self, pattern: str) -> Iterator[str]:
        for pkgname in self._list(self._path(self.channel), 'd'):
            if pattern and not fnmatch(pkgname, pattern):
                continue
            yield pkgname


    def _download(self, name: str, version: str, filename: str) -> Path:
        localfile = self.tmpdir / filename
        self.client.get(self._path(self.channel, name, version, filename), localfile)
        return localfile


    def get_package(self, pkg: Package) -> Path:
        manifest_path = None

        if self.channel.type == 'rbbuild':
            files = set(self.list_files(pkg.name, pkg.version))
            for legacy in (False, True):
                manifest_fname = self.manifest.make_filename(
                    pkg.name,
                    pkg.version,
                    pkg.toolchain,
                    legacy=legacy,
                )
                if manifest_fname in files:
                    manifest_path = self._download(pkg.name, pkg.version, manifest_fname)
                    break

        elif self.channel.type == 'plain':
            files = [(f, None) for f in self.list_files(pkg.name, pkg.version)]
            if files:
                manifest_path = self.plain_manifest(pkg.name, pkg.version, files)

        else:
            raise RuntimeError(f'Unknown SSH channel type {self.channel.type}')

        if not manifest_path:
            raise LookupError(f'Package not found: {pkg.name}-{pkg.version} ({pkg.toolchain})')

        return manifest_path


    def get_component(
        self,
        pkg: Package,
        component: Component,
    ) -> Path:
        return self._download(pkg.name, pkg.version, component.filename)


    def _exists(self, path: str) -> bool:
        proc = self.client.run(f'[ -e {shlex.quote(path)} ]', ok_codes=(0, 1))
        return proc.returncode == 0


    # Path of a temporary file next to target, hidden from _list()
    def _tmp_path(self, folder: str, filename: str) -> str:
        return build_path(folder, f'.{filename}.{uuid.uuid4().hex}.part')


    def _finalize(self, tmp: str, target: str, overwrite: bool) -> bool:
        if overwrite:
            script = f'mv -f {shlex.quote(tmp)} {shlex.quote(target)}'
        else:
            script = _FINALIZE.format(
                tmp=shlex.quote(tmp),
                target=shlex.quote(target),
                exists=EXISTS_EXIT_CODE,
            )
        proc = self.client.run(script, ok_codes=(0, EXISTS_EXIT_CODE))
        return proc.returncode == 0


    def upload_component(
        self,
        name: str,
        version: str,
        component: Component,
    ):
        if not component.localpath.exists():
            raise RuntimeError(f'Upload failed. {component.localpath!s} does not exist')

        term.info(f'[ ] {component.filename}', end='')

        if self.op_mode.dry_run is True:
            term.info(f'\r[{term.yellow("x")}] {component.filename} ({term.cyan("dry run")})', end='')
            return True

        folder = self._path(self.channel, name, version)
        target = build_path(folder, component.filename)
        conflict = VersionConflictError(
            f'{name}-{version} is already published to channel "{self.channel.name}"'
        )

        proc = self.client.run(
            f'mkdir -p {shlex.quote(folder)} && '
            f'if [ -e {shlex.quote(target)} ]; then exit {EXISTS_EXIT_CODE}; fi',
            ok_codes=(0, EXISTS_EXIT_CODE),
        )
        if proc.returncode == EXISTS_EXIT_CODE:
            term.info(f'\r[{term.red("!")}] {component.filename}')
            raise conflict

        tmp = self._tmp_path(folder, component.filename)
        try:
            self.client.put(component.localpath, tmp)
        except Exception:
            self.client.run(f'rm -f {shlex.quote(tmp)}', ok_codes=None)
            raise

        if not self._finalize(tmp, target, overwrite=False):
            term.info(f'\r[{term.red("!")}] {component.filename}')
            raise conflict

        term.info(f'\r[{term.green("*")}] {component.filename}', end='')


    # return True if file was copied, False if copy was skipped
    def copy(
        self,
        localfile: Path,
        name: str,
        version: str,
        source_channel: Channel,
        destination_channel: Channel,
        sha1sum: str,
    ) -> bool:
        source = self._path(source_channel, name, version, localfile.name)
        folder = self._path(destination_channel, name, version)
        target = build_path(folder, localfile.name)

        term.info(f'[ ] {localfile.name}', end='')

        if not self.op_mode.force and self._exists(target):
            term.info(f'\r[{term.yellow("x")}] {localfile.name} ({term.cyan("already exists")})')
            return False

        if self.op_mode.dry_run:
            term.info(f'\r[{term.yellow("x")}] {localfile.name} ({term.cyan("dry run")})')
            return True

        tmp = self._tmp_path(folder, localfile.name)
        self.client.run(
            f'mkdir -p {shlex.quote(folder)} && cp {shlex.quote(source)} {shlex.quote(tmp)}'
        )
        if not self._finalize(tmp, target, overwrite=bool(self.op_mode.force)):
            term.info(f'\r[{term.yellow("x")}] {localfile.name} ({term.cyan("already exists")})')
            return False

        term.info(f'\r[{term.green("*")}] {localfile.name}')
        return True


    def delete(
        self,
        name: str,
        version: str,
    ) -> bool:
        path = self._path(self.channel, name, version)
        lines = self.client.run_lines(
            f'if [ -d {shlex.quote(path)} ]; then rm -rf {shlex.quote(path)} && echo deleted; fi'
        )
        term.info(f'[{term.green("*")}] Deleted {term.cyan(self._url(name, version))}')
        return lines == ['deleted']
