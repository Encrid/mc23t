# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""asked_methods tells which methods of an object Python calls itself: for an
operator, a loop, a test, a text, and for its own functions.

ASKED       What a function of Python calls on each argument.
WITHIN      What it calls on each value that an argument holds.
FIRSTS      These functions loop over an object only if it has none of these.
RUNS        The functions and methods of Python that call their first argument.
            `iter` does so if it gets 2 arguments.
            Those of RUN are names of arguments that Python calls. If that is a
            function of Python too, it gets what the other arguments hold.
LONG        Python also asks for the length of what it puts into a list. For a
            tuple, only the versions before 3.14 do.
KEYED       The methods of a table that look for their first argument.
PAIRED      Python asks the second argument too, as for an operator.
OWN         If the class has the method, Python calls no other one. If not, it
            can call many, and no row says which.
FREE        Python calls nothing on the first argument of these.
WHOLE       The row tells of each argument, and not only of the first one.
QUIET       The methods of a table that call nothing on what it holds.
STORED      Those that only keep what they get, or their last argument.
PASSED      These give their arguments to the function as they are, and not
            what is in them.
LOOPED      The methods that go through what they get.
either      Each of the methods can be the one, since the other side of the
            operator can be first.
keyed       A table compares 2 keys with the same hash. An object with no hash
            is no key.
inner_same  To compare 2 tables, Python compares what they hold. It first looks
            for a pair that is not equal.
sided       Python asks the other side if the first one has no such method, or
            if it gives NotImplemented. It asks the other side first if that is
            of a class below.
each_of     A loop asks the object for an iterator, and then that one for each
            value. An object with no iterator has no length to ask for.
joined_to_map
            A table or its pairs come into a `dict`. Python loops over each
            pair.
by_keys     A `dict` loops over an object only if it has no method `keys`.
            MAPS has the tables that do so.
searched    `x in y` loops over an object that has no `__contains__`, and
            compares x with each value.
by_index    `reversed` and `join` look for a method first. If the object has
            only an index, they ask for its length.
deep        The text of a table has the text of all that it holds.
formatted   A text that asks for a field of an object does not ask the object
            for its text. No line shows that field, so it is counted. The same
            holds if no line shows the text, or if Python refuses it. The form
            of a field can name more fields, and they come after it.
