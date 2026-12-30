#!/usr/bin/env python3

# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Command line tool for the items of trace documents (#35)

import argparse
import io
import json
import os
import re
import subprocess
import sys

from pathlib import Path

from rbbuild import data_path
from rbbuild.buildsystem import trace
from rbbuild.buildsystem.trace import Item, TraceResult
from rbbuild.buildsystem.trace_edit import TraceEditor, split_items
from rbbuild.container.application import Application
from rbbuild.container.configuration import RBBuildConfiguration
from rbbuild.core.runtime_settings import not_found_hint
from rbbuild.librbb.term import ColorSchemeNone, LogLevel, term


# Options that select the operation -> whether it needs identifiers
# (True: needs them, False: does not take them)
_OPERATIONS = {
    'references':    True,
    'referenced_by': True,
    'run_tests':     True,
    'retire':        True,
    'delete':        True,
    'set_status':    True,
    'renumber':      True,
    'groups':        False,
    'gaps':          False,
    'impact':        False,
    'coverage':      False,
    'add':           False,
    'fix':           False,
}
_FILTERS = ('list', 'search', 'regex', 'status')

# Operations that work on the sources of the project, not on packages
_PROJECT_OPERATIONS = ('impact', 'coverage', 'run_tests', 'retire', 'delete',
                       'set_status', 'renumber', 'add', 'fix')

_EDITS = ('retire', 'delete', 'set_status', 'renumber', 'add', 'fix')

_OPTION_NAMES = {
    'list': '-l', 'search': '-s', 'gaps': '-G', 'coverage': '-c', 'run_tests': '-T',
    'add': '-a',
}


def _option(name: str) -> str:
    return _OPTION_NAMES.get(name, f'--{name.replace("_", "-")}')


class _ArgumentParser(argparse.ArgumentParser):
    # Reported like all other errors, with exit status 1
    def error(self, message: str):
        raise SyntaxError(f'{message}. See rbreq --help')


