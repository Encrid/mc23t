# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""value_members finds what a name means at a place, and what an object has.

arguments_set
            An argument with a default can have that value too. The function
            itself answers for it, since a call with no such argument does not
            name it.
typed       The type of an argument or of a name shows the class. A type as
            list[Row] shows what the list holds too. python_style names each
            text that is no type.
wants       The methods that Python calls on an argument. The line that gives
            the argument answers for them too.
stated      No class has a method of another name, so nobody looks for it.
unclear     The methods that Python calls on an object that no line shows.
members_of  The first class in the order that has the name gives it. The order
            is that of the class of the object. So SELF has 1 for each class
            below, and `super()` goes through what stands after its own class.
begun_by    A field that gets its value from an argument. So each object can
            have its own function there.
one_of      If the objects of a class have different functions in a field, no
            line shows which one a call of the field reaches.
held        The same for a table that each call of a function makes anew.
CALLABLE    These say that a call is possible, and not which class it is.
beyond      `Owner.run(x)` can come to a method of Python that calls `super()`.
            The search then goes on in the order of the class of x.
first_in    A class of Python that has the name ends the search, and None says
            so. If its method calls `super()`, the search goes on.
attributes  Python calls the function of a property when a line reads it.
tabled      A method that uses `__dict__` can give its object each field. So no
            line shows that the object lacks one.
is_foreign  A class that has 1 of Python above it can have more than we see.
            Each object has what `object` of Python has.
is_open     The lines and this Python do not show 1 of the classes above.
calls_ours  A method of Python can call a method of ours on the same object, as
            `generic_visit` calls `visit`. library_calls reads it. If the
            text leaves the object open, the line is counted. So is a method in
            C, if our class has a method that Python calls.
kinds_of    `type(x)` and `x.__class__` give the class of the object.
looped_over A table gives its keys to a loop. If no line shows a key of a table
            that is not empty, the last round gives UNKNOWN.
is_lacking  An `int` or a `list` never gets a new field. So a line that asks it
            for a name that it lacks asks another object there.
