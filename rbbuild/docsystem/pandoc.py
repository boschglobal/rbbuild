# SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import functools
import os
import re
import shutil
import subprocess

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, Iterator, List

from rbbuild import data_path
from rbbuild.buildsystem import trace
from rbbuild.core.paths import Paths
from rbbuild.package.package import Package


PDF_ENGINE = 'lualatex'

# Candidates per pandoc variable, in order of preference. A fallback font that
# is not installed is a fatal error of lualatex, so only installed fonts are
# passed.
FONT_FALLBACKS = {
    'mainfontfallback': [
        'Noto Serif', 'Noto Naskh Arabic', 'Noto Serif Hebrew',
        'Noto Serif CJK SC',
    ],
    'sansfontfallback': [
        'Noto Sans', 'Noto Sans Arabic', 'Noto Sans Hebrew',
        'Noto Sans CJK SC',
    ],
    'monofontfallback': [
        'Noto Sans Mono', 'Noto Sans Arabic', 'Noto Sans Hebrew',
        'Noto Sans Mono CJK SC',
    ],
}

# HarfBuzz shapes the glyphs of a fallback font as the default script unless
# the script is given; Arabic letters would not be joined.
FONT_SCRIPTS = {
    'Noto Naskh Arabic': 'arab',
    'Noto Sans Arabic':  'arab',
    'Noto Serif Hebrew': 'hebr',
    'Noto Sans Hebrew':  'hebr',
}

INSTALL_HINT = ('Hint: see "Pandoc documents" in the user manual of rbbuild '
                'for the packages to install.')


# luaotfload-tool ends with 0 even if a font is not found.
@functools.cache
def font_installed(name: str) -> bool:
    tool = shutil.which('luaotfload-tool')
    if not tool:
        return False
    proc = subprocess.run([tool, f'--find={name}'], capture_output=True,
                          text=True)
    return f'"{name}" found!' in proc.stdout + proc.stderr


def font_fallback_args() -> list[str]:
    args = []
    for variable, fonts in FONT_FALLBACKS.items():
        for font in fonts:
            if font_installed(font):
                features = 'mode=harf'
                if font in FONT_SCRIPTS:
                    features += f';script={FONT_SCRIPTS[font]}'
                args.extend(['-V', f'{variable}={font}:{features}'])
    return args


def latex_escape(text: str) -> str:
    return re.sub(r'([\\#$%&_{}~^])', lambda m: {
        '\\': r'\textbackslash{}', '~': r'\textasciitilde{}',
        '^': r'\textasciicircum{}',
    }.get(m.group(1), '\\' + m.group(1)), text)


# LaTeX header with a page footer that names the document and its version,
# so that reviewers can tell which version of a document they read.
def version_footer(docname: str, version: str) -> str:
    text = latex_escape(f'{docname} {version}')
    return (
        '\\usepackage{fancyhdr}\n'
        '\\fancypagestyle{plain}{\\fancyhf{}'
        '\\renewcommand{\\headrulewidth}{0pt}'
        f'\\fancyfoot[L]{{\\small {text}}}'
        '\\fancyfoot[R]{\\small\\thepage}}\n'
        '\\pagestyle{plain}\n'
    )


def metadata_args(config: dict) -> list[str]:
    metadata = dict(config.get('metadata', {}))
    if 'lang' in config:
        metadata['lang'] = config['lang']
    args = []
    for key, value in metadata.items():
        args.extend(['-M', f'{key}={value}'])
    return args



# Resolved dependencies of a repository: all packages by id, and the ids of
# the entries of the repository
@dataclass
class Dependencies:
    packages: Dict[str, Package] = field(default_factory=dict)
    top_level: List[str] = field(default_factory=list)


# PlantUML identifier of a package, e.g., zlib_1_3_1_0 for zlib-1.3.1.0
def _node_id(name: str) -> str:
    return re.sub(r'\W', '_', name)

