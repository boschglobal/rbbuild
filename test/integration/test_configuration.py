# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Configuration of repositories, profiles, and users, and the files that
# rbbuild -g creates

import importlib
import json
import sys
import tomllib

from pathlib import Path

import jinja2
import pytest

import rbbuild.container.configuration as configuration

from rbbuild.librbb.term import ColorSchemeWhiteOnBlack, term
from rbbuild.version import __version__


_PROJECT = '''
[project]
name    = 'site'
version = '1.2'

[packaging.html]
type  = 'archive'
files = ['site/index.html']
'''

# A profile that replaces the profile test needs the channels of another one
_IMPORT_STANDALONE = "[profile]\nimport = 'standalone'\n\n"

_skip_on_windows = pytest.mark.skipif(
    sys.platform == 'win32', reason='the toolchains of the tests are for Linux')


def _write_project(rbbuild, project: str = _PROJECT):
    (rbbuild.workdir / 'rbbuild.toml').write_text(project)
    (rbbuild.workdir / 'site').mkdir(exist_ok=True)
    (rbbuild.workdir / 'site/index.html').write_text('<h1>site</h1>')


# Builds and packages the project and returns its manifest
def _package(rbbuild, *options) -> dict:
    rbbuild.run(['-sbp', *options])
    manifests = list((rbbuild.workdir / 'obj').glob('*/*-manifest.json'))
    assert len(manifests) == 1
    return json.loads(manifests[0].read_text())


def _profile_tool(manifest: dict) -> dict:
    tools = [tool for tool in manifest['tools'] if tool['name'] != 'rbbuild']
    return tools[0]


# Writes the profile <name> into the folder profiles of root
def _write_profile(root: Path, name: str, content: str) -> Path:
    folder = root / 'profiles' / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f'{name}.toml').write_text(content)
    return folder


def _user_config(rbbuild) -> Path:
    return rbbuild.user_home / '.config/rbbuild'


def _read_indexdb(rbbuild) -> dict:
    return json.loads((rbbuild.workdir / 'staging/staging-indexdb.json').read_text())


@pytest.mark.trace('SPEC-1001')
def test_project_files_are_merged(rbbuild):
    (rbbuild.workdir / 'pyproject.toml').write_text(
        "[project]\nname = 'site'\nversion = '1.0'\n"
        "\n[tool.rbbuild]\nbuild-tools = ['rbbuild']\n"
        "\n[tool.rbbuild.packaging.html]\ntype = 'archive'\nfiles = ['site/index.html']\n")
    _write_project(rbbuild, "[project]\nversion = '2.0'\n")

    manifest = _package(rbbuild)

    assert manifest['package']['version_package'] == 'site'
    assert manifest['package']['version_string'].startswith('2.0')
    assert 'html' in [c['name'] for c in manifest['package']['components']]


# CMakeLists.txt would select CMake, which needs a toolchain
@pytest.mark.trace('SPEC-1002')
def test_build_tools_replace_defaults(rbbuild):
    _write_project(rbbuild, _PROJECT + "\n[rbbuild]\nbuild-tools = ['rbbuild']\n")
    (rbbuild.workdir / 'CMakeLists.txt').write_text('project(site)\n')

    rbbuild.run(['-sbp'])

    assert [path.name for path in (rbbuild.workdir / 'obj').iterdir()] == ['none-any']


# Writes a table with actions into the files of the user, the profile mine, or
# the repository. The error of an unknown action shows which file is used.
def _write_actions(rbbuild, source, table, actions):
    path = {
        'user': _user_config(rbbuild) / 'rbbuild.toml',
        'profile': _user_config(rbbuild) / 'profiles/mine/mine.toml',
        'rbbuild.toml': rbbuild.workdir / 'rbbuild.toml',
        'pyproject.toml': rbbuild.workdir / 'pyproject.toml',
    }[source]
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'a') as fd:
        fd.write(f'\n[{table}]\nactions = {actions}\n')


