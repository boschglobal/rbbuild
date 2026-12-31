# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Traceability of documents and tests (#25), also across repositories (#35).
# The rules are described in documentation/user-manual/traceability.md.

import hashlib
import json
import re

from fnmatch import fnmatch

from dataclasses import dataclass, field
from pathlib import Path

from rbbuild.buildsystem.trace_tests import (
    CTEST_RESULTS, FAILED, PASSED, PYTEST_RESULTS, UNKNOWN, TestRun, marked_tests)
from rbbuild.core.paths import Paths
from rbbuild.librbb.term import term


# Folder of the reports, relative to obj/<tcid>
REPORT_DIR = Path('Testing', 'trace')

# Version of the format of trace.json. Increase it for a change that earlier
# versions of rbbuild would misread, and keep reading all earlier versions.
JSON_VERSION = 1

# Package component with trace.json
COMPONENT = 'trace'

DIR_RE    = re.compile(r'(\d{2})-[a-z-]+')
FILE_RE   = re.compile(r'(\d{4})-[a-z-]+\.md')
STRING_RE = re.compile(r'''['"]([^'"]*)['"]''')
FENCE_RE  = re.compile(r'^\s*(```|~~~)')

# Target of a Markdown link after its text, e.g., (../file.md#anchor)
LINK_RE   = re.compile(r'\(([^)\s#]*)(#[^)\s]*)?\)')

# Link text of any Markdown link
LINK_TEXT_RE = re.compile(r'\[([^\]]*)\]\([^)]*\)')

HEADING_RE = re.compile(r'^#\s+(.*?)\s*#*$')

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
def normalize(name: str) -> str:
    package, sep, document = name.rpartition(':')
    return package + sep + re.sub(r'[_.]+', '-', document).lower()


# Sorts identifiers by group and item number: SPEC-2099 before SPEC-20100
def id_key(item_id: str) -> tuple[str, str, int]:
    prefix, number = item_id.split('-')
    return prefix, number[:2], int(number[2:])


def is_identifier(text: str, prefix: str = '[A-Z][A-Z0-9]*') -> bool:
    return re.fullmatch(rf'{prefix}-\d{{2}}(\d{{2}}|[1-9]\d{{2,}})', text) is not None


def marker_regex(trace_config: dict) -> re.Pattern:
    marker = re.escape((trace_config or {}).get('marker', 'trace'))
    return re.compile(rf'\bmark\.{marker}\(([^)]*)\)')


# trace.json of another repository
@dataclass
class Package:
    name: str
    version: str
    # Item ID -> {package, checksum, tests} of the referenced package items
    external: dict[str, dict] = field(default_factory=dict)
    # Test location -> result
    results: dict[str, str] = field(default_factory=dict)


    def __str__(self) -> str:
        return f'{self.name}-{self.version}'


@dataclass
class Document:
    # <package>:<name> for a document of a package, which has no path
    name: str
    path: Path | None
    prefix: str
    refines: list[str] = field(default_factory=list)
    tested: bool = False
    complete: bool = False
    retired: set[str] = field(default_factory=set)
    package: Package | None = None


@dataclass
class Item:
    id: str
    document: Document
    path: Path | None
    line: int
    status: str = ''
    refs: set[str] = field(default_factory=set)
    links: list[str] = field(default_factory=list)
    heading: str = ''
    # Last line of the text in the file
    end: int = 0
    lines: list[str] = field(default_factory=list)
    # Location in the sources of the package
    location: str = ''
    # Tests in the repository of the package
    tests: list[str] = field(default_factory=list)


    @property
    def text(self) -> str:
        return LINK_TEXT_RE.sub(r'\1', ' '.join(' '.join(self.lines).split()))


    @property
    def checksum(self) -> str:
        return hashlib.sha256(self.text.encode('utf-8')).hexdigest()


# A test that references an item; package is empty for the own tests
@dataclass
class TestReference:
    package: str
    location: str
    result: str


    def __str__(self) -> str:
        return f'{self.package}:{self.location}' if self.package else self.location


