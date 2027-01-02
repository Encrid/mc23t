# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""python_style checks the rules P2 to P9 of the tools and the tests in Python.
Its faults name the rule. Python has no page, so the rules stand here.

P2  A line has a most number of columns, and [style.python] gives it.
P3  A function has a most number of lines, from the same table.
P4  The imports stand at the top of the file and in their order: first those of
    Python, then ours, and `import` before `from`. Each one is used, and none
    takes all names.
P5  A function and an argument have a name in lowercase words, and a class one
    in capitalized words. A name of the module has uppercase words. A name that
    a class of Python above ours states or asks for is right in each form. The
    same holds for a name that a module of Python asks our file for.
    If no line shows a class above ours, the name is only counted.
P6  A name means 1 thing: it is there, it is defined 1 time, and nothing hides
    it. The files of the systems have the same functions. Python can ask each
    file for the same name.
P7  A call starts no shell, a text states its encoding, and an `except` names
    its error.
P8  No function can reach itself, also not through others, through `yield` or
    through a function that it hands to a call. A loop with a list of its own
    does the work.
P9  A call that gives a value never stands alone. The value is used, or the
    function gives nothing, or a function of ours takes it and stops the tool.
    The other way is a fault too: a call that gives nothing has no answer to
    use.
    P8 and P9 tell only what the lines prove. What no line shows is counted and
    printed, and a count is no promise.

again_of         The second definition of a name hides the first, and Python
                 says nothing.
undefined_of     Python looks for a name only when it runs the line. The
                 compiler adds names of its own, and no line has them. It does
                 not tell each name in a comprehension outside of functions.
unique_of        A name that 2 tools have means 2 things to a reader. The
                 module of each language or system has the same names. A file
                 of the tests is a program of its own. It counts only if 2 or
                 more files import it, and beside the other files of this kind.
lone_of          The files of the systems, as windows.py and posix.py, have the
                 same functions. Else a tool stops on 1 system only. A function
                 that its file alone uses starts with _.
shadows_of       A variable with the name of a function or an import hides
                 it, also outside of each function.
broken_types     The type of an argument, a name or an answer can be a text.
                 Python reads it only if somebody asks. A text in `Literal` is
                 a value. So is each part of `Annotated` after the first.
calls_of         A file that is opened with no encoding has another text on
                 another system. So has the output of a program. A program is a
                 call of subprocess, also under another name of an import.
