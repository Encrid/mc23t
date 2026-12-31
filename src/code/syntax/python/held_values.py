# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""held_values reads each line of Python and tells value_flow what it gives.

ACTS        The kinds of nodes, and the function that reads each one.
hidden      An operator, an index, a loop, a `with` and some functions of
            Python call a method of an object. Python fixes its name.
RESULTS     The functions of Python that give an object of 1 fixed class.
PASSING     The modules of Python that can give an object of ours back.
PUTS        The methods that put 1 value into a table. Those of JOINS put in
            all values of what they get. Those of COPIES make a table of its
            own.
freed       A line that hands on a function without a call.
lent        An inner function that uses an argument of the outer one. What the
            outer one gives back can then call the argument.
part_of     functools.partial gives the same function. Its first arguments have
            their values then.
binary      A text answers `%` itself, and never asks the other side.
rows_of     Some functions make rows with 1 value from each source, as zip.
"""
import ast
import builtins
import collections

from syntax.python.asked_methods import (
    ENTERED, EQUAL, HASH, INDEXED, ORDERS, SIGNS, SWAPPED, TRUE, Asked)
from syntax.python.scopes import (
    SCOPES, all_constant, argument_places, arguments_of, every_argument, is_class, is_generator, is_silent,
    library_pair)
from syntax.python.value_flow import (
    BOUND, FUNCTION, GIVEN, LIBRARY, MADE, MODULE, NONE, NOTHING, OBJECT, OURS, SELF, SUPER, THEIRS, UNKNOWN)
from syntax.python.value_members import KEEPS, TEXTS

PASSING = ('collections', 'concurrent', 'contextlib', 'copy', 'functools', 'heapq', 'importlib', 'inspect', 'itertools',
           'operator', 'queue', 'random', 'typing', 'weakref')
RESULTS = {'open': 'open', 'len': 'int', 'ord': 'int', 'hash': 'int', 'id': 'int', 'repr': 'str', 'ascii': 'str',
           'chr': 'str', 'hex': 'str', 'bin': 'str', 'oct': 'str', 'format': 'str', 'input': 'str', 'any': 'bool',
           'all': 'bool', 'isinstance': 'bool', 'issubclass': 'bool', 'callable': 'bool', 'hasattr': 'bool',
           'sorted': 'list', 'dir': 'list', 'divmod': 'tuple'}
PLAIN = {'split': 'list', 'rsplit': 'list', 'splitlines': 'list', 'partition': 'tuple', 'rpartition': 'tuple',
         'encode': 'bytes', 'decode': 'str', 'find': 'int', 'rfind': 'int', 'index': 'int', 'count': 'int',
         'startswith': 'bool', 'endswith': 'bool'}
PUTS = 'append', 'appendleft', 'add', 'insert', 'setdefault'
JOINS = 'extend', 'extendleft', 'update'
COPIES = 'copy', 'union', 'difference', 'intersection', 'symmetric_difference', 'keys', 'values'
ROW = 'row'
HASHED = 'dict', 'set', 'frozenset', 'collections.defaultdict', 'collections.OrderedDict'
SAME = 'copy.copy', 'copy.deepcopy', 'dataclasses.replace', 'functools.wraps', 'staticmethod', 'classmethod'
FIRSTS = 'next', 'min', 'max'
LITERALS = {ast.JoinedStr: 'str', ast.List: 'list', ast.ListComp: 'list', ast.Tuple: 'tuple', ast.Set: 'set',
            ast.SetComp: 'set', ast.Dict: 'dict', ast.DictComp: 'dict', ast.GeneratorExp: 'generator'}


class Values(Asked):
    def constant(self, node, _):
        return {NONE} if node.value is None else {(MADE, type(node.value).__name__, None)}

    def literal(self, node, _):
        if all_constant(node):
            return {(MADE, 'tuple', None)}
        if isinstance(node, (ast.DictComp, ast.Dict)):
            inner = [node.key, node.value] if isinstance(node, ast.DictComp) else [*node.keys, *node.values]
        else:
            inner = [node.elt] if hasattr(node, 'elt') else getattr(node, 'elts', [])
        if isinstance(node, (ast.Dict, ast.DictComp, ast.Set, ast.SetComp)):
            keys = inner if isinstance(node, (ast.Set, ast.SetComp)) else getattr(node, 'keys', inner[:1])
            self.note(self.hidden, node, self.methods(self.deep(self.read(*keys)), *HASH))
        self.fill(node, self.given_in(inner))
        return {(MADE, LITERALS[type(node)], node)}

    def given_in(self, nodes):
        stars = [node.value for node in nodes if isinstance(node, ast.Starred)]
        return self.read(*(node for node in nodes if not isinstance(node, ast.Starred))) | self.elements(
            self.read(*stars))

    def name(self, node, scope):
        if not isinstance(node.ctx, ast.Load):
            return NOTHING
        found = self.looked(self.renamed.get(node, node.id), scope)
        for one in found:
            if one[0] == GIVEN and one[1] != scope.key:
                self.note(self.lent, (scope.key, one[2]), {one[1]})
        self.freed(node, found)
        return found

    def freed(self, node, values):
        above = self.parents.get(node)
        if not (isinstance(above, ast.Call) and above.func is node or isinstance(above, (ast.Attribute, *SCOPES))):
            for one in values:
                for key in self.starts_of(one[1]) if one[0] == OURS else [one[1]] if one[0] == FUNCTION else []:
                    self.note(self.free, key, {key})

    def attribute(self, node, scope):
        if not isinstance(node.ctx, ast.Load):
            self.called_in(
                node, self.read(node.value), '__setattr__' if isinstance(node.ctx, ast.Store) else '__delattr__')
            return NOTHING
        found, asked = self.attributes(self.read(node.value), node.attr, scope)
        self.note(self.hidden, node, asked)
        self.freed(node, found)
        return found

    def index(self, node, _):
        values = self.read(node.value)
        found = self.methods(values, *INDEXED[type(node.ctx)])
        found |= self.methods(self.deep(self.read(node.slice)), *HASH) if HASH[0] in self.stated else NOTHING
        self.note(self.hidden, node, found)
        if not isinstance(node.ctx, ast.Load):
            return NOTHING
        if isinstance(node.slice, ast.Slice) or any(one[0] in (OURS, LIBRARY) for one in values):
            return values
        at = getattr(node.slice, 'value', None)
        values = {one for one in values if one[0] not in (OBJECT, SELF)}
        return (self.elements_at(values, at) if type(at) is int else self.elements(values)) | NOTHING.union(
            *(self.got(self.answers, key) for key in found))

    def branches(self, node, _):
        if isinstance(node, ast.IfExp):
            self.called_in(node, self.read(node.test), *TRUE)
            return self.read(node.body, node.orelse)
        self.called_in(node, self.read(*node.values[:-1]), *TRUE)
        return self.read(*node.values)

    def asked_if(self, node, _):
        self.called_in(node, self.read(node.test), *TRUE)

    def passed(self, node, _):
        return self.read(node.value)

    def named_value(self, node, scope):
        self.spread(node.target, self.read(node.value), scope)
        return self.read(node.value)

    def small(self, node, scope):
        key = self.keys[node]
        self.add(self.answers, key, self.got(self.facts, node.body))
        return {(FUNCTION, key, 0)}

    def joined(self, node, _):
        self.note(self.hidden, node, self.told_by(self.read(node.value), {114: 'r', 115: 's', 97: 'r'}.get(
            node.conversion, '')))

    def binary(self, node, _):
        left, right, name = self.read(node.left), self.read(node.right), SWAPPED[type(node.op).__name__]
        texts = {one for one in left if one[0] == MADE and one[1] in TEXTS} if name == 'mod' else NOTHING
        asked = self.sided(left - texts, right, '__%s__' % name, '__r%s__' % name)
        told = self.mod_by(node, right) if texts else NOTHING
        self.note(self.hidden, node, asked | told)
        if asked:
            return NOTHING.union(*(self.got(self.answers, key) for key in asked))
        plain = left and all(one[0] == MADE and one[1] not in ('int', 'float', 'bool') for one in left)
        self.filled_with(left, self.elements(right) if plain else NOTHING)
        return left if plain else left | right

    def signed(self, node, _):
        values = self.read(node.operand)
        found = self.methods(values, *SIGNS[type(node.op).__name__])
        self.note(self.hidden, node, found)
        return {(MADE, 'bool', None)} if isinstance(node.op, ast.Not) else NOTHING.union(
            values if not found else NOTHING, *(self.got(self.answers, key) for key in found))

    def compared(self, node, _):
        before, found = node.left, set()
        for kind, after in zip(node.ops, node.comparators):
            names = ORDERS.get(type(kind).__name__, ())
            first, last = self.read(before), self.read(after)
            if type(kind) in (ast.In, ast.NotIn):
                tables = {one for one in last if one[0] == MADE}
                found |= self.methods(last, *names) | self.same_by(first, self.elements(tables))
                if any(one[1] in HASHED for one in tables):
                    found |= self.methods(self.deep(first), *HASH)
            elif names:
                found |= self.sided(first, last, names[0], names[-1])
                found |= self.same_by(first, last) if names[-1] in EQUAL else NOTHING
            before = after
        self.note(self.hidden, node, found)
        return {(MADE, 'bool', None)}

    def assigned(self, node, scope):
        if node.value is None:
            self.spread(node.target, self.typed(node.annotation, scope), scope)
            return
        values = self.read(node.value)
        if isinstance(node, ast.AnnAssign):
            typed = self.typed(node.annotation, scope)
            values = values - {UNKNOWN} | typed if typed and any(
                one[0] in (GIVEN, UNKNOWN[0]) for one in values) else values
        for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
            pairs = [(target, values)]
            if isinstance(target, ast.Tuple) and isinstance(node.value, ast.Tuple) and len(target.elts) == len(
                    node.value.elts) and not any(isinstance(one, ast.Starred) for one in target.elts):
                pairs = [(one, self.read(value)) for one, value in zip(target.elts, node.value.elts)]
            for one, given in pairs:
                self.spread(one, given, scope)

    def added_to(self, node, scope):
        name, target = SWAPPED[type(node.op).__name__], node.target
        whole = self.looked(target.id, scope) if isinstance(target, ast.Name) else self.attributes(
            self.read(target.value), target.attr, scope)[0] if isinstance(target, ast.Attribute) else \
            self.elements(self.read(target.value))
        values = self.read(node.value)
        own = {one for one in whole if self.methods({one}, '__i%s__' % name)}
        self.note(self.hidden, node, self.methods(own, '__i%s__' % name) | self.sided(
            whole - own, values, '__%s__' % name, '__r%s__' % name))
        self.filled_with(whole, self.elements(values))
        self.spread(target, values if not whole else NOTHING, scope)

    def looped(self, node, scope):
        values = self.read(node.iter)
        self.note(self.hidden, node if isinstance(node, ast.stmt) else node.iter, self.each_of(values))
        for one in getattr(node, 'ifs', ()):
            self.called_in(one, self.read(one), *TRUE)
        self.spread(node.target, self.elements(values), scope)

    def starred(self, node, _):
        if isinstance(node.ctx, ast.Load):
            long = not isinstance(self.parents[node], ast.Set)
            self.note(self.hidden, node, self.each_of(self.read(node.value), long))
        return self.read(node.value)

    def compared_to(self, node, _):
        above = self.parents[node]
        while not isinstance(above, ast.Match):
            above = self.parents[above]
        self.note(self.hidden, node, self.same_by(self.read(above.subject)))

    def entered(self, node, scope):
        values, found = self.read(node.context_expr), set()
        ends = {key for name in ENTERED for key in self.methods(values, name)}
        self.note(self.hidden, node.context_expr, ends)
        for one in values:
            keys = self.functions_of(one, '__enter__') if one[0] in (OBJECT, SELF) else ()
            found |= NOTHING.union(*map(self.gives, keys)) if keys else self.held(
                one[2]) if one[0] == MADE and one[1] == 'generator' else {one}
        if node.optional_vars:
            self.spread(node.optional_vars, found, scope)

    def caught(self, node, scope):
        if node.name:
            kinds = self.read(node.type)
            made = {(OBJECT, one[1]) if one[0] == OURS else (MADE, one[1], None) for one in kinds | self.elements(kinds)
                    if one[0] in (OURS, LIBRARY)}
            self.add(self.places, self.place_of(node.name, scope), made)

    def matched(self, node, scope):
        name, above = getattr(node, 'name', None) or getattr(node, 'rest', None), self.parents.get(node)
        whole = self.parents[above].subject if isinstance(above, ast.match_case) else None
        if name:
            self.add(self.places, self.place_of(name, scope), self.read(whole) if whole else {UNKNOWN})

    def imported(self, node, scope):
        for alias in node.names:
            name, whole = library_pair(node, alias)
            file, inner = self.files[alias]
            if isinstance(node, ast.Import) and not alias.asname and '.' in alias.name:
                file = None
            place = file and ((file, '', 0), inner)
            self.add(self.places, (scope.key, name), {(LIBRARY, whole)} if not file else {(MODULE, file)} if not inner
                     else self.got(self.places, place))

    def defined(self, node, scope):
        key = self.keys[node]
        if isinstance(node, ast.ClassDef):
            self.found[key] = [{one[1] for one in self.read(base) if one[0] == OURS} - {key} for base in node.bases]
            self.note(self.foreign, key, {one for one in self.read(*node.bases) if one[0] != OURS})
            self.add(self.places, (scope.key, node.name), {(OURS, key)})
            self.note(self.hidden, node, self.methods([(SUPER, key)], '__init_subclass__'))
            return
        self.add(self.places, (scope.key, node.name), {(FUNCTION, key, 0)})
        for one in node.decorator_list:
            found = [value for value in self.read(one) if value[0] == FUNCTION]
            for value in found:
                given = {name: {(FUNCTION, key, 0)} for name in self.arguments_named(value)[:1]}
                for name in given:
                    self.give((value[1], name), given[name])
                self.add(self.places, (scope.key, node.name), {
                    inner for inner in self.answered(value[1], given, scope) if inner[0] == FUNCTION})

    def answered_with(self, node, scope):
        table = self.answers if isinstance(node, ast.Return) else self.yields
        values = self.read(node.value) if node.value else NOTHING
        while isinstance(scope.node, ast.Lambda):
            scope = scope.around
        self.add(table, scope.key, self.elements(values) if isinstance(node, ast.YieldFrom) else values)
        return NOTHING if isinstance(node, ast.Return) else {UNKNOWN}

    def arguments_named(self, value):
        return arguments_of(self.inner[value[1]].node)[value[2]:]

    def bound_to(self, value, node):
        top, given = self.inner[value[1]].node, collections.defaultdict(set)
        names, every = self.arguments_named(value), every_argument(top)
        for name, one in argument_places(top, names, node):
            given[name] |= self.elements(self.read(one.value)) if isinstance(one, ast.Starred) else self.read(one)
        for one in node.keywords:
            for name in [one.arg] if one.arg in every else [top.args.kwarg.arg] if one.arg and top.args.kwarg else \
                    [name for name in every - set(given) if not one.arg]:
                given[name] |= self.read(one.value) if one.arg else self.elements(self.read(one.value))
        lasts = [*zip(arguments_of(top)[::-1], top.args.defaults[::-1]), *(
            (one.arg, left) for one, left in zip(top.args.kwonlyargs, top.args.kw_defaults) if left)]
        for name, one in lasts:
            given[name] |= self.got(self.facts, one) if name not in given else NOTHING
        return given

    def handed(self, value, given, node):
        found = set()
        for name, values in given.items():
            self.give((value[1], name), values)
            for names in self.got(self.wants, (value[1], name)):
                found |= self.methods(values, *names)
        self.note(self.hidden, node, found)

    def answered(self, key, given, scope):
        found, node = set(), self.inner[key].node
        for one in self.gives(key):
            found |= given.get(one[2], NOTHING) if one[:2] == (GIVEN, key) else {one}
        closed = {one[1] for one in found if one[0] == FUNCTION and self.inner[one[1]].around.key == key}
        found |= {one for name, values in given.items() for one in values if one[0] in (FUNCTION, OURS)
                  and any(self.got(self.lent, (inner, name)) for inner in closed)}
        return {NONE} if is_silent(node) else self.seen(found, scope)

    def called(self, node, scope):
        found = set()
        for value in self.read(node.func):
            if value[0] == OURS:
                found.add((OBJECT, value[1]))
                self.started(value[1], node)
            elif value[0] == LIBRARY:
                found |= self.of_python(value[1], node, scope)
            elif value[0] == BOUND:
                found |= self.of_method(value, node)
            elif value[:2] == (MADE, 'collections.namedtuple'):
                self.fill(node, self.given_to(node))
                found.add((MADE, 'tuple', node))
            elif value[0] in (GIVEN, UNKNOWN[0], MADE):
                found.add(THEIRS if value == THEIRS else UNKNOWN)
                if value[0] == MADE and value != THEIRS and any(
                        one[0] in (OBJECT, SELF, UNKNOWN[0]) for one in self.given_to(node)):
                    self.note(self.unclear, self.at, ('__call__',))
            for one in [value] if value[0] == FUNCTION else [
                    (FUNCTION, key, 1) for key in self.methods([value] if value != UNKNOWN else [], '__call__')]:
                given = self.bound_to(one, node)
                self.handed(one, given, node)
                answers = self.answered(one[1], given, scope)
                yields = is_generator(self.inner[one[1]].node)
                if yields:
                    self.fill(node, answers)
                found |= {(MADE, 'generator', node)} if yields else answers
        return found

    def started(self, owner, node):
        keys = self.functions_of((OBJECT, owner), '__init__')
        for key in keys:
            self.handed((FUNCTION, key, 1), self.bound_to((FUNCTION, key, 1), node), node)
        for order in self.orders[owner] if not keys else ():
            rows = [(one.target.id, above) for above in reversed(order) for one in self.nodes[above].body
                    if isinstance(one, ast.AnnAssign)]
            names = dict(rows)
            for name, one in [*zip(names, node.args), *((one.arg, one.value) for one in node.keywords if one.arg)]:
                if name in names and not isinstance(one, ast.Starred):
                    typed = self.got(self.places, (names[name], name)) - {UNKNOWN}
                    values = self.seen(self.read(one), None)
                    self.field_put((OBJECT, names[name]), name, values - {UNKNOWN} if typed else values)

    def of_python(self, name, node, scope):
        given = self.given_to(node)
        first = self.read(node.args[0]) if node.args else NOTHING
        self.asked_by(name, node)
        if name == 'collections.namedtuple':
            return {(MADE, name, node)}
        if name in ('getattr', 'setattr', 'hasattr', 'delattr') and len(node.args) > 1:
            return self.by_text(name, node, first, scope)
        if name == 'type' and len(node.args) == 1:
            return NOTHING.union(*(self.kinds_below(one[1]) if one[0] == SELF else {(OURS, one[1])} if one[0] == OBJECT
                                   else {(LIBRARY, one[1])} if one[0] == MADE else {UNKNOWN} for one in first))
        if name == 'super':
            owners = {one[1] for one in first if one[0] == OURS} if node.args else {scope.owner} - {None}
            return {(SUPER, owner) for owner in owners}
        if name in SAME:
            return first
        if name == 'functools.partial' and node.args and all(one[0] in (FUNCTION, OURS) for one in first):
            return self.part_of(first, ast.Call(node.args[0], node.args[1:], node.keywords))
        if name in FIRSTS:
            return self.elements(first) | (given if len(node.args) > 1 else NOTHING)
        if name == 'dataclasses.field':
            return self.fields_made(node, scope)
        if name == 'collections.defaultdict':
            self.fill(node, self.made_from(first, node.args[0]) if node.args else NOTHING)
            return {(MADE, name, node)}
        if name == 'iter':
            self.fill(node, self.elements(first))
            return {(MADE, 'generator', node)}
        if name in ('enumerate', 'zip'):
            parts = [self.elements(self.read(one)) for one in node.args]
            return self.rows_of(node, name, parts if name == 'zip' else [{(MADE, 'int', None)}, *parts[:1]])
        if RESULTS.get(name, 'list') != 'list' or is_class(name) and name not in KEEPS and not any(
                one[0] in (FUNCTION, OURS, OBJECT, SELF, UNKNOWN[0]) or one[:2] == (MADE, name) for one in given):
            return {(MADE, RESULTS.get(name, name), None)}
        if name in RESULTS or is_class(name):
            self.fill(node, self.kept(name, node, first) if name in KEEPS or name in RESULTS else given)
            return {(MADE, RESULTS.get(name, name), node)}
        passes = name.partition('.')[0] in PASSING or hasattr(builtins, name) or any(
            one[0] in (FUNCTION, OURS, OBJECT, SELF) for one in given)
        return {UNKNOWN} if passes else {THEIRS}

    def part_of(self, values, node):
        found = set()
        for one in values:
            if one[0] == OURS:
                self.started(one[1], node)
            else:
                self.handed(one, self.bound_to(one, node), node)
            found.add((*one[:2], one[2] + len(node.args)) if one[0] == FUNCTION else one)
        return found

    def rows_of(self, node, kind, parts):
        for at, values in enumerate(parts):
            self.fill((node, at), values)
        self.fill((node, ROW), NOTHING.union(*parts))
        self.fill(node, {(MADE, 'tuple', (node, ROW))})
        return {(MADE, kind, node)}

    def given_to(self, node):
        return self.given_in([*node.args, *(one.value for one in node.keywords if one.arg != 'key')])

    def kept(self, name, node, first):
        if name in ('map', 'filter'):
            made = NOTHING.union(*(self.got(self.answers, one[1]) for one in first if one[0] == FUNCTION))
            return made if name == 'map' and made else self.elements(self.given_in(node.args[1:])) | made
        named = [one.value for one in node.keywords if one.arg and one.arg not in ('key', 'reverse', 'strict')]
        return self.elements(self.given_in(node.args)) | self.read(*named) | self.elements(
            self.read(*(one.value for one in node.keywords if not one.arg)))

    def by_text(self, name, node, first, scope):
        text = node.args[1]
        if not isinstance(text, ast.Constant) or not isinstance(text.value, str):
            return {UNKNOWN}
        if name == 'delattr':
            self.note(self.hidden, node, self.methods(first, '__delattr__'))
            return {NONE}
        if name != 'setattr':
            found, asked = self.attributes(first, text.value, scope)
            self.note(self.hidden, node, asked)
            return found | self.read(*node.args[2:])
        self.note(self.hidden, node, self.methods(first, '__setattr__'))
        for one in first:
            values = self.read(*node.args[2:])
            if one[0] in (OURS, OBJECT, SELF):
                self.field_put(one, text.value, values)
            else:
                self.add(self.loose, text.value, values)
        return {NONE}

    def fields_made(self, node, scope):
        found = set()
        for one in node.keywords:
            values = self.read(one.value)
            if one.arg == 'default_factory':
                self.note(self.makers, scope.key, {value[1] for value in values if value[0] == FUNCTION})
                self.note(self.makers, scope.key, {key for value in values if value[0] == OURS
                                                  for key in self.starts_of(value[1])})
                found |= self.made_from(values, node)
            elif one.arg == 'default':
                found |= values
        return found

    def made_from(self, makers, site):
        found = {(OBJECT, value[1]) if value[0] == OURS else (MADE, value[1], site) for value in makers
                 if value[0] in (OURS, LIBRARY)}
        return found.union(*(self.got(self.answers, value[1]) for value in makers if value[0] == FUNCTION),
                           {UNKNOWN} if UNKNOWN in makers else NOTHING)

    def of_method(self, value, node):
        _, kind, name, site = value
        self.asked_by(name, node, method=True)
        self.asked_in(kind, name, node, self.held(site) if site else NOTHING)
        if kind in TEXTS:
            return {(MADE, PLAIN.get(name, kind), None)}
        if kind in ('int', 'float', 'bool'):
            return {(MADE, 'int', None)}
        given = self.given_to(node)
        held = self.held(site) if site else {UNKNOWN} if kind.startswith(PASSING) else {THEIRS}
        if kind not in (*KEEPS, 'generator', THEIRS[1]):
            self.filled_with({(MADE, kind, site)}, given)
            return held
        if name in JOINS:
            self.filled_with({(MADE, kind, site)}, self.elements(self.read(*node.args)) | self.read(
                *(one.value for one in node.keywords)))
        elif name in PUTS:
            self.filled_with({(MADE, kind, site)}, given)
        if name == 'items':
            return self.rows_of(node, 'list', [held, held])
        if name in COPIES:
            self.fill(node, held | self.elements(given))
            return {(MADE, 'list' if name in ('keys', 'values') else kind, node)}
        return {NONE} if name in PUTS + JOINS and name != 'setdefault' else {(MADE, PLAIN[name], None)} \
            if name in PLAIN else held | given


ACTS = {ast.Constant: Values.constant, ast.Name: Values.name, ast.Attribute: Values.attribute,
        ast.Subscript: Values.index, ast.IfExp: Values.branches, ast.BoolOp: Values.branches, ast.If: Values.asked_if,
        ast.While: Values.asked_if, ast.Assert: Values.asked_if, ast.Await: Values.passed,
        ast.Starred: Values.starred, ast.MatchValue: Values.compared_to,
        ast.NamedExpr: Values.named_value, ast.Lambda: Values.small, ast.FormattedValue: Values.joined,
        ast.BinOp: Values.binary, ast.UnaryOp: Values.signed, ast.Compare: Values.compared, ast.Call: Values.called,
        ast.Assign: Values.assigned, ast.AnnAssign: Values.assigned, ast.AugAssign: Values.added_to,
        ast.For: Values.looped, ast.AsyncFor: Values.looped, ast.comprehension: Values.looped,
        ast.withitem: Values.entered, ast.ExceptHandler: Values.caught, ast.MatchAs: Values.matched,
        ast.MatchStar: Values.matched, ast.MatchMapping: Values.matched, ast.Import: Values.imported,
        ast.ImportFrom: Values.imported, ast.FunctionDef: Values.defined, ast.AsyncFunctionDef: Values.defined,
        ast.ClassDef: Values.defined, ast.Return: Values.answered_with, ast.Yield: Values.answered_with,
        ast.YieldFrom: Values.answered_with, **dict.fromkeys(LITERALS, Values.literal)}


def held_values(trees):
    return Values(trees, ACTS)
