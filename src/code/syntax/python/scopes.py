# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""scopes tells what each function, class and file of Python has of its own.

own_nodes   The parts of a function, without those of a function or a class in
            it. These have their own row.
scope_nodes The same parts, and without those of a lambda. The inner ones
            come first. The decorators and the usual values of an inner
            function belong to the outer one, which runs them.
names_of_scope
            The names that a function sets, and those that it says are not its
            own. Such a name has no meaning from outside there.
loop_names  A name that a comprehension sets is not the one of outside. The
            iterable of its first loop still sees the outer one.
found_by    An import can start from the folder of its file. A name can also
            come from the __init__.py of a folder, before a file of that name.
modules_of  What a file imports from Python, also through a file of ours.
python_object
            It imports only what Python itself has, and no other library. A
            file of the project can have the same name, so the file must stand
            below the folder of Python.
is_shown    This Python has the class. One of a different version or system is
            not shown, so nobody knows its methods and what stands above it.
python_order
            The keys of a class of Python and of those above it, by the words
            of Python itself. It stands in the order of a class of ours too.
ends_at     A method of Python that calls `super()` goes on to ours. So does
            each `__init_subclass__`.
goes_on     The class has such a method, or nobody can see if it has one.
held_member   An object of Python can refuse the question for a name, or answer
            it with anything. So no answer ends the check.
without_slices
            What `__getitem__` gives for an index, and not for a slice.
is_there    A name of a different library, or of one that this system lacks, is
            there if it is short. A loop could make a longer one with no end.
CLASS       A class of Python, or 1 of its functions with a small letter that
            make an object.
