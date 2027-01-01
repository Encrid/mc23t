# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""held_values reads each line of Python and tells value_flow what it gives.

ACTS        The kinds of nodes, and the function that reads each one.
hidden      An operator, an index, a loop, a `with` and some functions of
            Python call a method of an object. Python fixes its name.
RESULTS     The functions of Python that give an object of 1 fixed class. Also
            the methods, as those of a parser that make its parts.
PUTS        The methods that put 1 value into a table. Those of JOINS put in
            all values of what they get. Those of COPIES make a table of its
            own.
READS_CODE  These run a text, and no line shows what it calls.
freed       A line that hands on a function without a call.
handed      The function that gets a value shows what it does with it. The line
            that gives the value answers for that.
given_by_stars
            No line shows which argument gets a value of `*rows` or `**more`.
index       `rows[at] += 1` reads the place before it writes. So does a field.
made_with   A `defaultdict` calls its function for a key that it lacks. And
            `property(get, put)` runs 1 of them where a line uses the field.
lent        An inner function that uses an argument of the outer one. What the
            outer one gives back can then call the argument.
part_of     functools.partial gives the same function. Its first arguments have
            their values then. Nothing can call None, so it does not count.
classes_in  A base as `Row[int]` is the class `Row`. It stands in no
            order if no line shows it, and is counted.
shaped      A pattern with fields reads each one, so a property runs. A pattern
            of a list or a table asks only an object with a class of Python.
binary      A text answers `%` itself, and never asks the other side.
rows_of     Some functions make rows with 1 value from each source, as zip.
VIEWS       A view of a table is no table. It has a class of its own, and no
            row tells of that one. An operator with a view gives a set.
is_later    A line does not see the function that only a later line defines. In
            a loop it can.
ALIKE       These methods of a text give a text of the same class. A method of
            no list here gives an object of no known class.
