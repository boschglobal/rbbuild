#!/usr/bin/env python

# SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import json
import pytest
import tomllib


@pytest.mark.trace('SPEC-1105', 'SPEC-1203')
def test_empty_project_dir(rbbconf_empty, tmp_path):
    assert len([*rbbconf_empty.workdir.iterdir()]) == 0
    # These commands are part of the default build pipeline and should not
    # fail with an exception or sys.exit(1)
    rbbconf_empty.run(['-g'])

    # default profile — value is repr-formatted (quoted) by getconf
    rbbconf_empty.run(['-g', 'settings.profile'])
    assert rbbconf_empty.read_console().strip() == "[settings]\nprofile = 'standalone'"

    rbbconf_empty.run(['-l', 'profiles'])
    rbbconf_empty.run(['-l', 'toolchains'])
    rbbconf_empty.run(['-l', 'channels'])
    rbbconf_empty.run(['-l', 'services'])
    rbbconf_empty.run(['-l', 'all'])
    rbbconf_l_all_out = rbbconf_empty.read_console()

    rbbconf_empty.run(['-l'])
    rbbconf_l_out = rbbconf_empty.read_console()

    # Ensure that the output of "rbbconf -l" and "rbbconf -l all" are the same
    assert rbbconf_l_out == rbbconf_l_all_out

    # None of the above commands should have created any files, e.g., obj or staging folders
    assert len([*rbbconf_empty.workdir.iterdir()]) == 0


@pytest.mark.trace('SPEC-1203')
def test_default_project_dir(rbbconf, tmp_path):
    # active profile — value is repr-formatted (quoted) by getconf
    rbbconf.run(['-g', 'settings.profile', '-P', 'test'])
    assert rbbconf.read_console().strip() == "[settings]\nprofile = 'test'"

    rbbconf.run(['-l', 'profiles'])
    assert '*test' in rbbconf.read_console()

    # fake_artifactory service (from the builtin test profile)
    rbbconf.run(['-l', 'services'])
    cons_out = rbbconf.read_console()
    assert 'fake_artifactory' in cons_out
    for line in cons_out.split('\n'):
        if line.strip().startswith('fake_artifactory'):
            sname, stype, url = line.split(maxsplit=2)
            assert sname == 'fake_artifactory'
            assert stype == 'local_file_service'
            assert url.startswith('file:')
            assert '/share/rbbuild/config/../../../test/data' in url.replace('\\', '/')

    # sample-development channel (from the builtin test profile)
    rbbconf.run(['-l', 'channels'])
    cons_out = rbbconf.read_console()
    assert 'sample-development' in cons_out
    for line in cons_out.split('\n'):
        if line.startswith('sample-development'):
            parts = line.split()
            assert parts[0] == 'sample-development'
            assert parts[1] == 'rbbuild'
            assert parts[2] == 'fake_artifactory'
            assert parts[3] == 'sample-development-local'
            assert parts[4] == 'components'


@pytest.mark.trace('SPEC-1101', 'SPEC-1203')
def test_list_profiles_origin_attributes(rbbconf, tmp_path, monkeypatch):
    import rbbuild.container.configuration as configuration

    root = tmp_path / 'plugin_root'
    (root / 'profiles' / 'plug').mkdir(parents=True)
    (root / 'profiles' / 'plug' / 'plug.toml').write_text('')
    monkeypatch.setattr(configuration, 'load_config_roots', lambda: [root])
    user_profile = rbbconf.user_home / '.config/rbbuild/profiles/usr'
    user_profile.mkdir(parents=True)
    (user_profile / 'usr.toml').write_text('')

    rbbconf.run(['-l', 'profiles'])
    attrs = {}
    for line in rbbconf.read_console().split('\n'):
        tokens = line.split()
        if line.startswith('['):
            attrs[tokens[1].lstrip('*')] = tokens[-1]
    assert attrs['plug'] == 'plugin'
    assert attrs['standalone'] == 'builtin'
    assert attrs['test'] == 'builtin'
    assert attrs['usr'] == 'user'


