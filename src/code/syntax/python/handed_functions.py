# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""handed_functions tells what Python does with a function that it gets.

CALLS       The functions in C that call it, and the arguments that they call.
ONLY_KEPT   These keep it or read it. The call of it comes later, if at all.
given_at    The argument of the text that gets it. The object of a method comes
            before the first place.
names_with    A name has the function too, if a line gives it the argument.
is_read     The uses that only read it: a test, a comparison, a text. Or a
            plain name gets it, and names_with follows that name.
use_of      1 use of the name. True: the line calls it. False: is_read has the
            use. A name of a function with a place: that one gets it. None: no
            line shows more, as for a field, a table and a `return`.
table_says  What the tables say. Our own lines follow what the first call gives
            back. Nobody follows it in the text of Python, so what keeps the
            function there, or is LAZY, proves nothing.
python_runs Each use counts. 1 call is enough. An inner function can run later,
            and a `lambda` too.
"""
import ast
import functools

from syntax.python.asked_methods import FREE, KEYED, LOOPED, LOOPS, QUIET, STORED, TEXTED
from syntax.python.library_answers import most_of, python_text, sent_to
from syntax.python.scopes import INNER, decorated, own_nodes, python_object
from syntax.python.value_members import KEEPS

CALLS = {'map': (0,), 'filter': (0,), 'functools.reduce': (0,), 'itertools.starmap': (0,), 'itertools.takewhile': (0,),
         'itertools.dropwhile': (0,), 'itertools.filterfalse': (0,), 'itertools.accumulate': (1, 'func'),
         'itertools.groupby': (1, 'key'), 'sorted': ('key',), 'min': ('key',), 'max': ('key',),
         'list.sort': ('key',), 're.sub': (1, 'repl'), 're.subn': (1, 'repl'), 're.Pattern.sub': (0, 'repl'),
         're.Pattern.subn': (0, 'repl')}
ONLY_KEPT = {*FREE, *LOOPS, *TEXTED, *KEEPS, 'len', 'bool', 'hash', 'issubclass', 'property', 'classmethod',
             'staticmethod', 'atexit.register', 'atexit.unregister', 'weakref.ref', 'types.MethodType',
             'functools.wraps', 'functools.update_wrapper', 'dataclasses.field'}
TAKES = *STORED, *QUIET, *KEYED, *LOOPED, 'sort'
GIVES = ast.Assign, ast.AnnAssign, ast.NamedExpr
PASSES = ast.IfExp, ast.BoolOp, ast.NamedExpr
READS = ast.Compare, ast.Expr, ast.If, ast.IfExp, ast.While, ast.Assert, ast.FormattedValue, ast.UnaryOp
ONLY_READ = {*TEXTED, 'isinstance', 'issubclass', 'callable', 'len', 'bool', 'hash', 'id', 'type', 'hasattr'}
LAZY = 'map', 'filter', 'itertools.'
WORDS = '__name__', '__qualname__', '__module__', '__doc__'
TABLES = ast.Tuple, ast.List, ast.Set, ast.Dict


def given_at(node, at):
    args = node.args
    names = [one.arg for one in (*args.posonlyargs, *args.args)]
    if isinstance(at, int):
        return names[at] if at < len(names) else args.vararg and args.vararg.arg
    return at if at in (*names, *(one.arg for one in args.kwonlyargs)) else args.kwarg and args.kwarg.arg


def names_with(node, name):
    names = [name]
    for one in names:
        for made in own_nodes(node):
            left = [made.value] if isinstance(made, GIVES) else []
            for part in left:
                left += part.values if isinstance(part, ast.BoolOp) else [part.body, part.orelse] if isinstance(
                    part, ast.IfExp) else []
            if any(isinstance(part, ast.Name) and part.id == one for part in left):
                names += [target.id for target in getattr(made, 'targets', None) or [made.target] if isinstance(
                    target, ast.Name) and target.id not in names]
    return names


def is_of_self(node):
    return ast.unparse(node).startswith('self.')


def is_read(one, above):
    if isinstance(above, GIVES):
        return not isinstance(one, TABLES) and all(
            isinstance(target, ast.Name) for target in getattr(above, 'targets', None) or [above.target])
    return isinstance(above, READS) or isinstance(above, ast.Attribute) and above.attr in WORDS


def use_of(name, node, one, parents):
    above = parents[one]
    while isinstance(above, PASSES) and one is not getattr(above, 'test', None) or isinstance(above, TABLES):
        one, above = above, parents[above]
    word = above.arg if isinstance(above, ast.keyword) else None
    call = parents[above] if word else above
    if not isinstance(call, ast.Call):
        return False if is_read(one, call) else None
    if call.func is one:
        return True
    other = sent_to(name, node, call)
    at = word or call.args.index(one)
    return (other, at, is_of_self(call.func)) if other and not isinstance(one, TABLES) else None


def text_with(name):
    made = python_object(name)
    for inner in ('.__init__', '.__new__') if isinstance(made, type) else ('',):
        node = python_text(name + inner)
        if node:
            return name + inner, node
    return name, None


def table_says(name, at, is_first):
    if name in CALLS and at in CALLS[name]:
        return True if is_first or not name.startswith(LAZY) else None
    if name in CALLS or name in ONLY_READ:
        return False
    table = name.rpartition('.')[0] in KEEPS and name.rpartition('.')[2] in TAKES
    return False if is_first and (name in ONLY_KEPT or table) else None


@functools.cache
def python_runs(name, place, is_bound):
    left, told = [(name, place, is_bound)], {False}
    for one, at, own in left:
        whole, node = text_with(one)
        row = table_says(one, at, (one, at, own) == left[0])
        if one in CALLS or one in ONLY_READ or row is False or node is None:
            told.add(row)
            continue
        first = whole != one or own and not decorated(node, 'staticmethod') or decorated(node, 'classmethod')
        given, inner = given_at(node, at + first if isinstance(at, int) else at), {*own_nodes(node)}
        names = names_with(node, given)
        nodes = [*ast.walk(node)]
        parents = {lower: each for each in nodes for lower in ast.iter_child_nodes(each)}
        inner -= {lower for each in nodes if isinstance(each, INNER) and each is not node for lower in ast.walk(each)}
        uses = [use_of(whole, node, each, parents) if each in inner else None for each in nodes
                if isinstance(each, ast.Name) and isinstance(each.ctx, ast.Load) and each.id in names]
        left += [each for each in uses if isinstance(each, tuple) and each not in left]
        told.update(each for each in uses if not isinstance(each, tuple))
        told |= set() if given else {None}
    return most_of(told)