"""
import ast
import collections

from syntax.python.asked_methods import (
    ENTERED, EQUAL, HASHED, INDEXED, MAPS, ORDERS, SIGNS, SWAPPED, TRUE)
from syntax.python.library_answers import python_gives
from syntax.python.possible_calls import Possible, acts_of, is_theirs
from syntax.python.scopes import (
    SCOPES, argument_places, arguments_of, every_argument, is_class, is_generator, is_silent,
    library_pair, python_order, usual_values)
from syntax.python.value_flow import (
    ANY, BOUND, CAN_RUN, FUNCTION, GIVEN, HELD, LIBRARY, MADE, MODULE, NONE, NOTHING, OBJECT, OURS, RUN_IT, SELF,
    SUPER, THEIRS, UNKNOWN)
from syntax.python.value_members import KEEPS, PROPERTIES, TEXTS

RESULTS = {'open': 'open', 'len': 'int', 'ord': 'int', 'hash': 'int', 'id': 'int', 'repr': 'str', 'ascii': 'str',
           'chr': 'str', 'hex': 'str', 'bin': 'str', 'oct': 'str', 'format': 'str', 'input': 'str', 'any': 'bool',
           'all': 'bool', 'isinstance': 'bool', 'issubclass': 'bool', 'callable': 'bool', 'hasattr': 'bool',
           'sorted': 'list', 'itertools.starmap': 'generator', 'dir': 'list', 'divmod': 'tuple',
           'logging.getLogger': 'logging.Logger', 'logging.Logger.getChild': 'logging.Logger',
           'argparse.ArgumentParser.add_subparsers': 'argparse._SubParsersAction',
           'argparse._SubParsersAction.add_parser': 'argparse.ArgumentParser',
           **{'argparse.%s.add_%s' % (kind, word): 'argparse._' + made for kind in ('ArgumentParser', '_ArgumentGroup')
              for word, made in (('argument_group', 'ArgumentGroup'),
                                 ('mutually_exclusive_group', 'MutuallyExclusiveGroup'))}}
PLAIN = {'split': 'list', 'rsplit': 'list', 'splitlines': 'list', 'partition': 'tuple', 'rpartition': 'tuple',
         'encode': 'bytes', 'decode': 'str', 'find': 'int', 'rfind': 'int', 'index': 'int', 'count': 'int',
         'startswith': 'bool', 'endswith': 'bool', 'bit_length': 'int', 'bit_count': 'int'}
PUTS = 'append', 'appendleft', 'add', 'insert', 'setdefault'
JOINS = 'extend', 'extendleft', 'update'
COPIES = 'copy', 'union', 'difference', 'intersection', 'symmetric_difference'
GETS = 'get', 'pop', 'popleft', 'send', 'setdefault'
VIEWS = {'keys': 'collections.abc.KeysView', 'values': 'collections.abc.ValuesView',
         'items': 'collections.abc.ItemsView'}
ALIKE = ('capitalize', 'casefold', 'center', 'expandtabs', 'format', 'format_map', 'join', 'ljust', 'lower', 'lstrip',
         'removeprefix', 'removesuffix', 'replace', 'rjust', 'rstrip', 'strip', 'swapcase', 'title', 'translate',
         'upper', 'zfill')
BARE = (*TEXTS, 'int', 'float', 'bool', 'complex', 'bytearray', 'range', 'slice')
ROW, TEXT = 'row', frozenset({(MADE, 'str', None)})
LOOPING = ast.For, ast.AsyncFor, ast.While
READS_CODE = 'eval', 'exec'
SAME = 'copy.copy', 'copy.deepcopy', 'dataclasses.replace', 'functools.wraps', 'staticmethod', 'classmethod'
FIRSTS = 'next', 'min', 'max'
LITERALS = {ast.JoinedStr: 'str', ast.List: 'list', ast.ListComp: 'list', ast.Tuple: 'tuple', ast.Set: 'set',
            ast.SetComp: 'set', ast.Dict: 'dict', ast.DictComp: 'dict', ast.GeneratorExp: 'generator'}


class Values(Possible):
    def constant(self, node, _):
        return {NONE} if node.value is None else {(MADE, type(node.value).__name__, None)}

    def literal(self, node, _):
        if isinstance(node, (ast.DictComp, ast.Dict)):
            inner = [node.key, node.value] if isinstance(node, ast.DictComp) else [*node.keys, *node.values]
        else:
            inner = [node.elt] if hasattr(node, 'elt') else getattr(node, 'elts', [])
        if isinstance(node, (ast.Dict, ast.DictComp, ast.Set, ast.SetComp)):
            keys = inner if isinstance(node, (ast.Set, ast.SetComp)) else getattr(node, 'keys', inner[:1])
            wholes = [one for one, key in zip(getattr(node, 'values', ()), keys) if not key]
            self.note(self.hidden, node, self.keyed(self.deep(self.given_in([*filter(None, keys)]))) | self.by_keys(
                self.read(*wholes)))
            self.fill_keys(node, self.given_in([*filter(None, keys)]) | self.keys_from(self.read(*wholes)))
        if isinstance(node, (ast.Dict, ast.DictComp)):
            named = [one for one in inner[len(keys):] if one not in wholes]
            self.fill(node, self.given_in(named) | self.elements(self.read(*wholes)))
        else:
            self.fill(node, self.given_in(inner))
        return {(MADE, LITERALS[type(node)], node)}

    def given_in(self, nodes):
        stars = [node.value for node in nodes if isinstance(node, ast.Starred)]
        return self.read(*(node for node in nodes if not isinstance(node, ast.Starred))) | self.looped_over(
            self.read(*stars))

    def name(self, node, scope):
        if not isinstance(node.ctx, ast.Load):
            return NOTHING
        found = {one for one in self.looked(self.renamed.get(node, node.id), scope) if not self.is_later(
            one, node, scope)}
        for one in found:
            if one[0] == GIVEN and one[1] != scope.key:
                self.note(self.lent, (scope.key, one[2]), {one[1]})
        self.freed(node, found)
        return found

    def is_later(self, value, node, scope):
        made = self.inner[value[1]] if value[0] == FUNCTION else None
        if not made or made.around is not scope or made.node.lineno <= node.lineno:
            return False
        while node and not isinstance(node, LOOPING):
            node = self.parents.get(node)
        return node is None

    def freed(self, node, values):
        above = self.parents.get(node)
        if not (isinstance(above, ast.Call) and above.func is node or isinstance(above, (ast.Attribute, *SCOPES))):
            for one in values:
                for key in self.starts_of(one[1]) if one[0] == OURS else [one[1]] if one[0] == FUNCTION else []:
                    self.note(self.free, key, {key})

    def attribute(self, node, scope):
        if not isinstance(node.ctx, ast.Load):
            if isinstance(self.parents.get(node), ast.AugAssign):
                self.note(self.hidden, node, self.attributes(self.read(node.value), node.attr, scope)[1])
            names = ('__setattr__', '__set__') if isinstance(node.ctx, ast.Store) else ('__delattr__', '__delete__')
            self.called_in(node, self.read(node.value), names[0])
            self.called_in(node, self.in_class(self.read(node.value), node.attr), names[1])
            if names[1] in self.stated and any(one[0] in (GIVEN, UNKNOWN[0]) for one in self.read(node.value)):
                self.note(self.unclear, self.at, {names[1]})
            return NOTHING
        found, asked = self.attributes(self.read(node.value), node.attr, scope)
        self.note(self.hidden, node, asked)
        for one in self.read(node.value):
            self.note(self.wants, one[1:], {HELD} if one[0] == GIVEN else set())
        self.can_lack(node, self.read(node.value), node.attr)
        self.freed(node, found)
        self.working(node, found)
        return found

    def index(self, node, _):
        values = self.read(node.value)
        is_read = isinstance(node.ctx, ast.Load) or isinstance(self.parents.get(node), ast.AugAssign)
        found = NOTHING.union(*(self.methods(values, *INDEXED[kind]) for kind in {
            type(node.ctx), ast.Load if is_read else type(node.ctx)}))
        parts = [node.slice.lower, node.slice.upper, node.slice.step] if isinstance(node.slice, ast.Slice) else [
            node.slice]
        given = self.read(*filter(None, parts))
        self.keys_put(values, given)
        if any(one[0] == MADE and one[1] in HASHED for one in values):
            found |= self.keyed(self.deep(given))
            self.counted(node, self.same_key(self.deep(values)))
        if any(one[0] == MADE and one[1] not in HASHED and not is_theirs(one) for one in values):
            found |= self.methods(given, '__index__')
        if any(one[0] not in (OBJECT, SELF, MADE) or is_theirs(one) for one in values):
            self.can_ask(node, given)
        found |= {key for one in values if one[0] == OURS for key in self.functions_of(one, '__class_getitem__')}
        self.note(self.hidden, node, found)
        for one in values if is_read else ():
            if one[:2] == (MADE, 'collections.defaultdict') and one[2]:
                self.run_by(node, self.held((one[2], HELD)), one[2] not in self.mixed or None)
        if not isinstance(node.ctx, ast.Load):
            return NOTHING
        if isinstance(node.slice, ast.Slice) or any(one[0] in (OURS, LIBRARY) for one in values):
            return values
        at = getattr(node.slice, 'value', None)
        values = {one for one in values if one[0] not in (OBJECT, SELF)}
        return (self.elements_at(values, at) if type(at) is int else self.elements(values)) | NOTHING.union(
            *map(self.gives_at, found))

    def branches(self, node, _):
        if isinstance(node, ast.IfExp):
            self.called_in(node, self.read(node.test), *TRUE)
            return self.read(node.body, node.orelse)
        self.called_in(node, self.read(*node.values[:-1]), *TRUE)
        return self.read(*node.values)

    def asked_if(self, node, _):
        self.called_in(node, self.read(node.test), *TRUE)

    def awaited(self, node, _):
        self.can_ask(node, self.read(node.value))
        return self.read(node.value)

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
        asked = self.sided(left - texts, right, ('__%s__' % name,), ('__r%s__' % name,))
        told = self.mod_by(node, right) if texts else NOTHING
        self.note(self.hidden, node, asked | told)
        self.meets(node, name, left, right)
        if asked:
            return NOTHING.union(*(self.got(self.answers, key) for key in asked))
        plain = left and all(one[0] == MADE and one[1] not in ('int', 'float', 'bool') for one in left)
        self.filled_with(left, self.elements(self.seen(right, None)) if plain else NOTHING)
        self.keys_put(left, self.keys_from(right) if plain else NOTHING)
        return self.sets_of(left) if plain else left | right

    def sets_of(self, values):
        return {(MADE, 'set', one[2]) if one[0] == MADE and one[1] in VIEWS.values() else one for one in values}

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
                lists = {one for one in tables if one[1] not in HASHED}
                found |= self.methods(last, *names) | (self.same_by(first, self.elements(lists)) if lists else NOTHING)
                found |= self.searched(last, first)
                if any(one[1] in HASHED for one in tables):
                    found |= self.keyed(self.deep(first))
            elif names:
                pair = (names, names) if names[-1] in EQUAL else (names[:1], names[1:])
                found |= self.sided(first, last, *pair) | self.inner_same(first, last, *names)
            self.meets(node, 'in' if type(kind) in (ast.In, ast.NotIn) else '', first, last)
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
        self.add(self.facts, target, whole)
        values = self.read(node.value)
        own = {one for one in whole if self.methods({one}, '__i%s__' % name)}
        self.note(self.hidden, node, self.methods(own, '__i%s__' % name) | self.sided(
            whole - own, values, ('__%s__' % name,), ('__r%s__' % name,)))
        self.meets(node, name, whole, values)
        if name == 'add' and any(one[0] == MADE for one in whole):
            self.note(self.hidden, node, self.each_of(values, True))
        if name == 'or' and any(one[0] == MADE and one[1] in MAPS for one in whole):
            self.note(self.hidden, node, self.joined_to_map(values))
        self.filled_with(whole, self.elements(self.seen(values, None)))
        self.keys_put(whole, self.keys_from(values))
        self.spread(target, self.sets_of(whole) - whole if whole else values, scope)

    def looped(self, node, scope):
        values = self.read(node.iter)
        self.note(self.hidden, node if isinstance(node, ast.stmt) else node.iter, self.each_of(values))
        for one in getattr(node, 'ifs', ()):
            self.called_in(one, self.read(one), *TRUE)
        if isinstance(node, ast.AsyncFor) or getattr(node, 'is_async', 0):
            self.can_ask(node, values)
        self.spread(node.target, self.looped_over(values), scope)

    def starred(self, node, _):
        if isinstance(node.ctx, ast.Load):
            long = not isinstance(self.parents[node], ast.Set)
            self.note(self.hidden, node, self.each_of(self.read(node.value), long))
        return self.read(node.value)

    def subject_of(self, node):
        while not isinstance(node, ast.Match):
            node = self.parents[node]
        return self.read(node.subject)

    def compared_to(self, node, _):
        self.note(self.hidden, node, self.same_by(self.subject_of(node)))

    def shaped(self, node, scope):
        objects = {one for one in self.deep(self.subject_of(node)) if one[0] in (OBJECT, SELF)}
        self.can_ask(node, {one for one in objects if self.is_foreign(one)})
        names = {name for one in objects for order in self.orders_of(one) for above in order if above in self.scopes
                 for name in self.scopes[above].names} if getattr(node, 'patterns', ()) else set()
        for name in {*names, *node.kwd_attrs} if isinstance(node, ast.MatchClass) else ():
            self.note(self.hidden, node, self.attributes(objects, name, scope)[1])
        if isinstance(node, ast.MatchMapping):
            self.matched(node, scope)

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
            self.add(self.places, self.place_set(node.name, scope), made)

    def matched(self, node, scope):
        name, above = getattr(node, 'name', None) or getattr(node, 'rest', None), self.parents.get(node)
        whole = self.parents[above].subject if isinstance(above, ast.match_case) else None
        if name:
            self.add(self.places, self.place_set(name, scope), self.read(whole) if whole else {UNKNOWN})

    def imported(self, node, scope):
        for alias in node.names:
            name, whole = library_pair(node, alias)
            file, inner = self.files[alias]
            if isinstance(node, ast.Import) and not alias.asname and '.' in alias.name:
                file = None
            place = file and ((file, '', 0), inner)
            self.add(self.places, (scope.key, name), {(LIBRARY, whole)} if not file else {(MODULE, file)} if not inner
                     else self.got(self.places, place))

    def classes_in(self, base):
        values = self.read(base).union(self.read(base.value) if isinstance(base, ast.Subscript) else NOTHING)
        return {one[1] for one in values if one[0] == OURS}.union(
            *(python_order(one[1])[:1] for one in values if one[0] == LIBRARY))

    def defined(self, node, scope):
        key = self.keys[node]
        if isinstance(node, ast.ClassDef):
            self.found[key] = [self.classes_in(base) - {key} for base in node.bases]
            self.note(self.foreign, key, {one for one in self.read(*node.bases) if one[0] not in (OURS, LIBRARY)})
            self.add(self.places, (scope.key, node.name), {(OURS, key)})
            self.note(self.hidden, node, self.methods([(SUPER, key)], '__init_subclass__') | self.methods(
                self.read(*node.decorator_list), '__call__'))
            self.class_made(node, key)
            return
        self.called_in(node, self.read(*node.decorator_list), '__call__')
        self.add(self.places, (scope.key, node.name), {(FUNCTION, key, 0)})
        for one in node.decorator_list:
            found = [value for value in self.read(one) if value[0] == FUNCTION]
            for owner in {value[1] for value in self.read(one) if value[0] == OURS}:
                self.add(self.places, (scope.key, node.name), {(OBJECT, owner)})
                found += [(FUNCTION, inner, 1) for inner in self.functions_of((OBJECT, owner), '__init__')]
            for value in found:
                given = {name: {(FUNCTION, key, 0)} for name in self.arguments_named(value)[:1]}
                self.handed(value, given, node)
                self.add(self.places, (scope.key, node.name), {
                    inner for inner in self.answered(value[1], given, scope) if inner[0] == FUNCTION})

    def answered_with(self, node, scope):
        if isinstance(node, ast.YieldFrom):
            self.note(self.hidden, node, self.each_of(self.read(node.value)))
        table = self.answers if isinstance(node, ast.Return) else self.yields
        values = self.read(node.value) if node.value else NOTHING
        while isinstance(scope.node, ast.Lambda):
            scope = scope.around
        self.add(table, scope.key, self.looped_over(values) if isinstance(node, ast.YieldFrom) else values)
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
        for name, one in [(name, one) for name, one in usual_values(top) if name not in given]:
            given[name] |= self.got(self.facts, one)
        return given

    def given_by_stars(self, value, given, node):
        args = getattr(node, 'args', []) if isinstance(node, ast.Call) else []
        first = next((at for at, one in enumerate(args) if isinstance(one, ast.Starred)), len(args))
        if first == len(args) and not any(not one.arg for one in getattr(node, 'keywords', ())):
            return set()
        named = {one.arg for one in node.keywords} | {
            name for name, _ in argument_places(self.inner[value[1]].node, self.arguments_named(value), ast.Call(
                node.func, args[:first], []))}
        return {name for name in given if name not in named}

    def handed(self, value, given, node, is_run=True):
        found, loose = set(), self.given_by_stars(value, given, node)
        for name, values in given.items():
            self.give((value[1], name), values)
            wanted = self.got(self.wants, (value[1], name))
            for names in {ANY, CAN_RUN} if wanted and name in loose else wanted:
                if names == ANY:
                    self.can_ask(node, values)
                if names in (RUN_IT, CAN_RUN):
                    self.run_by(node, values, True if names == RUN_IT and is_run else None)
                if names == HELD:
                    self.run_by(node, self.deep(values) - values, None)
                found |= self.methods(values, *names) if names not in (ANY, CAN_RUN, HELD) else NOTHING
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
        self.note(self.hidden, node, self.by_keys(self.read(*(one.value for one in node.keywords if not one.arg))))
        for value in self.read(node.func):
            if value[0] not in (OURS, FUNCTION, NONE[0]):
                self.taken_by(node, *self.name_called(value))
            if value[0] == OURS:
                found.add((OBJECT, value[1]))
                self.started(value[1], node)
            elif value[0] == LIBRARY:
                self.can_take(value[1], node)
                found |= self.of_python(value[1], node, scope)
            elif value[0] == BOUND:
                found |= self.of_method(value, node)
            elif value[:2] == (MADE, 'collections.namedtuple'):
                self.fill(node, self.given_to(node))
                found.add((MADE, 'tuple', node))
            elif value[0] in (GIVEN, UNKNOWN[0], MADE):
                found.add(THEIRS if value == THEIRS else UNKNOWN)
                self.called_by_name(node, self.seen({value}, None))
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

    def name_called(self, value):
        name = value[1] if value[0] == LIBRARY else '%s.%s' % value[1:3] if value[0] == BOUND else None
        return name, value[0] == BOUND

    def called_by_name(self, node, values):
        for one in values:
            if one[0] == LIBRARY:
                self.asked_by(one[1], node)
                self.can_take(one[1], node)
            elif one[0] == MADE:
                self.can_ask(node, self.given_to(node))
            elif one == UNKNOWN and any(given[0] in (OBJECT, SELF, UNKNOWN[0]) for given in self.seen(
                    self.given_to(node), None)):
                self.note(self.blind, self.at, {node})

    def started(self, owner, node):
        self.asks_python((OBJECT, owner), ('__new__', '__init__'))
        keys = self.functions_of((OBJECT, owner), '__init__')
        for key in keys:
            self.handed((FUNCTION, key, 1), self.bound_to((FUNCTION, key, 1), node), node)
        for above in self.python_with((OBJECT, owner), '__init__') - {'object'} if not keys else ():
            self.taken_by(node, above + '.__init__', True)
        for order in self.orders[owner] if not keys else ():
            rows = [(one.target.id, above) for above in reversed(order) if above in self.nodes
                    for one in self.nodes[above].body if isinstance(one, ast.AnnAssign)
                    and isinstance(one.target, ast.Name)]
            names = dict(rows)
            for name, one in [*zip(names, node.args), *((one.arg, one.value) for one in node.keywords if one.arg)]:
                if name in names and not isinstance(one, ast.Starred):
                    typed = self.got(self.places, (names[name], name)) - {UNKNOWN}
                    values = self.seen(self.read(one), None)
                    self.field_put((OBJECT, names[name]), name, values - {UNKNOWN} if typed else values)
                    self.note(self.begun_with, (names[name], name), values)

    def of_python(self, name, node, scope):
        given = self.given_to(node)
        first = self.read(node.args[0]) if node.args else NOTHING
        self.asked_by(name, node)
        if name == 'collections.namedtuple':
            return {(MADE, name, node)}
        if name in ('getattr', 'setattr', 'hasattr', 'delattr', 'object.__setattr__') and len(node.args) > 1:
            return self.by_text(name, node, first, scope)
        if name == 'type' and len(node.args) == 1:
            return self.kinds_of(first)
        if name in ('type', *READS_CODE):
            self.note(self.unclear, self.at, {'__call__'} if name in READS_CODE else set())
            return {UNKNOWN}
        if name == 'super':
            owners = {one[1] for one in first if one[0] == OURS} if node.args else {scope.owner} - {None}
            return {(SUPER, owner) for owner in owners}
        if name in SAME:
            return first
        if name == 'functools.partial' and node.args and all(one[0] in (FUNCTION, OURS) for one in first - {NONE}):
            return self.part_of(first - {NONE}, ast.Call(node.args[0], node.args[1:], node.keywords))
        if name in FIRSTS:
            return self.looped_over(first) | (given if len(node.args) > 1 else NOTHING)
        if name == 'dataclasses.field':
            return self.fields_made(node, scope)
        if name == 'iter':
            self.fill(node, self.looped_over(self.seen(first, None)) if len(node.args) < 2 else {UNKNOWN})
            return {(MADE, 'generator', node)}
        if name in (*PROPERTIES, 'collections.defaultdict'):
            return self.made_with(name, node, first)
        if name in ('enumerate', 'zip'):
            parts = [self.looped_over(self.seen(self.read(one), None)) for one in node.args]
            return self.rows_of(node, name, parts if name == 'zip' else [{(MADE, 'int', None)}, *parts[:1]])
        if name in BARE or RESULTS.get(name, 'list') != 'list' or is_class(name) and name not in KEEPS and not any(
                one[0] in (FUNCTION, OURS, OBJECT, SELF, UNKNOWN[0]) or one[:2] == (MADE, name) for one in given):
            return {(MADE, RESULTS.get(name, name), None)}
        if name in RESULTS or is_class(name):
            self.fill(node, self.kept(name, node, first) if name in KEEPS or name in RESULTS else given)
            return {(MADE, RESULTS.get(name, name), node)}
        return {NONE} if python_gives(name, False) is False else {UNKNOWN}

    def made_with(self, name, node, makers):
        if name not in PROPERTIES:
            self.fill((node, HELD), makers)
            self.fill(node, self.made_from(makers, node.args[0]) if node.args else NOTHING)
        for at, word in enumerate(('fget', 'fset')) if name in PROPERTIES else ():
            self.fill((node, word), self.read(*node.args[at:at + 1], *(
                one.value for one in node.keywords if one.arg == word)))
        return {(MADE, name, node)}

    def part_of(self, values, node):
        found = set()
        for one in values:
            if one[0] == OURS:
                self.started(one[1], node)
            else:
                self.handed(one, self.bound_to(one, node), node, False)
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
            given = self.seen(self.given_in(node.args[1:]), None)
            return made if name == 'map' and made else self.looped_over(given) | made
        named = [one.value for one in node.keywords if one.arg and one.arg not in ('key', 'reverse', 'strict')]
        given = self.seen(self.given_in(node.args), None)
        whole = self.read(*(one.value for one in node.keywords if not one.arg))
        if name in MAPS:
            self.fill_keys(node, self.keys_from(given) | self.keys_from(whole) | (TEXT if named else NOTHING))
        return (self.elements if name in MAPS else self.looped_over)(given) | self.read(*named) | self.elements(whole)

    def by_text(self, name, node, first, scope):
        text = node.args[1]
        if not isinstance(text, ast.Constant) or not isinstance(text.value, str):
            return {UNKNOWN} | self.read(*(node.args[2:] if name == 'getattr' else ()))
        if name == 'delattr':
            self.note(self.hidden, node, self.methods(first, '__delattr__'))
            return {NONE}
        if name not in ('setattr', 'object.__setattr__'):
            found, asked = self.attributes(first, text.value, scope)
            self.note(self.hidden, node, asked)
            self.can_lack(node, first, text.value)
            return found | self.read(*node.args[2:])
        self.note(self.hidden, node, self.methods(first if name == 'setattr' else (), '__setattr__'))
        for one in first:
            values = self.read(*node.args[2:])
            if one[0] in (OURS, OBJECT, SELF):
                self.field_put(one, text.value, values)
            else:
                self.add(self.loose, text.value, values)
                self.run_by(node, values, None)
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
        self.can_take_in(kind, name, node, self.held(site) if site else NOTHING)
        if kind in (*TEXTS, 'int', 'float', 'bool'):
            return {(MADE, kind if name in ALIKE else PLAIN[name], None)} if name in (*ALIKE, *PLAIN) else {THEIRS}
        given = self.given_to(node)
        if '%s.%s' % (kind, name) in RESULTS:
            return {(MADE, RESULTS['%s.%s' % (kind, name)], None)}
        held = self.held(site) if site else {UNKNOWN}
        if kind not in (*KEEPS, 'generator', THEIRS[1]):
            self.filled_with({(MADE, kind, site)}, given)
            return held
        if name in JOINS:
            self.filled_with({(MADE, kind, site)}, self.elements(self.seen(self.read(*node.args), None)) | self.read(
                *(one.value for one in node.keywords)))
            self.keys_put({(MADE, kind, site)}, self.keys_from(self.read(*node.args)) | TEXT)
        elif name in PUTS:
            self.filled_with({(MADE, kind, site)}, given)
            self.keys_put({(MADE, kind, site)}, self.read(*node.args[:1]))
        if name == 'items':
            return self.rows_of(node, VIEWS[name], [self.looped_over({(MADE, kind, site)}), held])
        if name in COPIES or name in VIEWS:
            mine = {(MADE, kind, site)}
            self.fill(node, self.looped_over(mine) if name == 'keys' else held | self.elements(self.seen(given, None)))
            self.keys_put({(MADE, kind, node)}, self.looped_over(mine))
            return {(MADE, VIEWS.get(name, kind), node)}
        if name in PUTS + JOINS and name != 'setdefault':
            return {NONE}
        if python_gives('%s.%s' % (kind, name), False) is False:
            return {NONE}
        given = self.read(*node.args[1:]) if name in GETS else given
        return {(MADE, PLAIN[name], None)} if name in PLAIN else held | given | (NOTHING if name in GETS else {THEIRS})


ACTS = {ast.Constant: Values.constant, ast.Name: Values.name, ast.Attribute: Values.attribute,
        ast.Subscript: Values.index, ast.IfExp: Values.branches, ast.BoolOp: Values.branches, ast.If: Values.asked_if,
        ast.While: Values.asked_if, ast.Assert: Values.asked_if, ast.Await: Values.awaited,
        ast.Starred: Values.starred, ast.MatchValue: Values.compared_to,
        ast.NamedExpr: Values.named_value, ast.Lambda: Values.small, ast.FormattedValue: Values.joined,
        ast.BinOp: Values.binary, ast.UnaryOp: Values.signed, ast.Compare: Values.compared, ast.Call: Values.called,
        ast.Assign: Values.assigned, ast.AnnAssign: Values.assigned, ast.AugAssign: Values.added_to,
        ast.For: Values.looped, ast.AsyncFor: Values.looped, ast.comprehension: Values.looped,
        ast.withitem: Values.entered, ast.ExceptHandler: Values.caught, ast.MatchAs: Values.matched,
        ast.MatchStar: Values.matched, ast.Import: Values.imported,
        **dict.fromkeys((ast.MatchMapping, ast.MatchSequence, ast.MatchClass), Values.shaped),
        ast.ImportFrom: Values.imported, ast.FunctionDef: Values.defined, ast.AsyncFunctionDef: Values.defined,
        ast.ClassDef: Values.defined, ast.Return: Values.answered_with, ast.Yield: Values.answered_with,
        ast.YieldFrom: Values.answered_with, **dict.fromkeys(LITERALS, Values.literal)}
ACTS = acts_of(ACTS)


def held_values(trees):
    return Values(trees, ACTS)
