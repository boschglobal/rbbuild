# SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

from typing import Dict, Union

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


    def from_string(self, deps_line: str) -> Dict[str, Dict[str, Package]]:
        return self.from_config([{'deps': deps_line.split(',')}])


    def from_config(self, dependencies_config: list) -> Dict[str, Dict[str, Package]]:
        dependencies = {}

        for pkg_items, sec_attrs in self.deps_parser.walk(dependencies_config):
            namespace = sec_attrs.get('namespace', '')
            entries = {}
            for item in pkg_items:
                pkg = self.deps_parser.parse_item(self._expand_variables(item), sec_attrs)
                if not pkg:
                    continue
                pkgid = repr(pkg)
                if pkgid in entries:
                    entries[pkgid].merge(pkg)
                else:
                    entries[pkgid] = pkg

            if namespace not in dependencies:
                dependencies[namespace] = {}
            dependencies[namespace].update(entries)

        return dependencies


