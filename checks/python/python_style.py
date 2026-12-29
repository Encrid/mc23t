# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import ast
import collections
import fnmatch
import re
import sys

from core import check_exceptions
from core.arguments import arguments
from core.files import ours
from core.report import report
from core.settings import config_of

RULES = ('P2', 'P3', 'P4', 'P5', 'P6', 'P7', 'P8')
DEFINED = {ast.FunctionDef: 'function', ast.AsyncFunctionDef: 'function', ast.ClassDef: 'class'}
ROLES = ('main', 'faults', 'excused')
LOWER = re.compile(r'(?:_?[a-z][a-z0-9_]*|_)\Z')
UPPER = re.compile(r'_?[A-Z][A-Z0-9_]*\Z')
CLASS = re.compile(r'_?[A-Z][A-Za-z0-9]*\Z')
SPECIAL = re.compile(r'__[a-z]+__\Z')
TEXT = ('open', 'read_text', 'write_text')
PLACES = ('tools/*.py',)
ROW = re.compile(r'^(?:\| `|#+ `?)([A-Za-z_0-9]+)(?:\(|`? *$)', re.M)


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


def own_names(tree):
    names = {node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names.update((alias.asname or alias.name).split('.')[0] for alias in node.names)
    return names


def shadows_of(tree):
    names, found = own_names(tree), []
    for function in ast.walk(tree):
        if not isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        local = {(node.arg, node.lineno) for node in ast.walk(function.args) if isinstance(node, ast.arg)}
        local |= {(node.id, node.lineno) for node in ast.walk(function)
                  if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}
        found += [(line, 'P6', "'%s' takes the name of a function or an import of the module" % name)
                  for name, line in sorted(local) if name in names]
    return sorted(set(found))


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


def unique_of(trees):
    where = collections.defaultdict(list)
    for path, tree in trees.items():
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name not in ROLES:
                where[node.name].append((path, node.lineno))
    return [(path, line, 'P6', "the function '%s' is also a function of %s" % (name, ', '.join(
        other for other, _ in places if other != path))) for name, places in where.items() if len(dict(places)) > 1
        for path, line in places]


def documented(root, path, tree):
    doc = root / '.toolchain/docs' / (path.rpartition('/')[2] + '.md')
    if not doc.is_file():
        return []
    rows = set(ROW.findall(doc.read_text(encoding='utf-8')))
    return [(node.lineno, 'P8', "'%s' has no row in %s" % (node.name, doc.relative_to(root).as_posix()))
            for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name not in rows]


def main():
    args = arguments()
    root = args.root
    config = config_of(root)
    limits = config['style']['python']
    places = limits.get('places', PLACES)
    files = ours(root)
    paths = sorted(path for path in files if any(fnmatch.fnmatchcase(path, place) for place in places))
    lost = ['[style.python] places names no file: %s' % place for place in limits.get('places', [])
            if not fnmatch.filter(files, place)]
    trees, found = {}, []
    for path in paths:
        text = (root / path).read_text(encoding='utf-8').replace('\r\n', '\n')
        tree = trees[path] = ast.parse(text)
        found += [(path,) + fault for fault in lines_of(text, limits) + sizes_of(tree, limits)
                  + imports_of(tree) + names_of(tree) + shadows_of(tree) + again_of(tree) + calls_of(tree)
                  + documented(root, path, tree)]
    found += unique_of(trees)
    entries = [entry for entry in check_exceptions.entries_of(config, 'style', root) if entry.get('rule') in RULES]
    listed, wrong = check_exceptions.listed(entries, 'style', RULES)
    kept = ['%s:%d: %s %s' % fault for fault in sorted(found)
            if not check_exceptions.excused(listed, fault[2], fault[0])]
    report(lost + kept + wrong + check_exceptions.stale(listed), len(paths))