@pytest.mark.trace('SPEC-1002', 'SPEC-1008')
@pytest.mark.parametrize('sources, used', [
    (['profile'],                                           'profile'),
    (['profile', 'user'],                                   'user'),
    (['profile', 'user', 'pyproject.toml'],                 'pyproject.toml'),
    (['profile', 'user', 'rbbuild.toml'],                   'rbbuild.toml'),
    (['profile', 'user', 'pyproject.toml', 'rbbuild.toml'], 'rbbuild.toml'),
    (['profile', 'pyproject.toml'],                         'pyproject.toml'),
])
def test_order_of_rbbuild_settings(rbbuild_empty, sources, used):
    _write_project(rbbuild_empty)
    _write_profile(_user_config(rbbuild_empty), 'mine', _IMPORT_STANDALONE)
    for source in sources:
        table = 'tool.rbbuild' if source == 'pyproject.toml' else 'rbbuild'
        _write_actions(rbbuild_empty, source, table, [f'of-{source}'])

    with pytest.raises(SyntaxError, match=f'Unknown actions in "actions": of-{used}$'):
        rbbuild_empty.run(['-P', 'mine'])


@pytest.mark.trace('SPEC-1002')
def test_actions_of_command_line(rbbuild_empty):
    _write_project(rbbuild_empty)
    _write_actions(rbbuild_empty, 'rbbuild.toml', 'rbbuild', ['unknown'])
    rbbuild_empty.run(['-s'])


@pytest.mark.trace('SPEC-1008')
@pytest.mark.parametrize('source', ['user', 'profile', 'rbbuild.toml'])
def test_tool_rbbuild_is_only_used_in_pyproject_toml(rbbuild_empty, source):
    _write_project(rbbuild_empty)
    _write_profile(_user_config(rbbuild_empty), 'mine', _IMPORT_STANDALONE)
    _write_actions(rbbuild_empty, source, 'tool.rbbuild', ['unknown'])

    rbbuild_empty.run(['-P', 'mine'])

    assert (rbbuild_empty.workdir / 'obj').exists()
    console = rbbuild_empty.read_console()
    assert 'tool.rbbuild' not in console
    assert 'unknown' not in console


# Also replaces the actions of the user
@pytest.mark.trace('SPEC-1002')
@pytest.mark.parametrize('source, table', [
    ('rbbuild.toml', 'rbbuild'), ('pyproject.toml', 'tool.rbbuild')])
def test_no_actions(rbbuild_empty, source, table):
    _write_project(rbbuild_empty)
    _write_actions(rbbuild_empty, 'user', 'rbbuild', ['unknown'])
    _write_actions(rbbuild_empty, source, table, [])

    rbbuild_empty.run([])

    assert not (rbbuild_empty.workdir / 'obj').exists()


@pytest.mark.trace('SPEC-1002')
def test_no_sca_tools_of_user(rbbuild_empty):
    _write_project(rbbuild_empty)
    _user_config(rbbuild_empty).mkdir(parents=True)
    (_user_config(rbbuild_empty) / 'rbbuild.toml').write_text('[rbbuild]\nsca-tools = []\n')

    rbbuild_empty.run(['--sca'])

    assert 'No static code analysis tool available' in rbbuild_empty.read_console()


@pytest.mark.trace('SPEC-1002')
def test_no_build_tools(rbbuild_empty):
    _write_project(rbbuild_empty, _PROJECT + '\n[rbbuild]\nbuild-tools = []\n')
    (rbbuild_empty.workdir / 'CMakeLists.txt').write_text('project(site)\n')

    rbbuild_empty.run(['-sb'])

    assert 'toolchain: none-any' in rbbuild_empty.read_console()