@dataclass
class TraceResult:
    documents: list[Document]
    items: dict[str, Item] = field(default_factory=dict)
    # Item ID -> locations of the own tests (path:line)
    tests: dict[str, list[str]] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    root: Path | None = None
    packages: list[Package] = field(default_factory=list)
    # Location of the own tests -> result
    results: dict[str, str] = field(default_factory=dict)
    # Location of the own tests -> pytest node IDs; empty for trace comments
    nodes: dict[str, list[str]] = field(default_factory=dict)
    # Files of the own documents -> document and heading
    files: dict[Path, tuple[Document, str]] = field(default_factory=dict)
    # Files that are searched for test references
    test_files: list[Path] = field(default_factory=list)
    # Links to items: path, line, item ID, and target file
    links: list[tuple[Path, int, str, Path]] = field(default_factory=list)
    consolidate: bool = False
    accepted_gaps: dict[str, str] = field(default_factory=dict)


    def find(self, item_id: str) -> Item:
        if item_id in self.items:
            return self.items[item_id]
        if any(item_id in doc.retired for doc in self.documents):
            raise LookupError(f'{item_id} is retired')
        raise LookupError(f'{item_id} is unknown')


    # The documents that the coverage and the report consider
    def checked_documents(self) -> list[Document]:
        return [d for d in self.documents if self.consolidate or not d.package]


    # The tests of an item in this repository and in all packages
    def all_tests(self, item_id: str) -> list[TestReference]:
        tests = [TestReference('', t, self.results.get(t, UNKNOWN))
                 for t in self.tests.get(item_id, [])]
        item = self.items.get(item_id)
        for package in self.packages:
            locations = list(package.external.get(item_id, {}).get('tests', []))
            if item and item.document.package is package:
                locations += item.tests
            tests.extend(TestReference(package.name, t, package.results.get(t, UNKNOWN))
                         for t in locations)
        return tests


    def is_verified(self, item_id: str) -> bool:
        return any(t.result == PASSED for t in self.all_tests(item_id))


    # Items of documents that refine the document of item_id and reference it
    def refined_by(self, item_id: str) -> list[str]:
        doc = self.items[item_id].document
        return sorted((
            i.id for i in self.items.values()
            if item_id in i.refs and doc.name in i.document.refines), key=id_key)


    def is_refined(self, doc: Document) -> bool:
        return any(doc.name in d.refines for d in self.documents)


    def items_of(self, doc: Document) -> list[Item]:
        return sorted((i for i in self.items.values() if i.document is doc),
                      key=lambda i: id_key(i.id))


    # The coverage counts mandatory items only
    def coverage(self) -> list[str]:
        lines = []
        for doc in self.checked_documents():
            items = [i for i in self.items_of(doc) if not i.status]
            if self.is_refined(doc):
                refined = sum(1 for i in items if self.refined_by(i.id))
                lines.append(f'{doc.name} refined: {refined}/{len(items)}')
            if doc.tested:
                tested = sum(1 for i in items if self.all_tests(i.id))
                lines.append(f'{doc.name} referenced by tests: {tested}/{len(items)}')
                if self.consolidate:
                    passed = sum(1 for i in items if self.is_verified(i.id))
                    lines.append(f'{doc.name} verified by passed tests: {passed}/{len(items)}')
            counts = [f'{n} {status}' for status in STATUSES
                      if (n := sum(1 for i in self.items_of(doc) if i.status == status))]
            if counts:
                lines.append(f'{doc.name}: {", ".join(counts)}')
        return lines


# Reads trace.json of a package
def load_package(name: str, version: str, path: Path) -> tuple[Package, list[Document], list[Item]]:
    data = json.loads(path.read_text(encoding='utf-8'))
    json_version = data.get('json_version')
    if not isinstance(json_version, int) or not 1 <= json_version <= JSON_VERSION:
        raise RuntimeError(f'{name}-{version}: json_version {json_version} of trace.json '
                           f'is not supported (expected: 1 to {JSON_VERSION})')

    def qualified(document: str) -> str:
        return normalize(document if ':' in document else f'{name}:{document}')

    package = Package(name, version, data.get('external', {}), data.get('results', {}))
    documents = []
    items = []
    for doc_name, doc in data['documents'].items():
        document = Document(
            name     = qualified(doc_name),
            path     = None,
            prefix   = doc['prefix'],
            refines  = [qualified(r) for r in doc['refines']],
            tested   = doc['tested'],
            complete = doc['complete'],
            retired  = set(doc['retired']),
            package  = package,
        )
        documents.append(document)
        for item_id, item in doc['items'].items():
            items.append(PackageItem(
                id       = item_id,
                document = document,
                path     = None,
                line     = 0,
                status   = '' if item['status'] == 'mandatory' else item['status'],
                refs     = set(item['references']),
                links    = item['links'],
                heading  = item['heading'],
                lines    = [item['text']],
                location = item['location'],
                tests    = item['tests'],
                package_checksum = item['checksum'],
            ))
    return package, documents, items


