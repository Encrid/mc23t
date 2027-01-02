# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""unused_code finds each function, class and constant of the tools that no code
uses. A test that uses it does not count, since it would keep dead code.

names_made
         The names at the top of a file. A function that only calls itself is
         unused.
used     Another file uses a name by an import, as an attribute, or in a text.
         A text counts, since getattr takes one. The header of a file does not.
"""
import ast
import importlib
import re
import sys
from collections import Counter
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / 'src' / 'code'


def names_made(statement):
    if isinstance(statement, (ast.FunctionDef, ast.ClassDef)):
        return [statement.name]
    targets = statement.targets if isinstance(statement, ast.Assign) else [getattr(statement, 'target', None)]
    return [node.id for target in targets if target for node in ast.walk(target) if isinstance(node, ast.Name)]


def used(statement):
    near, far = set(), set()
    for node in ast.walk(statement):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            near.add(node.id)
        elif isinstance(node, ast.Attribute):
            far.add(node.attr)
        elif isinstance(node, ast.ImportFrom):
            far.update(one.name for one in node.names)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            far.update(re.findall(r'\w+', node.value))
    return near, far


def main():
    sys.path.insert(0, str(TOOLS))
    report, options = importlib.import_module('core.report').report, importlib.import_module('core.arguments')
    root = options.arguments(*options.FOR_CHECKS).root
    found_in = (root / 'tools').glob('*.py'), (root / 'src' / 'code').rglob('*.py')
    paths = [root / 'project.py'] + [path for found in found_in for path in sorted(found, key=Path.as_posix)]
    files = {}
    for path in paths:
        body = ast.parse(path.read_text(encoding='utf-8')).body
        files[path] = [(one, *used(one)) for one in body[bool(body and isinstance(body[0], ast.Expr)):]]
    far, faults = Counter(word for body in files.values() for *_, words in body for word in words), []
    for path, body in files.items():
        near = Counter(word for _, words, _ in body for word in words)
        faults += ['%s:%d: no code uses %s: remove it' % (path.relative_to(root).as_posix(), one.lineno, name)
                   for one, own, others in body for name in names_made(one)
                   if near[name] == (name in own) and far[name] == (name in others)]
    sys.exit(report(faults, len(files), 'files'))


if __name__ == '__main__':
    main()