is_system_test   An import can stand in an if that asks for the system.
"""
import ast
import builtins
import collections
import functools
import itertools
import re
import symtable
import sys

from core.arguments import arguments
from core.file_classes import CODE, TEST, none_of, taken
from core.languages import LANGUAGES
from core.report import report
from core.settings import config_of, tools_table
from syntax.python.dropped_results import lone_calls
from syntax.python.function_calls import Calls, function_circles, told_always
from syntax.python.imports import own_names
from syntax.python.library_calls import asked_names, asked_of_files, owners_of, stated_names
from syntax.python.scopes import found_by, imports_in, modules_of, own_nodes

DEFINED = {ast.FunctionDef: 'function', ast.AsyncFunctionDef: 'function', ast.ClassDef: 'class'}
ROLES = ('main', 'faults')
SYSTEMS = {row['system'] + '.py' for row in tools_table()['targets'].values()}
LOWER = re.compile(r'(?:_?[a-z][a-z0-9_]*|_)\Z')
UPPER = re.compile(r'_?[A-Z][A-Z0-9_]*\Z')
CLASS = re.compile(r'_?[A-Z][A-Za-z0-9]*\Z')
SPECIAL, WORDS = re.compile(r'__[a-z]+__\Z'), re.compile(r'__[a-z_]+__\Z')
TEXT = ('open', 'read_text', 'write_text')
STARTS = ('run', 'Popen', 'call', 'check_call', 'check_output')
READS = ((CODE, TEST), ('python',))
CIRCLE = "'%s' can reach itself: use a loop%s"
UNTOLD = 'calls that no line explains: %d. No line shows which function runs there\n' \
    'places that could run a function of ours: %d. No line shows if they do\n' \
    'calls that stand alone, and no line shows what they give: %d\n' \
    'names below a class that no line shows: %d. No line shows if that class asks for them'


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
    names = [(node.lineno, '.' * node.level + (node.module or '') if isinstance(node, ast.ImportFrom)
              else node.names[0].name) for node in nodes]
    keys = [(0 if name.split('.')[0] in sys.stdlib_module_names else 1, isinstance(node, ast.ImportFrom), name)
            for node, (_, name) in zip(nodes, names)]
    return [(line, 'P4', 'the import of %s is out of order' % name)
            for (line, name), key, last in zip(names[1:], keys[1:], keys) if key < last]


def names_of(tree):
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and not CLASS.match(node.name):
            found.append((node.lineno, 'P5', "the class '%s' is not in capitalized words" % node.name))
    for node in tree.body:
        given = node.targets if isinstance(node, ast.Assign) else []
        for target in [node.target] if isinstance(node, ast.AnnAssign) else given:
            found += [(node.lineno, 'P5', "the name '%s' of the module is not in uppercase words" % name.id)
                      for name in ast.walk(target) if isinstance(name, ast.Name) and isinstance(name.ctx, ast.Store)
                      and not UPPER.match(name.id)]
    return found


def scopes(table):
    found, left = [], [table]
    while left:
        found.append(left.pop())
        left += found[-1].get_children()
    return found


def used_names(text, tree):
    top = symtable.symtable(text, 'tool', 'exec')
    lines = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id not in lines:
            lines[node.id] = node.lineno
    used = {one.get_name() for scope in scopes(top) for one in scope.get_symbols()
            if one.is_referenced() and (scope is top or one.is_global())}
    defined = {one.get_name() for one in top.get_symbols() if one.is_assigned() or one.is_imported()
               or one.is_namespace()}
    alone = {node.id for node in own_nodes(tree) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)}
    return used | alone.intersection(top.get_identifiers()), defined, lines


def undefined_of(text, tree):
    used, defined, lines = used_names(text, tree)
    known = defined | set(dir(builtins)) | {'__file__', '__name__', '__doc__'}
    found = [(lines[name], 'P6', "the name '%s' is not defined" % name) for name in used - known if name in lines]
    for node in ast.walk(tree):
        for alias in node.names if isinstance(node, (ast.Import, ast.ImportFrom)) else []:
            name = (alias.asname or alias.name).split('.')[0]
            found += [] if name in used else [(node.lineno, 'P4', "nothing uses the import '%s'" % name)]
    return found


def shadows_of(tree):
    names = own_names(tree)
    given = {(node.arg, node.lineno) for node in ast.walk(tree) if isinstance(node, ast.arg)}
    given |= {(node.id, node.lineno) for node in ast.walk(tree)
              if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}
    return [(line, 'P6', "'%s' takes the name of a function or an import of the module" % name)
            for name, line in sorted(given) if name in names]


def subprocess_names(tree):
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {(alias.asname or alias.name, start) for alias in node.names if alias.name == 'subprocess'
                      for start in STARTS}
        if isinstance(node, ast.ImportFrom) and node.module == 'subprocess' and not node.level:
            names |= {(None, alias.asname or alias.name) for alias in node.names if alias.name in STARTS}
    return names


def calls_of(tree):
    found, starts = [], subprocess_names(tree)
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
        owner = getattr(getattr(node.func, 'value', None), 'id', None)
        if (owner, name) in starts and {'text', 'universal_newlines'} & set(words) and 'encoding' not in words:
            found.append((node.lineno, 'P7', 'a program whose text has no stated encoding'))
    return found


def is_asked(path, name, trees):
    return any(name in asked_of_files(one) for one in modules_of(path, trees))


def cased_names(calls, trees):
    found, counted, every = [], [], [(path, node) for path, tree in trees.items() for node in ast.walk(tree)]
    for path, node in every:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue
        name, line, above = getattr(node, 'name', '_'), node.lineno, calls.python_above(node)
        told = counted if calls.is_open(node) else found
        starts, words = zip(*map(asked_names, above)) if above else ((), ())
        if not (LOWER.match(name) or SPECIAL.match(name) or owners_of(above, name) or name.startswith(
                tuple(itertools.chain(*starts))) or WORDS.match(name) and name in stated_names()
                or node in trees[path].body and is_asked(path, name, trees)):
            told.append((path, line, 'P5', "the function '%s' is not in lowercase words" % name))
        told += [(path, one.lineno, 'P5', "the argument '%s' is not in lowercase words" % one.arg)
                 for one in ast.iter_child_nodes(node.args)
                 if isinstance(one, ast.arg) and not LOWER.match(one.arg)
                 and not any((name, one.arg) in each for each in words)]
    return found, counted


def broken_types(tree):
    left, found = [(stated_type(node), None) for node in ast.walk(tree) if stated_type(node)], []
    for node, line in left:
        line = line or node.lineno
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            try:
                left.append((ast.parse(node.value, mode='eval').body, line))
            except SyntaxError:
                found.append((line, 'P6', 'the type %r cannot be read' % node.value))
            continue
        name = ast.unparse(node.value).rpartition('.')[2] if isinstance(node, ast.Subscript) else ''
        parts = [node.slice] if name else ast.iter_child_nodes(node)
        parts = node.slice.elts[:1] if name == 'Annotated' and isinstance(node.slice, ast.Tuple) else parts
        left += [(one, line) for one in parts if name != 'Literal' and isinstance(one, ast.expr)]
    return found


def stated_type(node):
    return getattr(node, 'returns', None) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) else \
        node.annotation if isinstance(node, (ast.arg, ast.AnnAssign)) else None


def again_of(tree):
    found = []
    for node in ast.walk(tree):
        for body in (getattr(node, field, None) for field in ('body', 'orelse', 'finalbody')):
            first = {}
            for child in body if isinstance(body, list) else []:
                if type(child) in DEFINED and child.name in first:
                    found.append((child.lineno, 'P6', 'the %s %s is defined again, first at line %d'
                                  % (DEFINED[type(child)], child.name, first[child.name])))
                elif type(child) in DEFINED:
                    first[child.name] = child.lineno
    return found


def shared_name(path):
    return '/'.join('*' if name in LANGUAGES or name in SYSTEMS else name for name in path.split('/'))


def is_double(places):
    return len({shared_name(path) for path, _ in places}) > 1


def unique_of(some, trees):
    where = collections.defaultdict(list)
    for path, tree in some.items():
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name not in ROLES:
                where[node.name].append((path, node.lineno))
    left = {name: [(path, line) for path, line in places if not is_asked(path, name, trees)]
            for name, places in where.items() if is_double(places)}
    return [(path, line, 'P6', "the function '%s' is also a function of %s" % (name, ', '.join(
        other for other, _ in places if other != path)))
        for name, places in left.items() if is_double(places) for path, line in places]


def shared_of(trees):
    users = collections.Counter(file for path, tree in trees.items() for file in {
        found_by(path, node, alias, trees)[0] for node, alias in imports_in(tree)} - {None, path})
    return [path for path, count in users.items() if count > 1]


def lone_of(trees):
    folders = collections.defaultdict(dict)
    for path, tree in trees.items():
        folder, _, name = path.rpartition('/')
        if name in SYSTEMS:
            folders[folder][name] = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)
                                     and not node.name.startswith('_')}
    return [('%s/%s' % (folder, name), 1, 'P6', "it has no function '%s', and the file of a different system has it"
             % lone) for folder, files in folders.items() if len(files) > 1 for name, names in files.items()
            for lone in sorted(set().union(*files.values()) - names)]


def circles_told(calls):
    found = []
    for circle in function_circles(calls):
        first, *others = [name for _, name, _ in circle]
        way = ''.join(', through %s' % name for name in others)
        found.append((circle[0][0], calls.line_of(circle[0]), 'P8', CIRCLE % (first, way)))
    return found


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
                  + broken_types(tree) + undefined_of(text, tree)]
    calls = Calls(trees)
    tools = {path: trees[path] for path in taken(root, (CODE,), READS[1])}
    shared = {path: trees[path] for path in shared_of(trees) if path not in tools}
    found += unique_of(tools, trees) + unique_of(shared, trees) + lone_of(trees) + circles_told(calls)
    (dropped, unshown), (named, uncertain) = told_always(calls, lone_calls), told_always(
        calls, functools.partial(cased_names, trees=trees))
    found += named + [(path, line, 'P9', what) for path, line, what in dropped]
    print(UNTOLD % (len(list(calls.untold())), len(list(calls.blind())), len(unshown), len(uncertain)))
    report(['%s:%d: %s %s' % fault for fault in sorted(found)], len(paths), absent=none_of(READS[1]))