# The checksum is taken from the package, as its rules may change
@dataclass
class PackageItem(Item):
    package_checksum: str = ''


    @property
    def checksum(self) -> str:
        return self.package_checksum


# Reads the trace data of the installed packages
def load_installed_packages(names: list[str], paths: Paths) -> list[tuple]:
    index_file = paths.staging_root / 'staging-indexdb.json'
    index = json.loads(index_file.read_text(encoding='utf-8')) if index_file.is_file() else {}
    packages = []
    for name in names:
        if re.search(r'[\s<>=~]', name):
            raise ValueError(f"[trace]: '{name}': packages takes only package names. "
                             'Versions and components belong to the dependencies')
        # Key: [<installdir>/]<pkg>[@<toolchain>]
        for key, entry in index.items():
            installdir, _, package_id = key.rpartition('/')
            entry = entry['package']
            if package_id.split('@')[0] != name:
                continue
            path = next((path for c in entry['components'] if c['name'] == COMPONENT
                         and (path := paths.staging / installdir.lstrip('/') / c['filename']).is_file()),
                        None)
            if path:
                packages.append(load_package(name, entry['version_string'], path))
                break
        else:
            raise LookupError(f'[trace]: component {COMPONENT} of package {name} is not '
                              'installed. Add it to the dependencies and run rbbuild -FI')
    return packages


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
            name    = normalize(name),
            path    = root / cfg['path'],
            prefix  = cfg['prefix'],
            refines = [normalize(r) for r in cfg.get('refines', [])],
            tested  = bool(cfg.get('tested', False)),
            complete = bool(cfg.get('complete', False)),
            retired = set(cfg.get('retired', [])),
        ))

    return documents


def _check_documents(documents: list[Document]):
    names = {d.name for d in documents}
    prefixes = [d.prefix for d in documents]
    for doc in documents:
        if prefixes.count(doc.prefix) > 1:
            raise ValueError(f'[trace.documents]: prefix {doc.prefix} is used '
                             'by more than one document')
        # The packages that a package refines may be unused here
        for ref in doc.refines if not doc.package else []:
            if ref not in names or ref == doc.name:
                raise ValueError(f'[trace.documents.{doc.name}]: refines '
                                 f'unknown document {ref}')


