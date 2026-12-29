# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Traceability of documents and tests (#25). The rules are described in
# documentation/user-manual/traceability.md.

import json
import re

from fnmatch import fnmatch

from dataclasses import dataclass, field
from pathlib import Path

from rbbuild.core.paths import Paths
from rbbuild.librbb.term import term


# Folder of the reports, relative to obj/<tcid>
REPORT_DIR = Path('Testing', 'trace')

DIR_RE    = re.compile(r'(\d{2})-[a-z-]+')
FILE_RE   = re.compile(r'(\d{4})-[a-z-]+\.md')
STRING_RE = re.compile(r'''['"]([^'"]*)['"]''')
FENCE_RE  = re.compile(r'^\s*(```|~~~)')

# Target of a Markdown link after its text, e.g., (../file.md#anchor)
LINK_RE   = re.compile(r'\(([^)\s#]*)(#[^)\s]*)?\)')

# External links of items, e.g., [#25](https://...) or <https://...>
URL_RE    = re.compile(r'\]\((https?://[^)\s]+)\)|<(https?://[^>\s]+)>')

# References of tests without pytest marker, e.g., "# trace: SPEC-2001" in
# CMake or "// trace: SPEC-2001, SPEC-2002" in C++
COMMENT_RE = re.compile(r'(?:#|//)\s*trace:([^\n]*)')
COMMENT_ID_RE = re.compile(r'[A-Z][A-Z0-9]*-[\w-]+')
TEST_FILES = ['*.py', 'CMakeLists.txt', '*.cmake', '*.c', '*.cc', '*.cpp',
              '*.cxx', '*.h', '*.hh', '*.hpp']

# Lines that end the text of the current item
ITEM_END_RE = re.compile(r'^\s*($|#|[*+-]\s|\d+\.\s)')

# Status of an item after its identifier, e.g., [REQ-0101] (planned). Items
# without status are mandatory.
STATUS_RE = re.compile(r'\s*\(([a-z]+)\)')
STATUSES  = ('experimental', 'planned')


# Document names are keys of the configuration, which rbbuild stores with
# underscores; they are shown as written in configuration files, with dashes.
def _normalize(name: str) -> str:
    return re.sub(r'[_.]+', '-', name).lower()


# Sorts identifiers by group and item number: SPEC-2099 before SPEC-20100
def _id_key(item_id: str) -> tuple[str, str, int]:
    prefix, number = item_id.split('-')
    return prefix, number[:2], int(number[2:])


@dataclass
class Document:
    name: str
    path: Path
    prefix: str
    refines: list[str] = field(default_factory=list)
    tested: bool = False
    complete: bool = False
    retired: set[str] = field(default_factory=set)


@dataclass
class Item:
    id: str
    document: Document
    path: Path
    line: int
    status: str = ''
    refs: set[str] = field(default_factory=set)
    links: list[str] = field(default_factory=list)


@dataclass
class TraceResult:
    documents: list[Document]
    items: dict[str, Item] = field(default_factory=dict)
    # Item ID -> test locations (path:line)
    tests: dict[str, list[str]] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)


    # Items of documents that refine the document of item_id and reference it
    def refined_by(self, item_id: str) -> list[str]:
        doc = self.items[item_id].document
        return sorted((
            i.id for i in self.items.values()
            if item_id in i.refs and doc.name in i.document.refines), key=_id_key)


    def is_refined(self, doc: Document) -> bool:
        return any(doc.name in d.refines for d in self.documents)


    def items_of(self, doc: Document) -> list[Item]:
        return sorted((i for i in self.items.values() if i.document is doc),
                      key=lambda i: _id_key(i.id))


    # The coverage counts mandatory items only
    def coverage(self) -> list[str]:
        lines = []
        for doc in self.documents:
            items = [i for i in self.items_of(doc) if not i.status]
            if self.is_refined(doc):
                refined = sum(1 for i in items if self.refined_by(i.id))
                lines.append(f'{doc.name} refined: {refined}/{len(items)}')
            if doc.tested:
                tested = sum(1 for i in items if i.id in self.tests)
                lines.append(f'{doc.name} referenced by tests: {tested}/{len(items)}')
            counts = [f'{n} {status}' for status in STATUSES
                      if (n := sum(1 for i in self.items_of(doc) if i.status == status))]
            if counts:
                lines.append(f'{doc.name}: {", ".join(counts)}')
        return lines


