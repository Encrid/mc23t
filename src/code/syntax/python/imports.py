# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""imports finds the modules of Python that a file imports, and what they import
in turn. A build step that runs a script has them as inputs.

imported_names  It parses the bytes, so a coding line does no harm. A file that
                does not parse imports nothing.
all_statements  An import is one, so no expression is read.
reached_modules It follows import a.b and from a import b. It does not follow
                from . import b, or python -m.
"""
import ast
import functools
from pathlib import Path

PARTS = ast.stmt, ast.excepthandler, ast.match_case


def all_statements(node):
    left = [node]
    while left:
        one = left.pop()
        if isinstance(one, PARTS):
            yield one
        left += reversed([inner for inner in ast.iter_child_nodes(one) if isinstance(inner, PARTS)])


def imported_names(path):
    try:
        found = list(all_statements(ast.parse(path.read_bytes())))
    except (SyntaxError, ValueError):
        return []
    names = [alias.name for node in found if isinstance(node, ast.Import) for alias in node.names]
    taken = [node for node in found if isinstance(node, ast.ImportFrom) and node.module]
    return names + [node.module for node in taken] + [
        '%s.%s' % (node.module, alias.name) for node in taken for alias in node.names]


def module_files(base, name):
    parts = name.split('.')
    packages = [base.joinpath(*parts[:count], '__init__.py') for count in range(1, len(parts) + 1)]
    return [path for path in [base.joinpath(*parts[:-1], parts[-1] + '.py')] + packages if path.is_file()]


@functools.cache
def reached_modules(start, base=None):
    found, waiting, base = set(), [Path(start)], Path(base or Path(start).parent)
    while waiting:
        path = waiting.pop()
        if path.as_posix() in found or not path.is_file():
            continue
        found.add(path.as_posix())
        waiting += [file for name in imported_names(path) for file in module_files(base, name)]
    return sorted(found)


def own_names(tree):
    names = {node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names.update((alias.asname or alias.name).split('.')[0] for alias in node.names)
    return names


def module_names(tree):
    return own_names(tree) | {name.id for node in ast.walk(tree) if isinstance(node, (ast.Assign, ast.For, ast.If))
                              for name in ast.walk(node) if isinstance(name, ast.Name)
                              and isinstance(name.ctx, ast.Store)}
