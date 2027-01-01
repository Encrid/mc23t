# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""library_calls tells what a method of Python calls on its own object. A class
of ours below it can have a method with that name, and then Python runs it.

OwnCalls    What the text of 1 method shows. `names` are the members of its own
            object, and `starts` the texts that begin such a name, as 'visit_'.
            `above` has the names that it takes from `super()`.
            `others` has the names on any other object. `is_loose` says that
            its own object, or a name of it, goes where no line shows the rest.
            `words` has each member that it calls, and the argument it names.
method_text The lines of a method. A method in C has none.
owners_of   The classes that state the member, in the order of the object.
member_names
            `getattr` can have a name, or a text that begins 1. A variable has
            what the lines of the method give it.
OF_OBJECT   What `object` calls. It is in C, and Python states it.
stated_names
            The names as __post_init__ that Python has for a method. Some are
            in no class. Then the text of a module in STATES has them.
asked_names What the methods of a class ask for: the texts that begin a name,
            and the arguments that they name.
asked_of_files
            The names that a module of Python asks a file of ours for. It takes
            the file out of `sys.modules`, as unittest does for `setUpModule`.
is_file     A function of the same module can also give the file, as the one
            that unittest calls before it asks for `load_tests`.
"""
import ast
import builtins
import dataclasses
import functools
import sys
import types

from syntax.python.library_answers import by_line, text_of_module, tree_of
from syntax.python.scopes import FUNCTIONS, code_object, has_module, held_member, own_nodes, python_object

OF_OBJECT = {'__str__': '__repr__', '__format__': '__str__', '__ne__': '__eq__', '__reduce_ex__': '__reduce__'}
STATES = 'dataclasses', 'enum'
LOOKS = 'getattr', 'hasattr', 'setattr', 'delattr', 'isinstance', 'super', 'type', 'id'


@dataclasses.dataclass(frozen=True)
class OwnCalls:
    names: frozenset
    starts: tuple
    above: frozenset
    others: frozenset
    is_loose: bool
    words: frozenset = frozenset()


def method_text(owner, member):
    held = vars(python_object(owner))[member]
    for part in ('__func__', 'fget', 'func', '__wrapped__'):
        held = held_member(held, part, held)
    code = code_object(held)
    node = by_line(held_member(held, '__module__')).get(code.co_firstlineno) if code else None
    return node if node and node.name == code.co_name else None


def owners_of(names, member):
    return [one for one in names if member in vars(python_object(one))]


def member_names(node, values):
    names, starts, is_loose, left = set(), set(), False, [node]
    for one in left:
        first = one
        while isinstance(first, (ast.BinOp, ast.JoinedStr)):
            first = first.left if isinstance(first, ast.BinOp) else first.values[0]
        text = first.value if isinstance(first, ast.Constant) and isinstance(first.value, str) else ''
        start = text.partition('%')[0] if first is not one else ''
        if text and first is one:
            names.add(text)
        elif start:
            starts.add(start)
        elif isinstance(one, ast.Name) and values.get(one.id):
            left += [value for value in values[one.id] if value not in left]
        else:
            is_loose = True
    return names, starts, is_loose


def values_in(nodes):
    found = {}
    for node in nodes:
        for one in node.targets if isinstance(node, ast.Assign) else ():
            if isinstance(one, ast.Name):
                found.setdefault(one.id, []).append(node.value)
    return found


@functools.cache
def calls_back(owner, member):
    if owner == 'object':
        return OwnCalls(frozenset(OF_OBJECT.get(member, '').split()), (), frozenset(), frozenset(), False)
    top = method_text(owner, member)
    if top is None:
        return None
    nodes, every = [*ast.walk(top)], [*top.args.posonlyargs, *top.args.args]
    first = every[0].arg if every and not isinstance(vars(python_object(owner))[member], staticmethod) else None
    found, looked = {'names': set(), 'above': set(), 'others': set()}, [
        node for node in nodes if isinstance(node, ast.Call) and ast.unparse(node.func) in LOOKS and node.args]
    plain = {node.value for node in nodes if isinstance(node, ast.Attribute)} | {node.args[0] for node in looked} | {
        one for node in nodes if isinstance(node, ast.Compare) and isinstance(node.ops[0], (ast.Is, ast.IsNot))
        for one in (node.left, *node.comparators)} | {one for node in looked for one in node.args[1:2]
                                                    if ast.unparse(node.func) == 'super'}
    for node in nodes:
        if isinstance(node, ast.Attribute):
            own = isinstance(node.value, ast.Name) and node.value.id == first and isinstance(node.ctx, ast.Load)
            up = isinstance(node.value, ast.Call) and ast.unparse(node.value.func) == 'super'
            found['names' if own else 'above' if up else 'others'].add(node.attr)
    told = [member_names(node.args[1], values_in(nodes)) for node in looked if ast.unparse(node.func) == 'getattr'
            and ast.unparse(node.args[0]) == first]
    is_loose = any(loose for *_, loose in told) or any(
        isinstance(node, ast.Name) and node.id == first and node not in plain for node in nodes)
    words = {(node.func.attr, one.arg) for node in nodes if isinstance(node, ast.Call) and isinstance(
        node.func, ast.Attribute) and ast.unparse(node.func.value) == first for one in node.keywords if one.arg}
    return OwnCalls(frozenset(found['names'].union(*(names for names, *_ in told))), tuple(sorted(
        {start for _, starts, _ in told for start in starts})), frozenset(found['above']), frozenset(
            found['others']), is_loose, frozenset(words))


@functools.cache
def asked_names(owner):
    rows = [row for member in vars(python_object(owner)) for row in [calls_back(owner, member)] if row]
    return tuple({start for row in rows for start in row.starts}), frozenset().union(*(row.words for row in rows))


def is_file(node, givers):
    return isinstance(node, ast.Subscript) and ast.unparse(node.value) == 'sys.modules' or isinstance(
        node, ast.Call) and ast.unparse(node.func).rpartition('.')[2] in givers


@functools.cache
def asked_of_files(top):
    made, found = python_object(top) if has_module(top) else None, set()
    for name in [one for one in sys.modules if made and (one == top or one.startswith(top + '.'))]:
        every = [one for one in ast.walk(tree_of(name)) if isinstance(one, FUNCTIONS)]
        givers = {node.name for node in every if any(
            isinstance(one, ast.Return) and is_file(one.value, ()) for one in own_nodes(node))}
        for node in every:
            nodes = [*ast.walk(node)]
            files = {one for one, values in values_in(nodes).items() if any(is_file(value, givers) for value in values)}
            found.update(one.args[1].value for one in nodes if isinstance(one, ast.Call) and len(one.args) > 1
                         and ast.unparse(one.func) == 'getattr' and ast.unparse(one.args[0]) in files
                         and isinstance(one.args[1], ast.Constant))
    return frozenset(found)


@functools.cache
def stated_names():
    found = {name for module in (builtins, types) for one in vars(module).values() if isinstance(one, type)
             for name in vars(one)}
    for name in STATES:
        nodes = [*ast.walk(ast.parse(text_of_module(python_object(name).__name__)))]
        found.update(node.attr for node in nodes if isinstance(node, ast.Attribute))
        found.update(node.value for node in nodes if isinstance(node, ast.Constant) and isinstance(node.value, str))
    return frozenset(found)