class RBReqMain:
    def __init__(self, application: Application, trace_config: dict):
        self.application = application
        self.trace_config = trace_config or {}


    @property
    def root(self) -> Path:
        return self.application.core.paths().source


    def load_project(self) -> TraceResult:
        if not any((self.root / name).exists()
                   for name in ('rbbuild.toml', 'pyproject.toml')):
            raise FileNotFoundError(
                f'No rbbuild.toml or pyproject.toml found in {self.root}. Change to '
                'the folder of the project, or use --source-path')
        return trace.check_project(self.trace_config, self.application.core.paths())


    # Downloads the trace data of a published package
    def load_package(self, name: str) -> tuple:
        repoman = self.application.service.repository.repoman()
        pkg = next(iter(repoman.search(deps_item=name)), None)
        if not pkg:
            hint = not_found_hint(self.application.config.op_mode())
            raise LookupError(f'Could not find package {name}{hint}')
        pkg.components = [c for c in pkg.components if c.name == trace.COMPONENT]
        component = next(iter(repoman.download(pkg)), None)
        if not component:
            raise LookupError(f'{pkg.name}-{pkg.version} has no component {trace.COMPONENT}')
        return trace.load_package(pkg.name, str(pkg.version), component.localpath)


    def main(self, args):
        operation = _check_arguments(args)

        if args.package:
            if any('..' in name for name in args.package):
                if len(args.package) > 1 or args.items or operation:
                    raise SyntaxError('A comparison of versions takes no other package, '
                                      'identifier, or operation: '
                                      'rbreq -p <package>-<version>..<version>')
                self.compare(args.package[0], args)
                return
            packages = [self.load_package(name) for name in args.package]
            query = Query(trace.check({}, self.root, packages=packages), args.json, args.max_line)
            query.all_documents = True
        else:
            query = Query(self.load_project(), args.json, args.max_line)

        if operation in _EDITS:
            self.edit(operation, args, query.result)
        elif operation == 'run_tests':
            self.run_tests(query, args.items)
        elif operation == 'coverage':
            query.coverage()
        elif operation == 'groups':
            query.groups()
        elif operation == 'gaps':
            query.gaps()
        elif operation == 'impact':
            path = self.find_file(query.result, args.impact, tests=True)
            if not path:
                raise ValueError(self._no_trace_file(args.impact, tests=True))
            query.impact(path)
        elif operation == 'references':
            query.references(args.items)
        elif operation == 'referenced_by':
            query.referenced_by(args.items)
        elif args.items:
            query.show(args.items)
        else:
            query.list(args)


    # A document file is given by its number, its name, or its path; the start
    # of the path can be omitted
    def find_file(self, result: TraceResult, name: str, tests: bool = False) -> Path | None:
        files = list(result.files) + (result.test_files if tests else [])
        for path in (Path.cwd() / name, self.root / name):
            if path.is_file():
                if path.resolve() in files:
                    return path.resolve()
                raise ValueError(self._no_trace_file(name, tests))

        parts = Path(name).parts
        matches = []
        for path in files:
            names = {path.name}
            if path in result.files:
                names |= {path.stem, path.name[:4]}
            relative = path.relative_to(self.root).parts
            if parts and parts[-1] in names and (
                    parts[:-1] == relative[-len(parts):-1] or len(parts) == 1):
                matches.append(path)
        if len(matches) > 1:
            raise ValueError(f'{name} is ambiguous: ' + ', '.join(
                str(path.relative_to(self.root)) for path in matches))
        return matches[0] if matches else None


    def _no_trace_file(self, name: str, tests: bool) -> str:
        if tests:
            return (f'{name} is no file of a document or of the tests. Other files, '
                    'e.g., source code, have no trace links')
        return f'{name} is no file of a document. rbreq --groups lists the files'


    def edit(self, operation: str, args, result: TraceResult):
        editor = TraceEditor(result, self.trace_config, self.root)
        message = ''
        if operation == 'add':
            title, texts = ('', [args.text]) if args.text else split_items(
                _read_input(args.input))
            title = ' '.join((args.title or title).split())
            path = self.find_file(result, args.add)
            if not path:
                path = editor.new_file(args.add, title)
            elif title and title != result.files[path][1]:
                raise ValueError(f'The title "{title}" differs from the heading '
                                 f'"{result.files[path][1]}" of '
                                 f'{path.relative_to(self.root)}. Change it in the file')
            refines = [i.strip() for i in (args.refines or '').split(',') if i.strip()]
            message = f'Added {", ".join(editor.add(path, refines, texts))}'
        elif operation == 'retire':
            editor.retire(args.items)
            message = f'Retired {", ".join(args.items)}'
        elif operation == 'delete':
            editor.delete(args.items)
            message = f'Deleted {", ".join(args.items)}'
        elif operation == 'set_status':
            editor.set_status(args.items, args.set_status)
            message = f'Set status {args.set_status} of {", ".join(args.items)}'
        elif operation == 'renumber':
            new_id = editor.renumber(args.items[0], args.renumber)
            message = f'Renumbered {args.items[0]} to {new_id}'
        elif operation == 'fix':
            message = f'Corrected links: {editor.fix_links()}'

        if args.dry_run:
            term.stdout(editor.diff())
            return

        editor.write()
        term.info(message)
        for path in editor.changed_files():
            term.info(term.cyan(str(path.relative_to(self.root))))

        # The configuration may have changed, too
        for error in trace.check_project(_load_trace_config(args),
                                         self.application.core.paths()).errors:
            term.warning('trace', error)


    def run_tests(self, query, item_ids: list[str]):
        result = query.result
        nodes = []
        for where in query.tests_of(item_ids):
            if result.nodes[where]:
                nodes += [n for n in result.nodes[where] if n not in nodes]
            else:
                term.warning('not run', f'{where}: rbreq only runs tests with a pytest marker')
        if not nodes:
            raise RuntimeError(f'There is no test to run for {", ".join(item_ids)}')

        argv, environ = self.application.buildsystem.pytest().command()
        sys.stdout.flush()
        proc = subprocess.run([*argv, *nodes], cwd=self.root, env=environ)
        if proc.returncode != 0:
            raise RuntimeError(f'pytest failed with exit status {proc.returncode}')


    def compare(self, versions: str, args):
        old_name, new_name = self.application.deps.parser().parse_deps_range(versions)
        old, new = [Query(trace.check({}, self.root, packages=[self.load_package(name)]),
                          args.json, args.max_line) for name in (old_name, new_name)]
        old_items, new_items = old.result.items, new.result.items
        changed = [i for i in new_items if i in old_items and (
            (new_items[i].text, new_items[i].status)
            != (old_items[i].text, old_items[i].status))]
        added = [i for i in new_items if i not in old_items]
        dropped = [i for i in old_items if i not in new_items]
        renumbered = _find_renumbered(old_items, dropped, new_items, added)
        gone = [i for i in dropped if i not in renumbered.values()]
        all_retired = {i for doc in new.result.documents for i in doc.retired}

        project, affected, tests = new, [], []
        if self.trace_config.get('documents'):
            project = Query(self.load_project(), args.json, args.max_line)
            ids = {*changed, *dropped}
            affected = [i.id for i in project.result.items.values()
                        if not i.document.package and ids & i.refs]
            tests = sorted({where for i in [*affected, *ids]
                            for where in project.result.tests.get(i, [])})

        sections = {
            'added': (new, new.as_dicts([i for i in added if i not in renumbered])),
            'changed': (new, [
                {**item, 'old_status': old_items[item['id']].status or 'mandatory',
                 'old_text': old_items[item['id']].text}
                for item in new.as_dicts(changed)]),
            'renumbered': (new, [{**item, 'old_id': renumbered[item['id']]}
                                 for item in new.as_dicts(renumbered)]),
            'retired': (old, old.as_dicts([i for i in gone if i in all_retired])),
            'removed': (old, old.as_dicts([i for i in gone if i not in all_retired])),
            'affected': (project, project.as_dicts(affected)),
            'tests': (project, tests),
        }
        if args.json:
            term.stdout(json.dumps({name: entries for name, (_, entries)
                                    in sections.items()}, indent=4))
            return
        sections = {name: section for name, section in sections.items() if section[1]}
        for n, (name, (query, entries)) in enumerate(sections.items()):
            if n:
                term.stdout()
            term.stdout(term.bright_white(f'{name} ({len(entries)})'))
            if name == 'tests':
                for where in entries:
                    term.stdout(term.cyan(where))
            elif name == 'changed':
                query.print_files(entries, lambda item: query.print_change(
                    item, old.as_dict(old_items[item['id']])), spacing=True)
            else:
                query.print_files(entries, query.print_line)


