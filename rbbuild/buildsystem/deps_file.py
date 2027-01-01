# SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

from typing import Dict, List, Union

from rbbuild.deps.parser import DepsParser
from rbbuild.resolver.resolver import Resolver
from rbbuild.package.metadata import Metadata
from rbbuild.package.package import Package


class DepsFile:
    def __init__(
        self,
        deps_parser: DepsParser,
        resolver: Resolver,
        metadata: Metadata,
    ):
        self.resolver = resolver
        self.deps_parser = deps_parser
        self.metadata = metadata


    # Entries may name values of the repository, e.g., mydep-$PACKAGE_VERSION
    def _expand_variables(self, item: Union[str, dict]) -> Union[str, dict]:
        entry = item.get('entry', '') if isinstance(item, dict) else item
        if '$PACKAGE_' not in entry:
            return item
        variables = {
            '$PACKAGE_VERSION':  str(self.metadata.version),
            '$PACKAGE_NAME':     self.metadata.name,
            '$PACKAGE_MAJOR':    str(self.metadata.major),
            '$PACKAGE_MINOR':    str(self.metadata.minor),
            '$PACKAGE_REVISION': str(self.metadata.revision),
            '$PACKAGE_BUILD':    str(self.metadata.build),
        }
        for variable, value in variables.items():
            entry = entry.replace(variable, value)
        return {**item, 'entry': entry} if isinstance(item, dict) else entry


    # Entries that only contain metadata are not part of the result
    def from_config(self, dependencies_config: list) -> Dict[str, Dict[str, Package]]:
        dependencies = {}

        for pkg_items, sec_attrs in self.deps_parser.walk(dependencies_config):
            namespace = sec_attrs.get('namespace', '')
            entries = {}
            skipped = False
            for item in pkg_items:
                pkg = self.deps_parser.parse_item(self._expand_variables(item), sec_attrs)
                if not pkg:
                    continue
                if not pkg.install_action.is_fetched:
                    skipped = True
                    continue
                pkgid = repr(pkg)
                if pkgid in entries:
                    entries[pkgid].merge(pkg)
                else:
                    entries[pkgid] = pkg

            if skipped and not entries:
                continue

            if namespace not in dependencies:
                dependencies[namespace] = {}
            dependencies[namespace].update(entries)

        return dependencies


    # The entries that only contain metadata, see PackageInstallAction
    def metadata_entries(self, dependencies_config: list) -> List[Package]:
        packages = [
            self.deps_parser.parse_item(self._expand_variables(item), sec_attrs)
            for items, sec_attrs in self.deps_parser.walk(dependencies_config)
            for item in items
        ]
        return [pkg for pkg in packages if pkg and not pkg.install_action.is_fetched]
