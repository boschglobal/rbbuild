# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

# Tests that a trace marker applies to, and their results (#35)

import ast
import re
import xml.etree.ElementTree as ElementTree

from pathlib import Path


PYTEST_RESULTS = Path('Testing', 'pytest', 'Test.xml')
CTEST_RESULTS  = Path('Testing', 'ctest', 'Test.xml')

PASSED  = 'passed'
FAILED  = 'failed'
SKIPPED = 'skipped'
UNKNOWN = 'unknown'


# Names of the tests per line of a marker, e.g., {4: ['TestPages::test_list']}.
# An empty name stands for all tests of the file. Returns None if the file
# cannot be parsed.
def marked_tests(text: str, marker: str) -> dict[int, list[str]] | None:
    try:
        module = ast.parse(text)
    except SyntaxError:
        return None

    tests = {}

    def add(expression: ast.AST, name: str):
        for node in ast.walk(expression):
            if (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == marker
                    and isinstance(node.func.value, ast.Attribute)
                    and node.func.value.attr == 'mark'):
                # The line of "mark.trace(", which may follow "pytest."
                tests.setdefault(node.func.value.end_lineno, []).append(name)

    def visit(body: list, parents: tuple):
        for node in body:
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                if node.value and any(isinstance(t, ast.Name) and t.id == 'pytestmark'
                                      for t in targets):
                    add(node.value, '::'.join(parents))
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names = (*parents, node.name)
                for decorator in node.decorator_list:
                    add(decorator, '::'.join(names))
                if isinstance(node, ast.ClassDef):
                    visit(node.body, names)

    visit(module.body, ())
    return tests


def _combine(results: list[str]) -> str:
    return next((r for r in (FAILED, PASSED, SKIPPED) if r in results), UNKNOWN)


# The results of a test run in a JUnit file
class TestRun:
    def __init__(self, junit: Path):
        self.time = 0
        # (class name, test name without parameters, result)
        self.cases: list[tuple[str, str, str]] = []
        if not junit.is_file():
            return
        self.time = junit.stat().st_mtime
        try:
            root = ElementTree.parse(junit).getroot()
        except ElementTree.ParseError:
            # The run was aborted
            return
        for case in root.iter('testcase'):
            tags = {child.tag for child in case}
            if tags & {'failure', 'error'} or case.get('status') == 'fail':
                result = FAILED
            elif 'skipped' in tags or case.get('status') in ('notrun', 'disabled'):
                result = SKIPPED
            else:
                result = PASSED
            name = case.get('name', '').split('[', 1)[0]
            self.cases.append((case.get('classname', ''), name, result))


    def _is_current(self, path: Path) -> bool:
        return path.stat().st_mtime <= self.time


    def of_run(self, path: Path) -> str:
        if not self._is_current(path):
            return UNKNOWN
        return _combine([result for *_, result in self.cases])


    # The tests are given as in marked_tests()
    def of_tests(self, path: Path, root: Path, tests: list[str]) -> str:
        if not self._is_current(path):
            return UNKNOWN
        module = '.'.join(path.relative_to(root).with_suffix('').parts)
        # pytest names the module relative to its root folder, which can be a
        # parent of the project
        module_re = re.compile(rf'(?:.*\.)?{re.escape(module)}(?:\.(.*))?')
        results = []
        for classname, name, result in self.cases:
            match = module_re.fullmatch(classname)
            if not match:
                continue
            case = '::'.join([*(match.group(1) or '').split('.'), name]).lstrip(':')
            if any(not test or case == test or case.startswith(f'{test}::')
                   for test in tests):
                results.append(result)
        return _combine(results)