def _read_input(name: str) -> str:
    return sys.stdin.read() if name == '-' else Path(name).read_text(encoding='utf-8')


# Returns the new -> the old identifiers of items with the same text
def _find_renumbered(old_items: dict, dropped: list[str],
                     new_items: dict, added: list[str]) -> dict[str, str]:
    old_ids, new_ids = {}, {}
    for items, item_ids, by_text in ((old_items, dropped, old_ids),
                                     (new_items, added, new_ids)):
        for item_id in item_ids:
            by_text.setdefault(items[item_id].text, []).append(item_id)
    return {new_ids[text][0]: ids[0] for text, ids in old_ids.items()
            if len(ids) == len(new_ids.get(text, [])) == 1}


def _shorten(text: str, length: int) -> str:
    return text if len(text) <= length else text[:length - 3] + '...'


def _color_references(text: str, item: dict) -> str:
    return re.sub(r'\b[A-Z][A-Z0-9]*-\d{4,}\b',
                  lambda m: term.magenta(m[0]) if m[0] in item['references'] else m[0],
                  text)


# Prints words, which may be colored, in lines of up to max_line characters.
# Longer words are not split, so that paths and links can be copied
def _print_wrapped(words: list[str], max_line: int):
    line, length = '', 0
    for word in words:
        word_length = len(re.sub(r'\033\[[\d;]*m', '', word))
        if line and length + 1 + word_length > max_line:
            term.stdout(line)
            line = ''
        line, length = ((f'{line} {word}', length + 1 + word_length) if line
                        else (f'    {word}', 4 + word_length))
    term.stdout(line)