class _Checker:
    def __init__(self, trace_config: dict, root: Path, build: Path | None, packages: list[tuple]):
        self.root = root
        self.build = build
        self.marker = trace_config.get('marker', 'trace')
        self.test_dirs = [root / t for t in trace_config.get('tests', ['test'])]
        self.test_files = trace_config.get('test_files', TEST_FILES)
        documents = [d for _, docs, _ in packages for d in docs]
        documents += load_documents(trace_config, root)
        _check_documents(documents)
        self.result = TraceResult(
            documents,
            root        = root,
            packages    = [package for package, *_ in packages],
            consolidate = bool(trace_config.get('consolidate', False)),
            # The keys of the configuration are stored as, e.g., req_0001
            accepted_gaps = {key.replace('_', '-').upper(): str(reason) for key, reason
                             in (trace_config.get('accepted_gaps') or {}).items()},
        )
        for _, _, items in packages:
            self.result.items.update({item.id: item for item in items})
        self.by_prefix = {d.prefix: d for d in self.result.documents}

        # Without documents, no identifier matches
        prefixes = '|'.join(re.escape(p) for p in self.by_prefix) or '(?!)'
        # PREFIX-GGII+: two digits for the group, at least two for the item,
        # without further leading zeros, so that each item has one spelling
        self.id_re     = re.compile(
            rf'\b({prefixes})-(\d{{2}})(\d{{2}}|[1-9]\d{{2,}})\b(?!-\d)')
        self.any_id_re = re.compile(rf'\b({prefixes})-[\d-]*\d')
        self.marker_re = marker_regex(trace_config)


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
        heading = ''
        in_fence = False
        self.result.files[path] = (doc, heading)
        for lineno, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            if FENCE_RE.match(line):
                in_fence = not in_fence
                current = None
                continue
            if in_fence:
                continue
            if not heading and (heading_match := HEADING_RE.match(line)):
                heading = LINK_TEXT_RE.sub(r'\1', heading_match.group(1))
                self.result.files[path] = (doc, heading)
            if ITEM_END_RE.match(line):
                current = None
            if current:
                current.lines.append(line)
                current.end = lineno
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
                    self.result.links.append((path, lineno, item_id, target))
                if not bracketed or link:
                    if current:
                        current.refs.add(item_id)
                    continue
                current = self.define(doc, path, lineno, item_id, match, file_match)
                if current:
                    current.heading = heading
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
                       f'{location(first, self.root)}')
            return None
        item = Item(item_id, doc, path, lineno, end=lineno)
        status = STATUS_RE.match(match.string, match.end() + 1)
        text_start = match.end() + 1
        if status:
            if status.group(1) in STATUSES:
                item.status = status.group(1)
                text_start = status.end()
            else:
                self.error(path, lineno, f'{item_id}: unknown status '
                           f'{status.group(1)} ({", ".join(STATUSES)})')
        item.lines.append(match.string[text_start:])
        self.result.items[item_id] = item
        return item


    def item_error(self, item: Item, text: str):
        self.result.errors.append(f'{location(item, self.root)}: {text}')


    # The references of packages are checked in their repositories, and again
    # for a release, which may use other versions
    def check_refs(self):
        for item in self.result.items.values():
            doc = item.document
            if doc.package and not self.result.consolidate:
                continue
            for ref in sorted(item.refs, key=id_key):
                target = self.result.items.get(ref)
                if self.retired_doc(ref):
                    self.item_error(item, f'{item.id} references retired item {ref}')
                elif target is None:
                    self.item_error(item, f'{item.id} references unknown item {ref}')
                elif target.document is not doc and target.document.name not in doc.refines:
                    self.item_error(item, f'{item.id}: {doc.name} does not '
                                    f'refine {target.document.name} ({ref})')


    # A link to an item must point to the file that defines it
    def check_links(self):
        for path, lineno, item_id, target in self.result.links:
            item = self.result.items.get(item_id)
            if item is None:
                if not self.retired_doc(item_id):
                    self.error(path, lineno, f'link to unknown item {item_id}')
            elif item.document.package:
                self.error(path, lineno, f'link to {item_id}: items of packages are '
                           'referenced without link')
            elif target.resolve() != item.path.resolve():
                self.error(path, lineno, f'link to {item_id} points to '
                           f'{_relative(target, self.root)}, but it is defined in '
                           f'{item.path.relative_to(self.root)}')


    def parse_tests(self):
        pytest_run = TestRun(self.build / PYTEST_RESULTS) if self.build else None
        ctest_run = TestRun(self.build / CTEST_RESULTS) if self.build else None

        for test_dir in self.test_dirs:
            if not test_dir.is_dir():
                continue
            for path in sorted(test_dir.rglob('*')):
                if not path.is_file() or not any(fnmatch(path.name, p) for p in self.test_files):
                    continue
                self.result.test_files.append(path)
                text = path.read_text(encoding='utf-8', errors='replace')
                if path.suffix == '.py':
                    markers = list(self.marker_re.finditer(text))
                    tests = marked_tests(text, self.marker) if markers else {}
                    for marker in markers:
                        lineno = text.count('\n', 0, marker.start()) + 1
                        # A file that cannot be parsed fails if it is run
                        names = [''] if tests is None else tests.get(lineno, [])
                        result = (pytest_run.of_tests(path, self.root, names)
                                  if pytest_run and names else UNKNOWN)
                        for item_id in STRING_RE.findall(marker.group(1)):
                            self.test_reference(path, lineno, item_id, result, names)
                run = pytest_run if path.suffix == '.py' else ctest_run
                for comment in COMMENT_RE.finditer(text):
                    lineno = text.count('\n', 0, comment.start()) + 1
                    result = run.of_run(path) if run else UNKNOWN
                    for item_id in COMMENT_ID_RE.findall(comment.group(1)):
                        self.test_reference(path, lineno, item_id, result, [])


    def test_reference(self, path: Path, lineno: int, item_id: str, result: str,
                       names: list[str]):
        item = self.result.items.get(item_id)
        if self.retired_doc(item_id):
            self.error(path, lineno, f'test references retired item {item_id}')
        elif item is None:
            self.error(path, lineno, f'test references unknown item {item_id}')
        elif not item.document.tested and not item.document.package:
            self.error(path, lineno, f'test references {item_id}, but '
                       f'{item.document.name} is not tested')
        elif item.status == 'planned':
            self.error(path, lineno, f'test references planned item {item_id}')
        else:
            where = f'{path.relative_to(self.root)}:{lineno}'
            self.result.tests.setdefault(item_id, []).append(where)
            self.result.results[where] = result
            file = path.relative_to(self.root).as_posix()
            self.result.nodes[where] = [f'{file}::{name}' if name else file
                                        for name in names]


    def run(self) -> TraceResult:
        for doc in self.result.documents:
            if doc.package:
                continue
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
        if self.result.consolidate:
            self.check_checksums()
            self.check_release()
        else:
            self.check_complete()
        return self.result


    # Mandatory items of complete documents must be refined and tested
    def check_complete(self):
        for doc in self.result.documents:
            if not doc.complete or doc.package:
                continue
            for item in self.result.items_of(doc):
                if item.status:
                    continue
                if self.result.is_refined(doc) and not self.result.refined_by(item.id):
                    self.error(item.path, item.line, f'{item.id}: not refined')
                if doc.tested and item.id not in self.result.tests:
                    self.error(item.path, item.line, f'{item.id}: no test')


    # The text of an item may have changed after a package was checked with it
    def check_checksums(self):
        for package in self.result.packages:
            for ref, external in sorted(package.external.items()):
                target = self.result.items.get(ref)
                items = [i for i in self.result.items.values()
                         if i.document.package is package and ref in i.refs]
                sources = [f'{location(i, self.root)}: {i.id}' for i in items]
                sources += [f'{package}:{test}: test' for test in external['tests']]
                if target is None:
                    # References of items are reported by check_refs()
                    status = 'retired' if self.retired_doc(ref) else 'unknown'
                    self.result.errors.extend(f'{source} references {status} item {ref}'
                                              for source in sources[len(items):])
                elif target.checksum != external['checksum']:
                    self.result.errors.extend(
                        f'{source} references {ref}, whose text has changed since '
                        f'{package} was checked' for source in sources)


    # Every mandatory item must be refined or verified by a passed test
    def check_release(self):
        gaps = set()
        for doc in self.result.documents:
            for item in self.result.items_of(doc):
                failed = [t for t in self.result.all_tests(item.id) if t.result == FAILED]
                for test in failed:
                    self.item_error(item, f'{item.id}: test failed: {test}')
                if item.status or self.result.is_verified(item.id):
                    continue
                if doc.tested:
                    text = f'{item.id}: no passed test'
                elif not self.result.refined_by(item.id):
                    text = f'{item.id}: neither refined nor verified by a passed test'
                else:
                    continue
                gaps.add(item.id)
                if not failed and item.id not in self.result.accepted_gaps:
                    self.item_error(item, text)

        for item_id in self.result.accepted_gaps:
            if item_id not in self.result.items:
                self.result.errors.append(f'accepted-gaps: unknown item {item_id}')
            elif item_id not in gaps:
                self.result.errors.append(f'accepted-gaps: {item_id} has no gap, remove the entry')