# --- getconf filter tests ---

# getconf with a simple key name filter shows only entries with that key.
@pytest.mark.trace('SPEC-1202')
def test_getconf_key_filter(rbbconf):
    rbbconf.run(['-g', 'settings.default_channel'])
    out = rbbconf.read_console()
    # Default channel from test profile [settings]
    assert 'example-development' in out


# getconf with a section.key filter shows entries for a specific service.
@pytest.mark.trace('SPEC-1202')
def test_getconf_section_filter(rbbconf):
    rbbconf.run(['-g', 'profile.services.fake_artifactory'])
    out = rbbconf.read_console()
    assert 'fake_artifactory' in out
    assert 'local_file_service' in out
    # Other services must not appear
    assert 'fossid_service' not in out
    assert 'jira_service' not in out


# getconf with a wildcard section filter shows all matching sub-sections.
@pytest.mark.trace('SPEC-1202')
def test_getconf_wildcard_section(rbbconf):
    rbbconf.run(['-g', 'profile.channels.*'])
    out = rbbconf.read_console()
    # Both rbbuild-type channels from the test profile should appear
    assert 'example-development' in out
    assert 'example-stable' in out


# getconf with '.url' key filter shows every 'url' entry across all sections.
@pytest.mark.trace('SPEC-1202')
def test_getconf_url_filter(rbbconf):
    rbbconf.run(['-g', 'profile.services.*.url'])
    out = rbbconf.read_console()
    # fossid_service URL (defined in test user profile)
    assert 'https://fossid.example.com/15/' in out
    # jira_service URL
    assert 'https://jira.example.com/tracker/' in out


# getconf with JSON output
@pytest.mark.trace('SPEC-1202')
def test_getconf_json_output(rbbconf):
    rbbconf.run(['-g', 'settings', '--format=json'])
    out = rbbconf.read_console()
    data = json.loads(out)
    assert data['settings']['profile'] == 'test'


@pytest.mark.trace('SPEC-1202')
def test_getconf_json_output_without_filter(rbbconf):
    rbbconf.run(['-g', '--format=json'])
    data = json.loads(rbbconf.read_console())
    assert data['settings']['profile'] == 'test'
    assert data['skipped-components'] == []


@pytest.mark.trace('SPEC-1202')
@pytest.mark.parametrize('options', [[], ['--format=toml']])
def test_getconf_types(rbbconf_empty, user_home_empty, options):
    config_file = user_home_empty / '.config/rbbuild/rbbuild.toml'
    config_file.parent.mkdir(parents=True)
    config_file.write_text("[profile.channels.mine]\npublish = false\nproject = '80'\n")

    rbbconf_empty.run(['-g', 'rbreq', *options])
    assert tomllib.loads(rbbconf_empty.read_console()) == {'rbreq': {'max-line': 80}}
    rbbconf_empty.run(['-g', 'profile.channels.mine', *options])
    assert tomllib.loads(rbbconf_empty.read_console()) == {
        'profile': {'channels': {'mine': {'publish': False, 'project': '80'}}}}


@pytest.mark.trace('SPEC-1008')
def test_getconf_settings_of_rbbuild(rbbconf_empty):
    rbbconf_empty.run(['-g', 'rbbuild', '--format=json'])
    assert json.loads(rbbconf_empty.read_console())['rbbuild']['actions'] == ['setup', 'build']
    rbbconf_empty.run(['-g', 'tool', '--format=json'])
    assert json.loads(rbbconf_empty.read_console()) == {}


# --- setconf tests ---

# setconf stores a settings key in the user rbbuild.toml and reports it.
@pytest.mark.trace('SPEC-1201')
def test_setconf_simple_key(rbbconf_empty, user_home_empty):
    rbbconf_empty.run(['-s', 'toolchain-linux=ubuntu-armhf'])
    out = rbbconf_empty.read_console()
    assert 'toolchain-linux' in out
    assert 'ubuntu-armhf' in out

    # Verify the value was written to the user config file
    config_file = user_home_empty / '.config/rbbuild/rbbuild.toml'
    assert config_file.exists()
    with open(config_file, 'rb') as fd:
        saved = tomllib.load(fd)
    assert saved['settings']['toolchain-linux'] == 'linux-ubuntu-armhf'


