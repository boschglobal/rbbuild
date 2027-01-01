# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import re


# CPE names as defined by NIST IR 7695, as formatted string (2.3) or URI (2.2)
_VALUE = (r'(?:[*-]|[?*]*(?:[a-zA-Z0-9\-._]|'
          r'\\[\\*?!"#$%&\'()+,/:;<=>@\[\]^`{|}~])+[?*]*)')
_LANGUAGE = r'(?:[a-zA-Z]{2,3}(?:-(?:[a-zA-Z]{2}|[0-9]{3}))?|[*-])'
_CPE_2_3 = re.compile(
    rf'(cpe:2\.3:[aho*-]:{_VALUE}:{_VALUE}:)({_VALUE})'
    rf'((?::{_VALUE}){{2}}:{_LANGUAGE}(?::{_VALUE}){{4}})')
_CPE_2_2 = re.compile(r'cpe:/[aho]?(?::[a-zA-Z0-9._\-~%]*){0,6}', re.IGNORECASE)


def is_valid(cpe) -> bool:
    return isinstance(cpe, str) and bool(
        _CPE_2_3.fullmatch(cpe) or _CPE_2_2.fullmatch(cpe))


# Replaces the version '*' with the version of the package
def with_version(cpe: str, version: str) -> str:
    match = _CPE_2_3.fullmatch(cpe)
    if not match or match.group(2) != '*' or not version:
        return cpe
    escaped = re.sub(r'([^a-zA-Z0-9\-._])', r'\\\1', version)
    return f'{match.group(1)}{escaped}{match.group(3)}'