@pytest.mark.trace('SPEC-1003')
@pytest.mark.parametrize('options, jenkinsfiles, user_profile, profile', [
    ([], {}, 'test', 'test'),
    ([], {}, None, 'standalone'),
    ([], {'Jenkinsfile': 'standalone'}, 'test', 'standalone'),
    ([], {'Jenkinsfile': 'test', 'Jenkinsfile.rbbuild': 'standalone'}, 'test', 'standalone'),
    (['-P', 'test'], {'Jenkinsfile': 'standalone'}, None, 'test'),
])
def test_profile_order(rbbuild, options, jenkinsfiles, user_profile, profile):
    _write_project(rbbuild)
    for name, jenkinsfile_profile in jenkinsfiles.items():
        (rbbuild.workdir / name).write_text(f'rbbuild() {{\n    profile = "{jenkinsfile_profile}"\n}}\n')
    settings = f"[settings]\nprofile = '{user_profile}'\n" if user_profile else ''
    (_user_config(rbbuild) / 'rbbuild.toml').write_text(settings)

    assert _profile_tool(_package(rbbuild, *options))['name'] == profile


# Runs the real entry point of a tool, and returns its standard output and
# standard error
def _run_tool(monkeypatch, capsys, workdir, tool, *args):
    monkeypatch.chdir(workdir)
    monkeypatch.setattr(sys, 'argv', [tool, *args])
    monkeypatch.setattr(term, 'log_file', sys.stderr)
    monkeypatch.setattr(term, 'out_file', sys.stdout)
    try:
        importlib.import_module(f'rbbuild.{tool}').run()
    except SystemExit:
        pass
    return capsys.readouterr()


def _set_unknown_user_profile(rbbuild):
    _user_config(rbbuild).mkdir(parents=True)
    (_user_config(rbbuild) / 'rbbuild.toml').write_text("[settings]\nprofile = 'missing'\n")


# An unknown profile in the Jenkinsfile is only an error for the tools that
# read it
@pytest.mark.trace('SPEC-1007')
@pytest.mark.parametrize('tool, args, is_read', [
    ('__main__', ['-l'],                     True),
    ('rbfoss',   ['-D'],                     True),
    ('rbreq',    ['-l'],                     True),
    ('pkq',      ['-l'],                     False),
    ('pkq',      ['-R'],                     False),
    ('promote',  ['-n', 'site-1.0'],         False),
    ('rbbconf',  ['-g', 'settings.profile'], False),
])
def test_tools_that_read_jenkinsfile(rbbuild_empty, monkeypatch, capsys, tool, args, is_read):
    _write_project(rbbuild_empty)
    (rbbuild_empty.workdir / 'Jenkinsfile').write_text('rbbuild() {\n    profile = "missing"\n}\n')

    _, err = _run_tool(monkeypatch, capsys, rbbuild_empty.workdir, tool, *args)

    assert ('Could not find profile missing' in err) == is_read


@pytest.mark.trace('SPEC-1206')
@pytest.mark.parametrize('tool, args', [
    ('__main__', ['-l']),
    ('rbfoss',   ['-D']),
    ('rbreq',    ['-l']),
    ('pkq',      ['-l']),
    ('promote',  ['-n', 'site-1.0']),
    ('rbbconf',  ['-l', 'profiles']),
])
def test_unknown_profile_of_user(rbbuild_empty, monkeypatch, capsys, tool, args):
    _write_project(rbbuild_empty)
    _set_unknown_user_profile(rbbuild_empty)

    out, err = _run_tool(monkeypatch, capsys, rbbuild_empty.workdir, tool, *args)

    warnings = [line for line in err.splitlines() if 'missing' in line]
    assert len(warnings) == 1
    assert 'standalone' in warnings[0]
    assert '[failed]' not in warnings[0]
    assert 'missing' not in out


@pytest.mark.trace('SPEC-1206')
def test_unknown_profile_of_user_is_replaced(rbbuild_empty):
    _write_project(rbbuild_empty)
    _set_unknown_user_profile(rbbuild_empty)
    assert _profile_tool(_package(rbbuild_empty))['name'] == 'standalone'


