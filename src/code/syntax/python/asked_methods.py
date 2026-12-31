# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""asked_methods tells which methods of an object Python calls itself: for an
operator, a loop, a test, a text, and for its own functions.

ASKED       What a function of Python calls on each argument.
WITHIN      What it calls on each value that an argument holds.
RUNS        The functions and methods of Python that call their first argument.
            Those of RUN are names of arguments that Python calls. If that is a
            function of Python too, it gets what the other arguments hold.
LONG        Python also asks for the length of what it puts into a list. For a
            tuple, only the versions before 3.14 do.
KEYED       The methods of a table that look for their first argument.
LOOPED      The methods that go through what they get.
either      Each of the methods can be the one, since the other side of the
            operator can be first.
sided       Python asks the other side if the first one has no such method, or
            if it gives NotImplemented. It asks the other side first if that is
            of a class below.
each_of     A loop asks the object for an iterator, and then that one for each
            value.
deep        The text of a table has the text of all that it holds.
"""
import ast
import re

from syntax.python.scopes import declines
from syntax.python.value_flow import LIBRARY, MADE, NOTHING, OBJECT, SELF
from syntax.python.value_members import TEXTS, Members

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
WHOLE = '__int__', '__index__', '__float__'
ASKED = {'len': ('__len__',), 'bool': TRUE, 'hash': HASH, 'abs': ('__abs__',), 'int': (*WHOLE[:2], '__trunc__'),
         'float': ('__float__', '__index__'), 'complex': ('__complex__', '__float__', '__index__'),
         'bytes': ('__bytes__', *EACH, '__len__'), 'reversed': ('__reversed__', '__len__'), 'round': ('__round__',),
         'divmod': ('__divmod__', '__rdivmod__'), 'next': ('__next__',), 'dir': ('__dir__',), 'pow': ('__pow__',),
         'math.trunc': ('__trunc__',), 'math.floor': ('__floor__',), 'math.ceil': ('__ceil__',),
         'os.fspath': ('__fspath__',), 'copy.copy': ('__copy__',), 'copy.deepcopy': ('__deepcopy__',),
         **dict.fromkeys(('bin', 'hex', 'oct', 'operator.index'), ('__index__',))}
LOOPS = ('iter', 'list', 'tuple', 'set', 'frozenset', 'dict', 'sorted', 'sum', 'min', 'max', 'any', 'all', 'map',
         'filter', 'zip', 'enumerate', 'dict.fromkeys', 'functools.reduce', 'collections.deque', 'collections.Counter')
WITHIN = {'any': TRUE, 'all': TRUE, 'sorted': LEAST, 'min': LEAST, 'max': LEAST, 'sum': ('__radd__', '__add__'),
          **dict.fromkeys(('set', 'frozenset', 'dict.fromkeys', 'collections.Counter'), HASH)}
TEXTED = 'str', 'repr', 'ascii', 'print', 'format'
LEAST_OF = 'min', 'max'
LONG = 'list', 'tuple', 'sorted', 'extend'
KEYED = 'get', 'add', 'setdefault', 'discard', 'remove', 'pop', 'count', 'index'
LOOPED = ('extend', 'extendleft', 'update', 'join', 'union', 'difference', 'intersection', 'symmetric_difference',
          'writelines')
RUNS = ('map', 'filter', 'functools.reduce', 'functools.partial', 'itertools.starmap', 'atexit.register', 'submit')
RUN = 'key', 'target', 'initializer', 'default_factory'
NUMBER = re.compile('%[^%a-z]*[a-qt-z]')


class Asked(Members):
    def either(self, values, *names):
        return NOTHING.union(*(self.methods(values, name) for name in names))

    def sided(self, left, right, name, other):
        found = [self.methods({one}, name) for one in left]
        above = [one[1] for one in left if one[0] in (OBJECT, SELF)]
        asks = any(not keys or any(declines(self.inner[key].node) for key in keys) for keys in found) or any(
            one[0] in (OBJECT, SELF) and one[1] in self.below[owner] for one in right for owner in above)
        return NOTHING.union(*found, self.methods(right, other) if asks else NOTHING)

    def each_of(self, values, long=False):
        found = self.methods(values, *EACH)
        answers = NOTHING.union(*(self.got(self.answers, key) for key in found))
        return found | self.methods(answers, '__next__') | (self.methods(values, '__len__') if long else NOTHING)

    def deep(self, values):
        left, seen = [{*values}], {*values}
        for one in left:
            inner = self.elements({value for value in one if value[0] == MADE and value[1] not in TEXTS}) - seen
            seen |= inner
            left += [inner] if inner else []
        return seen

    def told_by(self, values, form=''):
        first = REPR if form == 'r' else TOLD if form == 's' else ('__format__', *TOLD)
        return self.methods(values, *first) | (
            self.methods(self.deep(values) - values, *REPR) if REPR[0] in self.stated else NOTHING)

    def same_by(self, *sides):
        return self.either(NOTHING.union(*map(self.deep, sides)), *EQUAL) if EQUAL[0] in self.stated else NOTHING

    def asked_of(self, name, given):
        every, named = NOTHING.union(*given), name.rpartition('.')
        if name in TEXTED:
            return self.told_by(every, {'str': 's', 'print': 's', 'format': ''}.get(name, 'r'))
        if named[0] == 'operator' and name not in ASKED:
            word = named[2].strip('_')
            if len(given) != 2 or given[0] is given[1]:
                return self.either(every, '__%s__' % word, '__r%s__' % word)
            return self.sided(given[0], given[1], '__%s__' % word, '__r%s__' % word)
        found = self.methods(self.deep(every) if name == 'hash' else every, *ASKED.get(name, ()))
        if name in LOOPS:
            loops = given if name in ('zip', 'collections.Counter') or len(given) < 2 else given[1:] if name in (
                'map', 'filter', 'functools.reduce') else () if name in LEAST_OF else given[:1]
            found |= self.each_of(NOTHING.union(*loops), name in LONG)
        if name == 'dict':
            found |= self.methods(self.elements(self.elements(every)), *HASH)
        if name in WITHIN:
            found |= self.within(every if name in LEAST_OF and len(given) > 1 else self.elements(every), WITHIN[name])
        return found

    def within(self, values, names):
        return self.methods(values, *names) if names == TRUE else self.either(values, *names)

    def asked_by(self, name, node, method=False):
        given = [self.elements(self.read(one.value)) if isinstance(one, ast.Starred) else self.read(one)
                 for one in node.args]
        found = set() if method else self.asked_of(name, given)
        called = [*node.args[:name in RUNS], *(one.value for one in node.keywords if one.arg in RUN)]
        for one in self.read(*called):
            if one[0] == LIBRARY:
                inner = [self.elements(values) for values in given[name in RUNS:]]
                found |= self.asked_of(one[1], [NOTHING.union(*inner)] * 2 if name == 'functools.reduce' else inner)
        if name == 'filter' and node.args and isinstance(node.args[0], ast.Constant):
            found |= self.methods(self.elements(given[-1]), *TRUE)
        self.note(self.hidden, node, found | self.methods(self.read(*called), '__call__'))

    def asked_in(self, kind, name, node, held):
        given = self.read(*node.args)
        found = self.each_of(self.read(*node.args), long=name in LONG) if name in LOOPED else set()
        if name in KEYED and node.args and kind not in TEXTS:
            first = self.read(node.args[0])
            found |= self.same_by(first, held) if kind in ('list', 'tuple', 'collections.deque') else self.methods(
                self.deep(first), *HASH)
        if name in ('update', 'union'):
            found |= self.methods(self.elements(given), *HASH)
        if name == 'sort':
            found |= self.either(held, *LEAST)
        if kind in TEXTS and name == 'format':
            text = getattr(node.func.value, 'value', '')
            found |= self.told_by(given, 'r' if '!r' in text else '') if isinstance(text, str) else NOTHING
        self.note(self.hidden, node, found)

    def mod_by(self, node, values):
        text = node.left.value if isinstance(node.left, ast.Constant) else '%s %r %d'
        inner, text = values | self.elements(values), text if isinstance(text, str) else text.decode('latin-1')
        found = self.methods(inner, *WHOLE) if NUMBER.search(text) else set()
        for form in 'sr':
            found |= self.told_by(inner, form) if '%' + form in text else NOTHING
        return found
