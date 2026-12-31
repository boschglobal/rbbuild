# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Edits of trace items (#35). An edit only collects the new texts of the
# files, so that an error leaves all files unchanged. write() stores them.

import difflib
import os
import re
import textwrap

from pathlib import Path

import tomlkit

from rbbuild.buildsystem import trace
from rbbuild.buildsystem.trace import Document, Item, TraceResult


_WIDTH = 79

_LIST_MARKER_RE = re.compile(r'\s*(?:[*+-]|\d+\.)\s+')


# Splits a text into its title, if any, and items: one per paragraph or list
# entry
def split_items(text: str) -> tuple[str, list[str]]:
    title = ''
    items = []
    is_new = True
    for line in text.splitlines():
        heading = trace.HEADING_RE.match(line)
        if heading and heading.group(1) and not title and not items:
            title = heading.group(1)
            continue
        if line.startswith('#'):
            raise ValueError(f'A heading cannot be part of an item: {line}')
        marker = _LIST_MARKER_RE.match(line)
        if marker:
            line = line[marker.end():]
        if not line.strip():
            is_new = True
        elif is_new or marker:
            items.append(line)
            is_new = False
        else:
            items[-1] += f'\n{line}'
    return title, items


class TraceEditor:
    def __init__(self, result: TraceResult, trace_config: dict, root: Path):
        self.result = result
        self.root = root
        self.marker_re = trace.marker_regex(trace_config)
        self._old: dict[Path, str] = {}
        self._new: dict[Path, str] = {}


    # Keeps the line ends of the file
    def _read(self, path: Path) -> str:
        if path not in self._new:
            with open(path, encoding='utf-8', newline='') as fd:
                self._old[path] = self._new[path] = fd.read()
        return self._new[path]


    def changed_files(self) -> list[Path]:
        return [path for path, text in self._new.items() if text != self._old[path]]


    def write(self):
        for path in self.changed_files():
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, 'w', encoding='utf-8', newline='') as fd:
                fd.write(self._new[path])


    def diff(self) -> str:
        lines = []
        for path in self.changed_files():
            name = str(path.relative_to(self.root))
            lines += difflib.unified_diff(self._old[path].splitlines(),
                                          self._new[path].splitlines(),
                                          name, name, lineterm='')
        return '\n'.join(lines)


    # The item with this identifier, which must be defined in this repository
    def own_item(self, item_id: str) -> Item:
        item = self.result.find(item_id)
        if item.document.package:
            raise LookupError(f'{item_id} is defined in the package '
                              f'{item.document.package}. Edit it in the repository '
                              'of the package')
        return item


    def _check_new_id(self, item_id: str, doc: Document, group: str):
        if (not trace.is_identifier(item_id, doc.prefix) or trace.id_key(item_id)[1] != group
                or trace.id_key(item_id)[2] == 0):
            raise ValueError(f'{item_id} does not belong to the group '
                             f'{doc.prefix}-{group} of the file')
        if item_id in doc.retired:
            raise ValueError(f'{item_id} is retired')
        if item_id in self.result.items:
            raise ValueError(f'{item_id} is already in use')


    # The highest number of the group plus one: gaps can be items that were
    # deleted, whose identifiers may still be in use
    def _next_id(self, doc: Document, group: str) -> str:
        used = [i.id for i in self.result.items.values() if i.document is doc]
        numbers = [number for _, g, number in map(trace.id_key, [*used, *doc.retired])
                   if g == group]
        return f'{doc.prefix}-{group}{max(numbers, default=0) + 1:02d}'


    # Prepares a new document file and returns its path. The name is a path, or
    # <document>/[<NN-category>/]<NNNN-description>. The default title is made
    # from the name
    def new_file(self, name: str, title: str = '') -> Path:
        *folders, stem = Path(name.removesuffix('.md')).parts or ('',)
        if not trace.FILE_RE.fullmatch(f'{stem}.md'):
            raise ValueError(f'There is no document file {name}. The name of a new file '
                             'must be NNNN-description. rbreq --groups lists the files')
        number = stem[:4]
        doc, folders = self._find_document(name, folders, stem)

        for path, (file_doc, _) in self.result.files.items():
            if file_doc is doc and path.name[:4] == number:
                raise ValueError(f'The number {number} of {name} is already used by '
                                 f'{path.relative_to(self.root)}')

        if len(folders) > 1:
            raise ValueError(f'{"/".join(folders)}: only one category folder is allowed')
        if folders:
            if (not trace.DIR_RE.fullmatch(folders[0])
                    or folders[0][:2] != number[:2]):
                raise ValueError(f'The category folder {folders[0]} of {name} must be '
                                 f'named {number[:2]}-category')
        else:
            folders = [p.name for p in doc.path.glob(f'{number[:2]}-*') if p.is_dir()]
            if len(folders) > 1:
                raise ValueError(f'{name} fits to several folders: '
                                 + ', '.join(sorted(folders)))

        path = doc.path.joinpath(*folders, f'{stem}.md')
        heading = title or stem[5:].replace('-', ' ').strip().capitalize()
        self.result.files[path] = (doc, heading)
        self._old[path] = ''
        self._new[path] = f'# {heading}\n\n'
        return path


    # Returns the document of a new file, and its folders below the document
    def _find_document(self, name: str, folders: list[str],
                       stem: str) -> tuple[Document, list[str]]:
        docs = [doc for doc in self.result.documents if not doc.package]
        for base in (Path.cwd(), self.root):
            folder = base.joinpath(*folders).resolve()
            for doc in docs:
                if folder.is_relative_to(doc.path.resolve()):
                    return doc, list(folder.relative_to(doc.path.resolve()).parts)
        for doc in docs:
            if folders and folders[0] == doc.name:
                return doc, folders[1:]
        if not folders and len(docs) == 1:
            return docs[0], []
        raise ValueError(f'There is no document file {name}. For a new file, give its '
                         'document: ' + ' or '.join(f'{doc.name}/{stem}' for doc in docs))


    # Adds one item per text, and returns their identifiers
    def add(self, path: Path, refines: list[str], texts: list[str]) -> list[str]:
        doc, _ = self.result.files[path]
        file_match = trace.FILE_RE.fullmatch(path.name)
        if not file_match:
            raise ValueError(f'{path.name}: file name must match NNNN-description.md')
        prefix, group, number = trace.id_key(
            self._next_id(doc, file_match.group(1)[:2]))
        item_ids = [f'{prefix}-{group}{number + n:02d}' for n in range(len(texts))]

        refs = []
        for ref in refines:
            target = self.result.find(ref)
            if target.document.name not in doc.refines:
                raise ValueError(f'{doc.name} does not refine {target.document.name} ({ref})')
            refs.append(ref if target.document.package
                        else f'[{ref}]({_link(target.path, path)})')

        contents = [' '.join(text.split()) for text in texts]
        if not contents or not all(contents):
            raise ValueError('The text of the item is empty')
        if refs:
            contents = [f'{content} ({", ".join(refs)})' for content in contents]

        lines = self._read(path).splitlines(keepends=True)
        newline = '\r\n' if lines and lines[0].endswith('\r\n') else '\n'
        items = [i for i in self.result.items.values() if i.path == path]
        last = max(items, key=lambda i: i.end, default=None)
        bullet = re.match(r'\s*[*+-]\s+', lines[last.line - 1]) if last else None
        marker = bullet.group(0) if bullet else '* '
        new = []
        for item_id, content in zip(item_ids, contents):
            new += textwrap.wrap(content, _WIDTH, initial_indent=f'{marker}[{item_id}] ',
                                 subsequent_indent=' ' * len(marker),
                                 break_long_words=False, break_on_hyphens=False)
        position = last.end if last else len(lines)
        if position and not lines[position - 1].endswith(('\n', '\r')):
            lines[position - 1] += newline
        # Without a list before it, the item starts a new one
        if position and not bullet and lines[position - 1].strip():
            new.insert(0, '')
        lines[position:position] = [line + newline for line in new]
        self._new[path] = ''.join(lines)
        return item_ids


    def delete(self, item_ids: list[str]):
        items = [self.own_item(item_id) for item_id in item_ids]
        # From the end, so that the line numbers stay valid
        for item in sorted(items, key=lambda i: i.line, reverse=True):
            lines = self._read(item.path).splitlines(keepends=True)
            start, end = item.line - 1, item.end
            # A paragraph leaves only one of the blank lines around it
            if (start and not lines[start - 1].strip()
                    and end < len(lines) and not lines[end].strip()
                    and not re.match(r'\s*[*+-]\s', lines[start])):
                end += 1
            del lines[start:end]
            self._new[item.path] = ''.join(lines)


    def retire(self, item_ids: list[str]):
        self.delete(item_ids)
        for item_id in item_ids:
            self._add_retired(self.own_item(item_id).document, item_id)


    # rbbuild.toml overrides pyproject.toml
    def _add_retired(self, doc: Document, item_id: str):
        sections = []
        for name, parents in (('rbbuild.toml', ()), ('pyproject.toml', ('tool', 'rbbuild'))):
            path = self.root / name
            if not path.is_file():
                continue
            toml = tomlkit.parse(self._read(path))
            section = toml
            for key in (*parents, 'trace', 'documents'):
                section = section.get(key, {})
            for key, value in section.items():
                if trace.normalize(key) == doc.name:
                    sections.append((path, toml, value))
        if not sections:
            raise LookupError(f'[trace.documents.{doc.name}] not found in the configuration')

        path, toml, section = next((s for s in sections if 'retired' in s[2]), sections[0])
        # Same quotes as the other values of the section
        literal = section['prefix'].as_string().startswith("'") if 'prefix' in section else True
        value = tomlkit.string(item_id, literal=literal)
        if 'retired' in section:
            section['retired'].append(value)
        else:
            retired = tomlkit.array()
            retired.append(value)
            section['retired'] = retired
        self._new[path] = tomlkit.dumps(toml)


    def set_status(self, item_ids: list[str], status: str):
        if status not in ('mandatory', *trace.STATUSES):
            raise ValueError(f'Unknown status {status} (expected: mandatory, '
                             f'{", ".join(trace.STATUSES)})')
        new = '' if status == 'mandatory' else f' ({status})'
        for item in [self.own_item(item_id) for item_id in item_ids]:
            lines = self._read(item.path).splitlines(keepends=True)
            lines[item.line - 1] = re.sub(
                rf'\[{re.escape(item.id)}\](?!\()(\s*\((?:{"|".join(trace.STATUSES)})\))?',
                f'[{item.id}]{new}', lines[item.line - 1], count=1)
            self._new[item.path] = ''.join(lines)


    def renumber(self, item_id: str, new_id: str | None) -> str:
        item = self.own_item(item_id)
        doc, group = item.document, trace.id_key(item_id)[1]
        if new_id:
            self._check_new_id(new_id, doc, group)
        else:
            new_id = self._next_id(doc, group)

        id_re = re.compile(rf'\b{re.escape(item_id)}\b(?!-\d)')

        def replace(match: re.Match) -> str:
            return id_re.sub(new_id, match.group(0))

        for path in self.result.files:
            lines = self._read(path).splitlines(keepends=True)
            in_fence = False
            for i, line in enumerate(lines):
                if trace.FENCE_RE.match(line):
                    in_fence = not in_fence
                elif not in_fence:
                    lines[i] = id_re.sub(new_id, line)
            self._new[path] = ''.join(lines)

        # Only markers and trace comments are references
        for path in sorted({self.root / where.rpartition(':')[0]
                            for where in self.result.tests.get(item_id, [])}):
            text = trace.COMMENT_RE.sub(replace, self._read(path))
            if path.suffix == '.py':
                text = self.marker_re.sub(replace, text)
            self._new[path] = text
        return new_id


    def fix_links(self) -> int:
        count = 0
        for path, lineno, item_id, target in self.result.links:
            item = self.result.items.get(item_id)
            if (item is None or item.document.package
                    or target.resolve() == item.path.resolve()):
                continue
            lines = self._read(path).splitlines(keepends=True)
            link_re = re.compile(rf'(\[{re.escape(item_id)}\]\()([^)\s#]*)')

            def replace(match: re.Match) -> str:
                old = path.parent / match.group(2) if match.group(2) else path
                if old.resolve() == item.path.resolve():
                    return match.group(0)
                return match.group(1) + _link(item.path, path)

            new = link_re.sub(replace, lines[lineno - 1])
            if new != lines[lineno - 1]:
                count += 1
                lines[lineno - 1] = new
                self._new[path] = ''.join(lines)
        return count


# Relative link from one document file to another
def _link(target: Path, source: Path) -> str:
    return Path(os.path.relpath(target, source.parent)).as_posix()