# The profile of the user is not used, so it needs no warning
@pytest.mark.trace('SPEC-1206')
@pytest.mark.parametrize('options, jenkinsfile_profile', [
    (['-P', 'test'], None), ([], 'test')])
def test_unknown_profile_of_user_is_overridden(rbbuild_empty, options, jenkinsfile_profile):
    _write_project(rbbuild_empty)
    _set_unknown_user_profile(rbbuild_empty)
    if jenkinsfile_profile:
        (rbbuild_empty.workdir / 'Jenkinsfile').write_text(
            f'rbbuild() {{\n    profile = "{jenkinsfile_profile}"\n}}\n')

    assert _profile_tool(_package(rbbuild_empty, *options))['name'] == 'test'
    assert 'missing' not in rbbuild_empty.read_console()


# Also if the user configuration has the same unknown profile
@pytest.mark.trace('SPEC-1206')
@pytest.mark.parametrize('options, jenkinsfile_profile', [
    (['-P', 'missing'], None), ([], 'missing')])
def test_unknown_profile_of_call_or_repository(rbbuild_empty, options, jenkinsfile_profile):
    _write_project(rbbuild_empty)
    _set_unknown_user_profile(rbbuild_empty)
    if jenkinsfile_profile:
        (rbbuild_empty.workdir / 'Jenkinsfile').write_text(
            f'rbbuild() {{\n    profile = "{jenkinsfile_profile}"\n}}\n')

    with pytest.raises(LookupError, match='Could not find profile missing'):
        rbbuild_empty.run(['-l', *options])


# Runs rbbconf -g outside of the repository, and returns its result
def _getconf(rbbuild, monkeypatch, capsys, *args) -> dict:
    out, err = _run_tool(monkeypatch, capsys, rbbuild.user_home, 'rbbconf', '-g', *args)
    assert '[failed]' not in err
    return json.loads(out) if '--format=json' in args else tomllib.loads(out)


@pytest.mark.trace('SPEC-1210')
def test_getconf_of_repository(rbbuild_empty, monkeypatch, capsys):
    _write_project(rbbuild_empty, _PROJECT + "\n[rbbuild]\nsca-tools = ['reuse']\n")
    (rbbuild_empty.workdir / 'pyproject.toml').write_text(
        "[tool.rbbuild]\nsca-tools = []\ntest-tools = ['trace']\n")
    _user_config(rbbuild_empty).mkdir(parents=True)
    (_user_config(rbbuild_empty) / 'rbbuild.toml').write_text(
        "[rbbuild]\nactions = ['build']\nsca-tools = ['ruff']\n")

    config = _getconf(rbbuild_empty, monkeypatch, capsys, '--source-path', str(rbbuild_empty.workdir))
    assert config['rbbuild']['sca-tools'] == ['reuse']
    assert config['rbbuild']['test-tools'] == ['trace']
    assert config['rbbuild']['actions'] == ['build']
    assert config['project']['name'] == 'site'
    assert config['settings']['toolchain-required'] is False

    config = _getconf(rbbuild_empty, monkeypatch, capsys)
    assert config['rbbuild']['sca-tools'] == ['ruff']
    assert 'project' not in config


# Also in the folder of the repository, the files are only read with the option
@pytest.mark.trace('SPEC-1210', 'SPEC-1007')
@pytest.mark.parametrize('options, profile', [
    ([], 'standalone'),
    (['--source-path', '.'], 'test'),
    (['--source-path', '.', '-P', 'standalone'], 'standalone'),
])
def test_getconf_profile_of_repository(rbbuild_empty, monkeypatch, capsys, options, profile):
    _write_project(rbbuild_empty)
    (rbbuild_empty.workdir / 'Jenkinsfile').write_text('rbbuild() {\n    profile = "test"\n}\n')
    out, _ = _run_tool(monkeypatch, capsys, rbbuild_empty.workdir,
                       'rbbconf', '-g', 'settings.profile', '--format=json', *options)
    assert json.loads(out) == {'settings': {'profile': profile}}


