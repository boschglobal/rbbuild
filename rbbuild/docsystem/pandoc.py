# SPDX-FileCopyrightText: 2026 Robert Bosch GmbH
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import functools
import re
import shutil
import subprocess

from pathlib import Path
from typing import Iterator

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


class Pandoc:
    def __init__(
        self,
        pandoc_config: dict,
        project_config: dict,
        paths: Paths,
        trace_config: dict,
    ):
        self.paths = paths
        self.source_path = paths.source
        self.documentation_path = paths.documentation
        self.pandoc_config = pandoc_config if pandoc_config else {}
        self.trace_config = trace_config if trace_config else {}


    def generate_from_deps(self, deps_map: dict) -> Path:
        deps_md = self.documentation_path / 'deps_diagram.md'

        if 'rbbuild' not in deps_map:
            return None

        if not deps_md.parent.exists():
            deps_md.parent.mkdir(parents=True)

        with open(deps_md, 'w') as fd:
            fd.write( '# Dependencies Package Diagram\n'
                      '```plantuml\n')
            for name, pkg in deps_map['rbbuild'].items():
                fd.write(f'package "{repr(pkg)}" << {pkg.version} >> #lightblue ' + '{\n}\n')
                for dname, dpkg in pkg.dependencies.items():
                    fd.write(f'"{dname}" ..> "{repr(pkg)}" : "<color:green> dynamic"\n')

            fd.write('```\n')

        return deps_md


    def generate_from_manifest(self, mypkg: Package):
        if not mypkg.dependencies:
            return None
        manifest_md = self.documentation_path / 'manifest_diagram.md'
        if not manifest_md.parent.exists():
            manifest_md.parent.mkdir(parents=True)

        with open(manifest_md, 'w') as fd:
            fd.write( '# Manifest Package Diagram\n'
                      '```plantuml\n')
            for child, pkg in mypkg.dependencies.items():
                fd.write(f'package "{repr(pkg)}" << {pkg.version} >> #lightblue ' + '{\n}\n')
                fd.write(f'"{repr(mypkg)}" ..> "{repr(pkg)}" : "<color:green> dynamic"\n')

            fd.write('```\n')

        return manifest_md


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


    def build_documentation(self, deps_map: dict, mypkg: Package) -> Iterator[Path]:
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
                *self.options(config),
                *self.version_options(docname, mypkg),
            ]

            md_files = []
            for md in config['files']:
                if md == '$GENERATED_DEPS_DIAGRAM':
                    deps_md = self.generate_from_deps(deps_map)
                    if deps_md and deps_md.exists():
                        md_files.append(str(deps_md))
                elif md == '$GENERATED_TRACE_REPORT':
                    # Findings are listed in the report; rbbuild -T fails on them
                    version = str(mypkg.version) if mypkg else ''
                    trace.write_reports(self.trace_config, self.paths, version)
                    md_files.append(str(self.paths.build / trace.REPORT_DIR / 'trace.md'))
                elif md == '$GENERATED_MANIFEST_DIAGRAM':
                    manifest_md = self.generate_from_manifest(mypkg)
                    if manifest_md and manifest_md.exists():
                        md_files.append(str(manifest_md))
                else:
                    for p in sorted(self.source_path.glob(md)):
                        md_files.append(str(p))

            if not md_files:
                raise FileNotFoundError(f'No files match the specified pattern {config["files"]}!\nHint: check the pandoc configuration in pyproject.toml or rbbuild.toml.')

            argv.extend(md_files)

            proc = subprocess.run(argv)
            if proc.returncode != 0:
                raise RuntimeError(f'Command failed: {" ".join(argv)}:\n{proc.stderr}')

            yield outfile