# Location of an item: path:line, for an item of a package after its name
def location(item: Item, root: Path) -> str:
    if item.document.package:
        return f'{item.document.package}:{item.location}'
    return f'{item.path.relative_to(root)}:{item.line}'


def _relative(path: Path, root: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path)


# Without a build folder, the results of the tests are unknown
def check(trace_config: dict, root: Path, build: Path | None = None,
          packages: list[tuple] = ()) -> TraceResult:
    return _Checker(trace_config or {}, Path(root), build, list(packages)).run()


# Checks a project with its test results and its installed packages
def check_project(trace_config: dict, paths: Paths) -> TraceResult:
    if not (trace_config or {}).get('documents') and not (trace_config or {}).get('packages'):
        raise RuntimeError('trace needs [trace.documents.<name>] in the configuration')
    names = trace_config.get('packages') or []
    packages = load_installed_packages(names, paths) if names else []
    return check(trace_config, paths.source, paths.build, packages)


def report_markdown(result: TraceResult, version: str) -> str:
    lines = ['# Trace report', '', f'Version: {version}', '']
    if result.consolidate:
        lines += ['Tests: the tests of all packages that reference an item, with '
                  'their results.', '']
    else:
        lines += ['Tests: the tests that reference an item. Whether they pass is '
                  'checked by `rbbuild -T`; a package is only published after '
                  '`rbbuild -T` passed.', '']
    lines.extend(f'* {line}' for line in result.coverage())
    if result.packages:
        lines.extend(['', '## Packages', ''])
        lines.extend(f'* {package.name} {package.version}' for package in result.packages)
    if result.accepted_gaps:
        lines.extend(['', '## Accepted gaps', ''])
        lines.extend(f'* {item_id}: {reason}'
                     for item_id, reason in result.accepted_gaps.items())
    for doc in result.checked_documents():
        items = result.items_of(doc)
        tests = {item.id: result.all_tests(item.id) for item in items}
        columns = ['Item']
        if result.is_refined(doc):
            columns.append('Refined by')
        has_tests = doc.tested or any(tests.values())
        if has_tests:
            columns.append('Tests')
        links = any(item.links for item in items)
        if links:
            columns.append('Links')
        lines.extend(['', f'## {doc.name}', '',
                      '| ' + ' | '.join(columns) + ' |',
                      '|' + '---|' * len(columns)])
        for item in items:
            row = [f'{item.id} ({item.status})' if item.status else item.id]
            if result.is_refined(doc):
                row.append(', '.join(result.refined_by(item.id)) or '(not refined)')
            if has_tests:
                row.append(', '.join(f'{t} ({t.result})' if result.consolidate else str(t)
                                     for t in tests[item.id]) or '(no test)')
            if links:
                row.append(', '.join(f'<{url}>' for url in item.links))
            lines.append('| ' + ' | '.join(row) + ' |')
    if result.errors:
        lines.extend(['', '## Findings', ''])
        lines.extend(f'* {e}' for e in result.errors)
    return '\n'.join(lines) + '\n'