@pytest.mark.trace('SPEC-1202', 'SPEC-1210')
@pytest.mark.parametrize('options', [[], ['--format=toml'], ['--format=json']])
def test_getconf_names_and_tables_of_repository(rbbuild_empty, monkeypatch, capsys, options):
    _write_project(rbbuild_empty, '''
[project]
name = 'site'

[packaging.my_docs]
files = [{src = 'site/*.html', dest = "it's"}, 'a\\b']

[[dependencies]]
deps     = ['libfoo build_only']
platform = 'linux'
''')
    config = _getconf(rbbuild_empty, monkeypatch, capsys, '--source-path',
                      str(rbbuild_empty.workdir), *options)
    assert config['packaging'] == {'my_docs': {
        'files': [{'src': 'site/*.html', 'dest': "it's"}, 'a\\b']}}
    assert config['dependencies'] == [{'deps': ['libfoo build_only'], 'platform': 'linux'}]


@pytest.mark.trace('SPEC-1210')
@pytest.mark.parametrize('args, error', [
    (['-g', '--source-path', 'missing'], 'missing'),
    (['-l', '--source-path', '.'], '--source-path'),
    (['-s', 'profile=test', '--source-path', '.'], '--source-path'),
])
def test_invalid_source_path_of_rbbconf(rbbuild_empty, monkeypatch, capsys, args, error):
    _write_project(rbbuild_empty)
    out, err = _run_tool(monkeypatch, capsys, rbbuild_empty.workdir, 'rbbconf', *args)
    assert out == ''
    assert '[failed]' in err
    assert error in err
    assert not (_user_config(rbbuild_empty) / 'rbbuild.toml').exists()


# Names with dots are quoted, and settings without section come first
@pytest.mark.trace('SPEC-1202')
def test_getconf_prints_valid_toml(rbbuild_empty, monkeypatch, capsys):
    config = _getconf(rbbuild_empty, monkeypatch, capsys)
    assert config == _getconf(rbbuild_empty, monkeypatch, capsys, '--format=json')
    assert 'linux-pypy3.9' in config['profile']['toolchains']


# The result can be read by other programs, also with a warning
@pytest.mark.trace('SPEC-1202')
def test_getconf_prints_to_standard_output(rbbuild_empty, monkeypatch, capsys):
    _set_unknown_user_profile(rbbuild_empty)
    out, err = _run_tool(monkeypatch, capsys, rbbuild_empty.workdir, 'rbbconf', '-g', '--format=json')
    assert json.loads(out)['settings']['profile'] == 'standalone'
    assert 'missing' in err


@pytest.mark.trace('SPEC-1202')
def test_getconf_has_no_colors_in_pipes_and_files(rbbuild_empty, monkeypatch, capsys):
    monkeypatch.setattr(term, 'color', ColorSchemeWhiteOnBlack)
    monkeypatch.delenv('RBB_COLOR_ALWAYS_WRITE', raising=False)
    out, _ = _run_tool(monkeypatch, capsys, rbbuild_empty.workdir, 'rbbconf', '-g', 'rbreq')
    assert out == '[rbreq]\nmax-line = 80\n'

    monkeypatch.setenv('RBB_COLOR_ALWAYS_WRITE', '1')
    monkeypatch.setattr(term, 'color', ColorSchemeWhiteOnBlack)
    out, _ = _run_tool(monkeypatch, capsys, rbbuild_empty.workdir, 'rbbconf', '-g', 'rbreq')
    assert '\033' in out
    _run_tool(monkeypatch, capsys, rbbuild_empty.workdir, 'rbbconf', '-g', 'rbreq', '-o', 'out.toml')
    assert (rbbuild_empty.workdir / 'out.toml').read_text() == '[rbreq]\nmax-line = 80\n'


