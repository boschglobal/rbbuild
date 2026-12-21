# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Keys of rbbuild configuration files are written with dashes, e.g.,
# remote-service. Underscores are accepted as aliases (remote_service).
# Internally, keys are stored with underscores, so that the DI layer can
# access them as attributes.
#
# Tables whose keys are names (of channels, services, ...) are not changed.

from typing import Tuple


# Tables whose keys are names, as paths of internal keys ('*' is any name)
_NAME_TABLES = {
    ('profile', 'channels'),
    ('profile', 'services'),
    ('profile', 'oss'),
    ('profile', 'issuetracker'),
    ('profile', 'sonar'),
    ('profile', 'licensedb'),
    ('profile', 'ci'),
    ('profile', 'toolchains'),
    ('profile', 'template_variables'),
    ('service',),
    ('profiles',),
    ('tool',),
}


def _convert(cfg: dict, old: str, new: str, path: Tuple[str, ...]) -> dict:
    names = path in _NAME_TABLES
    out = {}
    for key, value in cfg.items():
        out_key = key if names else key.replace(old, new)
        if isinstance(value, dict):
            child = '*' if names else key.replace('-', '_')
            value = _convert(value, old, new, (*path, child))
        out[out_key] = value
    return out


# Keys as stored internally: remote-service -> remote_service
def internal_keys(cfg: dict) -> dict:
    return _convert(cfg, '-', '_', ())


# Keys as written in configuration files: remote_service -> remote-service
def file_keys(cfg: dict) -> dict:
    return _convert(cfg, '_', '-', ())


# Lookup of a key in either spelling, for options of remote services
class Options(dict):
    def get(self, key, default=None):
        for candidate in (key, key.replace('-', '_'), key.replace('_', '-')):
            if candidate in self:
                return self[candidate]
        return default
