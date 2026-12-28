# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

from rbbuild.container.config_keys import Options, file_keys, internal_keys
from rbbuild.container.configuration import RBBuildConfiguration

# Keys of configuration files are written with dashes; underscores are
# accepted. Names (of channels, services, ...) are never changed.


def test_internal_keys_keep_names():
    cfg = {
        'settings': {'toolchain-linux': 'linux-native'},
        'profile': {
            'channels': {'my-channel': {'remote-service': 'my_service', 'root_path': 'x'}},
            'services': {'my_service': {'auth-method': 'none'}},
        },
        'service': {'my-service': {'refresh-token': 't'}},
    }
    assert internal_keys(cfg) == {
        'settings': {'toolchain_linux': 'linux-native'},
        'profile': {
            'channels': {'my-channel': {'remote_service': 'my_service', 'root_path': 'x'}},
            'services': {'my_service': {'auth_method': 'none'}},
        },
        'service': {'my-service': {'refresh_token': 't'}},
    }


def test_file_keys_keep_names():
    cfg = {'paths': {'build_root': 'obj'}, 'profile': {'channels': {'a_b': {'branch_pattern': []}}}}
    assert file_keys(cfg) == {'paths': {'build-root': 'obj'}, 'profile': {'channels': {'a_b': {'branch-pattern': []}}}}


def test_options_accept_both_spellings():
    options = Options({'ssh_options': ['-v'], 'drive-id': 'x'})
    assert options.get('ssh-options') == ['-v']
    assert options.get('drive_id') == 'x'
    assert options.get('missing', 1) == 1


def test_profile_accepts_dashes_and_underscores(tmp_path):
    system = tmp_path / 'system'
    system.mkdir()
    (tmp_path / 'user' / 'profiles' / 'p').mkdir(parents=True)
    (system / 'rbbuild.toml').write_text(f'[paths]\nuser-config = "{(tmp_path / "user").as_posix()}"\n')
    (tmp_path / 'user' / 'profiles' / 'p' / 'p.toml').write_text(
        "[settings]\nprofile-version = '1.0'\n"
        "[profile.channels.new-style]\ntype = 'rbbuild'\nremote-service = 's'\nroot-path = 'c'\n"
        "[profile.channels.old_style]\ntype = 'rbbuild'\nremote_service = 's'\nroot_path = 'c'\n"
    )
    cfg = RBBuildConfiguration()
    cfg.load_configuration(tmp_path, system)
    cfg.load_profile('p', system, tmp_path / 'user', config_roots=[])
    channels = cfg.profile.channels()
    assert channels['new-style']['remote_service'] == 's'
    assert channels['old_style']['root_path'] == 'c'
    assert cfg.settings.profile_version() == '1.0'
    assert cfg.paths.user_config() == tmp_path / 'user'
