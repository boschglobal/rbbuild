# SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import os

from fnmatch import fnmatch
from git import Repo, InvalidGitRepositoryError
from typing import List, Optional

from rbbuild.container.config_keys import boolean_option


# Channels of this type install packages on a host instead of storing them.
# They are sinks: they can be published or promoted to, but never read.
INSTALL_TYPE = 'install'

# Built-in channel for entries with pkg:pypi
PYTHON_INDEX = 'python-index'


# Branch of the project: BRANCH_NAME (set by CI, also to the tag of tag
# builds), else the branch of the git checkout
def project_branch(source_path: str) -> Optional[str]:
    if os.environ.get('BRANCH_NAME'):
        return os.environ['BRANCH_NAME']
    if not source_path:
        return None
    try:
        repo = Repo(source_path)
        if repo.head.is_detached is False:
            return repo.head.ref.name
    except InvalidGitRepositoryError:
        pass
    return None


# Name of the channel whose "branch_pattern" matches the project branch, or
# None. At most one channel may match.
def _branch_channel(channels_config: dict, source_path: str) -> Optional[str]:
    branch = project_branch(source_path)
    if not branch:
        return None
    matches = [
        chname for chname, cfg in channels_config.items()
        if any(fnmatch(branch, pattern) for pattern in cfg.get('branch_pattern', []))
    ]
    if len(matches) > 1:
        raise SyntaxError(
            f'Branch {branch} matches the branch-pattern of several channels: {", ".join(matches)}. '
            f'Use publish-also to publish to several channels'
        )
    return matches[0] if matches else None


def _is_install(channels_config: dict, chname: str) -> bool:
    return (channels_config.get(chname) or {}).get('type') == INSTALL_TYPE


# Package indexes are sinks, too. RBBuildConfiguration sets package_index.
def _is_index(channels_config: dict, chname: str) -> bool:
    return (channels_config.get(chname) or {}).get('package_index') is True


def _is_sink(channels_config: dict, chname: str) -> bool:
    return _is_install(channels_config, chname) or _is_index(channels_config, chname)


def _selected_names(selection: Optional[str], channels_config: dict, source_path: str) -> List[str]:
    if selection:
        return [name.strip() for name in selection.split(',') if name.strip()]
    branch_channel = _branch_channel(channels_config, source_path)
    return [branch_channel] if branch_channel else []


# Raises if a channel is read that cannot be read
def check_readable(name: str, channels_config: dict, purpose: str):
    if _is_install(channels_config, name):
        raise SyntaxError(f'Channel {name} is an install channel and cannot be read ({purpose})')
    if _is_index(channels_config, name):
        raise SyntaxError(f'Channel {name} is a package index and cannot be read ({purpose})')


# Channels to publish to: the selection ("a,b"), else the channel matching the
# project branch, else the default channel; each followed by its
# "publish_also" channels. Duplicates are removed.
def publish_channel_names(
    selection: Optional[str],
    default_channel: str,
    channels_config: dict,
    source_path: str,
) -> List[str]:
    names = []
    for name in _selected_names(selection, channels_config, source_path) or [default_channel]:
        cfg = channels_config.get(name)
        if cfg is None:
            raise LookupError(f'Channel {name} not found')
        for linked in [name, *cfg.get('publish_also', [])]:
            linked_cfg = channels_config.get(linked)
            if linked_cfg is None:
                raise LookupError(f'Channel {linked} (publish-also of {name}) not found')
            if linked != name and linked_cfg.get('publish_also'):
                raise SyntaxError(
                    f'[profile.channels.{name}]: publish-also channel {linked} has publish-also '
                    f'itself; only one level is supported'
                )
            if linked not in names:
                names.append(linked)

    # The first repository channel determines the version (.devN)
    repositories = [n for n in names if not _is_sink(channels_config, n)]
    development = {boolean_option(channels_config[n], 'development', False, f'[profile.channels.{n}]')
                   for n in repositories}
    if len(development) > 1:
        raise SyntaxError(
            f'Channels {", ".join(repositories)} differ in "development"; '
            f'packages published together need the same version'
        )
    return names


class Channel:
    def __init__(
        self,
        name: str,
        default_channel: str,
        channels_config: dict,
        source_path: str,
        for_dependencies: bool = True,
    ):
        # Usually, the channel name is defined when reading from manifests,
        # or when it is explicitly defined as package prefix in deps.json.
        #
        # Dependencies are resolved from the first repository channel of the
        # selection ("a,b", else the channel whose "branch_pattern" matches
        # the project branch), else from "default_channel". Install channels
        # and package indexes are skipped: they cannot be read.
        if for_dependencies:
            candidates = _selected_names(name, channels_config, source_path)
            name = next((n for n in candidates if not _is_sink(channels_config, n)), None)
            if not name:
                name = default_channel

        cfg = channels_config.get(name)
        if not cfg:
            raise LookupError(f'Channel {name} not found')
        section = f'[profile.channels.{name}]'

        self.name: str                 = name
        self.type: str                 = cfg['type']
        # "host" is an alias of "remote_service"
        self.remote_service: str       = cfg.get('remote_service') or cfg.get('host')
        self.repository: str           = cfg.get('repository', '')
        self.root_path: str            = cfg.get('root_path', '')
        self.redirect_repos: List[str] = cfg.get('redirect_repos', [])
        # Channels published together with this channel (one level)
        self.publish_also: List[str]   = cfg.get('publish_also', [])
        self.project: str              = cfg.get('project') # cfg.get('project', '~' + os.environ.get('USER', ''))
        # permission level, one of: read, upload, overwrite, delete --> enum
        self.permissions: str          = cfg.get('permissions', 'delete')
        self.publish: bool             = boolean_option(cfg, 'publish', True, section)
        self.development: bool         = boolean_option(cfg, 'development', False, section)   # will append .devN to the version if True
        self.config: dict              = cfg

        if not self.remote_service:
            raise SyntaxError(f'[profile.channels.{name}]: remote-service is required')


    @property
    def is_install(self) -> bool:
        return self.type == INSTALL_TYPE


    @property
    def is_index(self) -> bool:
        return self.config.get('package_index') is True


    def __repr__(self) -> str:
        return f'Channel(name={self.name}, type={self.type}, repository={self.repository}, root_path={self.root_path}, redirect_repos={self.redirect_repos!s}, project={self.project}, permissions={self.permissions}, publish={self.publish}, development={self.development})'


    def __str__(self) -> str:
        return self.name

