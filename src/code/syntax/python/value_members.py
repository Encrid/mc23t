# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""value_members finds what a name means at a place, and what an object has.

typed       The type of an argument or of a name shows the class. A type as
            list[Row] shows what the list holds too.
wants       The methods that Python calls on an argument. The line that gives
            the argument answers for them too.
stated      No class has a method of another name, so nobody looks for it.
unclear     The methods that Python calls on an object that no line shows.
members_of  The first class in the order that has the name gives it. The order
            is that of the class of the object. So SELF has 1 for each class
            below, and `super()` goes through what stands after its own class.
beyond      `Owner.run(x)` can come to a method of Python that calls `super()`.
            The search then goes on in the order of the class of x.
first_in    A class of Python that has the name ends the search, and None says
            so. If its method calls `super()`, the search goes on.
attributes  Python calls the function of a property when a line reads it.
is_foreign  A class that has 1 of Python above it can have more than we see.
            Each object has what `object` of Python has.
elements_at A tuple has its own values at each index, if it is 1 tuple.
loose       A field of an object that no line shows.
KEEPS       The classes of Python that hold what they get.
"""
import ast
import builtins

from syntax.python.class_orders import after
from syntax.python.scopes import (
    FUNCTIONS, PYTHON, decorated, ends_at, goes_on, has_method, is_class, is_generator, is_there)
from syntax.python.value_flow import (
    BOUND, FUNCTION, GIVEN, LIBRARY, MADE, MODULE, NONE, NOTHING, OBJECT, OURS, SELF, SUPER, THEIRS, UNKNOWN,
    Flow)

STARTS = '__init__', '__new__', '__post_init__'
TEXTS = 'str', 'bytes'
KEEPS = ('list', 'dict', 'set', 'tuple', 'frozenset', 'zip', 'map', 'filter', 'enumerate', 'reversed',
         'collections.deque', 'collections.defaultdict', 'collections.OrderedDict')


class Members(Flow):
    def arguments_set(self, scope):
        top = scope.node
        if not isinstance(top, (*FUNCTIONS, ast.Lambda)):
            return
        every = [*top.args.posonlyargs, *top.args.args, *top.args.kwonlyargs]
        method = scope.owner and scope.around.key == scope.owner and not decorated(top, 'staticmethod')
        for at, one in enumerate(every):
            place = scope.key, one.arg
            if method and at == 0:
                made = decorated(top, 'classmethod') or getattr(top, 'name', '') in ('__new__', '__init_subclass__')
                self.add(self.places, place, self.kinds_below(scope.owner) if made else {(SELF, scope.owner)})
            else:
                self.add(self.places, place, self.typed(one.annotation, scope.around) or {(GIVEN, *place)})
        for one, kind in ((top.args.vararg, 'tuple'), (top.args.kwarg, 'dict')):
            if one:
                self.add(self.places, (scope.key, one.arg), {(MADE, kind, one)})
                self.fill(one, {(GIVEN, scope.key, one.arg)})

    def typed(self, node, scope):
        held, left = {None: set()}, [(node, None, None)] if node else []
        for one, whole, site in left:
            found = held.setdefault(whole, set())
            if isinstance(one, ast.Constant) and isinstance(one.value, str):
                if one not in self.types:
                    self.types[one] = ast.parse(one.value, mode='eval').body
                    self.numbered(ast.walk(self.types[one]))
                left.append((self.types[one], whole, site))
            elif isinstance(one, ast.BinOp):
                left += [(one.left, whole, None), (one.right, whole, None)]
            elif isinstance(one, ast.Constant):
                found.add(NONE)
            elif isinstance(one, ast.Subscript):
                name = ast.unparse(one.value).rpartition('.')[2]
                inner = one.slice.elts if isinstance(one.slice, ast.Tuple) else [one.slice]
                same = name in ('Optional', 'Union', 'Annotated')
                left += [(part, whole if same else one, None) for part in inner]
                left += [] if same else [(one.value, whole, one)]
            else:
                for value in self.of_type(self.named(one, scope)):
                    holds = value[0] == MADE and value[1] in KEEPS
                    found.add((MADE, value[1], site or one) if holds else value)
                    held |= {site or one: held.get(site or one, set())} if holds else {}
        for site, values in held.items():
            if site:
                self.fill(site, values or {UNKNOWN})
        return held[None] if held[None] - {NONE} else set()

    @staticmethod
    def of_type(values):
        return {(SELF, one[1]) if one[0] == OURS else (MADE, one[1], None) for one in values
                if one[0] == OURS or one[0] == LIBRARY and one[1] not in ('object', 'typing.Any')
                and is_class(one[1])}

    def named(self, node, scope):
        first, *words = ast.unparse(node).split('.')
        found = self.looked(first, scope) if first.isidentifier() else NOTHING
        for word in words:
            found = self.attributes(found, word, scope)[0]
        return found

    def place_of(self, name, scope):
        if scope.outer.get(name) is ast.Global:
            return (scope.key[0], '', 0), name
        one = scope if name not in scope.outer else scope.around
        while one and (name not in one.names or one is not scope and isinstance(one.node, ast.ClassDef)):
            one = one.around
        return (one.key, name) if one else None

    def looked(self, name, scope):
        place = self.place_of(name, scope)
        if place:
            return self.seen(self.got(self.places, place), scope)
        return {(MADE, 'str', None)} if name in ('__file__', '__name__') else \
            {(LIBRARY, name)} if hasattr(builtins, name) else NOTHING

    def kinds_below(self, owner):
        return {(OURS, one) for one in self.below[owner]}

    def orders_of(self, value):
        if value[:2] not in self.looks:
            kinds = self.below[value[1]] if value[0] in (SELF, SUPER) else [value[1]]
            rows = [order for one in kinds for order in self.orders[one]]
            if value[0] == SUPER:
                rows = [after(order, value[1]) for order in rows if value[1] in order]
            self.looks[value[:2]] = tuple(dict.fromkeys(rows))
        return self.looks[value[:2]]

    def is_foreign(self, value):
        every = {one for order in self.orders_of(value) for one in order}
        return any(one[0] == PYTHON or self.got(self.foreign, one) for one in every)

    def first_in(self, order, name, seen):
        first = next((one for one in order if (
            ends_at(one[1], name) if one[0] == PYTHON else name in self.scopes[one].names)), None)
        found = {None if first[0] == PYTHON else (first, name)} if first else set()
        return found.union((one, name) for kind, one in self.got(self.fields, name) if kind in seen and one in order)

    def members_of(self, value, *names, fields=False):
        found, lacks, seen = set(), False, (OURS, OBJECT, SELF) if fields and value[0] in (OBJECT, SELF) else (OURS,)
        for order in self.orders_of(value):
            places = next(filter(None, (self.first_in(order, name, seen) for name in names)), set())
            found |= places
            lacks = lacks or not places
        if value[0] == OURS:
            found = found.union(*(self.first_in(order, name, seen) for name in names for order in self.beyond(
                value, name)))
        return found, lacks

    def beyond(self, value, name):
        passed = [one for order in self.orders_of(value) for one in order if one[0] == PYTHON and goes_on(one[1], name)]
        return {after(order, one) for one in passed for order in self.orders_of((SELF, value[1])) if one in order}

    def functions_of(self, value, *names):
        return {one[1] for place in self.members_of(value, *names)[0] - {None}
                for one in self.got(self.places, place) if one[0] == FUNCTION}

    def field_put(self, value, name, values):
        self.note(self.fields, name, {value[:2]})
        self.add(self.places, (value[1], name), values)

    def methods(self, values, *names):
        found, names = set(), tuple(name for name in names if name in self.stated)
        for value in values if names else ():
            if value[0] == GIVEN:
                self.note(self.wants, value[1:], {names})
            elif value == UNKNOWN:
                self.note(self.unclear, self.at, names)
            if value[0] in (OBJECT, SELF, SUPER):
                found |= self.functions_of(value, *names)
        return found

    def called_in(self, node, values, *names):
        self.note(self.hidden, node, self.methods(values, *names))

    def held_by(self, place, value, scope):
        found, asked = set(), set()
        for one in self.seen(self.got(self.places, place), scope):
            node = self.inner[one[1]].node if one[0] == FUNCTION else None
            asked |= self.functions_of(one, '__get__') if one[0] == OBJECT else NOTHING
            if node is None or one[2] or value[0] == OURS and not decorated(node, 'classmethod'):
                found.add(one)
            elif decorated(node, 'property', 'cached_property'):
                asked.add(one[1])
            elif not decorated(node, 'setter', 'deleter'):
                bound = one[1][1].startswith(place[0][1] + '.') and not decorated(node, 'staticmethod')
                found.add((FUNCTION, one[1], int(bound)))
        return found, asked

    def attributes(self, values, name, scope):
        found, asked = set(), set()
        for value in values:
            if value[0] == MODULE:
                found |= self.seen(self.got(self.places, ((value[1], '', 0), name)), scope)
            elif value[0] in (OURS, OBJECT, SELF, SUPER):
                places, lacks = self.members_of(value, name, fields=True)
                lacks = lacks and (self.last or name not in self.stated)
                self.unsure.add(self.at)
                for held, getters in (self.held_by(place, value, scope) for place in places - {None}):
                    found |= held
                    asked |= getters
                asked |= self.methods([value], '__getattribute__')
                asked |= self.methods([value], '__getattr__') if lacks else set()
                theirs = None in places or lacks and (hasattr(object, name) or self.is_foreign(value))
                found |= {THEIRS} if theirs else set()
            elif value[0] == LIBRARY:
                whole = '%s.%s' % (value[1], name)
                path = self.dotted[scope.key[0]].get(whole)
                found.add((MODULE, path) if path else (LIBRARY, whole) if is_there(whole) else UNKNOWN)
            elif value[:2] == THEIRS[:2] or value[0] == BOUND:
                found.add(THEIRS)
            elif value[0] == MADE:
                found |= {(BOUND, value[1], name, value[2])} if has_method(value[1], name) else {THEIRS} if value[
                    2] is None or value[1] in KEEPS and value[1] != 'tuple' else {THEIRS, *self.held(value[2])}
            elif value != NONE:
                found.add(UNKNOWN)
                if value == UNKNOWN:
                    self.note(self.unclear, self.at, {name, '__getattr__', '__getattribute__'})
        for key in asked:
            found |= self.seen(self.got(self.answers, key), scope)
        return found, asked

    def elements(self, values):
        found = set()
        for value in values:
            if value[0] == MADE:
                found |= {value} if value[1] in TEXTS else self.held(value[2]) if value[2] else {THEIRS}
            elif value[0] in (FUNCTION, OURS, GIVEN) or value == UNKNOWN:
                found.add(value)
            elif value[0] in (OBJECT, SELF):
                each = self.methods([value], '__iter__', '__getitem__')
                found |= NOTHING.union(*map(self.gives, each)) \
                    if each else {value} if self.is_foreign(value) else NOTHING
        return found

    def elements_at(self, values, at, count=None):
        found = set()
        for value in values:
            site = value[2] if value[0] == MADE else None
            if site is None or value[1] != 'tuple' or self.root(site) in self.mixed:
                found |= self.elements({value})
            elif isinstance(site, tuple):
                found |= self.held((site[0], at))
            elif not isinstance(site, ast.Tuple) or any(isinstance(one, ast.Starred) for one in site.elts):
                found |= self.elements({value})
            elif at < len(site.elts) and count in (None, len(site.elts)):
                found |= self.seen(self.read(site.elts[at]), None)
        return found

    def spread(self, target, values, scope):
        left = [(target, values)]
        for one, given in left:
            if isinstance(one, ast.Name):
                place = self.place_of(self.renamed.get(one, one.id), scope)
                self.add(self.places, place, given if place[0] == scope.key else self.seen(given, None))
            elif isinstance(one, (ast.Tuple, ast.List)):
                self.note(self.hidden, one, self.each_of(self.seen(given, None)))
                fixed = not any(isinstance(inner, ast.Starred) for inner in one.elts)
                left += [(inner, self.elements_at(given, at, len(one.elts)) if fixed else self.elements(given))
                         for at, inner in enumerate(one.elts)]
            elif isinstance(one, ast.Starred):
                self.fill(one, given)
                left.append((one.value, {(MADE, 'list', one)}))
            elif isinstance(one, ast.Attribute):
                self.field_set(one, self.seen(given, None))
            elif isinstance(one, ast.Subscript):
                whole = self.read(one.value)
                self.filled_with(whole, given)
                self.note(self.hidden, one, self.methods(whole, '__setitem__'))
                self.put_in(one, whole, given)

    def field_set(self, target, values):
        for one in self.read(target.value):
            if one[0] in (OURS, OBJECT, SELF, MODULE):
                setters = {key for key in (self.functions_of(one, target.attr) if one[0] != MODULE else ())
                           if decorated(self.inner[key].node, 'setter')}
                self.note(self.hidden, target, setters)
                if one[0] == MODULE:
                    self.add(self.places, ((one[1], '', 0), target.attr), values)
                elif not setters:
                    self.field_put(one, target.attr, values)
            else:
                self.add(self.loose, target.attr, values)

    def filled_with(self, values, given):
        for one in self.seen(values, None):
            if one[0] == MADE and one[2] is not None and one[1] not in TEXTS:
                self.fill(one[2], given)

    def gives(self, key):
        return self.got(self.yields if is_generator(self.inner[key].node) else self.answers, key)

    def starts_of(self, owner):
        found = {key for name in STARTS for key in self.functions_of((OBJECT, owner), name)}
        return found.union(*(self.got(self.makers, one) for order in self.orders[owner] for one in order))