LISTED      What an object of these classes holds is known from its own lines.
elements_at A tuple has its own values at each index, if it is 1 tuple.
loose       A field of an object that no line shows.
KEEPS       The classes of Python that hold what they get.
"""
import ast
import builtins

from syntax.python.class_orders import after
from syntax.python.library_calls import calls_back, owners_of
from syntax.python.scopes import (
    FUNCTIONS, PYTHON, arguments_of, decorated, ends_at, goes_on, has_method, is_called, is_class,
    is_generator, is_shown, is_there, usual_values, without_slices)
from syntax.python.value_flow import (
    ANY, BOUND, CAN_RUN, FUNCTION, GIVEN, LIBRARY, MADE, MODULE, NONE, NOTHING, OBJECT, ONE_OF, OURS, SELF, SUPER,
    THEIRS, UNKNOWN, Flow)

STARTS = '__init__', '__new__', '__post_init__', '__del__'
TEXTS, NUMBERS = ('str', 'bytes'), ('int', 'float', 'bool', 'complex', 'NoneType', 'ellipsis')
KEEPS = ('list', 'dict', 'set', 'tuple', 'frozenset', 'zip', 'map', 'filter', 'enumerate', 'reversed',
         'collections.deque', 'collections.defaultdict', 'collections.OrderedDict')
LISTED = (*KEEPS, 'generator', 'range', 'int', 'float', 'bool', 'NoneType', THEIRS[1])
PROPERTIES = 'property', 'functools.cached_property'
CALLABLE = {(LIBRARY, 'typing.Callable'), (LIBRARY, 'collections.abc.Callable')}
MAPS = 'dict', 'collections.defaultdict', 'collections.OrderedDict'


def is_listed(value):
    return value[2] is not None or value[1] in LISTED


def can_hold(value):
    return value[0] == MADE and value[1] not in (*TEXTS, *NUMBERS) and is_listed(value)


def is_lacking(kind, name):
    return hasattr(builtins, kind) and kind != 'tuple' and not hasattr(getattr(builtins, kind), name)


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
        for name, one in usual_values(top):
            self.add(self.places, (scope.key, name), {
                value for value in self.got(self.facts, one) if value[0] not in (NONE[0], LIBRARY) and (
                    value[0] != MADE or value[2])})
        for one, kind in ((top.args.vararg, 'tuple'), (top.args.kwarg, 'dict')):
            if one:
                self.add(self.places, (scope.key, one.arg), {(MADE, kind, one)})
                self.fill(one, {(GIVEN, scope.key, one.arg)})
                self.fill_keys(one, {(MADE, 'str', None)})

    def typed(self, node, scope):
        held, left = {None: set()}, [(node, None, None)] if node else []
        for one, whole, site in left:
            found = held.setdefault(whole, set())
            if isinstance(one, ast.Constant) and isinstance(one.value, str):
                left += [(self.read_type(one), whole, site)]
            elif isinstance(one, ast.BinOp):
                left += [(one.left, whole, None), (one.right, whole, None)]
            elif isinstance(one, ast.Constant):
                found.add(NONE)
            elif isinstance(one, ast.Subscript):
                name = ast.unparse(one.value).rpartition('.')[2]
                inner = one.slice.elts if isinstance(one.slice, ast.Tuple) else [one.slice]
                inner = inner[:1] if name == 'Annotated' else inner
                if name == 'Literal':
                    found.update(NONE if part.value is None else (MADE, type(part.value).__name__, None)
                                 for part in inner if isinstance(part, ast.Constant))
                    continue
                same = name in ('Optional', 'Union', 'Annotated')
                left += [(part, whole if same else one, None) for part in inner]
                left += [] if same else [(one.value, whole, one)]
            elif whole is None and not CALLABLE.isdisjoint(self.named(one, scope)):
                return set()
            else:
                for value in self.of_type(self.named(one, scope)):
                    holds = value[0] == MADE and value[1] in KEEPS
                    found.add((MADE, value[1], site or one) if holds else value)
                    held |= {site or one: held.get(site or one, set())} if holds else {}
        for site, values in held.items():
            if site:
                self.fill(site, values or {UNKNOWN})
                self.fill_keys(site, values or {UNKNOWN})
        return held[None] if held[None] - {NONE} else set()

    def read_type(self, node):
        if node not in self.types:
            try:
                self.types[node] = ast.parse(node.value, mode='eval').body
            except SyntaxError:
                self.types[node] = ast.Constant(None)
            self.numbered(ast.walk(self.types[node]))
        return self.types[node]

    @staticmethod
    def of_type(values):
        return {(SELF, one[1]) if one[0] == OURS else (MADE, one[1], None) for one in values
                if one[0] == OURS or one[0] == LIBRARY and one[1] not in ('object', 'typing.Any')
                and one not in CALLABLE and is_class(one[1])}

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

    def place_set(self, name, scope):
        return self.place_of(name, scope) or (scope.key, name)

    def looked(self, name, scope):
        place = self.place_of(name, scope)
        if place:
            return self.seen(self.in_time(place, self.got(self.places, place), place[0] == scope.key), scope)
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

    def is_open(self, value):
        every = {one for order in self.orders_of(value) for one in order}
        return any(not is_shown(one[1]) if one[0] == PYTHON else self.foreign.get(one) for one in every)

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
        found, every, names = set(), names, tuple(name for name in names if name in self.stated)
        for value in values:
            if value[0] in (OBJECT, SELF, SUPER):
                self.asks_python(value, every)
            if not names:
                continue
            if value[0] == GIVEN:
                late = '__call__' in names and value[1] != self.steps[self.at][0].key
                self.note(self.wants, value[1:], {ANY, CAN_RUN} if late else {names})
            elif value == UNKNOWN:
                self.note(self.unclear, self.at, names)
            if value[0] in (OBJECT, SELF, SUPER):
                found |= self.functions_of(value, *names)
            elif value[0] == OURS:
                found = found.union(*(self.functions_of((OBJECT, kind), *names) for one, kind in self.got(
                    self.kinds, None) if any(one in order for order in self.orders_of(value))))
        return found

    def asks_python(self, value, names):
        for name in names if self.python_above(value) else ():
            if not self.functions_of(value, name):
                for one in self.python_with(value, name):
                    self.calls_ours(value, one, name)

    def python_above(self, value):
        if value[:2] not in self.theirs:
            self.theirs[value[:2]] = tuple(dict.fromkeys(
                one[1] for order in self.orders_of(value) for one in order if one[0] == PYTHON and is_shown(one[1])))
        return self.theirs[value[:2]]

    def python_with(self, value, name, below=None):
        found = set()
        for order in self.orders_of(value):
            names = [one[1] for one in order if one[0] == PYTHON and is_shown(one[1])]
            if below is None or below in names:
                found.update(owners_of(names[names.index(below) + 1 if below else 0:], name)[:1])
        return found or {*owners_of(['object'], name)} if below != 'object' else found

    def in_class(self, values, name):
        return NOTHING.union(*(self.got(self.places, place) for value in values if value[0] in (OBJECT, SELF)
                               for place in self.members_of(value, name)[0] - {None}))

    def called_in(self, node, values, *names):
        self.note(self.hidden, node, self.methods(values, *names))

    def one_of(self, values):
        every = {one[:2] for one in values if one[0] in (FUNCTION, OURS) or one[0] in (OBJECT, SELF)
                 and self.functions_of(one, '__call__')}
        return {ONE_OF} if len(every) > 1 else set()

    def held(self, site):
        top = self.root(site)
        tokens = {one for one in self.got(self.contents, top) if one[0] == GIVEN}
        while isinstance(top, tuple):
            top = top[0]
        home = self.homes.get(top)
        is_other = tokens and home != self.reader and isinstance(self.inner[home].node, (*FUNCTIONS, ast.Lambda))
        return super().held(site) | (self.one_of(self.seen(tokens, None)) if is_other else NOTHING)

    def held_by(self, place, value, scope):
        found, asked = self.one_of(self.got(self.begun_with, place)), set()
        for one in self.seen(self.in_time(place, self.got(self.places, place), False), scope):
            node = self.inner[one[1]].node if one[0] == FUNCTION else None
            found |= self.held(one[2]) if one[:2] == (MADE, 'functools.partialmethod') else NOTHING
            asked |= self.run_through(one, 'fget')
            asked |= self.functions_of(one, '__get__') if one[0] == OBJECT else NOTHING
            if node is None or one[2] or value[0] == OURS and not decorated(node, 'classmethod'):
                found.add(one)
            elif decorated(node, 'property', 'cached_property'):
                asked.add(one[1])
            elif not decorated(node, 'setter', 'deleter'):
                bound = one[1][1].startswith(place[0][1] + '.') and not decorated(node, 'staticmethod')
                found.add((FUNCTION, one[1], int(bound)))
        return found, asked

    def run_through(self, value, word):
        held = self.held((value[2], word)) if value[0] == MADE and value[1] in PROPERTIES and value[2] else NOTHING
        return {one[1] for one in held if one[0] == FUNCTION}

    def attributes(self, values, name, scope):
        found, asked = set(), set()
        for value in values:
            if value[0] == MODULE:
                place = (value[1], '', 0), name
                found |= self.seen(self.in_time(place, self.got(self.places, place), False), scope)
            elif value[0] in (OURS, OBJECT, SELF, SUPER):
                places, lacks = self.members_of(value, name, fields=True)
                lacks = lacks and (self.last or name not in self.stated)
                self.unsure.add(self.at)
                for held, getters in (self.held_by(place, value, scope) for place in places - {None}):
                    found |= held
                    asked |= getters
                asked |= self.methods([value], '__getattribute__')
                tabled = any(one in self.tabled for order in self.orders_of(value) for one in order)
                asked |= self.methods([value], '__getattr__') if lacks and not hasattr(
                    object, name) and not tabled else set()
                found |= self.of_python_above(value, name) if None in places or lacks and (
                    not places or self.is_foreign(value)) else set()
            elif value[0] == LIBRARY:
                whole = '%s.%s' % (value[1], name)
                path = self.dotted[scope.key[0]].get(whole)
                found.add((MODULE, path) if path else (LIBRARY, whole) if is_there(whole) else UNKNOWN)
            elif value[0] == MADE and not is_lacking(value[1], name):
                held = self.held(value[2]) if value[2] and (value[1] not in KEEPS or value[1] == 'tuple') else NOTHING
                is_field = value[1] == 'tuple' and value[2] and (held or not self.last)
                self.unsure.update([self.at] if is_field else ())
                found |= {(BOUND, value[1], name, value[2])} if has_method(value[1], name) else held if is_field else {
                    UNKNOWN} | held
            elif value != NONE and value[0] != MADE:
                found.add(UNKNOWN)
                if value == UNKNOWN:
                    self.note(self.unclear, self.at, {name, '__getattr__', '__getattribute__'})
        for key in asked:
            found |= self.seen(self.got(self.answers, key), scope)
        return found, asked

    def kinds_of(self, values):
        return NOTHING.union(*(self.kinds_below(one[1]) if one[0] == SELF else {(OURS, one[1])} if one[0] == OBJECT
                               else {(LIBRARY, one[1])} if one[0] == MADE else {UNKNOWN} for one in values))

    def of_python_above(self, value, name):
        if name == '__class__':
            return self.kinds_of({value})
        above = self.python_with(value, name)
        for one in above:
            self.calls_ours(value, one, name)
        return {(BOUND, one, name, None) if is_called(one, name) else UNKNOWN for one in above} or {UNKNOWN}

    def calls_ours(self, value, kind, name):
        value = (SELF, value[1]) if value[0] == SUPER else value
        names, others = self.comes_back(value[:2], kind, name)
        self.note(self.hidden, self.steps[self.at][1], NOTHING.union(*(
            self.functions_of(value, inner) for inner in names)))
        if any(self.functions_of(value, inner) for inner in others):
            self.note(self.unclear, self.at, {'__call__'})

    def comes_back(self, value, kind, name):
        if (value, kind, name) in self.backs:
            return self.backs[value, kind, name]
        every = {inner for order in self.orders_of(value) for one in order if one in self.scopes
                 for inner in self.scopes[one].names} - {*STARTS}
        names, others, left = set(), set(), [(kind, name)]
        for owner, member in left:
            row = calls_back(owner, member)
            if row is None:
                inner = every.intersection(self.magic) - {name}
                others |= inner if is_called(owner, member) and member not in STARTS else set()
                continue
            names |= {inner for inner in every if inner in row.names or inner.startswith(row.starts)}
            others |= every if row.is_loose else every & row.others
            inner = [(one, each) for each in row.names - every for one in self.python_with(value, each)]
            inner += [(one, each) for each in row.above for one in self.python_with(value, each, owner)]
            left += [one for one in dict.fromkeys(inner) if one not in left]
        self.backs[value, kind, name] = names, others - names
        return self.backs[value, kind, name]

    def elements(self, values):
        found = set()
        for value in values:
            if value[0] == MADE:
                found |= {value} if value[1] in TEXTS else self.held(value[2]) if value[2] else {
                    THEIRS if is_listed(value) else UNKNOWN}
            elif value[0] in (FUNCTION, OURS, GIVEN) or value == UNKNOWN:
                found.add(value)
            elif value[0] in (OBJECT, SELF):
                each = self.methods([value], '__iter__', '__getitem__')
                found |= NOTHING.union(*map(self.gives_at, each)) \
                    if each else {UNKNOWN} if self.is_foreign(value) else NOTHING
        return found

    def looped_over(self, values):
        found, maps = set(), {one for one in values if one[0] == MADE and one[1] in MAPS and one[2] is not None}
        for one in maps:
            keys = self.got(self.key_rows, self.root(one[2]))
            found |= keys if keys or not self.last or not self.held(one[2]) else {UNKNOWN}
        return found | self.elements(values - maps)

    def keys_of(self, values):
        return NOTHING.union(*(self.got(self.key_rows, self.root(one[2])) for one in values if one[0] == MADE
                               and one[1] in MAPS and one[2] is not None))

    def keys_put(self, values, keys):
        for one in self.rooted(values):
            if one[0] == MADE and one[1] in MAPS and one[2] is not None:
                self.fill_keys(one[2], keys)

    def keys_from(self, values):
        maps = {one for one in values if one[0] == MADE and one[1] in MAPS}
        return self.looped_over(maps) | self.elements_at(self.elements(values - maps), 0)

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
                place = self.place_set(self.renamed.get(one, one.id), scope)
                self.add(self.places, place, given if place[0] == scope.key else self.seen(given, None))
            elif isinstance(one, (ast.Tuple, ast.List)):
                self.note(self.hidden, one, self.each_of(self.seen(given, None)))
                star = next((at for at, inner in enumerate(one.elts) if isinstance(inner, ast.Starred)), len(one.elts))
                count = len(one.elts) if star == len(one.elts) else None
                left += [(inner, self.elements_at(given, at, count) if at < star else self.looped_over(given))
                         for at, inner in enumerate(one.elts)]
            elif isinstance(one, ast.Starred):
                self.fill(one, given)
                left.append((one.value, {(MADE, 'list', one)}))
            elif isinstance(one, ast.Attribute):
                self.field_set(one, self.seen(given, None))
                self.begun_by(one, {value for value in given if value[0] == GIVEN and value[1] == scope.key})
            elif isinstance(one, ast.Subscript):
                whole = self.read(one.value)
                self.filled_with(whole, self.elements(self.seen(given, None)) if isinstance(
                    one.slice, ast.Slice) else given)
                self.note(self.hidden, one, self.methods(whole, '__setitem__'))
                self.put_in(one, whole, given)

    def begun_by(self, target, tokens):
        for one in self.read(target.value) if tokens else ():
            if one[0] in (OBJECT, SELF):
                self.note(self.begun_with, (one[1], target.attr), self.seen(tokens, None))

    def field_set(self, target, values):
        for one in self.read(target.value):
            if one[0] in (OURS, OBJECT, SELF, MODULE):
                setters = {key for key in (self.functions_of(one, target.attr) if one[0] != MODULE else ())
                           if decorated(self.inner[key].node, 'setter')}
                made = self.members_of(one, target.attr)[0] - {None} if one[0] in (OBJECT, SELF) else ()
                setters.update(key for place in made for value in self.got(self.places, place)
                               for key in self.run_through(value, 'fset'))
                self.note(self.hidden, target, setters)
                if one[0] == MODULE:
                    self.add(self.places, ((one[1], '', 0), target.attr), values)
                elif not setters:
                    self.field_put(one, target.attr, values)
            else:
                self.add(self.loose, target.attr, values)
                self.run_by(target, values, None)

    def filled_with(self, values, given):
        for one in self.seen(values, None):
            if one[0] == MADE and one[2] is not None and one[1] not in TEXTS:
                self.fill(one[2], given)

    def gives(self, key):
        return self.got(self.yields if is_generator(self.inner[key].node) else self.answers, key)

    def gives_at(self, key):
        node = self.inner[key].node
        names, found = tuple(arguments_of(node)[1:2]) if hasattr(node, "args") else (), set()
        if getattr(node, 'name', '') != '__getitem__' or is_generator(node):
            return self.gives(key)
        for one in without_slices(node, names):
            found |= self.read(one)
        return found

    def starts_of(self, owner):
        found = {key for name in STARTS for key in self.functions_of((OBJECT, owner), name)}
        return found.union(*(self.got(self.makers, one) for order in self.orders[owner] for one in order))