same_class  For 2 objects of 1 class, `+` and its kind ask only the first one.
"""
import ast
import contextlib
import re
import string

from syntax.python.scopes import declines
from syntax.python.value_flow import LIBRARY, MADE, NOTHING, OBJECT, SELF
from syntax.python.value_members import MAPS, TEXTS, Members, can_hold

SWAPPED = {'Add': 'add', 'Sub': 'sub', 'Mult': 'mul', 'MatMult': 'matmul', 'Div': 'truediv', 'FloorDiv': 'floordiv',
           'Mod': 'mod', 'Pow': 'pow', 'LShift': 'lshift', 'RShift': 'rshift', 'BitOr': 'or', 'BitXor': 'xor',
           'BitAnd': 'and'}
ORDERS = {'Eq': ('__eq__',), 'NotEq': ('__ne__', '__eq__'), 'Lt': ('__lt__', '__gt__'), 'LtE': ('__le__', '__ge__'),
          'Gt': ('__gt__', '__lt__'), 'GtE': ('__ge__', '__le__'), 'In': ('__contains__', '__iter__', '__getitem__'),
          'NotIn': ('__contains__', '__iter__', '__getitem__')}
SIGNS = {'USub': ('__neg__',), 'UAdd': ('__pos__',), 'Invert': ('__invert__',), 'Not': ('__bool__', '__len__')}
INDEXED = {ast.Load: ('__getitem__',), ast.Store: ('__setitem__',), ast.Del: ('__delitem__',)}
EACH, TOLD, TRUE = ('__iter__', '__getitem__'), ('__str__', '__repr__'), ('__bool__', '__len__')
HASH, EQUAL, REPR, LEAST = ('__hash__',), ('__eq__',), ('__repr__',), ('__lt__', '__gt__')
ENTERED = '__enter__', '__exit__', '__aenter__', '__aexit__'
COUNTED = '__int__', '__index__', '__float__'
LENGTH = '__len__', '__length_hint__'
ASKED = {'len': ('__len__',), 'bool': TRUE, 'hash': HASH, 'abs': ('__abs__',), 'int': COUNTED[:2],
         'float': ('__float__', '__index__', '__buffer__'), 'complex': ('__complex__', '__float__', '__index__'),
         'bytes': ('__bytes__', '__index__', '__buffer__'), 'bytearray': ('__index__', '__buffer__'),
         'reversed': ('__reversed__',), 'round': ('__round__',), 'next': ('__next__',), 'dir': ('__dir__',),
         'os.fspath': ('__fspath__',), 'operator.getitem': ('__getitem__',), 'operator.contains': ORDERS['In'],
         **dict.fromkeys(('bin', 'hex', 'oct', 'chr', 'range', 'operator.index'), ('__index__',))}
COMPARING = {name for names in ORDERS.values() for name in names[:2]}
FIRSTS = 'bytes', 'bytearray'
PAIRED = {
    **{one: (('__%s__' % one,), ('__r%s__' % one,)) for one in ('divmod', 'pow')},
    **{'operator.' + (one + '_' if one in ('and', 'or') else one): (('__%s__' % one,), ('__r%s__' % one,))
       for one in SWAPPED.values()},
    **{'operator.' + ORDERS[one][0].strip('_'): (ORDERS[one][:1], ORDERS[one][1:])
       for one in ('Lt', 'LtE', 'Gt', 'GtE')},
    'operator.eq': (ORDERS['Eq'], ORDERS['Eq']), 'operator.ne': (ORDERS['NotEq'], ORDERS['NotEq'])}
OWN = {'copy.copy': ('__copy__',)}
FREE = ('id', 'type', 'callable', 'getattr', 'setattr', 'hasattr', 'delattr', 'super', 'isinstance',
        'functools.partial')
WHOLE = ('zip', 'print', 'min', 'max', 'map', 'filter', 'getattr', 'setattr', 'super', 'functools.partial',
         'functools.reduce', *PAIRED)
QUIET = 'clear', 'copy', 'items', 'keys', 'values', 'reverse', 'popleft', 'popitem', 'close', 'throw'
STORED = 'append', 'appendleft', 'insert', 'send', 'get', 'setdefault', 'pop'
LOOPS = ('iter', 'list', 'tuple', 'set', 'frozenset', 'dict', 'sorted', 'sum', 'min', 'max', 'any', 'all', 'map',
         'filter', 'zip', 'enumerate', 'dict.fromkeys', 'functools.reduce', 'collections.deque', 'collections.Counter')
WITHIN = {'any': TRUE, 'all': TRUE, 'sorted': LEAST, 'min': LEAST, 'max': LEAST, 'sum': ('__radd__', '__add__'),
          **dict.fromkeys(('set', 'frozenset', 'dict.fromkeys', 'collections.Counter'), HASH),
          'bytes': ('__index__',), 'bytearray': ('__index__',)}
TEXTED = 'str', 'repr', 'ascii', 'print', 'format'
LEAST_OF = 'min', 'max'
ORDERED = 'list', 'tuple', 'collections.deque'
HASHED = 'dict', 'set', 'frozenset', 'collections.defaultdict', 'collections.OrderedDict'
LONG = 'list', 'tuple', 'sorted', 'extend', 'bytes'
KEYED = 'get', 'add', 'setdefault', 'discard', 'remove', 'pop', 'count', 'index'
LOOPED = ('extend', 'extendleft', 'update', 'join', 'union', 'difference', 'intersection', 'symmetric_difference',
          'writelines')
RUNS = ('map', 'filter', 'functools.reduce', 'functools.partial', 'itertools.starmap', 'atexit.register', 'submit')
PASSED = 'functools.partial', 'atexit.register', 'submit'
RUN = 'key', 'target', 'initializer', 'default_factory'
NUMBER = re.compile('%[^%a-z]*[a-qt-z]')


def runs_first(name, node):
    return name in RUNS or name == 'iter' and len(node.args) > 1


def looped_in(name, given):
    if len(given) > 1 and name in (*LEAST_OF, 'iter'):
        return ()
    return given if name in ('zip', 'collections.Counter') else given[1:] if name in RUNS else given[:1]


def fields_asked(text):
    if not isinstance(text, str):
        return None
    with contextlib.suppress(ValueError):
        rows = [row for one in string.Formatter().parse(text) for row in (one, *string.Formatter().parse(one[2] or ''))]
        return [one[1::2] for one in rows if one[1] is not None]
    return None


class Asked(Members):
    def either(self, values, *names):
        return NOTHING.union(*(self.methods(values, name) for name in names))

    def can_have(self, one, found):
        return found or one[0] not in (OBJECT, SELF) or self.is_foreign(one)

    def keyed(self, values):
        return self.methods(values, *HASH) | self.same_key(values)

    def same_key(self, values):
        return self.methods({one for one in values if self.can_have(one, self.methods({one}, *HASH))}, *EQUAL)

    def sided(self, left, right, names, others):
        found = [self.methods({one}, *names) for one in left]
        above = [one[1] for one in left if one[0] in (OBJECT, SELF)]
        asks = any(not keys or any(declines(self.inner[key].node) for key in keys) for keys in found) or any(
            one[0] in (OBJECT, SELF) and one[1] in self.below[owner] for one in right for owner in above)
        if left and others[0] not in COMPARING:
            right = {one for one in right if any(not self.same_class(one, other) for other in left)}
        return NOTHING.union(*found, self.methods(right, *others) if asks else NOTHING)

    def same_class(self, one, other):
        return one[0] in (OBJECT, SELF) and other[0] in (OBJECT, SELF) and one[1] == other[1] and (
            one[0] == other[0] == OBJECT or len(self.below[one[1]]) == 1)

    def each_of(self, values, long=False):
        found = set()
        for one in values:
            each = self.methods({one}, *EACH)
            answers = NOTHING.union(*(self.got(self.answers, key) for key in each))
            found |= each | self.methods(answers, '__next__')
            found |= self.methods({one}, *LENGTH) if long and self.can_have(one, each) else NOTHING
        return found

    def by_keys(self, values):
        found = set()
        for one in values:
            own = self.methods({one}, 'keys')
            found |= own | self.each_of(NOTHING.union(*(self.got(self.answers, key) for key in own)) if own else {one})
            found |= self.methods({one}, '__getattr__') if not own else NOTHING
            found |= self.methods({one}, '__getitem__') if own else NOTHING
        return found

    def joined_to_map(self, values):
        pairs = self.elements({one for one in values if one[0] != MADE or one[1] not in MAPS})
        return self.by_keys(values) | self.each_of(pairs, True) | self.keyed(self.deep(self.elements(pairs)))

    def searched(self, values, given):
        loops = {one for one in values if not self.methods({one}, '__contains__') and self.methods({one}, *EACH)}
        return self.each_of(loops) | self.same_by(given, self.elements(loops)) if loops else NOTHING

    def by_index(self, values, first):
        return NOTHING.union(*(self.methods({one}, '__len__') for one in values if not self.methods(
            {one}, first) and self.can_have(one, self.methods({one}, '__getitem__'))))

    def deep(self, values):
        left, seen = [{*values}], {*values}
        for one in left:
            tables = {value for value in one if can_hold(value)}
            inner = (self.elements(tables) | self.keys_of(tables)) - seen
            seen |= inner
            left += [inner] if inner else []
        return seen

    def told_by(self, values, form=''):
        first = REPR if form == 'r' else TOLD if form == 's' else ('__format__', *TOLD)
        return self.methods(values, *first) | (
            self.methods(self.deep(values) - values, *REPR) if REPR[0] in self.stated else NOTHING)

    def same_by(self, *sides):
        return self.either(NOTHING.union(*map(self.deep, sides)), *EQUAL) if EQUAL[0] in self.stated else NOTHING

    def inner_same(self, left, right, *names):
        return self.either((self.deep(left) - left) | (self.deep(right) - right), *EQUAL, *names)

    def asked_of(self, name, given):
        every = NOTHING.union(*given)
        if name in TEXTED:
            return self.told_by(every, {'str': 's', 'print': 's', 'format': ''}.get(name, 'r'))
        if name in PAIRED:
            own, others = PAIRED[name]
            inner = self.inner_same(every, NOTHING, *own, *others) if others[0] in COMPARING else NOTHING
            if len(given) != 2 or given[0] is given[1]:
                return self.either(every, *own, *others) | inner
            return self.sided(given[0], given[1], own, others) | inner
        found = self.methods(self.deep(every) if name == 'hash' else every, *ASKED.get(name, ()))
        if name == 'int':
            left = {one for one in every if not self.methods({one}, *ASKED[name])}
            found |= self.either(left, '__trunc__', '__buffer__')
        if name in FIRSTS:
            found |= self.each_of({one for one in every if not self.methods({one}, *ASKED[name])}, name in LONG)
        if name == 'reversed':
            found |= self.by_index(every, '__reversed__')
        if name in LOOPS:
            found |= self.joined_to_map(every) if name == 'dict' else self.each_of(
                NOTHING.union(*looped_in(name, given)), name in LONG)
        if name in WITHIN:
            found |= self.within(every if name in LEAST_OF and len(given) > 1 else self.elements(every), WITHIN[name])
        return found

    def within(self, values, names):
        if names in (TRUE, HASH):
            return self.keyed(self.deep(values)) if names == HASH else self.methods(values, *names)
        inner = self.inner_same(values, NOTHING, *names) if names == LEAST else NOTHING
        return self.either(values, *names) | inner

    def asked_by(self, name, node, method=False):
        given = [self.elements(self.read(one.value)) if isinstance(one, ast.Starred) else self.read(one)
                 for one in node.args]
        found = set() if method else self.asked_of(name, given if name in (*WHOLE, *RUNS) else given[:1])
        called = [*node.args[:runs_first(name, node)], *(one.value for one in node.keywords if one.arg in RUN)]
        for one in self.read(*called):
            if one[0] == LIBRARY:
                inner = given[1:] if name in PASSED else [self.elements(values) for values in given[name in RUNS:]]
                found |= self.asked_of(one[1], [NOTHING.union(*inner)] * 2 if name == 'functools.reduce' else inner)
        if name in ('isinstance', 'issubclass') and len(given) > 1:
            found |= self.either(given[1] | self.elements(given[1]), '__instancecheck__', '__subclasscheck__')
        if name == 'operator.contains' and len(given) > 1:
            found |= self.searched(*given[:2])
        if name == 'filter' and node.args and isinstance(node.args[0], ast.Constant):
            found |= self.methods(self.elements(given[-1]), *TRUE)
        self.note(self.hidden, node, found | self.methods(self.read(*called), '__call__'))

    def asked_in(self, kind, name, node, held):
        given = self.read(*node.args)
        found = set() if name not in LOOPED else self.joined_to_map(given) if name == 'update' and kind in MAPS else (
            self.each_of(given, long=name in LONG))
        if name == 'join':
            found |= self.by_index(given, '__iter__')
        if name in KEYED and node.args and kind not in TEXTS:
            first = self.read(node.args[0])
            found |= self.keyed(self.deep(first)) if kind not in ORDERED else self.methods(
                first, '__index__') if name == 'pop' else self.same_by(first, held)
        if kind == 'bytes' and name == 'join':
            found |= self.methods(self.elements(given), '__buffer__')
        if name in LOOPED and kind in HASHED and kind not in MAPS:
            found |= self.keyed(self.deep(self.elements(given)))
        if name == 'insert' and kind in ORDERED:
            found |= self.methods(self.read(*node.args[:1]), '__index__')
        if name == 'sort':
            found |= self.within(held, LEAST)
        if name == 'index' and kind in ORDERED or name == 'remove' and kind == 'collections.deque':
            found |= self.told_by(given, 'r')
        if kind in TEXTS and name == 'format':
            found |= self.formatted(node, fields_asked(getattr(getattr(node.func, 'value', None), 'value', None)))
        self.note(self.hidden, node, found)

    def formatted(self, node, parts):
        found, turn = set(), 0
        if parts is None:
            self.counted(node, self.told_by(self.read(*node.args, *(one.value for one in node.keywords))))
            return found
        given = {**{str(at): one for at, one in enumerate(node.args)}, **{one.arg: one.value for one in node.keywords}}
        for name, form in parts:
            first = re.split(r'[.\[]', name)[0]
            told = self.told_by(self.read(given.get(first or str(turn))), form or '')
            turn += not first
            self.counted(node, told if first != name else NOTHING)
            found |= told if first == name else NOTHING
        return found

    def mod_by(self, node, values):
        text = node.left.value if isinstance(node.left, ast.Constant) else '%s %r %d'
        inner, text = values | self.elements(values), text if isinstance(text, str) else text.decode('latin-1')
        found = self.methods(inner, *COUNTED) if NUMBER.search(text) else set()
        for form in 'sr':
            found |= self.told_by(inner, form) if '%' + form in text else NOTHING
        return found