def load_documents(trace_config: dict, root: Path) -> list[Document]:
    documents = []
    for name, cfg in (trace_config.get('documents') or {}).items():
        for key in ('path', 'prefix'):
            if not cfg.get(key):
                raise ValueError(f'[trace.documents.{name}]: {key} is missing')
        if not re.fullmatch(r'[A-Z][A-Z0-9]*', cfg['prefix']):
            raise ValueError(f'[trace.documents.{name}]: prefix must consist '
                             'of upper-case letters and digits')
        documents.append(Document(
            name    = _normalize(name),
            path    = root / cfg['path'],
            prefix  = cfg['prefix'],
            refines = [_normalize(r) for r in cfg.get('refines', [])],
            tested  = bool(cfg.get('tested', False)),
            complete = bool(cfg.get('complete', False)),
            retired = set(cfg.get('retired', [])),
        ))

    names = {d.name for d in documents}
    prefixes = [d.prefix for d in documents]
    for doc in documents:
        if prefixes.count(doc.prefix) > 1:
            raise ValueError(f'[trace.documents]: prefix {doc.prefix} is used '
                             'by more than one document')
        for ref in doc.refines:
            if ref not in names or ref == doc.name:
                raise ValueError(f'[trace.documents.{doc.name}]: refines '
                                 f'unknown document {ref}')
    return documents


