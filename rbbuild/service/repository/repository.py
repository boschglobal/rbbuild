# SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import json
import shutil

from abc import ABCMeta, abstractmethod
from copy import copy
from pathlib import Path
from typing import Callable, Iterator, List, Set, Tuple

from rbbuild.core.channel import Channel
from rbbuild.core.toolchain import Toolchain
from rbbuild.librbb.crypto import compute_sha1sum
from rbbuild.librbb.term import term
from rbbuild.package.component import Component
from rbbuild.package.manifest import Manifest
from rbbuild.package.package import Package
from rbbuild.service.remote_service import RemoteService, AuthMethod
from rbbuild.service.utility import version_sort_function


class LocalFileStorage:
    pass


# Raised when a package version was already published to a channel and
# cannot be overwritten (e.g. HTTP 403/409, or a pre-existing component).
class VersionConflictError(RuntimeError):
    pass


# abstract class implemented by repository instances (Artifactory, ...)
class Repository(RemoteService, metaclass=ABCMeta):
    # Components that come over a network are checked against the checksum of
    # the manifest; local files and the cache are trusted.
    verify_checksums = True

    # False for services that can be used with --offline
    needs_connection = True

    # The manifests come from the server, not from the dependency itself
    has_remote_manifests = True

    # Only use the cache, set by RepositoryManager
    offline = False

    # Files that were downloaded again in this run, shared by all services of
    # RepositoryManager. None: use the files of the cache.
    refreshed: Set[Path] = None


    def __init__(
        self,
        cache: LocalFileStorage,
        channel: Channel,
        manifest: Manifest,
        url: str,
        auth_method: AuthMethod,
        user: str,
        credentials: str,
        truststore: bool,
    ):
        RemoteService.__init__(
            self,
            url=url,
            auth_method=auth_method,
            user=user,
            credentials=credentials,
            truststore=truststore,
        )
        self.cache=cache
        self.channel=channel
        self.manifest=manifest

        # Callback to print progress (terminal or UI)
        self.progress_cb: Callable[[int, int], None] = term.print_download_progress


    # Returns a list of version strings
    @abstractmethod
    def get_versions(self, name: str) -> List[str]:
        pass


    # Download manifest and return Path (temp)
    @abstractmethod
    def get_package(
        self,
        name: str,
        version: str,
        toolchain: Toolchain,
    ) -> Path:
        pass


    @abstractmethod
    def get_component(
        self,
        pkg: Package,
        component: Component,
    ) -> Path:
        pass


    # Delete package version, return True if file deletion was executed
    @abstractmethod
    def delete(
        self,
        name: str,
        version: str,
    ) -> bool:
        pass


    @abstractmethod
    def upload_component(
        self,
        name: str,
        version: str,
        component: Component,
    ):
        pass


    @abstractmethod
    def list_package_names(self, pattern: str) -> Iterator[str]:
        pass


    # Return all manifest filenames for an exact name+version
    # (e.g. ['boost-1.0-linux-native-manifest.json', 'boost-1.0-native-manifest.json'])
    @abstractmethod
    def list_manifest_names(self, name: str, version: str) -> List[str]:
        pass


    # Identification URL for a package within this service.
    @abstractmethod
    def resource_url(self, pkg: Package) -> str:
        pass


    #
    # Common repository methods
    #

    # True if copy() on this service can copy to a channel of the other
    # service. Services with more settings than the URL must override it.
    def can_copy_to(self, other: 'Repository') -> bool:
        return type(self) is type(other) and self.url == other.url


    # Writes a manifest for a 'plain' channel from (filename, checksum) pairs
    def plain_manifest(
        self,
        name: str,
        version: str,
        files: List[Tuple[str, str]],
    ) -> Path:
        manifest_data = {
            'json_version': 5,
            'package': {
                'version_package': name,
                'version_string': version,
                'components': [],
            }
        }
        for filename, checksum in files:
            suffix = None
            if '.' in filename:
                _, suffix = filename.rsplit('.', maxsplit=1)
            manifest_data['package']['components'].append({
                'name':     filename,
                'suffix':   suffix,
                'filename': filename,
                'checksum': checksum,
            })

        localfile = self.tmpdir / f'{name}-{version}-manifest.json'
        with open(localfile, 'w') as fd:
            json.dump(manifest_data, fd, indent=4)

        return localfile


    def list_versions(self, name: str, version: str) -> List[str]:
        if version:
            return [version]

        # Versions that the server does not list anymore stay in the cache: their
        # files are needed to uninstall them
        source = self.cache if self.offline is True else self
        return sorted(set(source.get_versions(name)), key=version_sort_function, reverse=True)


    # True once per file and run if the files of the cache are replaced
    def _needs_download(self, localfile: Path) -> bool:
        if self.refreshed is None or self.offline is True:
            return not localfile.exists()
        return localfile not in self.refreshed


    def _add_to_cache(self, downloaded: Path, localfile: Path):
        localfile.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(downloaded, localfile)
        if self.refreshed is not None:
            self.refreshed.add(localfile)


    def find_package(self, pkg: Package) -> Package:
        localfile = self.cache.get_package(pkg=pkg)
        if self._needs_download(localfile):
            if self.offline is True and self.has_remote_manifests:
                return None

            try:
                downloaded = self.get_package(pkg=pkg)
            except LookupError:
                return None
            except Exception:
                raise

            self._add_to_cache(downloaded, localfile)

        pkg_out = self.manifest.load(localfile)
        return pkg_out


    def find_components(
        self,
        pkg: Package,
    ) -> Iterator[Component]:
        for comp in pkg.components:
            localfile = self.cache.get_component(pkg, comp)
            if self._needs_download(localfile):
                if self.offline is True:
                    raise LookupError(
                        f'{comp.filename} of {pkg.name}-{pkg.version} is not in the '
                        'download cache (--offline)')

                downloaded = self.get_component(pkg, comp)
                if not downloaded:
                    continue
                if self.verify_checksums and comp.checksum:
                    sha1sum = compute_sha1sum(downloaded)
                    if sha1sum.lower() != comp.checksum.lower():
                        downloaded.unlink(missing_ok=True)
                        raise RuntimeError(
                            f'Checksum mismatch of {comp.filename} '
                            f'({pkg.name}-{pkg.version}): expected '
                            f'{comp.checksum}, got {sha1sum}')

                self._add_to_cache(downloaded, localfile)

            component = copy(comp)
            component.localpath = localfile
            component.sha1sum = compute_sha1sum(localfile)
            yield component