class Query:
    def __init__(self, result: TraceResult, as_json: bool = False, max_line: int = 80):
        self.result = result
        # 0 and -1: no limit
        self.max_line = max_line if max_line > 0 else sys.maxsize
        self.as_json = as_json
        # Consider the documents of packages in --gaps
        self.all_documents = result.consolidate
        self._order = {doc.name: n for n, doc in enumerate(result.documents)}


    def _key(self, item: Item) -> tuple:
        return self._order[item.document.name], self._file(item), trace.id_key(item.id)


    def _file(self, item: Item) -> str:
        return self._location(item).rpartition(':')[0]


    def _location(self, item: Item) -> str:
        return trace.location(item, self._root(item))


    # The files of the own documents are absolute
    def _root(self, item: Item) -> Path | None:
        return None if item.document.package else self.root


    @property
    def root(self) -> Path:
        return self.result.root


    def as_dict(self, item: Item) -> dict:
        return {
            'id': item.id,
            'document': item.document.name,
            'status': item.status or 'mandatory',
            'text': item.text,
            'location': self._location(item),
            'references': sorted(item.refs, key=trace.id_key),
            'refined_by': self.result.refined_by(item.id),
            'tests': [str(t) for t in self.result.all_tests(item.id)],
            'links': item.links,
        }


    def as_dicts(self, item_ids) -> list[dict]:
        items = [self.result.items[i] for i in item_ids]
        return [self.as_dict(i) for i in sorted(items, key=self._key)]


    def _print_json(self, data):
        term.stdout(json.dumps(data, indent=4))


    # Prints an item, or the location of a test
    def print_line(self, entry):
        if isinstance(entry, str):
            term.stdout(term.cyan(entry))
            return
        ids = [entry['old_id'], entry['id']] if 'old_id' in entry else [entry['id']]
        status = '' if entry['status'] == 'mandatory' else f'({entry["status"]}) '
        text = _shorten(f'{status}{entry["text"]}', self.max_line - len(
            ' -> '.join(f'[{i}]' for i in ids)) - 1)
        term.stdout(' -> '.join(f'[{term.magenta(i)}]' for i in ids),
                    _color_references(text, entry))


    # Prints the items below the headers of their files
    def print_files(self, entries: list[dict], print_entry, spacing: bool = False):
        last_file = None
        for entry in entries:
            item = self.result.items[entry['id']]
            file = (item.document.name, self._file(item))
            if last_file and (spacing or file != last_file):
                term.stdout()
            if file != last_file:
                prefix, group, _ = trace.id_key(item.id)
                header = f'{prefix}-{group} {item.heading}'.rstrip()
                term.stdout(term.bright_white(_shorten(header, self.max_line)))
                last_file = file
            print_entry(entry)


    def print_list(self, item_ids):
        items = self.as_dicts(item_ids)
        if self.as_json:
            self._print_json(items)
            return
        self.print_files(items, self.print_line)


    # Prints a label with the status of the item, and the text below
    def _print_text(self, label: str, item: dict):
        status = '' if item['status'] == 'mandatory' else f' ({item["status"]})'
        term.stdout(f'{label}{status}')
        _print_wrapped(_color_references(item['text'], item).split(' '), self.max_line)


    def print_change(self, item: dict, old_item: dict):
        term.stdout(f'[{term.magenta(item["id"])}]')
        self._print_text(f'{term.bright_white("old")}:', old_item)
        self._print_text(f'{term.bright_white("new")}:', item)


    def print_groups(self, groups: dict):
        if self.as_json:
            self._print_json(groups)
            return
        groups = {name: entries for name, entries in groups.items() if entries}
        for n, (name, entries) in enumerate(groups.items()):
            if n:
                term.stdout()
            term.stdout(term.bright_white(name.replace('_', ' ')))
            for entry in entries:
                self.print_line(entry)


    def show(self, item_ids: list[str]):
        items = [self.as_dict(self.result.find(i)) for i in item_ids]
        if self.as_json:
            self._print_json(items)
            return
        colors = {'location': term.cyan, 'references': term.magenta,
                  'refined_by': term.magenta, 'tests': term.cyan, 'links': str}
        for n, item in enumerate(items):
            if n:
                term.stdout()
            self._print_text(f'[{term.magenta(item["id"])}]', item)
            for name, color in colors.items():
                values = [item[name]] if isinstance(item[name], str) else item[name]
                if values:
                    term.stdout(f'{term.bright_white(name.replace("_", " "))}:')
                    _print_wrapped([*(f'{color(v)},' for v in values[:-1]),
                                    color(values[-1])], self.max_line)


    def list(self, args):
        items = list(self.result.items.values())
        if args.list:
            items = [i for i in items if self._is_selected(i, args.list)]
            if not items:
                raise LookupError(f'No items found for {args.list}. rbreq --groups '
                                  'lists the documents and groups')
        if args.search is not None:
            words = args.search.lower().split()
            items = [i for i in items
                     if all(w in f'{i.heading}\n{i.text}'.lower() for w in words)]
        if args.regex is not None:
            try:
                pattern = re.compile(args.regex, re.IGNORECASE)
            except re.error as ex:
                raise ValueError(f'Invalid regular expression {args.regex}: {ex}')
            items = [i for i in items if pattern.search(i.text) or pattern.search(i.heading)]
        if args.status:
            if args.status not in ('mandatory', *trace.STATUSES):
                raise ValueError(f'Unknown status {args.status} (expected: mandatory, '
                                 f'{", ".join(trace.STATUSES)})')
            items = [i for i in items if (i.status or 'mandatory') == args.status]
        self.print_list([i.id for i in items])


    def _is_selected(self, item: Item, selection: str) -> bool:
        prefix, group, _ = trace.id_key(item.id)
        if selection in (prefix, group, f'{prefix}-{group}'):
            return True
        # Numbers and document prefixes are no names
        if re.fullmatch(r'\d{2}|[A-Z][A-Z0-9]*-\d{2}', selection) or any(
                doc.prefix == selection for doc in self.result.documents):
            return False
        doc = item.document
        path = (item.location.rpartition(':')[0] if doc.package
                else str(item.path.relative_to(doc.path)))
        return any(selection.lower() in name.lower()
                   for name in (doc.name, *Path(path).with_suffix('').parts))


    def groups(self):
        files = {}
        for path, (doc, heading) in self.result.files.items():
            files[(doc.name, str(path.relative_to(self.root)))] = [doc, heading, path.name[:2], 0]
        for item in self.result.items.values():
            doc = item.document
            file = self._file(item)
            entry = files.setdefault((doc.name, file),
                                     [doc, item.heading, trace.id_key(item.id)[1], 0])
            entry[3] += 1
        groups = [{'group': f'{doc.prefix}-{group}', 'document': name, 'file': file,
                   'heading': heading, 'items': count}
                  for (name, file), (doc, heading, group, count) in files.items()]
        groups.sort(key=lambda g: (self._order[g['document']], g['file']))
        if self.as_json:
            self._print_json(groups)
            return
        widths = [max((len(str(g[key])) for g in groups), default=0)
                  for key in ('group', 'items', 'file')]
        for g in groups:
            term.stdout(f'{g["group"]:<{widths[0]}}  {g["items"]:>{widths[1]}}  '
                        f'{g["file"]:<{widths[2]}}  {g["heading"]}'.rstrip())


    def gaps(self):
        result = self.result
        items = [i for i in result.items.values()
                 if self.all_documents or not i.document.package]
        mandatory = [i for i in items if not i.status]
        self.print_groups({
            'not_refined': self.as_dicts([
                i.id for i in mandatory
                if result.is_refined(i.document) and not result.refined_by(i.id)]),
            'no_test': self.as_dicts([
                i.id for i in mandatory
                if i.document.tested and not result.all_tests(i.id)]),
            'planned': self.as_dicts([i.id for i in items if i.status == 'planned']),
        })


    def impact(self, path: Path):
        items = self.result.items
        if path in self.result.files:
            ids = {i.id for i in items.values() if i.path == path}
            ids |= {i.id for i in items.values() if ids & i.refs}
        else:
            file = str(path.relative_to(self.root))
            ids = {item_id for item_id, tests in self.result.tests.items()
                   if any(where.rpartition(':')[0] == file for where in tests)}
            ids |= {ref for i in ids for ref in items[i].refs if ref in items
                    and items[ref].document.name in items[i].document.refines}
        self.print_list(ids)


    def references(self, item_ids: list[str]):
        refs = {ref for i in item_ids for ref in self.result.find(i).refs}
        self.print_list([ref for ref in refs if ref in self.result.items])


    def referenced_by(self, item_ids: list[str]):
        items = {self.result.find(i).id for i in item_ids}
        tests = [str(t) for i in item_ids for t in self.result.all_tests(i)]
        self.print_groups({
            'items': self.as_dicts([i.id for i in self.result.items.values()
                                    if items & i.refs]),
            'tests': list(dict.fromkeys(tests)),
        })


    # Locations of the own tests of the items. Items of documents without
    # tests are verified by the tests of the items that refine them.
    def tests_of(self, item_ids: list[str]) -> list[str]:
        locations = {}
        pending, seen = [self.result.find(i).id for i in item_ids], set()
        while pending:
            item_id = pending.pop(0)
            if item_id in seen:
                continue
            seen.add(item_id)
            locations.update(dict.fromkeys(self.result.tests.get(item_id, [])))
            if not self.result.items[item_id].document.tested:
                pending += self.result.refined_by(item_id)
        return list(locations)


    def coverage(self):
        errors = self.result.errors
        if self.as_json:
            self._print_json({'coverage': self.result.coverage(), 'errors': errors})
        else:
            for line in self.result.coverage():
                term.stdout(line)
        for error in errors:
            term.error('trace', error)
        if errors:
            raise RuntimeError(f'trace: {len(errors)} finding(s)')