@pytest.mark.trace('SPEC-1101', 'SPEC-1106')
@pytest.mark.parametrize('roots, tool', [
    ([], {'vendor': 'Example Corp', 'name': 'test', 'version': __version__}),
    (['plugin'], {'vendor': 'Plugin Corp', 'name': 'acme-profiles', 'version': '2.1'}),
    (['plugin', 'user'], {'vendor': 'User Corp', 'name': 'test', 'version': '3.0'}),
])
def test_profile_locations(rbbuild, tmp_path, monkeypatch, roots, tool):
    plugin = tmp_path / 'plugin'
    monkeypatch.setattr(configuration, 'load_config_roots', lambda: [plugin])
    monkeypatch.setattr(configuration, 'config_root_packages',
                        lambda: {plugin: ('acme-profiles', '2.1')})
    if 'plugin' in roots:
        _write_profile(plugin, 'test', _IMPORT_STANDALONE + "[profile.supplier]\nname = 'Plugin Corp'\n")
    if 'user' in roots:
        _write_profile(_user_config(rbbuild), 'test',
                       _IMPORT_STANDALONE + "[settings]\nprofile-version = '3.0'\n\n"
                       "[profile.supplier]\nname = 'User Corp'\n")
    _write_project(rbbuild)

    assert _profile_tool(_package(rbbuild)) == tool


@pytest.mark.trace('SPEC-1102')
def test_profile_import(rbbuild):
    _write_profile(_user_config(rbbuild), 'base',
                   "[profile]\nimport = 'test'\n\n[profile.supplier]\nname = 'Base Corp'\nurl = 'https://base.example.com/'\n")
    _write_profile(_user_config(rbbuild), 'mine',
                   "[profile]\nimport = 'base'\n\n[profile.supplier]\nname = 'Mine Corp'\n")
    _write_project(rbbuild)

    manifest = _package(rbbuild, '-P', 'mine')

    assert _profile_tool(manifest)['vendor'] == 'Mine Corp'
    # The channel of the profile test
    assert manifest['package']['channel'] == 'example-development'


@pytest.mark.trace('SPEC-1102')
def test_profile_import_is_circular(rbbuild):
    _write_profile(_user_config(rbbuild), 'one', "[profile]\nimport = 'two'\n")
    _write_profile(_user_config(rbbuild), 'two', "[profile]\nimport = 'one'\n")
    _write_project(rbbuild)

    with pytest.raises(RuntimeError, match='circular'):
        rbbuild.run(['-P', 'one', '-sbp'])


# remote-services of a configuration root are shared by its profiles; a
# profile overrides a service of the same name
@pytest.mark.trace('SPEC-1103')
def test_profile_remote_services(rbbconf, tmp_path, monkeypatch):
    plugin = tmp_path / 'plugin'
    monkeypatch.setattr(configuration, 'load_config_roots', lambda: [plugin])
    (plugin / 'remote-services').mkdir(parents=True)
    for name in ('shared', 'own'):
        (plugin / f'remote-services/{name}.toml').write_text(
            f"[profile.services.{name}]\ntype = 'url'\nurl = 'https://root.example.com/{name}/'\n")
    own = _write_profile(plugin, 'mine', "[profile]\nimport = 'test'\n")
    (own / 'remote-services').mkdir()
    (own / 'remote-services/own.toml').write_text(
        "[profile.services.own]\ntype = 'url'\nurl = 'https://profile.example.com/own/'\n")

    rbbconf.run(['-P', 'mine', '-l', 'services'])

    services = {line.split()[0]: line.split()[-1] for line in rbbconf.read_console().splitlines()
                if line.strip()}
    assert services['shared'] == 'https://root.example.com/shared/'
    assert services['own'] == 'https://profile.example.com/own/'
    assert 'fake_artifactory' in services


@pytest.mark.trace('SPEC-1104')
def test_profiles_of_rbbuild(rbbconf_empty):
    rbbconf_empty.run(['-l', 'profiles'])

    profiles = [line.split()[1].lstrip('*') for line in rbbconf_empty.read_console().splitlines()
                if line.startswith('[')]
    assert sorted(profiles) == ['standalone', 'test']


