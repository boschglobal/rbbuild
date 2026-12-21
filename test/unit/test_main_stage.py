# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import sys

from unittest.mock import MagicMock

import pytest

from rbbuild.__main__ import RBBuildMain, _warn_deprecated_options, parse_command_line

# rbbuild --stage and its deprecated options -i and --install.


def _parse(monkeypatch, *argv):
    monkeypatch.setattr(sys, 'argv', ['rbbuild', *argv])
    return parse_command_line()


def test_stage_option(monkeypatch):
    args = _parse(monkeypatch, '--stage')
    assert args.action == ['stage']
    assert args.deprecated_options == []


# argparse itself prints nothing: run() reports the options with term
@pytest.mark.parametrize('option', ['-i', '--install'])
def test_install_option_is_deprecated_alias_of_stage(option, monkeypatch, capsys):
    args = _parse(monkeypatch, '-b', option)
    assert args.action == ['build', 'stage']
    assert args.deprecated_options == [(option, '--stage')]
    assert capsys.readouterr().err == ''


def test_deprecated_options_are_reported(monkeypatch):
    warning = MagicMock()
    monkeypatch.setattr('rbbuild.__main__.term.warning', warning)
    _warn_deprecated_options(_parse(monkeypatch, '-i'))
    warning.assert_called_once_with('deprecated', '-i: use --stage')


def test_stage_installs_with_build_tools_that_support_it(monkeypatch):
    cmake = MagicMock()
    pypa = MagicMock(spec=['package'])
    monkeypatch.setattr(RBBuildMain, 'build_tools', lambda self: [pypa, cmake])
    RBBuildMain().stage()
    cmake.install.assert_called_once_with()
