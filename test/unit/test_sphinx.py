# SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import ast

from pathlib import Path
from types import SimpleNamespace

from rbbuild.docsystem.sphinx import Sphinx


_BUILTIN_TEMPLATES = Path('share/rbbuild/templates').absolute()


def _make_sphinx(tmp_path, sphinx_config=None, project_config=None,
                 template_paths=None, template_variables=None):
    paths = SimpleNamespace(
        source=tmp_path / 'src',
        documentation=tmp_path / 'doc',
        templates=_BUILTIN_TEMPLATES,
    )

    return Sphinx(
        sphinx_config=sphinx_config,
        project_config=project_config,
        paths=paths,
        issueman=SimpleNamespace(),
        template_paths=template_paths,
        template_variables=template_variables,
    )


# Executes the generated conf.py and returns its variables
def _conf_py(tmp_path, docname='manual') -> dict:
    content = (tmp_path / 'doc' / 'sphinx' / docname / 'conf.py').read_text()
    ast.parse(content)
    variables = {}
    exec(content, variables)
    return variables


def _make_package(name='mypkg', version='1.0.0'):
    pkg = SimpleNamespace()
    pkg.name = name
    pkg.version = version
    return pkg


def test_setup_with_no_project_section(tmp_path):
    """project_config=None (no [project] in pyproject.toml) must not raise."""
    sphinx = _make_sphinx(
        tmp_path,
        sphinx_config={'manual': {'sourcedir': 'docs', 'title': 'My Manual'}},
        project_config=None,
    )

    # Should not raise AttributeError: 'NoneType' object has no attribute 'get'
    sphinx._setup(_make_package())

    conf_py = tmp_path / 'doc' / 'sphinx' / 'manual' / 'conf.py'
    assert conf_py.exists()
    content = conf_py.read_text()
    assert 'mypkg' in content


def test_setup_with_authors(tmp_path):
    sphinx = _make_sphinx(
        tmp_path,
        sphinx_config={'manual': {'sourcedir': 'docs'}},
        project_config={'authors': [{'name': 'Alice'}, {'name': 'Bob'}]},
    )

    sphinx._setup(_make_package())

    content = (tmp_path / 'doc' / 'sphinx' / 'manual' / 'conf.py').read_text()
    assert 'Alice' in content
    assert 'Bob' in content


def test_setup_skips_existing_conf_py(tmp_path):
    """If conf.py already exists it must not be overwritten."""
    sphinx = _make_sphinx(
        tmp_path,
        sphinx_config={'manual': {'sourcedir': 'docs'}},
        project_config=None,
    )

    conf_py = tmp_path / 'doc' / 'sphinx' / 'manual' / 'conf.py'
    conf_py.parent.mkdir(parents=True)
    conf_py.write_text('# already here\n')

    sphinx._setup(_make_package())

    assert conf_py.read_text() == '# already here\n'


def test_conf_py_of_rbbuild_template(tmp_path):
    sphinx = _make_sphinx(
        tmp_path,
        sphinx_config={'manual': {'sourcedir': 'docs', 'title': 'My Manual', 'logo': 'logo.png'}},
        project_config={'authors': [{'name': 'Alice'}, {'name': 'Bob'}]},
    )
    sphinx._setup(_make_package())

    conf = _conf_py(tmp_path)
    assert conf['project'] == 'mypkg'
    assert conf['author'] == 'Alice, Bob'
    assert conf['release'] == '1.0.0'
    assert conf['latex_engine'] == 'lualatex'
    assert conf['latex_documents'] == [
        ('index', 'manual.tex', 'My Manual', 'Alice \\and Bob', 'manual'),
    ]
    assert conf['latex_logo'] == str(tmp_path / 'src' / 'logo.png')


def test_conf_py_without_logo(tmp_path):
    sphinx = _make_sphinx(tmp_path, sphinx_config={'manual': {'sourcedir': 'docs'}})
    sphinx._setup(_make_package())
    assert 'latex_logo' not in _conf_py(tmp_path)


def test_conf_py_of_profile_template(tmp_path):
    templates = tmp_path / 'templates'
    templates.mkdir()
    (templates / 'sphinx-conf.py.in').write_text(
        "project = '{{ project_name }}'\ncopyright = '{{ variables.company }}'\n")
    sphinx = _make_sphinx(
        tmp_path,
        sphinx_config={'manual': {'sourcedir': 'docs'}},
        template_paths=[str(templates)],
        template_variables={'company': 'Example'},
    )
    sphinx._setup(_make_package())
    conf = _conf_py(tmp_path)
    assert conf['project'] == 'mypkg'
    assert conf['copyright'] == 'Example'