@pytest.mark.trace('SPEC-1105')
def test_standalone_profile(rbbuild_empty, user_home_empty):
    _write_project(rbbuild_empty)

    manifest = _package(rbbuild_empty, '--publish')

    assert _profile_tool(manifest)['name'] == 'standalone'
    assert (user_home_empty / '.cache/rbbuild/local/default/components/site').is_dir()
    rbbuild_empty.run(['-n', '--publish', 'local-install-archive'])
    rbbuild_empty.run(['-n', '--publish', 'local-install-pip'])


@pytest.mark.trace('SPEC-1106')
def test_manifest_names_rbbuild(rbbuild):
    _write_project(rbbuild)

    tools = _package(rbbuild)['tools']

    assert {'vendor': 'Robert Bosch GmbH', 'name': 'rbbuild', 'version': __version__} in [
        {key: tool[key] for key in ('vendor', 'name', 'version')} for tool in tools]


@pytest.mark.trace('SPEC-1202')
def test_getconf_credentials(rbbconf, tmp_path):
    rbbconf.run(['-g', 'service.fossid_service.credentials'])
    assert 'test_user_credentials' not in rbbconf.read_console()
    assert '********' in rbbconf.read_console()

    outfile = tmp_path / 'config.toml'
    rbbconf.run(['-g', 'service.fossid_service.credentials', '-o', str(outfile)])
    assert "credentials = 'test_user_credentials'" in outfile.read_text()


@_skip_on_windows
@pytest.mark.trace('SPEC-1204', 'SPEC-2105')
def test_user_default_toolchain(rbbuild):
    config = _user_config(rbbuild) / 'rbbuild.toml'
    config.write_text(config.read_text().replace(
        '[settings]', "[settings]\ntoolchain-linux = 'linux-ubuntu-armhf'"))
    (rbbuild.workdir / 'deps.json').write_text('{"/": {"deps": ["libbar"]}}')

    rbbuild.run(['-FI'])

    assert _read_indexdb(rbbuild)['libbar@linux-ubuntu-armhf']['package']['version_string'] == '3.0.0.3'


@_skip_on_windows
@pytest.mark.trace('SPEC-1205', 'SPEC-2105')
@pytest.mark.parametrize('options, toolchain', [
    ([], 'linux-ubuntu-armhf'),
    (['-t', 'linux-native'], 'linux-native'),
])
def test_toolchain_from_environment(rbbuild, monkeypatch, options, toolchain):
    monkeypatch.setenv('RBB_TOOLCHAIN_ID', 'linux-ubuntu-armhf')
    (rbbuild.workdir / 'deps.json').write_text('{"/": {"deps": ["libbar"]}}')

    rbbuild.run(['-FI', *options])

    assert f'libbar@{toolchain}' in _read_indexdb(rbbuild)


@pytest.mark.trace('SPEC-1205')
def test_package_name_and_version_from_environment(rbbuild, monkeypatch):
    monkeypatch.setenv('RBB_PACKAGE_NAME', 'webshop')
    monkeypatch.setenv('RBB_PACKAGE_VERSION', '7.1')
    _write_project(rbbuild)

    manifest = _package(rbbuild)

    assert manifest['package']['version_package'] == 'webshop'
    assert manifest['package']['version_string'].startswith('7.1')


@pytest.mark.trace('SPEC-1301')
@pytest.mark.parametrize('sources, files', [
    ({}, ['.vscode', 'Jenkinsfile', 'rbbuild.toml']),
    ({'main.c': 'int main() {return 0;}'},
     ['.vscode', 'CMakeLists.txt', 'Jenkinsfile', 'main.c', 'rbbuild.toml']),
    ({'tool/main.py': 'print()'},
     ['.vscode', 'Jenkinsfile', 'project', 'pyproject.toml', 'tool']),
])
def test_generate_files(rbbuild, sources, files):
    for name, content in sources.items():
        (rbbuild.workdir / name).parent.mkdir(exist_ok=True)
        (rbbuild.workdir / name).write_text(content)

    rbbuild.run(['-g', '.'])

    assert sorted(path.name for path in rbbuild.workdir.iterdir()) == files
    tasks = json.loads((rbbuild.workdir / '.vscode/tasks.json').read_text())['tasks']
    # rbbuild is installed as rbbuild.exe on Windows
    assert {task['command'] for task in tasks} == {'rbbuild'}