"""
import ast
import builtins
import contextlib
import functools
import importlib.util
import re
import sys
import types
from pathlib import Path

FUNCTIONS = ast.FunctionDef, ast.AsyncFunctionDef
SCOPES = (*FUNCTIONS, ast.ClassDef)
INNER = (*SCOPES, ast.Lambda)
CLASS = re.compile(r'(?:^|\.)([A-Z][A-Za-z]*|(de)?compressobj|popen|signature)$')
DEEP, PYTHON = 6, ''


@functools.cache
def own_nodes(top):
    left, found = list(ast.iter_child_nodes(top)), []
    while left:
        node = left.pop()
        found.append(node)
        if not isinstance(node, SCOPES):
            left += ast.iter_child_nodes(node)
    return tuple(found)


def outside_of(node):
    if isinstance(node, ast.ClassDef):
        return [*node.decorator_list, *node.bases, *node.keywords]
    given = [*node.args.defaults, *(one for one in node.args.kw_defaults if one)]
    return given if isinstance(node, ast.Lambda) else [*node.decorator_list, *given]


def scope_nodes(top):
    left, found = [top.body] if isinstance(top, ast.Lambda) else list(top.body), []
    while left:
        node = left.pop()
        found.append(node)
        left += outside_of(node) if isinstance(node, INNER) else ast.iter_child_nodes(node)
    return found[::-1]


def arguments_of(node):
    one = node.args
    return [arg.arg for arg in (*one.posonlyargs, *one.args)]


def usual_values(node):
    one = node.args
    return [*zip(arguments_of(node)[::-1], one.defaults[::-1]), *(
        (arg.arg, left) for arg, left in zip(one.kwonlyargs, one.kw_defaults) if left)]


def argument_places(top, names, call):
    stars = [at for at, one in enumerate(call.args) if isinstance(one, ast.Starred)]
    rest, named = [top.args.vararg.arg] if top.args.vararg else [], {one.arg for one in call.keywords}
    free = [name for name in names if name not in named]
    first, behind = (stars[0], len(call.args) - stars[-1] - 1) if stars else (len(call.args), 0)
    ends = free[len(free) - behind:] if 0 < behind <= len(free) and not rest and not top.args.defaults else []
    for at, one in enumerate(call.args):
        if at < first:
            yield from ((name, one) for name in names[at:at + 1] or rest)
        elif ends and at > stars[-1]:
            yield ends[at - len(call.args)], one
        else:
            yield from ((name, one) for name in [name for name in names[first:] if name not in ends] + rest)


@functools.cache
def every_argument(node):
    return {one.arg for one in ast.walk(node.args) if isinstance(one, ast.arg)}


@functools.cache
def is_silent(node):
    return not isinstance(node, ast.Lambda) and not any(
        isinstance(one, (ast.Return, ast.Yield, ast.YieldFrom)) and one.value for one in own_nodes(node))


@functools.cache
def without_slices(top, names):
    tests = {"isinstance(%s, slice)" % name for name in names}
    left, found = list(top.body), []
    for node in left:
        if isinstance(node, (ast.Return, ast.IfExp, ast.If)):
            parts = [node.value] if isinstance(node, ast.Return) else [node.body, node.orelse]
            parts = parts[1:] if not isinstance(node, ast.Return) and ast.unparse(node.test) in tests else parts
            left += [one for part in parts for one in (part if isinstance(part, list) else [part]) if one]
        elif isinstance(node, ast.expr):
            found.append(node)
        elif not isinstance(node, SCOPES):
            left += [one for one in ast.iter_child_nodes(node) if not isinstance(one, ast.expr)]
    return found


@functools.cache
def declines(node):
    return any(isinstance(one, ast.Name) and one.id == 'NotImplemented' for one in own_nodes(node))


@functools.cache
def is_generator(node):
    return any(isinstance(one, (ast.Yield, ast.YieldFrom)) for one in own_nodes(node))


def names_set(node):
    if isinstance(node, INNER[:3]):
        return [node.name]
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return [(alias.asname or alias.name).split('.')[0] for alias in node.names]
    if isinstance(node, ast.Name):
        return [] if isinstance(node.ctx, ast.Load) else [node.id]
    return [name for name in (getattr(node, 'name', None), getattr(node, 'rest', None)) if name] if isinstance(
        node, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar, ast.MatchMapping)) else []


@functools.cache
def every_node(tree):
    return tuple(ast.walk(tree))


def loop_names(tree):
    found = {}
    for at, top in enumerate(node for node in every_node(tree) if hasattr(node, 'generators')):
        names = {one.id for each in top.generators for one in ast.walk(each.target) if isinstance(one, ast.Name)}
        before = {*ast.walk(top.generators[0].iter)}
        found.update((node, '%s of %d' % (node.id, at)) for node in ast.walk(top)
                     if isinstance(node, ast.Name) and node.id in names and node not in before)
    return found


def names_of_scope(top, nodes, own):
    given = {node.arg for node in ast.walk(top.args) if isinstance(node, ast.arg)} if hasattr(top, 'args') else set()
    outer = {name: type(node) for node in nodes if isinstance(node, (ast.Global, ast.Nonlocal)) for name in node.names}
    found = given.union(*([own[node]] if node in own else names_set(node) for node in nodes))
    return frozenset(found - {*outer}), outer


@functools.cache
def decorated(node, *names):
    return any(ast.unparse(one).rpartition('.')[2] in names for one in getattr(node, 'decorator_list', ()))


def fields_begun(node):
    first = arguments_of(node)[:1] if getattr(node, 'name', '') == '__init__' else []
    return {one.attr for one in own_nodes(node) if isinstance(one, ast.Attribute) and isinstance(one.ctx, ast.Store)
            and ast.unparse(one.value) in first} if first else set()


def names_defined(tree):
    return {node.name for node in every_node(tree) if isinstance(node, FUNCTIONS)} | {
        getattr(node, 'id', getattr(node, 'attr', '')) for node in every_node(tree)
        if isinstance(getattr(node, 'ctx', None), ast.Store)} | {
        node.args[1].value for node in every_node(tree) if isinstance(node, ast.Call) and len(node.args) == 3
        and ast.unparse(node.func).endswith(('setattr', '__setattr__')) and isinstance(getattr(
            node.args[1], 'value', None), str)}


def imports_in(top):
    for node in every_node(top):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            yield from ((node, alias) for alias in node.names)


def file_of(folder, name, paths):
    whole = '/'.join([*folder, *filter(None, name.split('.'))])
    ends = [whole + '.py', whole + '/__init__.py'] if whole else []
    return next((path for end in ends for path in paths
                 if path == end or not folder and path.endswith('/' + end)), None)


def found_by(path, node, alias, trees):
    if isinstance(node, ast.Import):
        return file_of([], alias.name, trees), None
    folder = path.split('/')[:-node.level] if node.level else []
    inner = file_of(folder, '%s.%s' % (node.module or '', alias.name), trees)
    above = file_of(folder, node.module or '', trees)
    return (above, alias.name) if above and (not inner or alias.name in names_there(trees[above])) else (inner, None)


def modules_of(path, trees):
    left, found = [path], set()
    for one in left:
        for node, alias in imports_in(trees[one]):
            file, _ = found_by(one, node, alias, trees)
            left += [file] if file and file not in left else []
            found.update([(getattr(node, 'module', None) or alias.name).partition('.')[0]] if not file else ())
    return found


def names_there(tree):
    return {node.name for node in own_nodes(tree) if isinstance(node, SCOPES)} | {
        node.id for node in own_nodes(tree) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)} | {
        alias.asname or alias.name for _, alias in imports_in(tree)}


def library_pair(node, alias):
    if isinstance(node, ast.ImportFrom):
        return alias.asname or alias.name, '%s%s.%s' % ('.' * node.level, node.module or '', alias.name)
    if alias.asname:
        return alias.asname, alias.name
    first = alias.name.split('.')[0]
    return first, first


@functools.cache
def has_module(name):
    found = importlib.util.find_spec(name) if name in sys.stdlib_module_names else None
    return found is not None and (not found.has_location or Path(found.origin).is_relative_to(sys.base_prefix))


def held_member(made, name, other=None):
    try:
        return getattr(made, name, other)
    except Exception:
        return other


def code_object(made):
    code = held_member(made, '__code__')
    return code if isinstance(code, types.CodeType) else None


@functools.cache
def python_object(name):
    found, inner = None, name.split('.')
    for count in range(len(inner), 0, -1) if has_module(inner[0]) else ():
        with contextlib.suppress(ImportError):
            found = importlib.import_module('.'.join(inner[:count]))
            inner = inner[count:]
            break
    if found is None:
        found = builtins
    for part in inner:
        found = held_member(found, part)
    return found


@functools.cache
def is_there(name):
    words = name.split('.')
    above = python_object('.'.join(words[:-1]))
    if hasattr(builtins, words[0]) or python_object(words[0]) is not None:
        return len(words) < DEEP and (python_object(name) is not None or isinstance(above, types.ModuleType))
    return len(words) < DEEP // 2 + 1


@functools.cache
def is_class(name):
    return isinstance(python_object(name), type) or bool(CLASS.search(name))


@functools.cache
def has_method(name, method):
    made = python_object(name)
    return not isinstance(made, type) or callable(held_member(made, method))


def is_shown(name):
    return isinstance(python_object(name), type)


@functools.cache
def python_order(name):
    made = python_object(name)
    names = ['%s.%s' % (one.__module__, one.__qualname__) for one in made.__mro__ if one is not object] \
        if is_shown(name) else [name]
    return tuple((PYTHON, one, 0) for one in names)


@functools.cache
def ends_at(name, member):
    made = python_object(name)
    held = vars(made).get(member) if is_shown(name) else None
    code = code_object(held_member(held, '__func__', held))
    return held is not None and member != '__init_subclass__' and not (code and 'super' in code.co_names)


def goes_on(name, member):
    return not is_shown(name) or member in vars(python_object(name)) and not ends_at(name, member)


def is_called(name, member):
    return callable(held_member(python_object(name), member))


def is_plain(name):
    made = python_object(name)
    return isinstance(made, type) and '__call__' not in dir(made)
