# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import os
import subprocess

from typing import Iterator, List

from rbbuild.core.channel import Channel
from rbbuild.core.runtime_settings import OperationMode
from rbbuild.librbb.program import require_program
from rbbuild.librbb.term import term
from rbbuild.package.component import Component
from rbbuild.package.package import Package
from rbbuild.service.remote_service import AuthMethod, RemoteService


# Wheels and source distributions of a package. Raises if an index would
# refuse them.
def index_files(pkg: Package) -> List[Component]:
    files = [c for c in pkg.components
             if c.type in ('python', None) and c.filename.endswith(('.whl', '.tar.gz'))]
    if not files:
        raise LookupError(f'{pkg} has no wheel or source distribution '
                          f'for the package index {pkg.channel}')
    local = [c.filename for c in files if '+' in c.filename]
    if local:
        raise ValueError(
            f'The package index {pkg.channel} does not accept versions with a local part, '
            f'e.g., development versions: {", ".join(local)}')
    return files


# A Python package index, e.g., PyPI. It is only written, by uv.
class PackageIndex(RemoteService):
    needs_connection = True


    def __init__(
        self,
        channel: Channel,
        url: str,
        auth_method: AuthMethod,
        user: str,
        credentials: str,
        truststore: bool,
        cache,
        options: dict,
        op_mode: OperationMode,
    ):
        super().__init__(url=url, auth_method=auth_method, user=user,
                         credentials=credentials, truststore=truststore)
        self.channel = channel
        self.user = user
        self.credentials = credentials
        self.truststore = truststore
        self.op_mode = op_mode
        self.index_url = options.get('index-url')
        if not url or not self.index_url:
            raise SyntaxError(
                f'[profile.services.{channel.remote_service}]: url and index-url are required')


    # The credentials are not visible in the list of processes
    def _environment(self) -> dict:
        environ = os.environ.copy()
        if self.credentials and self.user:
            environ['UV_PUBLISH_USERNAME'] = self.user
            environ['UV_PUBLISH_PASSWORD'] = self.credentials
        elif self.credentials:
            environ['UV_PUBLISH_TOKEN'] = self.credentials
        if self.truststore:
            environ['UV_SYSTEM_CERTS'] = '1'
        return environ


    # uv skips files that the index already has, see --check-url
    def publish(self, components: List[Component]) -> Iterator[Component]:
        if self.op_mode.dry_run is True:
            for component in components:
                term.info(f'[{term.yellow("x")}] {component.filename} \u2192 '
                          f'{self.channel.name} ({term.cyan("dry run")})')
            return
        argv = [require_program('uv'), 'publish', '--publish-url', self.url,
                '--check-url', self.index_url, *(str(c.localpath) for c in components)]
        proc = subprocess.run(argv, env=self._environment())
        if proc.returncode != 0:
            raise RuntimeError(f'uv publish to {self.channel.name} failed ({proc.returncode})')
        for component in components:
            term.info(f'[{term.green("*")}] {component.filename}')
            yield component