# All spellings of a default toolchain are stored as settings.toolchain-<platform> = <platform>-<tcid>
@pytest.mark.parametrize('setting', [
    'toolchain-linux=linux-ubuntu-armhf',
    'toolchain-linux=ubuntu-armhf',
    'toolchain=linux-ubuntu-armhf',
    'toolchain=ubuntu-armhf',
])
@pytest.mark.trace('SPEC-1201')
def test_setconf_default_toolchain_is_canonical(rbbconf_empty, user_home_empty, setting):
    rbbconf_empty.run(['--platform', 'linux', '-s', setting])

    with open(user_home_empty / '.config/rbbuild/rbbuild.toml', 'rb') as fd:
        saved = tomllib.load(fd)
    assert saved['settings'] == {'toolchain-linux': 'linux-ubuntu-armhf'}


# setconf with a multi-part dotted key writes into the correct TOML section.
@pytest.mark.trace('SPEC-1201')
def test_setconf_dotted_key(rbbconf_empty, user_home_empty):
    rbbconf_empty.run(['-s', 'profile.services.artifactory_service.url=https://example.com/'])
    config_file = user_home_empty / '.config/rbbuild/rbbuild.toml'
    with open(config_file, 'rb') as fd:
        saved = tomllib.load(fd)
    assert saved['profile']['services']['artifactory_service']['url'] == 'https://example.com/'


# credentials are masked in setconf output but stored verbatim in the user config.
@pytest.mark.trace('SPEC-1201')
def test_setconf_credentials_masked(rbbconf_empty, user_home_empty):
    rbbconf_empty.run(['-s', 'profile.services.fake_artifactory.credentials=MY_SECRET_KEY'])
    out = rbbconf_empty.read_console()
    assert 'MY_SECRET_KEY' not in out
    assert '********' in out

    config_file = user_home_empty / '.config/rbbuild/rbbuild.toml'
    with open(config_file, 'rb') as fd:
        saved = tomllib.load(fd)
    assert saved['profile']['services']['fake_artifactory']['credentials'] == 'MY_SECRET_KEY'


# setconf accepts multiple comma-separated key=value pairs in a single call.
@pytest.mark.trace('SPEC-1201')
def test_setconf_multiple_keys(rbbconf_empty, user_home_empty):
    rbbconf_empty.run(['-s', 'toolchain-linux=linux-native,toolchain-win32=win32-mingw'])
    out = rbbconf_empty.read_console()
    assert 'linux-native' in out
    assert 'win32-mingw' in out

    config_file = user_home_empty / '.config/rbbuild/rbbuild.toml'
    with open(config_file, 'rb') as fd:
        saved = tomllib.load(fd)
    assert saved['settings']['toolchain-linux'] == 'linux-native'
    assert saved['settings']['toolchain-win32'] == 'win32-mingw'


# Keys are stored with dashes, and a key replaces its other spelling. Names,
# e.g., of services, are not changed.
@pytest.mark.trace('SPEC-1201')
@pytest.mark.parametrize('first, second', [
    ('max-line', 'max_line'), ('max_line', 'max-line'), ('max_line', 'max_line')])
def test_setconf_spelling_of_keys(rbbconf_empty, user_home_empty, first, second):
    config_file = user_home_empty / '.config/rbbuild/rbbuild.toml'
    config_file.parent.mkdir(parents=True, exist_ok=True)
    config_file.write_text(
        f"[rbreq]\n{first} = 30\n\n[service.my_service]\nauth_method = 'basic'\n")

    rbbconf_empty.run(['-s', f'rbreq.{second}=0,service.my_service.user=jdoe'])

    with open(config_file, 'rb') as fd:
        saved = tomllib.load(fd)
    assert saved == {'rbreq': {'max-line': 0},
                     'service': {'my_service': {'auth_method': 'basic', 'user': 'jdoe'}}}


