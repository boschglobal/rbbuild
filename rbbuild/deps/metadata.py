# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import re

from typing import Iterator, List

from packaging.licenses import (
    InvalidLicenseExpression,
    canonicalize_license_expression,
)

from rbbuild.package import cpe
from rbbuild.package.package import Package, PackageInstallAction


# Removes the invalid attributes of an entry. Returns a message for each.
def drop_invalid_attributes(entry: Package) -> List[str]:
    problems = []
    if entry.cpe is not None and not cpe.is_valid(entry.cpe):
        problems.append(f'{entry.entry}: invalid CPE "{entry.cpe}"')
        entry.cpe = None

    for lic in entry.licenses or []:
        # The name of a license is free text
        expression = lic.expression or lic.id
        if not expression:
            continue
        try:
            canonicalize_license_expression(expression)
        except InvalidLicenseExpression:
            problems.append(
                f'{entry.entry}: the license "{expression}" is not a valid '
                'SPDX expression')
            entry.licenses = None
            break
    return problems


# Applies the entries that rbbuild does not fetch to the dependencies of the
# package. Returns a message for each entry that does not fit.
def apply_entries(entries: List[Package], mypkg: Package) -> List[str]:
    problems = []
    for entry in entries:
        if not entry.entry.startswith('pkg:'):
            problem = 'the entry must be a PackageURL'
        elif entry.install_action == PackageInstallAction.UPDATE_METADATA:
            problem = _update(entry, mypkg)
        else:
            problem = _declare(entry, mypkg)
        if problem:
            problems.append(
                f'{entry.entry} (package_install_action='
                f'{entry.install_action}): {problem}')
    return problems


def _update(entry: Package, mypkg: Package) -> str:
    installed = [pkg for pkg in _walk(mypkg)
                 if not pkg.channel and _is_same_package(pkg, entry)]
    if not installed:
        return 'no package manager installed this package'

    matches = [pkg for pkg in installed
               if entry.version in (None, pkg.version)]
    if not matches:
        versions = ', '.join(sorted({pkg.version for pkg in installed}))
        return f'the installed version is {versions}'

    for pkg in matches:
        pkg.apply_sbom_attributes(entry)


def _declare(entry: Package, mypkg: Package) -> str:
    if not entry.version or re.search(r'^[<>=!~^]|[*,\s]', entry.version):
        return 'an exact version is required'

    if any(_is_same_package(pkg, entry) for pkg in mypkg.dependencies.values()
           if pkg.install_action != PackageInstallAction.METADATA_ONLY):
        return ('the package is installed. Use package_install_action='
                'update-metadata to correct its data')

    if entry.cpe:
        entry.cpe = cpe.with_version(entry.cpe, entry.version)
    mypkg.dependencies[str(entry.purl)] = entry


def _is_same_package(pkg: Package, entry: Package) -> bool:
    return bool(pkg.purl) and (
        (pkg.purl.type, pkg.purl.namespace, pkg.purl.name)
        == (entry.purl.type, entry.purl.namespace, entry.purl.name))


def _walk(pkg: Package) -> Iterator[Package]:
    for child in pkg.dependencies.values():
        yield child
        yield from _walk(child)