class _Checker:
    def __init__(self, trace_config: dict, root: Path):
        self.root = root
        self.marker = trace_config.get('marker', 'trace')
        self.test_dirs = [root / t for t in trace_config.get('tests', ['test'])]
        self.test_files = trace_config.get('test_files', TEST_FILES)
        self.result = TraceResult(load_documents(trace_config, root))
        self.by_prefix = {d.prefix: d for d in self.result.documents}

        prefixes = '|'.join(re.escape(p) for p in self.by_prefix)
        # PREFIX-GGII+: two digits for the group, at least two for the item,
        # without further leading zeros, so that each item has one spelling
        self.id_re     = re.compile(
            rf'\b({prefixes})-(\d{{2}})(\d{{2}}|[1-9]\d{{2,}})\b(?!-\d)')
        self.any_id_re = re.compile(rf'\b({prefixes})-[\d-]*\d')
        self.marker_re = re.compile(
            rf'\bmark\.{re.escape(self.marker)}\(([^)]*)\)')
        # Links to items: (path, line, item ID, target file)
        self.links: list[tuple[Path, int, str, Path]] = []


    def error(self, path: Path, line: int, text: str):
        where = path.relative_to(self.root)
        self.result.errors.append(f'{where}:{line}: {text}' if line else f'{where}: {text}')


    def retired_doc(self, item_id: str) -> Document | None:
        prefix = item_id.split('-', 1)[0]
        doc = self.by_prefix.get(prefix)
        return doc if doc and item_id in doc.retired else None


    def check_names(self, doc: Document):
        for path in sorted(doc.path.rglob('*')):
            rel = path.relative_to(doc.path)
            if path.is_dir():
                if len(rel.parts) > 1:
                    self.error(path, 0, 'more than one subfolder level')
                elif not DIR_RE.fullmatch(path.name):
                    self.error(path, 0, 'folder name must match NN-category')
                continue
            if path.suffix != '.md':
                continue
            match = FILE_RE.fullmatch(path.name)
            if not match:
                self.error(path, 0, 'file name must match NNNN-description.md')
            elif len(rel.parts) == 2 and not match.group(1).startswith(rel.parts[0][:2]):
                self.error(path, 0, 'file number must start with the folder number')


    def parse_document(self, doc: Document, path: Path):
        file_match = FILE_RE.fullmatch(path.name)
        current = None
        in_fence = False
        for lineno, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            if FENCE_RE.match(line):
                in_fence = not in_fence
                current = None
                continue
            if in_fence:
                continue
            if ITEM_END_RE.match(line):
                current = None
            for match in self.any_id_re.finditer(line):
                if not self.id_re.fullmatch(match.group(0)):
                    self.error(path, lineno, f'malformed identifier {match.group(0)}')
            for match in self.id_re.finditer(line):
                item_id = match.group(0)
                bracketed = (line[match.start() - 1:match.start()] == '['
                             and line[match.end():match.end() + 1] == ']')
                link = LINK_RE.match(line, match.end() + 1) if bracketed else None
                if link:
                    target = path.parent / link.group(1) if link.group(1) else path
                    self.links.append((path, lineno, item_id, target))
                if not bracketed or link:
                    if current:
                        current.refs.add(item_id)
                    continue
                current = self.define(doc, path, lineno, item_id, match, file_match)
            if current:
                for match in URL_RE.finditer(line):
                    url = match.group(1) or match.group(2)
                    if url not in current.links:
                        current.links.append(url)


    def define(self, doc, path, lineno, item_id, match, file_match) -> Item | None:
        if match.group(1) != doc.prefix:
            self.error(path, lineno, f'{item_id}: prefix must be {doc.prefix}')
        if file_match and match.group(2) != file_match.group(1)[:2]:
            self.error(path, lineno, f'{item_id}: must start with '
                       f'{file_match.group(1)[:2]} (file number)')
        if match.group(3) == '00':
            self.error(path, lineno, f'{item_id}: item numbers start with 01')
        if item_id in doc.retired:
            self.error(path, lineno, f'{item_id}: is retired')
        if item_id in self.result.items:
            first = self.result.items[item_id]
            self.error(path, lineno, f'{item_id}: already defined at '
                       f'{first.path.relative_to(self.root)}:{first.line}')
            return None
        item = Item(item_id, doc, path, lineno)
        status = STATUS_RE.match(match.string, match.end() + 1)
        if status:
            if status.group(1) in STATUSES:
                item.status = status.group(1)
            else:
                self.error(path, lineno, f'{item_id}: unknown status '
                           f'{status.group(1)} ({", ".join(STATUSES)})')
        self.result.items[item_id] = item
        return item


    def check_refs(self):
        for item in self.result.items.values():
            doc = item.document
            for ref in sorted(item.refs, key=_id_key):
                target = self.result.items.get(ref)
                if self.retired_doc(ref):
                    self.error(item.path, item.line, f'{item.id} references retired item {ref}')
                elif target is None:
                    self.error(item.path, item.line, f'{item.id} references unknown item {ref}')
                elif target.document is not doc and target.document.name not in doc.refines:
                    self.error(item.path, item.line, f'{item.id}: {doc.name} does not '
                               f'refine {target.document.name} ({ref})')


    # A link to an item must point to the file that defines it
    def check_links(self):
        for path, lineno, item_id, target in self.links:
            item = self.result.items.get(item_id)
            if item is None:
                if not self.retired_doc(item_id):
                    self.error(path, lineno, f'link to unknown item {item_id}')
            elif target.resolve() != item.path.resolve():
                self.error(path, lineno, f'link to {item_id} points to '
                           f'{_relative(target, self.root)}, but it is defined in '
                           f'{item.path.relative_to(self.root)}')


    def parse_tests(self):
        for test_dir in self.test_dirs:
            if not test_dir.is_dir():
                continue
            for path in sorted(test_dir.rglob('*')):
                if not path.is_file() or not any(fnmatch(path.name, p) for p in self.test_files):
                    continue
                text = path.read_text(encoding='utf-8', errors='replace')
                if path.suffix == '.py':
                    for marker in self.marker_re.finditer(text):
                        lineno = text.count('\n', 0, marker.start()) + 1
                        for item_id in STRING_RE.findall(marker.group(1)):
                            self.test_reference(path, lineno, item_id)
                for comment in COMMENT_RE.finditer(text):
                    lineno = text.count('\n', 0, comment.start()) + 1
                    for item_id in COMMENT_ID_RE.findall(comment.group(1)):
                        self.test_reference(path, lineno, item_id)


    def test_reference(self, path: Path, lineno: int, item_id: str):
        item = self.result.items.get(item_id)
        if self.retired_doc(item_id):
            self.error(path, lineno, f'test references retired item {item_id}')
        elif item is None:
            self.error(path, lineno, f'test references unknown item {item_id}')
        elif not item.document.tested:
            self.error(path, lineno, f'test references {item_id}, but '
                       f'{item.document.name} is not tested')
        elif item.status == 'planned':
            self.error(path, lineno, f'test references planned item {item_id}')
        else:
            where = f'{path.relative_to(self.root)}:{lineno}'
            self.result.tests.setdefault(item_id, []).append(where)


    def run(self) -> TraceResult:
        for doc in self.result.documents:
            for item_id in sorted(doc.retired):
                if not self.id_re.fullmatch(item_id) or not item_id.startswith(f'{doc.prefix}-'):
                    raise ValueError(f'[trace.documents.{doc.name}]: retired '
                                     f'identifier {item_id} is malformed')
            if not doc.path.is_dir():
                self.error(doc.path, 0, f'folder of document {doc.name} not found')
                continue
            self.check_names(doc)
            for path in sorted(doc.path.rglob('*.md')):
                self.parse_document(doc, path)
        self.check_refs()
        self.check_links()
        self.parse_tests()
        self.check_complete()
        return self.result


    # Mandatory items of complete documents must be refined and tested
    def check_complete(self):
        for doc in self.result.documents:
            if not doc.complete:
                continue
            for item in self.result.items_of(doc):
                if item.status:
                    continue
                if self.result.is_refined(doc) and not self.result.refined_by(item.id):
                    self.error(item.path, item.line, f'{item.id}: not refined')
                if doc.tested and item.id not in self.result.tests:
                    self.error(item.path, item.line, f'{item.id}: no test')


