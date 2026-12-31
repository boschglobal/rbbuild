# SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import subprocess

from pathlib import Path
from typing import Iterator, List

from rbbuild.core.paths import Paths
from rbbuild.core.templates import template_environment, template_search_path
from rbbuild.docsystem.pandoc import PDF_ENGINE
from rbbuild.librbb.program import require_program
from rbbuild.librbb.term import term
from rbbuild.package.package import Package
from rbbuild.service.issuetracker.issuetracker_manager import IssueTrackerManager


class Sphinx:
    def __init__(
        self,
        sphinx_config: dict,
        project_config: dict,
        paths: Paths,
        issueman: IssueTrackerManager,
        template_paths: List[str] = None,
        template_variables: dict = None,
    ):
        self.source_path = paths.source
        self.documentation_path = paths.documentation
        self.template_variables = template_variables or {}
        self._env = template_environment(template_search_path(template_paths, paths.templates))
        self.project_config = project_config or {}
        self.issueman = issueman

        self.documents = {}
        if sphinx_config:
            for doc, config in sphinx_config.items():
                self.documents[doc] = config


    def _setup(self, mypkg: Package):
        for docname, config in self.documents.items():
            conf_py = self.documentation_path / 'sphinx' / docname / 'conf.py'
            if not conf_py.exists():
                conf_py.parent.mkdir(parents=True, exist_ok=True)
                authors = self.project_config.get('authors', {})
                logo = str(self.source_path / config['logo']) if 'logo' in config else None
                conf_py_content = self._env.get_template('sphinx-conf.py.in').render(
                    project_name   = mypkg.name,
                    author_names   = [author['name'] for author in authors],
                    document_name  = docname,
                    document_title = config.get('title', mypkg.name),
                    version        = mypkg.version,
                    logo           = logo,
                    variables      = self.template_variables,
                )

                with open(conf_py, 'w') as fd:
                    fd.write(conf_py_content)


    def _do_generate_changelog(self, changelog_jira, outfile: Path):
        jira_project_id, jira_release_version = changelog_jira.split(':', maxsplit=1)
        jira_service = self.issueman.service(jira_project_id)
        jira_url = jira_service.url.rstrip('/')

        with open(outfile, 'w') as fd:
            fd.write(
               f'.. table:: {jira_release_version}\n'
               f'\n'
               f'    {"="*80} {"="*100}\n'
               f'    {"**Ticket ID**":80.80} {"Summary":100.100}\n'
               f'    {"="*80} {"="*100}\n'
            )
            jql = f'project={jira_project_id} AND fixVersion={jira_release_version} ORDER BY key ASC'
            for issue in jira_service.search(query=jql):
                ticket_url = f'`{issue.key} <{jira_url}/browse/{issue.key}>`_'
                fd.write(
                    f'    {ticket_url:80.80} {issue.summary:100.100}\n'
                )

            fd.write(
               f'    {"="*80} {"="*100}\n'
                '\n'
            )

    def _generate_changelog(self):
        self.documentation_path.mkdir(parents=True, exist_ok=True)
        for docname, config in self.documents.items():
            outpath = self.documentation_path / 'sphinx' / docname
            if 'generate_changelog' in config:
                for i, changelog_jira in enumerate(config['generate_changelog']):
                    outfile = outpath / f'changelog_{i}.rst'
                    term.debug('Generating changelog', f'{str(outfile)}: {term.magenta(changelog_jira)}')
                    self._do_generate_changelog(changelog_jira, outfile)


    def build_documentation(self, dependencies, mypkg: Package) -> Iterator[Path]:
        self._setup(mypkg)
        self._generate_changelog()
        self.documentation_path.mkdir(parents=True, exist_ok=True)
        for docname, config in self.documents.items():
            outpath = self.documentation_path / 'sphinx' / docname
            filename = f'{docname}.pdf'

            self._run([require_program('sphinx-build'),
                       '-c', str(outpath),
                       config['sourcedir'],
                       str(outpath),
                       '-b', 'latex'])
            self._latex(outpath, docname)

            yield outpath / filename


    # Two runs of the engine resolve the table of contents and references
    def _latex(self, outpath: Path, docname: str):
        engine = [PDF_ENGINE, '-interaction=nonstopmode', '-halt-on-error', f'{docname}.tex']
        self._run(engine, cwd=outpath)
        if (outpath / f'{docname}.idx').exists():
            self._run(['makeindex', '-s', 'python.ist', f'{docname}.idx'], cwd=outpath)
        self._run(engine, cwd=outpath)


    def _run(self, argv: List[str], cwd: Path = None):
        proc = subprocess.run(argv, cwd=cwd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f'Command failed: {" ".join(argv)}:\n{proc.stdout}{proc.stderr}')
