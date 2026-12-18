# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import tomllib

from pathlib import Path
from unittest.mock import MagicMock

import jinja2
import pytest

from rbbuild.generate.project_file_generator import ProjectFileGenerator

# Unit tests for rbbuild -g: Jinja2 templates of rbbuild and of profiles


_BUILTIN_TEMPLATES = Path('share/rbbuild/templates').absolute()


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    home = tmp_path / 'home'
    home.mkdir()
    (home / '.gitconfig').write_text('[user]\nname = Jane Doe\nemail = jdoe@example.com\n')
    monkeypatch.setenv('HOME', str(home))
    monkeypatch.setenv('USERPROFILE', str(home))
    return home


@pytest.fixture
def project(tmp_path):
    path = tmp_path / 'project'
    path.mkdir()
    return path


def _generator(template_paths=None, variables=None):
    toolchain = MagicMock(platform='linux')
    toolchain.name = 'native'
    return ProjectFileGenerator(
        paths=MagicMock(templates=_BUILTIN_TEMPLATES),
        toolchain=toolchain,
        settings=MagicMock(profile_name='myprofile'),
        template_paths=[str(p) for p in template_paths or []],
        template_variables=variables,
    )


def _toml(path: Path) -> dict:
    with open(path, 'rb') as fd:
        return tomllib.load(fd)


# ---------------------------------------------------------------------------
# Templates of rbbuild
# ---------------------------------------------------------------------------

def test_jenkinsfile(project):
    _generator().create_files(project, 'mypkg', files=['Jenkinsfile'])
    content = (project / 'Jenkinsfile').read_text()
    assert 'profile    = "myprofile"' in content
    assert 'toolchains = [ "linux-native" ]' in content


def test_pyproject_toml(project):
    (project / 'mypkg').mkdir()
    (project / 'mypkg' / 'main.py').write_text('')
    _generator().create_files(project, 'mypkg')
    data = _toml(project / 'pyproject.toml')
    assert data['project']['name'] == 'mypkg'
    assert data['project']['authors'] == [{'name': 'Jane Doe', 'email': 'jdoe@example.com'}]
    assert data['tool']['rbbuild']['packaging']['mypkg'] == {'type': 'python', 'files': ['mypkg']}
    assert not (project / 'rbbuild.toml').exists()


def test_cmakelists_with_sources(project):
    (project / 'src').mkdir()
    (project / 'src' / 'main.c').write_text('')
    _generator().create_files(project, 'mypkg', files=['CMakeLists.txt'])
    content = (project / 'CMakeLists.txt').read_text()
    assert 'set(SOURCES src/main.c)' in content
    assert 'add_executable(mypkg ${SOURCES})' in content


def test_existing_files_are_kept(project):
    (project / 'Jenkinsfile').write_text('mine')
    _generator().create_files(project, 'mypkg', files=['Jenkinsfile'])
    assert (project / 'Jenkinsfile').read_text() == 'mine'


# ---------------------------------------------------------------------------
# Templates of profiles
# ---------------------------------------------------------------------------

def test_profile_template_overrides_rbbuild(project, tmp_path):
    profile = tmp_path / 'profile' / 'templates'
    imported = tmp_path / 'imported' / 'templates'
    for path, text in [(profile, 'profile {{ profile }}\n'), (imported, 'imported\n')]:
        path.mkdir(parents=True)
        (path / 'Jenkinsfile.in').write_text(text)
    (imported / 'rbbuild.toml.in').write_text('# imported {{ project_name }}\n')

    _generator([profile, imported]).create_files(project, 'mypkg', files=['Jenkinsfile', 'rbbuild.toml'])
    assert (project / 'Jenkinsfile').read_text() == 'profile myprofile\n'
    assert (project / 'rbbuild.toml').read_text() == '# imported mypkg\n'


def test_profile_template_variables(project, tmp_path):
    templates = tmp_path / 'templates'
    templates.mkdir()
    (templates / 'rbbuild.toml.in').write_text('# {{ variables.company }}\n')
    _generator([templates], {'company': 'Example'}).create_files(
        project, 'mypkg', files=['rbbuild.toml'])
    assert (project / 'rbbuild.toml').read_text() == '# Example\n'


def test_undefined_variable_is_an_error(project, tmp_path):
    templates = tmp_path / 'templates'
    templates.mkdir()
    (templates / 'rbbuild.toml.in').write_text('{{ missing }}\n')
    with pytest.raises(jinja2.UndefinedError):
        _generator([templates]).create_files(project, 'mypkg', files=['rbbuild.toml'])