# The own items, and the items of packages that they or the tests reference
def report_json(result: TraceResult, version: str) -> str:
    own = [doc for doc in result.documents if not doc.package]
    refs = {ref for doc in own for item in result.items_of(doc) for ref in item.refs}
    external = {
        item_id: {
            'package': item.document.package.name,
            'checksum': item.checksum,
            'tests': result.tests.get(item_id, []),
        }
        for item_id in sorted(refs | set(result.tests), key=id_key)
        if (item := result.items.get(item_id)) and item.document.package
    }
    data = {
        'json_version': JSON_VERSION,
        'version': version,
        'documents': {
            doc.name: {
                'prefix': doc.prefix,
                'refines': doc.refines,
                'tested': doc.tested,
                'complete': doc.complete,
                'retired': sorted(doc.retired, key=id_key),
                'items': {
                    item.id: {
                        'location': f'{item.path.relative_to(doc.path.parent)}:{item.line}',
                        'heading': item.heading,
                        'text': item.text,
                        'checksum': item.checksum,
                        'status': item.status or 'mandatory',
                        'references': sorted(item.refs, key=id_key),
                        'refined_by': result.refined_by(item.id),
                        'tests': result.tests.get(item.id, []),
                        'links': item.links,
                    }
                    for item in result.items_of(doc)
                },
            }
            for doc in own
        },
        'external': external,
        'results': result.results,
        'errors': result.errors,
    }
    return json.dumps(data, indent=4) + '\n'


# Checks and writes the reports to obj/<tcid>/Testing/trace. Used by
# rbbuild -T and rbbuild -D, in either order, so that the reports always
# match the sources.
def write_reports(trace_config: dict, paths: Paths, version: str) -> TraceResult:
    result = check_project(trace_config, paths)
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
