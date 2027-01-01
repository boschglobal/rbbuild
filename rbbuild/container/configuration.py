# SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import os
import re
import sys
import tomllib

from dependency_injector import providers
from pathlib import Path
from typing import List

from rbbuild.container.config_keys import boolean_option, internal_keys
from rbbuild.container.config_roots import config_root_packages, load_config_roots
from rbbuild.core.channel import PYTHON_INDEX
from rbbuild.core.runtime_settings import OperationMode, CompareState, DiffMode
from rbbuild.deps.converter import deps_json_to_config, load_deps_json
from rbbuild.librbb.term import term

from rbbuild.sourcedir.jenkinsfile import Jenkinsfile


# Build tools that need a toolchain, with the file that activates each of them
_TOOLCHAIN_BUILD_TOOLS = {
    'cmake': 'CMakeLists.txt',
}

# Variables that rbbuild replaces itself ($OBJ in [packaging], $PACKAGE in
# install channels, ...): kept when environment variables are expanded
_RBBUILD_VARIABLES = ('OBJ', 'STAGING', 'DOCUMENTATION', 'PACKAGE')


# Keys of the former version.properties are ignored: only version of
# [project] and the environment set the version
_IGNORED_VERSION_KEYS = ('version_major', 'version_minor', 'version_revision', 'version_build')


def _ignore_version_keys(cfg: dict):
    project = cfg.get('project', {})
    for key in _IGNORED_VERSION_KEYS:
        if key in project:
            del project[key]
            term.warning('deprecated', f'{key.replace("_", "-")} of [project] is ignored: use version')


# Normalize sub-section keys so that 'build-tools', 'build_tools', and
# 'build.tools' are all treated as the same key.  The canonical storage
# form uses underscores so the DI layer can access them as attributes.
def _normalize_config(cfg: dict) -> dict:
    def normalize(k): return re.sub(r'[-.]+', '_', k).lower()

    cfg_out = {}

    for k, v in cfg.items():
        if type(v) is dict:
            cfg_out[normalize(k)] = _normalize_config(v)
        else:
            cfg_out[normalize(k)] = v
    return cfg_out


# Credentials only come from the user configuration or RBB_CREDENTIALS, never
# from the files of a repository or a profile (REQ-0005)
def _reject_credentials(cfg: dict, source: Path):
    sections = {
        **{f'service.{name}': value for name, value in cfg.get('service', {}).items()},
        **{f'profile.services.{name}': value
           for name, value in cfg.get('profile', {}).get('services', {}).items()},
    }
    for name, section in sections.items():
        if isinstance(section, dict) and 'credentials' in section:
            raise SyntaxError(
                f'{source}: [{name}] has credentials, which belong in the user '
                f'configuration (~/.config/rbbuild/rbbuild.toml) or in RBB_CREDENTIALS'
            )


