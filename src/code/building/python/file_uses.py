# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""file_uses reads the imports of Python, and the names of the tools that a tool
starts.

imported_by  The folder where Python looks is known only in a run. So a name
             that several files can have gives all of them.
started_by   A tool that starts another one in a new process uses it too. The
             name of a tool in such a file is that use.
lost_names   A name that its module lacks, in an import or after a point.
             Only a run knows the start of the path of a module, so each
             module that ends with that path counts.
taken_by     A tool takes the module of each language by its name.
"""
import ast
import sys
from pathlib import Path

from syntax.python.imports import imported_names, module_names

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


def module_of(trees, name):
    return [tree for path, tree in trees.items() if ('/' + path).endswith('/' + name.replace('.', '/') + '.py')]


def lacks_name(modules, name):
    return modules and not any(name in module_names(tree) for tree in modules)


def lost_names(trees):
    found = []
    for path, tree in trees.items():
        modules = {}
        for node in (one for one in ast.walk(tree) if isinstance(one, ast.ImportFrom) and one.module):
            first = module_of(trees, node.module) + module_of(trees, node.module + '.' + node.names[0].name)
            if node.module.split('.')[0] not in sys.stdlib_module_names and not first:
                found.append((path, node.lineno, 'no module %s is here or in Python' % node.module))
            for alias in node.names:
                modules[alias.asname or alias.name] = module_of(trees, node.module + '.' + alias.name)
                if lacks_name(module_of(trees, node.module), alias.name):
                    found.append((path, node.lineno, '%s has no %s' % (node.module, alias.name)))
        found += [(path, node.lineno, 'no module %s is here or in Python' % alias.name) for node in ast.walk(tree)
                  if isinstance(node, ast.Import) for alias in node.names
                  if alias.name.split('.')[0] not in sys.stdlib_module_names and not module_of(trees, alias.name)]
        found += [(path, node.lineno, '%s has no %s' % (node.value.id, node.attr)) for node in ast.walk(tree)
                  if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                  and lacks_name(modules.get(node.value.id), node.attr)]
    return found


def unknown(args, paths):
    trees = {path: ast.parse((Path(args.root) / path).read_bytes()) for path in paths}
    return ['%s:%d: %s' % fault for fault in lost_names(trees)]


def library_uses(args, paths):
    return {}
