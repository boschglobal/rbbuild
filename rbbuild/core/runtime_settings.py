# SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

from dataclasses import dataclass
from enum import Enum, IntEnum
from typing import Set


@dataclass
class OperationMode:
    debug: bool
    verbose: bool
    force: bool
    ignore_errors: bool
    dry_run: bool
    offline: bool
    manifest_only: bool
    transitive: bool
    refresh_cache: bool = False    # download files again that are in the cache


# End of a message about a package that was not found
def not_found_hint(op_mode: OperationMode) -> str:
    return ' in the download cache (--offline)' if op_mode.offline is True else ''


# For services that have no cache
def check_online(op_mode: OperationMode, service: str):
    if op_mode.offline is True:
        raise ConnectionError(f'{service} cannot be used with --offline')


# result of compare_packages()
class CompareState(Enum):
    SAME    = 0   # no change
    CHANGED = 1   # same package, but different version
    NEW     = 2   # newly added
    DELETED = 3   # only in previous
    MOVED   = 4   # same package, but different namespace


class DiffMode(IntEnum):
    BASIC       = 0
    COMMITS     = 1
    JIRADETAILS = 2
    GITDETAILS  = 3


@dataclass
class RuntimeSettings:
    profile_name: str
    profile_version: str
    channel: str
    platform: str
    toolchain: str
    op_mode: OperationMode
    filtered_components: Set
    skipped_components: Set
    profile_package: str = None


    # Loads and returns profile/component_registry/<pkgman>_components.json
    # The variable "pkgman" is a string that is defined as package URL type, i.e., pkg:<pkgman>/<package>
    #def component_registry(self, pkgman: str) -> dict:
    #    if pkgman not in self._component_registry:
    #        registry_json = self.profile_path / f'component_registry/{pkgman}_components.json'
    #
    #        #if not registry_json.exists():
    #        #    if self.inherited_profile_path:
    #        #        registry_json = self.inherited_profile_path / f'component_registry/{pkgman}_components.json'
    #
    #        if not registry_json.exists():
    #            raise LookupError(f'Component registry file {str(registry_json)} not found')
    #
    #        with open(registry_json, 'r') as jfd:
    #            self._component_registry[pkgman] = json.load(jfd)
    #
    #    return self._component_registry[pkgman]