def test_profile_gitignore_is_copied(project, tmp_path):
    templates = tmp_path / 'templates'
    templates.mkdir()
    (templates / '.gitignore').write_text('/out\n')
    _generator([templates]).create_files(project, 'mypkg', files=['.gitignore'])
    assert (project / '.gitignore').read_text() == '/out\n'


def test_rbbuild_gitignore_is_default(project):
    _generator().create_files(project, 'mypkg', files=['.gitignore'])
    assert (project / '.gitignore').read_text() == (_BUILTIN_TEMPLATES / '.gitignore').read_text()


# ---------------------------------------------------------------------------
# Dockerfile
# ---------------------------------------------------------------------------

_PYPROJECT = '''\
[project]
name = "mypkg"
scripts = { mytool = "mypkg.main:main" }

# packaging of the wheel
[tool.rbbuild.packaging.mypkg]
type = 'python'
files = ['mypkg']
'''


def test_dockerfile_for_python_project(project):
    (project / 'pyproject.toml').write_text(_PYPROJECT)
    _generator().create_files(project, 'mypkg', files=['Dockerfile'])

    content = (project / 'Dockerfile').read_text()
    assert 'ARG BASE_IMAGE=python:3.14-slim' in content
    assert 'COPY components/*.whl /tmp/wheels/' in content
    assert 'CMD ["mytool"]' in content
    assert '{{' not in content and '{%' not in content

    text = (project / 'pyproject.toml').read_text()
    assert text.startswith(_PYPROJECT)
    assert '[tool.rbbuild.docker.app]' in text
    assert _toml(project / 'pyproject.toml')['tool']['rbbuild']['docker'] == {
        'app': {'inputs': ['mypkg']},
    }


def test_dockerfile_without_scripts(project):
    (project / 'pyproject.toml').write_text(_PYPROJECT.replace(
        'scripts = { mytool = "mypkg.main:main" }\n', ''))
    _generator().create_files(project, 'mypkg', files=['Dockerfile'])
    assert 'CMD ["python3", "-m", "mypkg"]' in (project / 'Dockerfile').read_text()


def test_dockerfile_base_image_of_profile(project):
    (project / 'pyproject.toml').write_text(_PYPROJECT)
    _generator(variables={'base_image': 'ubuntu:26.04'}).create_files(
        project, 'mypkg', files=['Dockerfile'])
    assert 'ARG BASE_IMAGE=ubuntu:26.04' in (project / 'Dockerfile').read_text()


def test_dockerfile_for_rbbuild_toml_project(project):
    (project / 'rbbuild.toml').write_text('[dependencies]\ndeps = []\n')
    _generator().create_files(project, 'mypkg', files=['Dockerfile'])

    content = (project / 'Dockerfile').read_text()
    assert '# COPY components/ /opt/mypkg/' in content
    assert 'COPY components/*.whl' not in content
    assert _toml(project / 'rbbuild.toml')['docker'] == {'app': {'inputs': []}}


# Dockerfile is generated after rbbuild.toml, independent of the order of --generate-files
def test_dockerfile_for_new_project(project):
    _generator().create_files(project, 'mypkg', files=['Dockerfile', 'rbbuild.toml'])
    assert _toml(project / 'rbbuild.toml')['docker'] == {'app': {'inputs': []}}


def test_dockerfile_keeps_existing_docker_entries(project):
    (project / 'rbbuild.toml').write_text('[docker.web]\ntarget = "web"\n')
    _generator().create_files(project, 'mypkg', files=['Dockerfile'])
    assert _toml(project / 'rbbuild.toml')['docker'] == {'web': {'target': 'web'}}


def test_profile_dockerfile_template(project, tmp_path):
    templates = tmp_path / 'templates'
    templates.mkdir()
    (templates / 'Dockerfile.in').write_text(
        'FROM {{ variables.base_image }}\n'
        '{% for p in python_packages %}# {{ p }}\n{% endfor %}')
    (project / 'pyproject.toml').write_text(_PYPROJECT)
    _generator([templates], {'base_image': 'ubuntu:26.04'}).create_files(
        project, 'mypkg', files=['Dockerfile'])
    assert (project / 'Dockerfile').read_text() == 'FROM ubuntu:26.04\n# mypkg\n'
