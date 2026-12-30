# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""file_uses reads the imports of Python, and the names of the tools that a tool
starts.

imported_by  The folder where Python looks is known only in a run. So a name
             that several files can have gives all of them.
started_by   A tool that starts another one in a new process uses it too. The
             name of a tool in such a file is that use.
taken_by     A tool takes the module of each language by its name.
"""
import ast

from syntax.python.imports import imported_names

STARTS, TAKES = 'tool_command', 'language_module'


def imported_by(root, path, known):
    names = sorted({'/' + name.replace('.', '/') + '.py' for name in imported_names(root / path)})
    found = [tuple(sorted(one for one in known if ('/' + one).endswith(name))) for name in names]
    return [one for one in found if one]


def started_by(root, path, known):
    tree = ast.parse((root / path).read_bytes())
    said = taken_by(tree)
    if any(isinstance(node, ast.Name) and node.id == STARTS for node in ast.walk(tree)):
        said |= {node.value for node in ast.walk(tree) if isinstance(node, ast.Constant)}
    return [(name,) for name in sorted(known) if name.endswith('.py') and name.rpartition('/')[2][:-3] in said]


def taken_by(tree):
    return {word.value for node in ast.walk(tree) if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name) and node.func.id == TAKES
            for word in node.args if isinstance(word, ast.Constant)}


def file_uses(args, paths, known):
    return {path: imported_by(args.root, path, known) + started_by(args.root, path, known) for path in paths}