class Pandoc:
    def __init__(
        self,
        pandoc_config: dict,
        project_config: dict,
        paths: Paths,
        trace_config: dict,
    ):
        self.paths = paths
        self.source_path = Path(paths.source).resolve()
        self.documentation_path = Path(paths.documentation).resolve()
        self.pandoc_config = pandoc_config if pandoc_config else {}
        self.trace_config = trace_config if trace_config else {}


    # PlantUML diagram of the package and the dependencies of the edges
    def _write_diagram(self, path: Path, title: str, mypkg: Package, edges: list) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        nodes = {str(mypkg): mypkg}
        for parent, child in edges:
            nodes[str(parent)] = parent
            nodes[str(child)] = child
        lines = [f'# {title}', '```plantuml']
        for name, pkg in nodes.items():
            lines.append(f'package "{pkg.name}" as {_node_id(name)} << {pkg.version} >> {{\n}}')
        for parent, child in edges:
            lines.append(f'{_node_id(str(parent))} ..> {_node_id(str(child))}')
        lines.append('```')
        path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
        return path


    # The resolved dependencies, with the dependencies of each package
    def generate_from_deps(self, mypkg: Package, dependencies: Dependencies) -> Path:
        resolved = {pkg.name: pkg for pkg in dependencies.packages.values()}
        edges = [(mypkg, dependencies.packages[pkgid]) for pkgid in dependencies.top_level]
        for pkg in dependencies.packages.values():
            for child in pkg.dependencies.values():
                if child.name in resolved:
                    edges.append((pkg, resolved[child.name]))
        return self._write_diagram(self.documentation_path / 'deps_diagram.md',
                                   'Dependencies', mypkg, edges)


    # The direct dependencies of the package, as listed in its manifest
    def generate_from_manifest(self, mypkg: Package, dependencies: Dependencies) -> Path:
        edges = [(mypkg, dependencies.packages[pkgid]) for pkgid in dependencies.top_level]
        return self._write_diagram(self.documentation_path / 'manifest_diagram.md',
                                   'Manifest', mypkg, edges)


    def options(self, config: dict) -> list[str]:
        return [
            '--defaults', str(data_path() / 'pandoc' / 'defaults.yaml'),
            '--pdf-engine', PDF_ENGINE,
            *font_fallback_args(),
            *metadata_args(config),
        ]


    def version_options(self, docname: str, mypkg: Package) -> list[str]:
        if mypkg is None:
            return []
        header = self.documentation_path / f'{docname}-version.tex'
        header.write_text(version_footer(docname, str(mypkg.version)),
                          encoding='utf-8')
        return ['--include-in-header', str(header)]


    # dependencies returns the resolved dependencies of the repository
    def build_documentation(self, dependencies: Callable[[], Dependencies],
                            mypkg: Package) -> Iterator[Path]:
        if self.pandoc_config and not shutil.which(PDF_ENGINE):
            raise FileNotFoundError(
                f'PDF engine {PDF_ENGINE} of pandoc not found!\n{INSTALL_HINT}')

        self.documentation_path.mkdir(parents=True, exist_ok=True)

        for docname, config in self.pandoc_config.items():
            outfile = self.documentation_path / f'{docname}.pdf'

            argv = [
                'pandoc',
                '-o', str(outfile),
                '--filter', 'pandoc-plantuml',
                '--resource-path', f'.{os.pathsep}{self.source_path}',
                *self.options(config),
                *self.version_options(docname, mypkg),
            ]

            md_files = []
            for md in config['files']:
                if md == '$GENERATED_DEPS_DIAGRAM':
                    md_files.append(str(self.generate_from_deps(mypkg, dependencies())))
                elif md == '$GENERATED_TRACE_REPORT':
                    # Findings are listed in the report; rbbuild -T fails on them
                    version = str(mypkg.version) if mypkg else ''
                    trace.write_reports(self.trace_config, self.paths, version)
                    md_files.append(str(self.paths.build / trace.REPORT_DIR / 'trace.md'))
                elif md == '$GENERATED_MANIFEST_DIAGRAM':
                    md_files.append(str(self.generate_from_manifest(mypkg, dependencies())))
                else:
                    for p in sorted(self.source_path.glob(md)):
                        md_files.append(str(p))

            if not md_files:
                raise FileNotFoundError(f'No files match the specified pattern {config["files"]}!\nHint: check the pandoc configuration in pyproject.toml or rbbuild.toml.')

            argv.extend(md_files)

            # pandoc-plantuml writes its images to plantuml-images in the
            # working folder, which is the build folder of the documents
            proc = subprocess.run(argv, cwd=self.documentation_path)
            if proc.returncode != 0:
                raise RuntimeError(f'Command failed: {" ".join(argv)}:\n{proc.stderr}')

            yield outfile