@pytest.mark.trace('SPEC-1301')
def test_generate_selected_files(rbbuild):
    (rbbuild.workdir / 'Jenkinsfile').write_text('// own\n')

    rbbuild.run(['-g', '.', '--generate-files', 'Jenkinsfile', '.gitignore'])

    assert sorted(path.name for path in rbbuild.workdir.iterdir()) == ['.gitignore', 'Jenkinsfile']
    assert (rbbuild.workdir / 'Jenkinsfile').read_text() == '// own\n'


@pytest.mark.trace('SPEC-1303')
@pytest.mark.parametrize('project, images', [
    ('', ['app']),
    ("[docker.web]\nfile = 'web.Dockerfile'\n", ['web']),
])
def test_generate_dockerfile(rbbuild, project, images):
    (rbbuild.workdir / 'rbbuild.toml').write_text(project)

    rbbuild.run(['-g', '.', '--generate-files', 'Dockerfile'])

    assert (rbbuild.workdir / 'Dockerfile').exists()
    with open(rbbuild.workdir / 'rbbuild.toml', 'rb') as fd:
        assert list(tomllib.load(fd)['docker']) == images


# Without a configuration, rbbuild.toml is the same as without --generate-files,
# followed by the image
@pytest.mark.trace('SPEC-1303')
def test_generate_dockerfile_without_configuration(rbbuild):
    config = rbbuild.workdir / 'rbbuild.toml'
    rbbuild.run(['-g', '.', '--generate-files', 'rbbuild.toml'])
    template = config.read_text()
    config.unlink()

    rbbuild.run(['-g', '.', '--generate-files', 'Dockerfile'])

    assert sorted(path.name for path in rbbuild.workdir.iterdir()) == ['Dockerfile', 'rbbuild.toml']
    assert config.read_text().startswith(template)
    assert tomllib.loads(config.read_text()) == {'docker': {'app': {'inputs': []}}}


@pytest.mark.trace('SPEC-1304')
def test_generate_from_templates_of_profiles(rbbuild):
    base = _write_profile(_user_config(rbbuild), 'base', "[profile]\nimport = 'test'\n")
    (base / 'templates').mkdir()
    (base / 'templates/Jenkinsfile.in').write_text('base\n')
    (base / 'templates/rbbuild.toml.in').write_text('# base {{ project_name }}\n')
    mine = _write_profile(_user_config(rbbuild), 'mine',
                          "[profile]\nimport = 'base'\n\n[profile.template-variables]\nteam = 'blue'\n")
    (mine / 'templates').mkdir()
    (mine / 'templates/Jenkinsfile.in').write_text('mine {{ variables.team }}\n')

    rbbuild.run(['-P', 'mine', '-g', '.'])

    assert (rbbuild.workdir / 'Jenkinsfile').read_text() == 'mine blue\n'
    assert (rbbuild.workdir / 'rbbuild.toml').read_text() == '# base project\n'
    assert (rbbuild.workdir / '.vscode/tasks.json').exists()


@pytest.mark.trace('SPEC-1304')
def test_generate_with_undefined_variable(rbbuild):
    mine = _write_profile(_user_config(rbbuild), 'mine', "[profile]\nimport = 'test'\n")
    (mine / 'templates').mkdir()
    (mine / 'templates/Jenkinsfile.in').write_text('{{ variables.team }}\n')

    with pytest.raises(jinja2.UndefinedError):
        rbbuild.run(['-P', 'mine', '-g', '.'])
