# SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import functools

from rbbuild.docsystem.pandoc import Dependencies, Pandoc
from rbbuild.docsystem.sphinx import Sphinx
from rbbuild.librbb.term import term
from rbbuild.package.package import Package


class DocumentationRunner:
    def __init__(self, rbbuild_config: dict, pandoc: Pandoc, sphinx: Sphinx, rbbuild=None):
        self.rbbuild_config = rbbuild_config if rbbuild_config else {}
        self.pandoc = pandoc
        self.sphinx = sphinx
        self.rbbuild = rbbuild


    # The resolved dependencies of the repository, for diagrams. They are only
    # resolved if a document needs them, because this may access channels.
    def _dependencies(self) -> Dependencies:
        dependencies = Dependencies()
        for entries in self.rbbuild.dependencies.values():
            result = self.rbbuild.resolver.run(entries, transitive=True, skip_build_only=True)
            if result.problems:
                raise RuntimeError('\n'.join(result.problems))
            dependencies.packages.update(result.packages)
            dependencies.top_level.extend(result.top_level)
        return dependencies


    def build_documentation(self, mypkg: Package):
        deps_map = functools.cache(self._dependencies)
        doctools = set(self.rbbuild_config.get('documentation_tools', []))

        if 'pandoc' in doctools:
            for outfile in self.pandoc.build_documentation(deps_map, mypkg):
                term.info(f'[{term.bright_white("pandoc")}]', f'generated document {term.cyan(str(outfile))}')
                pass

        if 'sphinx' in doctools:
            for outfile in self.sphinx.build_documentation(deps_map, mypkg):
                term.info(f'[{term.bright_white("sphinx")}]', f'generated document {term.cyan(str(outfile))}')
                pass
