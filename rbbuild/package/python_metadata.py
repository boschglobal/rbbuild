# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Core metadata of Python packages:
# https://packaging.python.org/en/latest/specifications/core-metadata/

import email.parser
import tarfile
import zipfile

from pathlib import Path

from rbbuild.buildsystem._license_map import PYTHON_CLASSIFIER_LICENSE_MAP
from rbbuild.package.license import License
from rbbuild.package.package import Package


def parse_metadata(text: str) -> dict:
    msg = email.parser.Parser().parsestr(text)

    def field(key):
        return str(msg.get(key) or '').strip()

    return {
        'name':               field('Name'),
        'version':            field('Version'),
        'home_page':          field('Home-page'),
        'classifiers':        [str(c) for c in (msg.get_all('Classifier') or [])],
        'license_expression': field('License-Expression'),
        'license':            field('License'),
        'author':             field('Author'),
        'author_email':       field('Author-email'),
        'maintainer':         field('Maintainer'),
        'maintainer_email':   field('Maintainer-email'),
        'requires_dist':      [str(r) for r in (msg.get_all('Requires-Dist') or [])],
    }


# Metadata of a wheel or a source distribution, None if it has none
def read_metadata(path: Path) -> dict:
    content = None
    if path.name.endswith('.tar.gz'):
        with tarfile.open(path) as archive:
            for member in archive:
                parts = member.name.removeprefix('./').split('/')
                if member.isfile() and len(parts) == 2 and parts[1] == 'PKG-INFO':
                    content = archive.extractfile(member).read()
                    break
    else:
        with zipfile.ZipFile(path) as archive:
            for name in archive.namelist():
                folder, _, filename = name.partition('/')
                if filename == 'PKG-INFO' or (
                        folder.endswith('.dist-info') and filename == 'METADATA'):
                    content = archive.read(name)
                    break
    return parse_metadata(content.decode('utf-8', 'replace')) if content else None


# Sets the licenses and the copyright of a package
def apply_metadata(pkg: Package, item: dict):
    # 1. Prefer classifiers that resolve to a known SPDX ID (non-None entries).
    spdx_licenses = []
    unknown_classifier_licenses = []
    for classifier in item.get('classifiers', []):
        if classifier in PYTHON_CLASSIFIER_LICENSE_MAP:
            lic_id = PYTHON_CLASSIFIER_LICENSE_MAP[classifier]
            if lic_id:
                spdx_licenses.append(License(id=lic_id))
            else:
                unknown_classifier_licenses.append(License(name=classifier))

    if spdx_licenses:
        pkg.licenses = list(set(spdx_licenses))
    else:
        # 2. Fall back to explicit SPDX expression string (e.g. "BSD-2-Clause").
        license_expression = (item.get('license_expression') or '').strip()
        if license_expression:
            pkg.licenses = license_expression
        elif unknown_classifier_licenses:
            # 3. Classifiers present but no SPDX ID — use raw classifier names.
            pkg.licenses = list(set(unknown_classifier_licenses))
        else:
            # 4. Last resort: raw License field.
            license_name = (item.get('license') or '').strip()
            if license_name and license_name.upper() != 'UNKNOWN':
                pkg.licenses = license_name

    contacts = []
    for label, field in [
        ('Author', 'author'),
        ('Author-email', 'author_email'),
        ('Maintainer', 'maintainer'),
        ('Maintainer-email', 'maintainer_email'),
    ]:
        value = (item.get(field) or '').strip()
        if value:
            contacts.append(f'{label}: {value}')

    if contacts:
        pkg.copyright = '; '.join(contacts)