# The other settings of a section with the other spelling are kept
@pytest.mark.trace('SPEC-1201')
def test_setconf_spelling_of_sections(rbbconf_empty, user_home_empty):
    config_file = user_home_empty / '.config/rbbuild/rbbuild.toml'
    config_file.parent.mkdir(parents=True, exist_ok=True)
    config_file.write_text("[profile.template_variables]\nbase_image = 'debian'\n")

    rbbconf_empty.run(['-s', 'profile.template-variables.user=jdoe'])

    with open(config_file, 'rb') as fd:
        saved = tomllib.load(fd)
    assert saved == {'profile': {'template-variables': {'base_image': 'debian', 'user': 'jdoe'}}}


@pytest.mark.trace('SPEC-1201')
def test_setconf_toolchain_with_underscore(rbbconf_empty, user_home_empty):
    rbbconf_empty.run(['-s', 'toolchain_linux=ubuntu-armhf'])
    with open(user_home_empty / '.config/rbbuild/rbbuild.toml', 'rb') as fd:
        saved = tomllib.load(fd)
    assert saved['settings'] == {'toolchain-linux': 'linux-ubuntu-armhf'}


@pytest.mark.trace('SPEC-1201')
def test_setconf_masks_refresh_token_with_underscore(rbbconf_empty):
    rbbconf_empty.run(['-s', 'service.my_service.refresh_token=MY_SECRET_KEY'])
    assert 'MY_SECRET_KEY' not in rbbconf_empty.read_console()


@pytest.mark.trace('SPEC-1207')
@pytest.mark.parametrize('setting', [
    'profile=missing', 'settings.profile=missing', 'profile=',
    'toolchain-linux=linux-native,profile=missing'])
def test_setconf_unknown_profile(rbbconf_empty, user_home_empty, setting):
    with pytest.raises(LookupError, match='standalone, test'):
        rbbconf_empty.run(['-s', setting])
    assert not (user_home_empty / '.config/rbbuild/rbbuild.toml').exists()


# Also repairs a configuration with an unknown profile
@pytest.mark.trace('SPEC-1206', 'SPEC-1207')
def test_setconf_available_profile(rbbconf_empty, user_home_empty):
    config_path = user_home_empty / '.config/rbbuild'
    (config_path / 'profiles/mine').mkdir(parents=True)
    (config_path / 'profiles/mine/mine.toml').write_text('')
    config_file = config_path / 'rbbuild.toml'
    config_file.write_text("[settings]\nprofile = 'missing'\n")
    for profile in ('mine', 'test'):
        rbbconf_empty.run(['-s', f'profile={profile}'])
        with open(config_file, 'rb') as fd:
            assert tomllib.load(fd) == {'settings': {'profile': profile}}


@pytest.mark.trace('SPEC-1208')
@pytest.mark.parametrize('setting', [
    'toolchain-linux=missing', 'settings.toolchain-linux=linux-missing',
    'toolchain=linux-missing', 'toolchain_linux=missing', 'toolchain-linux=',
    'toolchain-linux=mingw', 'toolchain-win32=mingw,toolchain-linux=missing'])
def test_setconf_unknown_toolchain(rbbconf_empty, user_home_empty, setting):
    with pytest.raises(LookupError, match='linux-native, .*win32-mingw'):
        rbbconf_empty.run(['-s', setting])
    assert not (user_home_empty / '.config/rbbuild/rbbuild.toml').exists()


