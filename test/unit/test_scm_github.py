# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

from unittest.mock import MagicMock

import pytest

from rbbuild.core.runtime_settings import CompareState, DiffMode
from rbbuild.librbb.term import term, ColorSchemeNone
from rbbuild.package.diff import PackageDiff
from rbbuild.package.package import Package
from rbbuild.service.scm.git_repository import GitCommit
from rbbuild.service.scm.github import GitHub
from rbbuild.service.scm.manager import SCMManager
from rbbuild.service.remote_service import AuthMethod

term.color = ColorSchemeNone


def _manager(provider):
    return SCMManager(
        {'github': {'type': 'github', 'url': 'https://api.github.com/'}},
        {},
        op_mode=MagicMock(),
        github=provider,
    )


# Git URLs of the manifest, as git clone and CI checkouts write them
@pytest.mark.parametrize('url', [
    'git@github.com:my-org/my.repo.git',
    'git@github.com:my-org/my.repo',
    'https://github.com/my-org/my.repo.git',
    'https://github.com/my-org/my.repo',
    'https://github.com/my-org/my.repo/',
])
def test_service_parses_github_urls(url):
    provider = MagicMock()
    _manager(provider).service(url=url)
    kwargs = provider.call_args.kwargs
    assert (kwargs['project'], kwargs['repository']) == ('my-org', 'my.repo')
    assert kwargs['endpoint_url'] == 'https://api.github.com/'


def test_service_rejects_url_without_project():
    with pytest.raises(SyntaxError, match='Invalid git URL'):
        _manager(MagicMock()).service(url='https://github.com/my.repo')


def _github(messages):
    github = GitHub('https://api.github.com/', 'my-org', 'my-repo',
                    AuthMethod.NONE, None, None, False)
    resp = MagicMock(ok=True)
    resp.json.return_value = {'commits': [
        {'sha': f'{n:040d}', 'commit': {'message': message,
                                        'author': {'name': 'A', 'email': 'a@b'}}}
        for n, message in enumerate(messages)
    ]}
    github.session = MagicMock()
    github.session.get.return_value = resp
    return github


def test_get_commits_finds_github_issues_and_jira_keys():
    github = _github([
        'Add feature (#28)\n\nCloses #31, see PROJ-12',
        'Write utf-8 text',
    ])
    commits = list(github.get_commits(since='a', until='b'))
    assert commits[0].jira_keys == ['#28', '#31', 'PROJ-12']
    assert commits[1].jira_keys == []
    url = github.session.get.call_args.kwargs['url']
    assert url == 'https://api.github.com/repos/my-org/my-repo/compare/a...b?per_page=100'


# GitHub issues have no Jira links, so the Jira mode lists them without lookup
def test_compare_text_with_github_issues_in_jira_mode():
    a = Package(name='mypkg', version='1.0.0')
    b = Package(name='mypkg', version='2.0.0')
    a.git_repo = b.git_repo = 'https://github.com/my-org/my-repo'
    a.git_hash, b.git_hash = 'a', 'b'
    scmman = MagicMock()
    scmman.service.return_value.get_commits.return_value = [
        GitCommit('url', 'b', 'Add feature (#28)', 'a@b', 'A', ['#28']),
    ]
    issueman = MagicMock()
    diff = PackageDiff(diffmode=DiffMode.JIRADETAILS, filter_changes=list(CompareState))
    result = diff.compare(a, b, traverse_deps=False)
    texts = list(diff.get_compare_text(result, scmman, issueman))
    assert '#28: Add feature (#28)' in texts
    issueman.service.assert_not_called()
