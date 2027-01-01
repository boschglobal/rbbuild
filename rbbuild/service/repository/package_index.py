# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import json
import os
import re
import subprocess

from dataclasses import asdict
from pathlib import Path
from typing import Iterator, List
from urllib.parse import urlparse

from packaging.version import InvalidVersion, Version

from rbbuild.core.channel import Channel
from rbbuild.core.runtime_settings import OperationMode
from rbbuild.core.temp_folder import TempFolder
from rbbuild.core.toolchain import Toolchain
from rbbuild.librbb.crypto import compute_sha1sum, compute_sha256sum
from rbbuild.librbb.program import require_program
from rbbuild.librbb.term import term
from rbbuild.package.component import Component
from rbbuild.package.manifest import Manifest
from rbbuild.package.package import Package
from rbbuild.package.python_metadata import apply_metadata, read_metadata
from rbbuild.service.remote_service import AuthMethod
from rbbuild.service.rest_helper import RESTHelper

from .index_files import (
    ACCEPT,
    IndexFile,
    parse_index,
    select_file,
    selectable_versions,
    supported_tags,
)
from .repository import Repository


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


# List of the files of a version in the download cache
_FILES_JSON = 'index-files.json'


def _normalize(name: str) -> str:
    return re.sub(r'[-_.]+', '-', name).lower()


# A Python package index, e.g., PyPI. It is written by uv. Only entries with
# pkg:pypi read it: uv has no command that only downloads the files.
class PackageIndex(Repository):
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
        manifest: Manifest,
        temp_folder: TempFolder,
        toolchain: Toolchain,
        listings: dict,
    ):
        super().__init__(cache=cache, channel=channel, manifest=manifest, url=url,
                         auth_method=auth_method, user=user,
                         credentials=credentials, truststore=truststore)
        self.temp_folder = temp_folder
        self.toolchain = toolchain
        # Answers of the indexes, shared by all objects of this run
        self.listings = listings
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


    def _list_files(self, name: str) -> List[IndexFile]:
        url = f'{self.index_url.rstrip("/")}/{_normalize(name)}/'
        if url not in self.listings:
            resp = self.session.get(url, headers={**self.headers, 'Accept': ACCEPT},
                                    auth=self.auth)
            if resp.status_code == 404:
                return []
            resp.raise_for_status()
            self.listings[url] = parse_index(resp)
        return self.listings[url]


    def _version_folder(self, name: str, version: str) -> Path:
        return self.cache.base_path / name / version


    # The files of a version. The list is cached, so that a pinned version
    # needs no connection once its file is in the cache.
    def _version_files(self, name: str, version: str) -> List[IndexFile]:
        cached = self._version_folder(name, version) / _FILES_JSON
        if self._needs_download(cached):
            if self.offline is True:
                return []
            try:
                wanted = Version(version)
            except InvalidVersion:
                return []
            files = [f for f in self._list_files(name) if f.version == wanted]
            if not files:
                return []
            downloaded = self.temp_folder.path / _FILES_JSON
            downloaded.write_text(json.dumps([asdict(f) for f in files], indent=4))
            self._add_to_cache(downloaded, cached)
        return [IndexFile(**f) for f in json.loads(cached.read_text())]


    def get_versions(self, name: str) -> List[str]:
        if self.offline is True:
            files = [f for path in (self.cache.base_path / name).glob(f'*/{_FILES_JSON}')
                     for f in self._version_files(name, path.parent.name)]
        else:
            files = self._list_files(name)
        return selectable_versions(files)


    # list_versions() of the other services reads the manifests of the cache
    def list_versions(self, name: str, version: str) -> List[str]:
        if version:
            return [version]
        return sorted(self.get_versions(name), key=Version, reverse=True)


    def find_package(self, pkg: Package) -> Package:
        files = self._version_files(pkg.name, pkg.version)
        if not files:
            return None

        specifier = pkg.component_specifier
        suffixes = {suffix for _, suffix in specifier.items if suffix} if specifier else set()
        file = select_file(files, supported_tags(pkg.toolchain or self.toolchain), suffixes)
        if not file:
            raise LookupError(
                f'{pkg}: {self.index_url} has no wheel or source distribution '
                f'that fits{" suffix=" + ",".join(sorted(suffixes)) if suffixes else ""}. '
                f'Files: {", ".join(f.filename for f in files)}')

        pkg_out = Package(name=pkg.name, version=pkg.version)
        pkg_out.purl = f'pkg:pypi/{pkg.name}@{pkg.version}'
        pkg_out.url = file.url
        component = Component(name='wheel' if file.is_wheel else 'sdist',
                              suffix=file.suffix, filename=file.filename, type='python')
        pkg_out.components = [component]

        # The licenses are only known from the file
        localpath = next(self.find_components(pkg_out)).localpath
        component.checksum = compute_sha1sum(localpath)
        metadata = read_metadata(localpath)
        if metadata:
            apply_metadata(pkg_out, metadata)
        return pkg_out


    def get_component(self, pkg: Package, component: Component) -> Path:
        file = next((f for f in self._version_files(pkg.name, pkg.version)
                     if f.filename == component.filename), None)
        if not file:
            raise LookupError(f'{self.index_url} has no file {component.filename}')
        if not file.sha256:
            raise RuntimeError(f'{self.index_url} has no SHA-256 checksum of {file.filename}')

        # The files may be on another host, which must not get the credentials
        own_host = urlparse(file.url).netloc == urlparse(self.index_url).netloc
        rest_helper = RESTHelper(self.temp_folder.path, progress_cb=self.progress_cb,
                                 session=self.session)
        localfile = rest_helper.download_file(
            url=file.url,
            headers=self.headers if own_host else {},
            auth=self.auth if own_host else None,
            filename=file.filename,
        )
        sha256sum = compute_sha256sum(localfile)
        if sha256sum != file.sha256.lower():
            localfile.unlink()
            raise RuntimeError(f'Checksum mismatch of {file.filename}: expected '
                               f'{file.sha256}, got {sha256sum}')
        return localfile


    def resource_url(self, pkg: Package) -> str:
        return pkg.url


    def get_package(self, pkg: Package) -> Path:
        raise NotImplementedError('A package index has no manifests')


    def delete(self, name: str, version: str) -> bool:
        raise NotImplementedError('Packages cannot be deleted from a package index')


    def upload_component(self, name: str, version: str, component: Component):
        raise NotImplementedError('See publish()')


    def list_package_names(self, pattern: str) -> Iterator[str]:
        raise NotImplementedError('The packages of a package index are not listed')


    def list_manifest_names(self, name: str, version: str) -> List[str]:
        return []
