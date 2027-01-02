# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""path_order finds each sort of paths that has no key. Python compares 2 paths
of Windows with small letters, and 2 paths of Linux as they are. So such a sort
gives 2 orders, and a zip, a hash or a report then differs by the machine. A
sort needs key=Path.as_posix, or it sorts the texts of the paths.

LISTS     The methods that give the files of a folder, each one as a path.
PASSES    A function that gives the same things again.
is_paths  A name counts too, if its function gave it such a list. If a
          comprehension takes a text of each path, it gives texts. A list that
          another function gives is not seen.
"""
import ast
import importlib
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / 'src' / 'code'
LISTS, ORDERS = {'glob', 'rglob', 'iterdir'}, {'sorted', 'min', 'max'}
PASSES = {'list', 'tuple', 'set', 'frozenset', 'reversed', 'filter', 'iter', *ORDERS}
WHOLE = (ast.List, ast.Tuple, ast.Set, ast.Starred, ast.IfExp, ast.BinOp, ast.BoolOp)
DRAWN = (ast.GeneratorExp, ast.ListComp, ast.SetComp)


def bare_names(node):
    return {one.id for one in (node.elts if isinstance(node, ast.Tuple) else [node]) if isinstance(one, ast.Name)}


def inner_nodes(node, given):
    if isinstance(node, DRAWN):
        return [one.iter for one in node.generators if bare_names(one.target) & bare_names(node.elt)]
    if isinstance(node, ast.Call):
        return node.args if getattr(node.func, 'id', '') in PASSES else []
    if isinstance(node, ast.Name):
        return given.pop(node.id, [])
    return list(ast.iter_child_nodes(node)) if isinstance(node, WHOLE) else []


def is_paths(nodes, given):
    left = [*nodes]
    while left:
        node = left.pop()
        if isinstance(node, ast.Call) and getattr(node.func, 'attr', '') in LISTS:
            return True
        left += inner_nodes(node, given)
    return False


def values_by_name(scope):
    found = {}
    for node in ast.walk(scope):
        for target in node.targets if isinstance(node, ast.Assign) else ():
            if isinstance(target, ast.Name):
                found.setdefault(target.id, []).append(node.value)
    return found


def lone_sorts(tree):
    for scope in (one for one in ast.walk(tree) if isinstance(one, (ast.Module, ast.FunctionDef))):
        given = values_by_name(scope) if isinstance(scope, ast.FunctionDef) else {}
        for node in ast.walk(scope):
            if isinstance(node, ast.Call) and getattr(node.func, 'id', '') in ORDERS and not any(
                    one.arg == 'key' for one in node.keywords) and is_paths(node.args, {**given}):
                yield node.lineno


def main():
    sys.path.insert(0, str(TOOLS))
    report, options = importlib.import_module('core.report').report, importlib.import_module('core.arguments')
    root = options.arguments(*options.FOR_CHECKS).root
    folders = [root / name for name in ('src/code', 'tools', 'tests')]
    paths = ['project.py'] + sorted(
        path.relative_to(root).as_posix() for folder in folders for path in folder.rglob('*.py'))
    faults = ['%s:%d: this sort of paths has 1 order on Windows and another on Linux: give it key=Path.as_posix' % (
        path, line) for path in paths
              for line in sorted({*lone_sorts(ast.parse((root / path).read_text(encoding='utf-8')))})]
    sys.exit(report(faults, len(paths), 'files'))


if __name__ == '__main__':
    main()