class RBBuildConfiguration(providers.Configuration):
    # Fallback for $RBB_CONFIG_PATH in config files if the env variable is unset
    _rbbuild_config_path: Path = None

    # Source folder of the loaded project configuration, if any
    _project_source_path: Path = None

    # toolchain-<platform> settings of the user config; they override the profile
    _user_toolchain_defaults: dict = None

    # [rbbuild] of the user config and the project; they override the profile
    _rbbuild_settings: tuple = ()

    # The profile is selected by the user config, not by -P or the Jenkinsfile
    _is_user_profile: bool = False

    # Remote services of RBB_CREDENTIALS
    _env_credentials: frozenset = frozenset()

    def load_configuration(
        self,
        rbbuild_root_path: Path,
        rbbuild_config_path: Path,
    ):
        self._rbbuild_config_path = rbbuild_config_path
        self.paths.rbbuild_root.from_value(str(rbbuild_root_path))
        # Load rbbuild config (defaults)
        rbbuild_config = rbbuild_config_path / 'rbbuild.toml'
        self.paths.rbbuild_config.from_value(rbbuild_config)
        self._load_toml_file(rbbuild_config, profile=False)

        # Load user config
        user_config_path = Path(self.paths.user_config())
        self.paths.user_config.from_value(user_config_path)  # Convert type to Path
        user_config = user_config_path / 'rbbuild.toml'
        if user_config.exists():
            self._load_toml_file(user_config, profile=False, user=True)
            self._is_user_profile = True
            self._user_toolchain_defaults = {
                key: value for key, value in (self.settings() or {}).items()
                if key.startswith('toolchain_')
            }

        # Credentials of CI jobs, also without user configuration
        self._load_credentials()


    # Loads configuration elements from rbbuild.toml or other project
    # configuration files (e.g., pyproject.toml).
    #
    # Project configuration is only relevant for rbbuild and rbfoss (i.e.,
    # where these tools work with actual source code repositories).
    # Hence, this method is loaded explicitly by those tools rather than
    # called by default with load_configuration().
    def load_project_configuration(self, source_path: Path):
        cfg = {}
        pyproject_toml = source_path / 'pyproject.toml'
        if pyproject_toml.exists():
            cfg = self._load_pyproject_toml(pyproject_toml)
            cfg = _normalize_config(cfg)

        rbbuild_toml = source_path / 'rbbuild.toml'
        if rbbuild_toml.exists():
            with open(rbbuild_toml, 'rb') as fd:
                rbbuild_toml_cfg = tomllib.load(fd)
                rbbuild_toml_cfg = _normalize_config(rbbuild_toml_cfg)

            # Need to merge config files recursively. Example:
            #
            # pyproject.toml:
            #   [project]
            #   name = ...
            #   license = ...
            #   authors = ...
            #   maintainers = ...
            #
            # rbbuild.toml:
            #   [project]
            #   name = ...
            #   version = ...
            #
            # If we simply did cfg.update(rbbuild_toml_cfg) then only
            # "name" and "version" are taken over.
            # The other fields (license, authors, maintainers) would vanish.

            def _merge_config(cfg, updated_cfg):
                for k, v in updated_cfg.items():
                    if type(v) is dict:
                        cfg[k] = _merge_config(cfg.get(k, {}), v)
                    else:
                        cfg[k] = v
                return cfg

            _merge_config(cfg, rbbuild_toml_cfg)

        # Normalize [dependencies] (dict) and [[dependencies]] (list) to always be a list
        if 'dependencies' in cfg and isinstance(cfg['dependencies'], dict):
            cfg['dependencies'] = [cfg['dependencies']]
        if 'dependencies' in cfg:
            cfg['dependencies'] = [_normalize_config(section) for section in cfg['dependencies']]


        deps_from_file = None
        deps_json = source_path / 'deps.json'
        if deps_json.exists():
            deps_from_file = load_deps_json(deps_json)
        else:
            # Legacy deps files (deps, deps.linux, deps.win32, …).
            legacy_files = sorted(
                f for f in source_path.iterdir()
                if f.is_file()
                and (f.name == 'deps' or f.name.startswith('deps.'))
                and not f.suffix.startswith('.json')
            )
            if legacy_files:
                deps_data = {'/' : {}}
                for df in legacy_files:
                    with open(df) as fd:
                        deps_data['/'][df.name] = [line.strip() for line in fd]
                deps_from_file = deps_json_to_config(deps_data)

        if deps_from_file:
            # If no [dependencies] was configured, detect and eagerly load file-based sources.
            if 'dependencies' not in cfg:
                cfg['dependencies'] = deps_from_file
            else:
                raise RuntimeError('Dependencies already defined rbbuild.toml/pyproject.toml. Remove conflicting deps file and retry!')

        _reject_credentials(cfg, source_path)
        _ignore_version_keys(cfg)
        self.from_dict(cfg)
        self._project_source_path = source_path
        self._rbbuild_settings = (*self._rbbuild_settings, cfg.get('rbbuild', {}))

        # Environment variables override
        if 'RBB_PACKAGE_NAME' in os.environ:
            self.project.name.from_env('RBB_PACKAGE_NAME')
        if 'BRANCH_NAME' in os.environ:
            self.project.branch.from_env('BRANCH_NAME')
        if 'BUILD_NUMBER' in os.environ:
            self.project.version_build.from_env('BUILD_NUMBER')
        elif 'GITHUB_RUN_NUMBER' in os.environ:
            self.project.version_build.from_env('GITHUB_RUN_NUMBER')
        if 'RBB_PACKAGE_VERSION' in os.environ:
            self.project.version.from_env('RBB_PACKAGE_VERSION')


    def _load_pyproject_toml(self, pyproject_toml: Path):
        with open(pyproject_toml, 'rb') as fd:
            data = tomllib.load(fd)

        cfg = {}

        # [project]
        project = data.get('project')
        if project:
            cfg['project'] = project

        # [tool.rbbuild]
        rbbuild = data.get('tool', {}).get('rbbuild')
        if rbbuild:
            cfg['rbbuild'] = {}
            for key in rbbuild.keys():
                # Map items from pyproject_toml[tool.rbbuild.<k>] -> cfg[<k>]
                if key in ['dependencies', 'packaging', 'oss', 'pandoc', 'sphinx', 'cmake', 'docker', 'trace']:
                    cfg[key] = rbbuild[key]

                # Former version.properties: only version of [project] sets the version
                elif key == 'version':
                    term.warning('deprecated', '[tool.rbbuild.version] is ignored: use version of [project]')

                # Map all other items from pyproject_toml[tool.rbbuild.<k>] -> cfg['rbbuild'][<k>]
                else:
                    cfg['rbbuild'][key] = rbbuild[key]

        # [tool.rbfoss] of earlier versions; [tool.rbbuild.oss] wins
        rbfoss = data.get('tool', {}).get('rbfoss')
        if rbfoss:
            cfg['oss'] = {**rbfoss, **cfg.get('oss', {})}

        return cfg


    def load_jenkinsfile(self, source_path: Path):
        # Jenkinsfile.rbbuild and Jenkinsfile are supported.
        # If both exist, Jenkinsfile.rbbuild will be used.
        # Repository-specific profile from Jenkinsfile overrides the
        # user-selected default.
        #
        # The selected profile and toolchain can be defined in the
        # Jenkinsfile configuration as repository specific setting.
        jenkinsfile = {}
        for jf in [source_path / 'Jenkinsfile.rbbuild', source_path / 'Jenkinsfile']:
            if jf.exists():
                jenkinsfile = Jenkinsfile(jf)
                break

        # Extract profile_name from the following sources (in this order):
        # - as command-line argument (-P)
        # - Jenkinsfile[.rbbuild]
        # - ~/.config/rbbuild.ini [settings] section
        # - otherwise, the default profile is "standalone"
        # [settings.profile]
        if 'profile' in jenkinsfile:
            self.settings.profile.from_value(jenkinsfile['profile'])
            self._is_user_profile = False


    # We need to do this before loading files from source path (Jenkinsfile, pyproject.toml)
    def load_cli_source_path(self, **kwargs):
        if kwargs.get('source_path'):
            self.paths.source.from_value(kwargs['source_path'])

    def load_cli_profile(self, **kwargs):
        if kwargs.get('profile'):
            self.settings.profile.from_value(kwargs['profile'])
            self._is_user_profile = False


    # A toolchain is only needed if an active build tool needs one. The tools
    # are taken from [rbbuild] build_tools or, by default, from the files of
    # the project. Without project configuration, the profile default applies.
    def _requires_toolchain(self) -> bool:
        if self._project_source_path is None:
            return True

        build_tools = self.rbbuild.build_tools()
        if build_tools is None:
            build_tools = list(_TOOLCHAIN_BUILD_TOOLS)
        source = Path(self.paths.source() or self._project_source_path)
        return any(
            tool in build_tools and (source / marker).exists()
            for tool, marker in _TOOLCHAIN_BUILD_TOOLS.items()
        )


    def load_cli(self, **kwargs):
        platform = kwargs.get('platform') or sys.platform
        self.settings.platform.from_value(platform)

        # settings.channel and settings.toolchain hold only the explicit selection
        if kwargs.get('channel'):
            self.settings.channel.from_value(kwargs['channel'])
        elif os.environ.get('RBB_CHANNEL'):
            self.settings.channel.from_value(os.environ['RBB_CHANNEL'])

        if kwargs.get('tcid'):
            self.settings.toolchain.from_value(kwargs['tcid'])
        elif os.environ.get('RBB_TOOLCHAIN_ID'):
            self.settings.toolchain.from_value(os.environ['RBB_TOOLCHAIN_ID'])

        self.settings.toolchain_required.from_value(self._requires_toolchain())

        if kwargs.get('install_prefix'):
            self.paths.install_prefix.from_value(kwargs['install_prefix'])

        if kwargs.get('deps_line'):
            self.rbbuild.rbbuild.deps_line.from_value(kwargs['deps_line'])

        if kwargs.get('depsfile'):
            self.rbbuild.rbbuild.depsfile.from_value(Path(kwargs['depsfile']))

        if kwargs.get('cmake_define'):
            self.cmake.cmake_defines.from_value(kwargs['cmake_define'])

        # Application operation mode
        op_mode = OperationMode(
            debug=kwargs.get('debug', False),
            verbose=kwargs.get('verbose', False),
            force=kwargs.get('force', False),
            ignore_errors=kwargs.get('ignore_errors', False),
            dry_run=kwargs.get('dry_run', False),
            offline=kwargs.get('offline', False),
            transitive=not kwargs.get('no_traverse', False),
        )
        self.op_mode.from_value(op_mode)

        # --components
        # Handle skipping of components via command line parameter. Example:
        #     rbbuild -FI --components=prod will accept only prod packages
        #     rbbuild -FI --components=~licenses,dev will skip licenses and dev packages
        filtered_components = set()
        skipped_components  = set()
        if kwargs.get('components'):
            for comp in kwargs['components'].split(','):
                skipped = comp.startswith('~')
                if skipped:
                    skipped_components.add(comp)
                else:
                    filtered_components.add(comp)
        self.filtered_components.from_value(filtered_components)
        self.skipped_components.from_value(skipped_components)

        self.load_cli_source_path(**kwargs)
        self.load_cli_profile(**kwargs)

        # pkq specific?
        if kwargs.get('diffmode'):
            dmode = kwargs['diffmode']
            if dmode == 'basic':
                diffmode = DiffMode.BASIC
            elif dmode == 'commits':
                diffmode = DiffMode.COMMITS
            elif dmode == 'jira':
                diffmode = DiffMode.JIRADETAILS
            elif dmode == 'git':
                diffmode = DiffMode.GITDETAILS
            else:
                raise SyntaxError('Valid arguments for --diff-mode: basic, commits, git, or jira')
            self.diffmode.from_value(diffmode)

        if kwargs.get('filter_changes'):
            filter_changes = kwargs['filter_changes']
            allowed_filter = []
            if filter_changes == 'all':
                filter_changes = 'same,changed,new,deleted,moved'
            for f in filter_changes.split(','):
                f = f.strip()
                if f == 'same':
                    allowed_filter.append(CompareState.SAME)
                elif f == 'changed':
                    allowed_filter.append(CompareState.CHANGED)
                elif f == 'new':
                    allowed_filter.append(CompareState.NEW)
                elif f == 'deleted':
                    allowed_filter.append(CompareState.DELETED)
                elif f == 'moved':
                    allowed_filter.append(CompareState.MOVED)
                else:
                    raise SyntaxError(f'Invalid filter changes parameter "{filter_changes}"')
            self.filter_changes.from_value(allowed_filter)


    # Load profile data. Profiles of the same name are overridden in the order
    # system, config roots (plugins), user. Remote services of the config roots
    # are shared by all profiles and may be overridden by the profile itself.
    def load_profile(
        self,
        profile_name: str,
        rbbuild_config_path: Path,
        user_config_path: Path,
        config_roots: List[Path] = None,
        root_packages: dict = None,
    ):
        if config_roots is None:
            config_roots = load_config_roots()
        if root_packages is None:
            root_packages = config_root_packages()

        self._rbbuild_config_path = rbbuild_config_path

        # Identify all profiles
        profiles = {}
        profile_dirs = [
            rbbuild_config_path / 'profiles',
            *(root / 'profiles' for root in config_roots),
            user_config_path / 'profiles',
        ]
        for profile_dir in profile_dirs:
            if not profile_dir.exists():
                continue
            for profile_path in profile_dir.iterdir():
                profile_toml = profile_path / f'{profile_path.name}.toml'
                if profile_toml.exists():
                    profiles[profile_path.name] = profile_toml

        if not profile_name:
            return

        self.profiles.from_dict(profiles)

        if profile_name not in profiles and self._is_user_profile:
            from rbbuild.librbb.term import term
            term.warning('profile', f'Could not find profile {profile_name} of the user configuration, '
                                    'using standalone. Available profiles: rbbconf -l profiles')
            profile_name = 'standalone'
            self.settings.profile.from_value(profile_name)

        if profile_name not in profiles:
            raise LookupError(f'Could not find profile {profile_name}')

        # Load profile configuration: imported profiles first, so that the
        # importing profile overrides them
        chain = self._profile_chain(profile_name, profiles)
        for name in chain:
            self._load_toml_file(profiles[name], profile=True)
        for settings in self._rbbuild_settings:
            self.from_dict({'rbbuild': settings})
        profile_paths = [profiles[name].parent for name in chain]
        self._set_profile_package(profile_name, profiles[profile_name].parent,
                                  rbbuild_config_path, config_roots, root_packages)
        if self._user_toolchain_defaults:
            self.from_dict({'settings': self._user_toolchain_defaults})

        # ruff.toml is passed to ruff as a file, so only its path is stored
        ruff_configs = [path / 'ruff.toml' for path in profile_paths if (path / 'ruff.toml').is_file()]
        if ruff_configs:
            self.from_dict({'profile': {'ruff_config': str(ruff_configs[-1])}})

        # Templates of rbbuild -g: the profile first, then the profiles it imports
        template_paths = [str(path / 'templates') for path in reversed(profile_paths)
                          if (path / 'templates').is_dir()]
        self.from_dict({'profile': {'template_paths': template_paths}})

        # Remote services
        service_dirs = [
            *(root / 'remote-services' for root in config_roots),
            *(path / 'remote-services' for path in profile_paths),
        ]
        for service_dir in service_dirs:
            for service_toml in sorted(service_dir.glob('*.toml')):
                self._load_toml_file(service_toml, profile=False)

        unknown = sorted(self._env_credentials - set(self.profile.services() or {}))
        if unknown:
            raise RuntimeError(
                f'RBB_CREDENTIALS: remote service {", ".join(unknown)} is not '
                f'configured in profile {profile_name}'
            )

        self.profile.services.url.from_dict({
            'type': 'url',
            'auth_method': 'none',
        })

        # Toolchains
        toolchains = self.profile_toolchains(profile_name, profiles)
        self.from_dict({'profile': {'toolchains': toolchains}})

        # A channel of the type pypi is a package index, e.g., PyPI, if its
        # remote service has this type, too, else a repository of Artifactory
        services = self.profile.services() or {}
        for name, channel in (self.profile.channels() or {}).items():
            service = services.get(channel.get('remote_service')) or {}
            if channel.get('type') == 'pypi' and service.get('type') == 'pypi':
                self.from_dict({'profile': {'channels': {name: {'package_index': True}}}})

        # Channels - handler for URL (not configurable)
        self.profile.channels.url.from_dict({
            'type': 'url',
            'remote_service': 'url',
            'repository': 'downloads',
        })

        self._set_python_index(services)


    # Channel for entries with pkg:pypi (not configurable): the default index of
    # uv in the profile, else PyPI
    def _set_python_index(self, services: dict):
        service = {}
        index_url = 'https://pypi.org/simple'
        default_index = (self.profile.uv() or {}).get('default_index')
        if default_index:
            name = default_index['remote_service']
            if name not in services:
                raise LookupError(f'[profile.uv.default-index]: remote service {name} not found')
            service = {
                'auth_method': services[name].get('auth_method', 'none'),
                'truststore': services[name].get('truststore', False),
                'credentials_of': name,
            }
            index_url = (f'{services[name]["url"]}{default_index["repository"]}/'
                         f'{default_index["root_path"]}')

        self.profile.services.from_dict({PYTHON_INDEX: {
            'auth_method': 'none',
            **service,
            'type': 'pypi',
            'url': index_url,
            'index_url': index_url,
        }})
        self.profile.channels.from_dict({PYTHON_INDEX: {
            'type': 'pypi',
            'remote_service': PYTHON_INDEX,
            # Folder in the download cache, one per index
            'repository': index_url.partition('://')[2].strip('/').replace(':', '_'),
            'package_index': True,
            'permissions': 'read',
        }})


    # The manifest names the package of the profile and its version, which
    # identify it uniquely. A profile of rbbuild has the version of rbbuild; a
    # profile in the user configuration, e.g., developed from its sources, has
    # its profile-version.
    def _set_profile_package(self, profile_name: str, profile_path: Path,
                             rbbuild_config_path: Path, config_roots: List[Path],
                             root_packages: dict):
        from rbbuild.version import __version__

        settings = {'profile_package': profile_name}
        if profile_path.parent == rbbuild_config_path / 'profiles':
            settings['profile_version'] = __version__
        for root in config_roots:
            if profile_path.parent == root / 'profiles' and root in root_packages:
                settings['profile_package'], settings['profile_version'] = root_packages[root]
        self.from_dict({'settings': settings})


    # Returns the profile preceded by the profiles it imports with
    # [profile] import, imported profiles first.
    def _profile_chain(self, profile_name: str, profiles: dict) -> List[str]:
        chain = []
        while profile_name:
            if profile_name in chain:
                raise RuntimeError(f'Profile {profile_name}: circular [profile] import')
            if profile_name not in profiles:
                raise LookupError(f'Could not find profile {profile_name}')
            chain.insert(0, profile_name)
            with open(profiles[profile_name], 'rb') as fd:
                profile_name = tomllib.load(fd).get('profile', {}).get('import')
        return chain


    # Toolchains of a profile and the profiles it imports
    def profile_toolchains(self, profile_name: str, profiles: dict) -> dict:
        toolchains = {}
        for name in self._profile_chain(profile_name, profiles):
            toolchains.update(self._load_toolchains(profiles[name].parent))
        return toolchains


    # A toolchain is defined by toolchains/<platform>-<tcid>.toml. Tool-specific
    # sections (the keys are in the Toolchain class):
    #   [toolchain]  native
    #   [cmake]      file     CMake toolchain file, relative to toolchains/.
    #                         Default: cmake/<platform>-<tcid>.cmake. It is not
    #                         checked here but passed to CMake as-is.
    #   [python]     executable    Name (looked up in PATH) or absolute path
    #   [python.environment]       Variables for processes using the executable
    #   [python]     import        Toolchain whose [python] section is taken
    #                              over; own keys override
    #   [wheel]      platform-tag
    def _load_toolchains(self, profile_path: Path) -> dict:
        toolchains_dir = profile_path / 'toolchains'
        toolchains = {}
        python_sections = {}
        for toolchain_toml in sorted(toolchains_dir.glob('*.toml')):
            name = toolchain_toml.stem
            platform, tcid = name.split('-', maxsplit=1)

            with open(toolchain_toml, 'rb') as fd:
                data = tomllib.load(fd)

            cmake_file = toolchains_dir / data.get('cmake', {}).get('file', f'cmake/{name}.cmake')

            toolchains[name] = {
                'platform': platform,
                'tcid': tcid,
                'cmake_file': cmake_file,
                'native': boolean_option(data.get('toolchain', {}), 'native', False, f'Toolchain {name}'),
            }
            python_sections[name] = data.get('python', {})
            wheel = data.get('wheel', {})
            platform_tag = wheel.get('platform-tag', wheel.get('platform_tag'))
            if platform_tag:
                toolchains[name]['wheel_platform_tag'] = platform_tag

        for name in toolchains:
            python = self._resolve_python_section(name, python_sections)
            if python.get('executable'):
                toolchains[name]['python_executable'] = python['executable']
            if python.get('environment'):
                toolchains[name]['python_environment'] = python['environment']

        return toolchains


    # Applies [python] import: the section of the imported toolchain is the
    # base, keys of the importing toolchain override it.
    def _resolve_python_section(self, name: str, sections: dict, stack: tuple = ()) -> dict:
        section = sections[name]
        imported = section.get('import')
        if not imported:
            return section

        if imported == name or imported in stack:
            raise RuntimeError(f'Toolchain {name}: circular [python] import of {imported}')
        if imported not in sections:
            raise LookupError(f'Toolchain {name}: [python] import of unknown toolchain {imported}')

        base = self._resolve_python_section(imported, sections, (*stack, name))
        return {
            **base,
            **{key: value for key, value in section.items() if key not in ('import', 'environment')},
            'environment': {**base.get('environment', {}), **section.get('environment', {})},
        }


    # Checked Python environs library. Issues:
    # * cannot assign environment variables but must use a file (.env)
    # * does not support env variables in default values
    def _expand_vars(self, cfg: dict):
        def _walk_config(config: dict, parent: dict=None):
            for key, value in config.items():
                if type(value) is dict:
                    yield from _walk_config(value, value)
                else:
                    yield key, value, parent

        for key, value, parent in _walk_config(cfg):
            # Note: only strings are replaced, but not list or dict
            if type(value) is str and value.count('$') > 0:
                # Replace 'var = $HOME/somepath' with 'var = /home/user/somepath'
                for i in range(value.count('$')):
                    default = ''
                    # Support environment variable patterns: '${VAR}' and '$VAR'
                    pattern =  r'\$(\w+)'
                    if '${' in value:
                        # Allow default values: ${MYVALUE:defaultvalue}
                        if mm := re.match(r'\${(\w+):(.+)}', value):
                            value = '$' + mm.group(1)
                            default = mm.group(2)
                        else:
                            pattern =  r'\${(\w+)}'
                    value = re.sub(pattern, lambda m: m.group(0) if m.group(1) in _RBBUILD_VARIABLES
                                   else self._lookup_var(m.group(1), default), value)
                parent[key] = value


    def _lookup_var(self, name: str, default: str) -> str:
        if name in os.environ:
            return os.environ[name]
        if name == 'RBB_CONFIG_PATH' and self._rbbuild_config_path:
            return str(self._rbbuild_config_path)
        return default


    # Only the user configuration may hold credentials (user = True)
    def _load_toml_file(self, toml: Path, profile: bool, user: bool = False):
        try:
            with open(toml, 'rb') as fd:
                cfg = tomllib.load(fd)
        except tomllib.TOMLDecodeError as ex:
            from rbbuild.librbb.term import term
            term.error(str(toml), 'Failed to parse TOML file')
            raise ex
        except Exception:
            raise

        self._expand_vars(cfg)
        cfg = internal_keys(cfg)
        if user:
            self._rbbuild_settings = (cfg.get('rbbuild', {}),)
        else:
            _reject_credentials(cfg, toml)
        # The explicit toolchain only comes from -t or RBB_TOOLCHAIN_ID; rbbuild 5 keys are ignored
        for legacy_key in ('toolchain', 'toolchains'):
            cfg.get('settings', {}).pop(legacy_key, None)
        # Template variables are used as identifiers in templates (base-image -> base_image)
        for key in ('template-variables', 'template_variables'):
            if key in cfg.get('profile', {}):
                cfg['profile']['template_variables'] = _normalize_config(cfg['profile'].pop(key))
        # The channel of a profile is only the default of the profile
        if profile and 'channel' in cfg.get('settings', {}):
            cfg['settings']['default_channel'] = cfg['settings'].pop('channel')
        self.from_dict(cfg)


    def _load_credentials(self):
        from rbbuild.librbb.term import term
        # Overwrite credentials if they are passed via environment variable
        if 'RBB_CREDENTIALS' in os.environ:
            for value in os.environ['RBB_CREDENTIALS'].split(';'):
                ncolon = value.count(':')
                user = None
                if ncolon == 1:
                    repo,cred = value.split(':', maxsplit=1)
                elif ncolon == 2:
                    repo,cred,user = value.split(':', maxsplit=2)
                else:
                    raise SyntaxError(f'Invalid credentials. Expected format: {term.bright_white("<repo>:<credentials>[:<user>]")}')

                # Checked against the remote services of the profile in load_profile()
                self._env_credentials = self._env_credentials | {repo}
                if cred:
                    self.service[repo].credentials.from_value(cred)
                if user:
                    self.service[repo].user.from_value(user)