# The toolchain linux-board only exists in the profile mine, and
# linux-cpython314 only in standalone. The order of the settings has no
# influence.
@pytest.mark.trace('SPEC-1208')
@pytest.mark.parametrize('args, is_valid', [
    (['-s', 'toolchain-linux=board'],                     False),
    (['-P', 'mine', '-s', 'toolchain-linux=board'],       True),
    (['-s', 'profile=mine,toolchain-linux=board'],        True),
    (['-s', 'toolchain-linux=board,profile=mine'],        True),
    (['-s', 'toolchain-linux=cpython314'],                True),
    (['-P', 'mine', '-s', 'toolchain-linux=cpython314'],  False),
    (['-s', 'profile=mine,toolchain-linux=cpython314'],   False),
])
def test_setconf_toolchain_of_profile(rbbconf_empty, user_home_empty, args, is_valid):
    config_path = user_home_empty / '.config/rbbuild'
    toolchains_path = config_path / 'profiles/mine/toolchains'
    (toolchains_path / 'cmake').mkdir(parents=True)
    (config_path / 'profiles/mine/mine.toml').write_text('')
    (toolchains_path / 'linux-board.toml').write_text('')
    (toolchains_path / 'cmake/linux-board.cmake').write_text('')

    if is_valid:
        rbbconf_empty.run(args)
        with open(config_path / 'rbbuild.toml', 'rb') as fd:
            toolchain = tomllib.load(fd)['settings']['toolchain-linux']
        assert toolchain == 'linux-' + args[-1].partition('toolchain-linux=')[2].split(',')[0]
    else:
        with pytest.raises(LookupError):
            rbbconf_empty.run(args)
        assert not (config_path / 'rbbuild.toml').exists()


@pytest.mark.trace('SPEC-1209')
@pytest.mark.parametrize('setting, value', [
    ('rbreq.max-line=-1',                          -1),
    ('rbreq.max_line=40',                          40),
    ('rbbuild.actions=build',                      ['build']),
    ('profile.services.my_service.truststore=true', True),
    ('profile.channels.mine.publish=false',        False),
    ('profile.channels.mine.development=true',     True),
    ('profile.channels.mine.sudo=false',           False),
    ('profile.channels.mine.publish=False',        False),
    ('profile.channels.mine.publish=TRUE',         True),
    ('profile.channels.mine.publish=0',            False),
    ('profile.channels.mine.publish=1',            True),
    # Strings that look like another type
    ('paths.dist=80',                              '80'),
    ('service.my_service.credentials=12345',       '12345'),
    ('service.my_service.user=true',               'true'),
    ('profile.template-variables.publish=true',    'true'),
])
def test_setconf_types(rbbconf_empty, user_home_empty, setting, value):
    rbbconf_empty.run(['-s', setting])
    with open(user_home_empty / '.config/rbbuild/rbbuild.toml', 'rb') as fd:
        saved = tomllib.load(fd)
    for key in setting.partition('=')[0].replace('max_line', 'max-line').split('.'):
        saved = saved[key]
    assert saved == value
    assert type(saved) is type(value)


# Settings that were written by hand are kept with their types
@pytest.mark.trace('SPEC-1201')
def test_setconf_keeps_types_of_other_settings(rbbconf_empty, user_home_empty):
    config_file = user_home_empty / '.config/rbbuild/rbbuild.toml'
    config_file.parent.mkdir(parents=True)
    config_file.write_text(
        "[profile.channels.mine]\npublish = false\nproject = '80'\npublish-also = ['a', 'b']\n"
        "\n[rbreq]\nmax-line = 40\n")
    with open(config_file, 'rb') as fd:
        expected = tomllib.load(fd)

    rbbconf_empty.run(['-s', 'service.my_service.user=jdoe'])

    with open(config_file, 'rb') as fd:
        assert tomllib.load(fd) == {**expected, 'service': {'my_service': {'user': 'jdoe'}}}


# Also after the file was written again
@pytest.mark.trace('SPEC-1201')
@pytest.mark.parametrize('value', ['a\\b', "it's", 'a"b', '\\\'"', 'C:\\temp\\new'])
def test_setconf_special_characters(rbbconf_empty, user_home_empty, value):
    rbbconf_empty.run(['-s', f'service.my_service.credentials={value}'])
    rbbconf_empty.run(['-s', 'service.my_service.user=jdoe'])
    with open(user_home_empty / '.config/rbbuild/rbbuild.toml', 'rb') as fd:
        assert tomllib.load(fd)['service']['my_service'] == {'credentials': value, 'user': 'jdoe'}