def _check_max_line(name: str, value: int | str) -> int:
    try:
        max_line = int(value)
    except ValueError:
        max_line = None
    if max_line is None or max_line < 20 and max_line not in (0, -1):
        raise SyntaxError(f'{name} needs at least 20 characters, or 0 for no limit, '
                          f'not {value}')
    return max_line


# Returns the selected operation, or None to show or list items
def _check_arguments(args) -> str | None:
    def is_set(name: str) -> bool:
        return getattr(args, name) not in (None, False)

    operations = [name for name in _OPERATIONS if is_set(name)]
    filters = [name for name in _FILTERS if is_set(name)]
    if len(operations) > 1 or (operations and filters):
        raise SyntaxError('Only one operation per call: '
                          + ', '.join(_option(name) for name in [*operations, *filters]))
    operation = operations[0] if operations else None

    for item in args.items:
        if not trace.is_identifier(item):
            raise SyntaxError(f'{item} is no identifier of an item, e.g., REQ-0101. '
                              'Use -p <package> for a package, and -s <words> to search')

    if args.max_line is not None:
        _check_max_line('--max-line', args.max_line)

    if args.package and operation in _PROJECT_OPERATIONS:
        raise SyntaxError(f'{_option(operation)} works on the documents of the project, '
                          'not on a package (-p)')
    if operation == 'add':
        if args.items:
            raise SyntaxError('-a takes no identifiers as arguments. Use --refines <ID>,... '
                              'for the items that the new item refines')
        if bool(args.text) == bool(args.input):
            raise SyntaxError('-a needs either --text <text> or --input <file>: '
                              'rbreq -a <file> [--refines <ID>,...] --text <text>')
        if args.title is not None and not args.title.strip():
            raise SyntaxError('--title needs a text')
    elif any(value is not None for value in (args.text, args.input, args.title,
                                             args.refines)):
        raise SyntaxError('--text, --input, --title, and --refines can only be used '
                          'with -a <file>')

    if args.output and (operation == 'run_tests'
                        or operation in _EDITS and not args.dry_run):
        raise SyntaxError(f'--output cannot be used with {_option(operation)}'
                          + (' without --dry-run' if operation in _EDITS else ''))

    if operation and _OPERATIONS[operation]:
        if not args.items:
            raise SyntaxError(f'{_option(operation)} needs the identifier of an item: '
                              f'rbreq <ID> {_option(operation)}')
        if operation == 'renumber' and len(args.items) > 1:
            raise SyntaxError('--renumber takes one item: rbreq <ID> --renumber [<new ID>]')
    elif args.items and (operation or filters):
        name = _option(operation or filters[0])
        raise SyntaxError(f'{name} takes no identifiers as arguments')
    elif not (args.items or operation or filters or args.package):
        raise SyntaxError('Nothing to do: give the identifier of an item or an option. '
                          'See rbreq --help')
    return operation


