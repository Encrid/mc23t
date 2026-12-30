# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""python_style checks the rules P2 to P7 of the tools in Python. Its faults name
the rule.

again_of         The second definition of a name hides the first, and Python
                 says nothing.
undefined_of     Python looks for a name only when it runs the line.
missing_names    A name that its module does not have, in an import or after a
                 point. Only a run knows the start of the path of a module, so
                 each module that ends with that path counts.
unique_of        A name that 2 tools have means 2 things to a reader. The
                 module of each language has the same names on purpose.
shadows_of       A variable with the name of a function or an import hides
                 it, also outside of each function.
calls_of         A file that is opened with no encoding has another text on
                 another system.
is_system_test   An import can stand in an if that asks for the system.
"""
import ast
import builtins
import collections
import re
import symtable
import sys

from core.arguments import arguments
from core.file_classes import CODE, none_of, taken
from core.languages import LANGUAGES
from core.report import report
from core.settings import config_of

DEFINED = {ast.FunctionDef: 'function', ast.AsyncFunctionDef: 'function', ast.ClassDef: 'class'}
ROLES = ('main', 'faults')
LOWER = re.compile(r'(?:_?[a-z][a-z0-9_]*|_)\Z')
UPPER = re.compile(r'_?[A-Z][A-Z0-9_]*\Z')
CLASS = re.compile(r'_?[A-Z][A-Za-z0-9]*\Z')
SPECIAL = re.compile(r'__[a-z]+__\Z')
TEXT = ('open', 'read_text', 'write_text')
READS = ((CODE,), ('python',))


def lines_of(text, limits):
    found = [(n, 'P2', 'the line is %d columns, and %d is the most' % (len(line), limits['columns']))
             for n, line in enumerate(text.split('\n'), 1) if len(line) > limits['columns']]
    return found


def sizes_of(tree, limits):
    return [(node.lineno, 'P3', "'%s' is %d lines, and %d is the most"
             % (node.name, node.end_lineno - node.lineno + 1, limits['lines']))
            for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.end_lineno - node.lineno + 1 > limits['lines']]


def is_system_test(node):
    return isinstance(node, ast.If) and 'os.name' in ast.unparse(node.test) or \
        isinstance(node, ast.If) and 'sys.platform' in ast.unparse(node.test)


def imports_of(tree):
    found, top, code = [], set(), False
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            top.add(node)
            found += [(node.lineno, 'P4', 'an import after the code')] if code else []
        elif is_system_test(node) and all(isinstance(one, (ast.Import, ast.ImportFrom))
                                          for one in node.body + node.orelse):
            top.update(node.body + node.orelse)
        elif node is not tree.body[0] or not ast.get_docstring(tree):
            code = True
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)) and node not in top:
            found.append((node.lineno, 'P4', 'an import that is not at the top of the file'))
        if isinstance(node, ast.ImportFrom) and any(alias.name == '*' for alias in node.names):
            found.append((node.lineno, 'P4', 'an import of *'))
    return found + order_of([node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom))])


def order_of(nodes):
    names = [(node.lineno, node.module if isinstance(node, ast.ImportFrom) else node.names[0].name) for node in nodes]
    keys = [(0 if name.split('.')[0] in sys.stdlib_module_names else 1, isinstance(node, ast.ImportFrom), name)
            for node, (_, name) in zip(nodes, names)]
    return [(line, 'P4', 'the import of %s is out of order' % name)
            for (line, name), key, last in zip(names[1:], keys[1:], keys) if key < last]


def names_of(tree):
    found = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not (LOWER.match(node.name)
                                                                            or SPECIAL.match(node.name)):
            found.append((node.lineno, 'P5', "the function '%s' is not in lowercase words" % node.name))
        if isinstance(node, ast.ClassDef) and not CLASS.match(node.name):
            found.append((node.lineno, 'P5', "the class '%s' is not in capitalized words" % node.name))
        if isinstance(node, ast.arg) and not LOWER.match(node.arg):
            found.append((node.lineno, 'P5', "the argument '%s' is not in lowercase words" % node.arg))
    for node in tree.body:
        for target in node.targets if isinstance(node, ast.Assign) else []:
            found += [(node.lineno, 'P5', "the name '%s' of the module is not in uppercase words" % name.id)
                      for name in ast.walk(target) if isinstance(name, ast.Name) and not UPPER.match(name.id)]
    return found


def scopes(table):
    return [table] + [one for child in table.get_children() for one in scopes(child)]


def used_names(text, tree):
    top = symtable.symtable(text, 'tool', 'exec')
    lines = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            lines.setdefault(node.id, node.lineno)
    used = {one.get_name() for scope in scopes(top) for one in scope.get_symbols()
            if one.is_referenced() and (scope is top or one.is_global())}
    return used, {one.get_name() for one in top.get_symbols() if one.is_assigned() or one.is_imported()
                  or one.is_namespace()}, lines


def undefined_of(text, tree):
    used, defined, lines = used_names(text, tree)
    known = defined | set(dir(builtins)) | {'__file__', '__name__', '__doc__'}
    found = [(lines.get(name, 1), 'P6', "the name '%s' is not defined" % name) for name in used - known]
    for node in ast.walk(tree):
        for alias in node.names if isinstance(node, (ast.Import, ast.ImportFrom)) else []:
            name = (alias.asname or alias.name).split('.')[0]
            found += [] if name in used else [(node.lineno, 'P4', "nothing uses the import '%s'" % name)]
    return found


def module_names(tree):
    return own_names(tree) | {name.id for node in ast.walk(tree) if isinstance(node, (ast.Assign, ast.For, ast.If))
                              for name in ast.walk(node) if isinstance(name, ast.Name)
                              and isinstance(name.ctx, ast.Store)}


def module_of(trees, name):
    return [tree for path, tree in trees.items() if ('/' + path).endswith('/' + name.replace('.', '/') + '.py')]


def lacks_name(modules, name):
    return modules and not any(name in module_names(tree) for tree in modules)


def missing_names(trees):
    found, folders = [], {name for path in trees for name in path.split('/')[:-1]} - set(sys.stdlib_module_names)
    for path, tree in trees.items():
        modules = {}
        for node in (one for one in ast.walk(tree) if isinstance(one, ast.ImportFrom) and one.module):
            first = module_of(trees, node.module) + module_of(trees, node.module + '.' + node.names[0].name)
            if node.module.split('.')[0] in folders and not first:
                found.append((path, node.lineno, 'P4', 'no module %s is there' % node.module))
            for alias in node.names:
                modules[alias.asname or alias.name] = module_of(trees, node.module + '.' + alias.name)
                if lacks_name(module_of(trees, node.module), alias.name):
                    found.append((path, node.lineno, 'P4', '%s has no %s' % (node.module, alias.name)))
        found += [(path, node.lineno, 'P4', '%s has no %s' % (node.value.id, node.attr)) for node in ast.walk(tree)
                  if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                  and lacks_name(modules.get(node.value.id), node.attr)]
    return found


def own_names(tree):
    names = {node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names.update((alias.asname or alias.name).split('.')[0] for alias in node.names)
    return names


def shadows_of(tree):
    names = own_names(tree)
    given = {(node.arg, node.lineno) for node in ast.walk(tree) if isinstance(node, ast.arg)}
    given |= {(node.id, node.lineno) for node in ast.walk(tree)
              if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}
    return [(line, 'P6', "'%s' takes the name of a function or an import of the module" % name)
            for name, line in sorted(given) if name in names]


def calls_of(tree):
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            found.append((node.lineno, 'P7', 'an except that names no error'))
        if not isinstance(node, ast.Call):
            continue
        words = {keyword.arg: keyword.value for keyword in node.keywords}
        if 'shell' in words:
            found.append((node.lineno, 'P7', 'a call with shell'))
        name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, 'id', '')
        builtin = isinstance(node.func, ast.Name) or name != 'open'
        mode = node.args[1] if name == 'open' and len(node.args) > 1 else words.get('mode')
        texts = [one.value for one in ast.walk(mode) if isinstance(one, ast.Constant)
                 and isinstance(one.value, str)] if mode else []
        binary = bool(texts) and all('b' in str(one) for one in texts)
        if name in TEXT and builtin and 'encoding' not in words and not binary:
            found.append((node.lineno, 'P7', "a call of %s that states no encoding" % name))
    return found


def again_of(tree):
    found = []
    for node in ast.walk(tree):
        for body in (getattr(node, field, None) for field in ('body', 'orelse', 'finalbody')):
            first = {}
            for child in body if isinstance(body, list) else []:
                if type(child) in DEFINED and child.name in first:
                    found.append((child.lineno, 'P6', 'the %s %s is defined again, first at line %d'
                                  % (DEFINED[type(child)], child.name, first[child.name])))
                if type(child) in DEFINED:
                    first.setdefault(child.name, child.lineno)
    return found


def shared_name(path):
    return '/'.join('*' if name in LANGUAGES else name for name in path.split('/'))


def unique_of(trees):
    where = collections.defaultdict(list)
    for path, tree in trees.items():
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name not in ROLES:
                where[node.name].append((path, node.lineno))
    return [(path, line, 'P6', "the function '%s' is also a function of %s" % (name, ', '.join(
        other for other, _ in places if other != path))) for name, places in where.items()
        if len({shared_name(path) for path, _ in places}) > 1
        for path, line in places]


def main():
    args = arguments()
    root = args.root
    config = config_of(root)
    limits = config['style']['python']
    paths = taken(root, *READS)
    trees, found = {}, []
    for path in paths:
        text = (root / path).read_text(encoding='utf-8').replace('\r\n', '\n')
        tree = trees[path] = ast.parse(text)
        found += [(path,) + fault for fault in lines_of(text, limits) + sizes_of(tree, limits)
                  + imports_of(tree) + names_of(tree) + shadows_of(tree) + again_of(tree) + calls_of(tree)
                  + undefined_of(text, tree)]
    found += unique_of(trees) + missing_names(trees)
    report(['%s:%d: %s %s' % fault for fault in sorted(found)], len(paths), absent=none_of(READS[1]))