# The type is taken from rbbuild, not from the current value of the user
@pytest.mark.trace('SPEC-1209')
def test_setconf_replaces_string(rbbconf_empty, user_home_empty):
    config_file = user_home_empty / '.config/rbbuild/rbbuild.toml'
    config_file.parent.mkdir(parents=True)
    config_file.write_text("[rbreq]\nmax-line = '0'\n")
    rbbconf_empty.run(['-s', 'rbreq.max-line=40'])
    with open(config_file, 'rb') as fd:
        assert tomllib.load(fd) == {'rbreq': {'max-line': 40}}


@pytest.mark.trace('SPEC-1209')
@pytest.mark.parametrize('setting', [
    'rbreq.max-line=wide', 'rbreq.max-line=',
    'profile.services.my_service.truststore=xxx', 'profile.channels.mine.publish=2',
    'profile.channels.mine.sudo='])
def test_setconf_invalid_type(rbbconf_empty, user_home_empty, setting):
    with pytest.raises(SyntaxError, match=setting.partition('=')[0]):
        rbbconf_empty.run(['-s', f'service.my_service.user=jdoe,{setting}'])
    assert not (user_home_empty / '.config/rbbuild/rbbuild.toml').exists()


@pytest.mark.trace('SPEC-1107')
def test_setconf_corrects_boolean(rbbconf_empty, user_home_empty):
    config_file = user_home_empty / '.config/rbbuild/rbbuild.toml'
    config_file.parent.mkdir(parents=True)
    config_file.write_text("[profile.channels.mine]\npublish = 'xxx'\n")
    rbbconf_empty.run(['-s', 'profile.channels.mine.publish=false'])
    with open(config_file, 'rb') as fd:
        assert tomllib.load(fd) == {'profile': {'channels': {'mine': {'publish': False}}}}


# setconf with a value that contains no '=' raises SyntaxError.
@pytest.mark.trace('SPEC-1201')
def test_setconf_invalid_syntax(rbbconf_empty):
    with pytest.raises(SyntaxError):
        rbbconf_empty.run(['-s', 'no_equals_sign'])


# --- list content tests ---

# list toolchains shows platform, tcid and cmake file path for the test profile.
@pytest.mark.trace('SPEC-1203')
def test_list_toolchains_content(rbbconf):
    rbbconf.run(['-l', 'toolchains'])
    out = rbbconf.read_console()
    assert 'linux' in out
    assert 'native' in out
    assert 'win32' in out
    assert 'mingw' in out
    assert 'linux-native.cmake' in out


# list channels shows all channel details for the test profile.
@pytest.mark.trace('SPEC-1203')
def test_list_channels_test_profile(rbbconf):
    rbbconf.run(['-l', 'channels'])
    out = rbbconf.read_console()
    assert 'example-development' in out
    for line in out.split('\n'):
        if line.startswith('example-development'):
            parts = line.split()
            assert parts[0] == 'example-development'
            assert parts[1] == 'rbbuild'
            assert parts[2] == 'fake_artifactory'
            assert parts[3] == 'example-development-local'
            assert parts[4] == 'components'
            break


# list services shows all three remote services configured in the test profile.
@pytest.mark.trace('SPEC-1203')
def test_list_services_test_profile(rbbconf):
    rbbconf.run(['-l', 'services'])
    out = rbbconf.read_console()
    assert 'fake_artifactory' in out
    assert 'fossid_service' in out
    assert 'jira_service' in out


# --- list: invalid target ---

# rbbconf -l with an unrecognised category raises SyntaxError.
@pytest.mark.trace('SPEC-1203')
def test_list_invalid_target(rbbconf_empty):
    with pytest.raises(SyntaxError, match='Invalid argument'):
        rbbconf_empty.run(['-l', 'foobar'])