def parse_command_line(cmdline=None):
    parser = _ArgumentParser(
        prog='rbreq',
        description='rbreq -- Query, test, and edit the items of trace documents')
    parser.add_argument( '-l', '--list',          action='store', metavar='SELECTION', nargs='?', const='', help='List items: all, or of a document (REQ), a group (REQ-01, 01), or of files and folders by name' )
    parser.add_argument( '-s', '--search',        action='store', metavar='WORDS',    help='List items that contain all words' )
    parser.add_argument(       '--regex',         action='store', metavar='PATTERN',  help='List items that match a regular expression' )
    parser.add_argument(       '--status',        action='store',                     help='List items with a status: mandatory, experimental, or planned' )
    parser.add_argument(       '--groups',        action='store_const', const=True, default=False, help='List the files of the documents with their groups' )
    parser.add_argument( '-G', '--gaps',          action='store_const', const=True, default=False, help='List items that are not refined, have no test, or are planned' )
    parser.add_argument(       '--references',    action='store_const', const=True, default=False, help='List the items that the given items reference' )
    parser.add_argument(       '--referenced-by', action='store_const', const=True, default=False, help='List the items and tests that reference the given items' )
    parser.add_argument(       '--impact',        action='store', metavar='FILE',     help='List the items affected by a change of a document or test file' )
    parser.add_argument( '-p', '--package',       action='append',                    help='Query a published package instead of the project: [<channel>:]<package>[-<version>]. Compare versions: <package>-<version>..<version>' )
    parser.add_argument( '-c', '--coverage',      action='store_const', const=True, default=False, help='Check the documents and print the coverage' )
    parser.add_argument( '-T', '--run-tests',     action='store_const', const=True, default=False, help='Run the pytest tests of the given items' )
    parser.add_argument( '-a', '--add',           action='store', metavar='FILE',     help='Add an item to a document file, given by its number, name, or path; a new file by <document>/[<NN-category>/]<NNNN-description> (requires --text or --input)' )
    parser.add_argument(       '--text',          action='store',                     help='Text of the new item (use with -a)' )
    parser.add_argument( '-i', '--input',         action='store', metavar='FILE',     help='Read the texts of new items from a file, one per paragraph or list entry; -: standard input (use with -a)' )
    parser.add_argument(       '--title',         action='store',                     help='Title of a new file. Default: the heading (# <title>) at the start of --input, or the file name (use with -a)' )
    parser.add_argument(       '--refines',       action='store', metavar='ID[,ID...]', help='Items that the new item refines (use with -a)' )
    parser.add_argument(       '--retire',        action='store_const', const=True, default=False, help='Remove the given items and retire their identifiers' )
    parser.add_argument(       '--delete',        action='store_const', const=True, default=False, help='Remove the given items without retiring them (drafts)' )
    parser.add_argument(       '--set-status',    action='store', metavar='STATUS',   help='Set the status of the given items: mandatory, experimental, or planned' )
    parser.add_argument(       '--renumber',      action='store', metavar='NEW_ID', nargs='?', const='', help='Give the item a new identifier (default: the next number)' )
    parser.add_argument(       '--fix',           action='store_const', const=True, default=False, help='Correct links to items that point to a wrong file' )
    parser.add_argument( '-n', '--dry-run',       action='store_const', const=True, default=False, help='Only show the changes of an edit' )
    parser.add_argument(       '--json',          action='store_const', const=True, default=False, help='Print the result as JSON' )
    parser.add_argument( '-o', '--output',        action='store', metavar='FILE',     help='Write the result to a file, without colors' )
    parser.add_argument(       '--max-line',      action='store', metavar='N', type=int, help='Maximum number of characters per line of lists and rbreq <ID>, 0 or -1: no limit (default: rbreq.max-line of the user configuration, or 80)' )
    parser.add_argument(       '--source-path',   action='store',                     help='Path of the project (default: current directory)' )
    parser.add_argument( '-P', '--profile',       action='store',                     help='Select profile' )
    parser.add_argument(       '--offline',       action='store_const', const=True, default=False, help='Do not connect to a server, work with download cache only' )
    parser.add_argument(       '--log-level',     action='store', dest='log_level',   help='Highest log level: %s. Default: INFO' % ', '.join(LogLevel.__members__.keys()))
    parser.add_argument(       'items',           metavar='ID', nargs='*',            help='Identifiers of items, e.g., REQ-0101' )
    return parser.parse_args(args=cmdline)