def _relative(path: Path, root: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path)


def check(trace_config: dict, root: Path) -> TraceResult:
    return _Checker(trace_config or {}, Path(root)).run()


def report_markdown(result: TraceResult, version: str) -> str:
    lines = ['# Trace report', '', f'Version: {version}', '',
             'Tests: the tests that reference an item. Whether they pass is '
             'checked by `rbbuild -T`; a package is only published after '
             '`rbbuild -T` passed.', '']
    lines.extend(f'* {line}' for line in result.coverage())
    for doc in result.documents:
        columns = ['Item']
        if result.is_refined(doc):
            columns.append('Refined by')
        if doc.tested:
            columns.append('Tests')
        links = any(item.links for item in result.items_of(doc))
        if links:
            columns.append('Links')
        lines.extend(['', f'## {doc.name}', '',
                      '| ' + ' | '.join(columns) + ' |',
                      '|' + '---|' * len(columns)])
        for item in result.items_of(doc):
            row = [f'{item.id} ({item.status})' if item.status else item.id]
            if result.is_refined(doc):
                row.append(', '.join(result.refined_by(item.id)) or '(not refined)')
            if doc.tested:
                row.append(', '.join(result.tests.get(item.id, [])) or '(no test)')
            if links:
                row.append(', '.join(f'<{url}>' for url in item.links))
            lines.append('| ' + ' | '.join(row) + ' |')
    if result.errors:
        lines.extend(['', '## Findings', ''])
        lines.extend(f'* {e}' for e in result.errors)
    return '\n'.join(lines) + '\n'


def report_json(result: TraceResult, version: str) -> str:
    data = {
        'version': version,
        'documents': {
            doc.name: {
                'prefix': doc.prefix,
                'refines': doc.refines,
                'tested': doc.tested,
                'complete': doc.complete,
                'items': {
                    item.id: {
                        'location': f'{item.path.relative_to(doc.path.parent)}:{item.line}',
                        'status': item.status or 'mandatory',
                        'references': sorted(item.refs, key=_id_key),
                        'refined_by': result.refined_by(item.id),
                        'tests': result.tests.get(item.id, []),
                        'links': item.links,
                    }
                    for item in result.items_of(doc)
                },
            }
            for doc in result.documents
        },
        'errors': result.errors,
    }
    return json.dumps(data, indent=2) + '\n'


# Checks and writes the reports to obj/<tcid>/Testing/trace. Used by
# rbbuild -T and rbbuild -D, in either order, so that the reports always
# match the sources.
def write_reports(trace_config: dict, paths: Paths, version: str) -> TraceResult:
    if not (trace_config or {}).get('documents'):
        raise RuntimeError('trace needs [trace.documents.<name>] in the configuration')
    result = check(trace_config, paths.source)
    outdir = paths.build / REPORT_DIR
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / 'trace.md').write_text(report_markdown(result, version), encoding='utf-8')
    (outdir / 'trace.json').write_text(report_json(result, version), encoding='utf-8')
    return result


class Trace:
    def __init__(self, trace_config: dict, paths: Paths, metadata):
        self.trace_config = trace_config or {}
        self.paths = paths
        self.metadata = metadata


    def run_tests(self) -> bool:
        result = write_reports(self.trace_config, self.paths, str(self.metadata.version))
        outdir = self.paths.build / REPORT_DIR

        for line in result.coverage():
            term.info(f'[{term.bright_white("trace")}]', line)
        term.info(f'[{term.bright_white("trace")}]', f'report: {term.cyan(str(outdir / "trace.md"))}')

        if result.errors:
            for error in result.errors:
                term.error(error)
            raise RuntimeError(f'trace: {len(result.errors)} finding(s)')
        return True