def _load_config(args) -> RBBuildConfiguration:
    rbbuild_root_path = Path(
        os.environ.get('RBB_ROOT') or
        Path(__file__).resolve().parent
    ).absolute()
    rbbuild_config_path = Path(
        os.environ.get('RBB_CONFIG_PATH') or
        data_path() / 'config'
    ).absolute()

    config = RBBuildConfiguration()
    config.load_configuration(rbbuild_root_path, rbbuild_config_path)
    # Before the configuration of the repository is loaded, which may not set it
    if args.max_line is None:
        max_line = config.rbreq.max_line()
        args.max_line = _check_max_line('rbreq.max-line',
                                        80 if max_line is None else max_line)
    config.load_cli_source_path(**vars(args))
    source_path = Path(config.paths.source())
    config.load_project_configuration(source_path)
    config.load_jenkinsfile(source_path)
    config.load_cli_profile(**vars(args))
    config.load_profile(
        profile_name=config.settings.profile(),
        rbbuild_config_path=rbbuild_config_path,
        user_config_path=Path(config.paths.user_config()),
    )
    config.load_cli(**vars(args))
    return config


def _load_trace_config(args) -> dict:
    return _load_config(args).trace() or {}


# Also writes the result of a check with findings, which ends with an error
def _write_output(main: RBReqMain, args):
    term.color = ColorSchemeNone
    stdout, term.out_file = term.out_file, io.StringIO()
    is_complete = False
    try:
        main.main(args)
        is_complete = True
    finally:
        text = term.out_file.getvalue()
        term.out_file = stdout
        if text or is_complete:
            term.info(f'Writing {args.output} ...')
            Path(args.output).write_text(text, encoding='utf-8')


def run():
    # term checks the standard error, but the results are often piped to grep
    if 'RBB_COLOR_ALWAYS_WRITE' not in os.environ and not sys.stdout.isatty():
        term.color = ColorSchemeNone

    try:
        args = parse_command_line()
        # --log-level
        term.log_level = args.log_level

        config = _load_config(args)
        application = Application(config=config)
        main = RBReqMain(application, config.trace())
        if args.output:
            _write_output(main, args)
        else:
            main.main(args)
    except Exception as e:
        import traceback
        term.error('failed', e)
        term.debug('Exception stack', traceback.format_exc())
        sys.exit(1)


if __name__ == '__main__':
    run()
