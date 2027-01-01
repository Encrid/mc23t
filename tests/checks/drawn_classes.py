# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""drawn_classes makes small programs of classes that stand above each other. The
methods have the same names in several classes, and they call each other.

A class has 0 to 3 bases, so 2 of them often share 1 above. Python itself says
which bases it takes and which method comes first, so no order stands here.

MEMBERS  What a class can have. Each has its line, the call through `self`, the
         call through `super()`, the call of a class by its name, and what it
         gives. `{s}` is the object, and `{c}` a class.
ALWAYS   Each object of Python has these, also if no class of ours has one.
BASES    How the line of a class names a base.
PYTHON   Classes of Python that can stand among the bases. 1 has a method of a
         name that ours have too, and 1 stands above another.
GONE     The reader does not get its file. So it is a class that Python lacks on
         a different system, and a program with it is unsure.
THEIRS   A method of 1 of the classes of PYTHON.
UNSURE   A base that can be 2 classes. Python takes the first one, and a reader
         must allow both.
is_good  Python finds the member for each object that can come to this line.
SHAPES   The bases of each class, by number. In `shared`, 2 or 3 classes share 1
         above them. In `many`, a base of a base is unsure too, so a reader
         cannot take each order alone. In `long`, a method that comes from above
         gives the base of the next class, so a reader needs a turn for each one.
         All of them ask only for what is above.
"""
import queue
import string

MEMBERS = {
    'walk': ('def walk(self):', '{s}.walk()', 'walk()', '{c}.walk({s})', '0'),
    'turn': ('def turn(self):', '{s}.turn()', 'turn()', '{c}.turn({s})', '0'),
    'make': ('@classmethod\ndef make(cls):', '{s}.make()', 'make()', '{c}.make()', '0'),
    'size': ('@property\ndef size(self):', '{s}.size', 'size', '', '0'),
    '__init__': ('def __init__(self):', '{s}.__init__()', '__init__()', '{c}.__init__({s})', 'None'),
    '__str__': ('def __str__(self):', 'str({s})', '__str__()', '{c}.__str__({s})', "'a'"),
    '__iter__': ('def __iter__(self):', 'list({s})', '__iter__()', '{c}.__iter__({s})', 'iter(())'),
    '__add__': ('def __add__(self, other):', '{s} + 1', '__add__(1)', '{c}.__add__({s}, 1)', '1'),
    '__radd__': ('def __radd__(self, other):', '1 + {s}', '__radd__(1)', '{c}.__radd__({s}, 1)', '1')}
ALWAYS = '__init__', '__str__'
BASES = {
    'name': ('', '{c}'), 'second name': ('Kind{k} = {c}', 'Kind{k}'),
    'answer': ('def same{k}(kind):\n    return kind\n', 'same{k}({c})'), 'table': ('KINDS{k} = [{c}]', 'KINDS{k}[0]')}
NAMING = ('isinstance({s}, {c})', 'issubclass({c}, ({c}, int))', '{s} is {c}', 'kind: {c} = 1',
          'try:\n    pass\nexcept {c}:\n    pass')
PYTHON = {'string.Formatter': string.Formatter, 'queue.Queue': queue.Queue, 'queue.LifoQueue': queue.LifoQueue,
          'gone.Row': type('Row', (string.Formatter,), {})}
GONE = '''import string


class Row(string.Formatter):
    def __init__(self):
        super().__init__()
'''
THEIRS = "super().format('a')", "{s}.format('a')"
UNSURE = 'Some{k} = {c} if done else {d}', 'Some{k}'
WAYS = 'self', 'super', 'super of', 'class', 'other', 'pair', 'naming', 'theirs'
SHAPES = {
    'shared': (((), (0,), (0,), (1, 2)), ((), (), (0, 1), (0,), (2, 3)), ((), (0,), (0,), (0,), (1, 2, 3))),
    'many': (((), (), (), (0,), (1,), (2,), (3, 4, 5)),), 'long': (((), *((at,) for at in range(11))),)}
GIVE = 'def give_{k}(self):\n    return Kind_{k}'


def moved(text):
    return ''.join('    ' + line + '\n' for line in text.splitlines())


class Kin:
    def __init__(self, draw, name, unsure, shape=''):
        self.draw, self.name, self.unsure, self.shape = draw, name, unsure, shape
        self.circle, self.hidden, self.ways = False, False, []
        self.kinds, self.bases, self.owned = {}, {}, {}
        members = [*dict.fromkeys([*(ALWAYS if shape == 'many' else ()), *draw.order(MEMBERS)])][:3]
        rows = draw.pick(SHAPES[shape]) if shape else [None] * (3 + draw.below(4))
        self.cut = draw.below(len(rows)) if shape != 'long' and draw.happens() else len(rows)
        for at, row in enumerate(rows):
            kind = 'Kind_%d' % at
            self.drawn_class(kind, draw.order(self.kinds)[:draw.below(4)] if row is None else draw.order(
                'Kind_%d' % one for one in row))
            self.owned[kind] = [one for one in members if draw.happens()] or members[:1]
        first, last = name + '_a', name + '_b'
        top = 'import queue\nimport string\n\nimport gone\nfrom limit import done'
        self.parts = {first: [top], last: ['%s\nimport %s' % (top, first)]}
        for kind in self.kinds:
            self.parts[self.file_of(kind)].append('\n\n'.join([self.head_of(kind)] + [
                moved(self.method_of(kind, one, members)) for one in self.owned[kind]] + [
                    moved(GIVE.format(k=int(kind[5:]) + 1))] * (shape == 'long' and kind != [*self.kinds][-1])))

    def drawn_class(self, name, bases):
        every, bases = {**PYTHON, **self.kinds}, [*bases]
        theirs = self.draw.order(PYTHON if self.unsure else [*PYTHON][:-1])
        for one in theirs[:1 + self.draw.below(2)] if self.draw.happens(3) else ():
            bases.insert(self.draw.below(len(bases) + 1), one)
        while name not in self.kinds:
            try:
                self.kinds[name] = type(name, tuple(every[one] for one in bases), {})
            except TypeError:
                bases.remove(next((one for one in bases if one in PYTHON), bases[0]))
        self.bases[name] = bases

    def file_of(self, kind):
        return '%s_%s' % (self.name, 'a' if int(kind[5:]) < self.cut else 'b')

    def told(self, kind, other):
        return other if self.file_of(kind) == self.file_of(other) else '%s.%s' % (self.file_of(other), other)

    def head_of(self, kind):
        above, words = [], []
        for number, base in enumerate(self.bases[kind]):
            if base in PYTHON:
                words.append(base)
                continue
            way, key = self.draw.pick(BASES), '%s_%d' % (kind[5:], number)
            line, word = UNSURE if self.unsure and (self.shape or self.draw.happens()) else BASES[way]
            if self.shape == 'long' and base != 'Kind_0':
                line, word = '', '{c}().give_%s()' % base[5:]
            other = self.draw.pick(one for one in self.kinds if int(one[5:]) < int(kind[5:]))
            above += [line.format(c=self.told(kind, base), d=self.told(kind, other), k=key)] if line else []
            words.append(word.format(c=self.told(kind, base), k=key))
            self.ways.append(way)
        return '\n\n'.join([*above, 'class %s%s:' % (kind, '(%s)' % ', '.join(words) if words else '')])

    def method_of(self, kind, member, members):
        head, *_, end = MEMBERS[member]
        calls = [self.drawn_call(kind, member, self.draw.pick(members)) for _ in range(self.draw.below(4))]
        lines = ['if done():\n    return ' + end, *filter(None, calls), 'return ' + end]
        return head + '\n' + moved('\n'.join(lines))

    def above(self, kind):
        return [one.__name__ for one in self.kinds[kind].__mro__ if one.__name__ in self.kinds]

    def has_theirs(self, kind):
        orders = [one.__mro__ for one in self.kinds.values() if self.kinds[kind] in one.__mro__]
        return all(string.Formatter in order[order.index(self.kinds[kind]):] for order in orders)

    def is_good(self, orders, name):
        return name in ALWAYS or all(any(name in self.owned[one] for one in order) for order in orders)

    def drawn_call(self, kind, member, name):
        way = self.draw.pick(WAYS[:3] if self.shape else WAYS)
        _, own, after, whole, _ = MEMBERS[name]
        me, mine = ('cls', 'cls()') if member == 'make' else ('self', 'self')
        orders = [order for order in map(self.above, self.kinds) if kind in order]
        other = self.draw.pick(self.above(kind) if way == 'class' else [
            one for one in self.kinds if self.file_of(one) <= self.file_of(kind)])
        good, text = self.is_good([self.above(other)], name), self.told(kind, other)
        if way.startswith('super'):
            good = self.is_good([order[order.index(kind) + 1:] for order in orders], name) and (
                member != 'make' or name == 'make')
            text = ('super().' if way == 'super' else 'super(%s, %s).' % (kind, me)) + after
        elif way == 'self':
            good, text = self.is_good(orders, name), own.format(s=mine)
        elif way == 'pair':
            good, text = self.unsure and self.is_good([self.above(other)], '__add__'), '%s() + %s()' % (
                text, self.told(kind, self.draw.pick(self.above(kind))))
        elif way == 'theirs':
            good, text = self.has_theirs(kind), self.draw.pick(THEIRS[member == 'make':]).format(s=mine)
        elif way == 'naming':
            good, text = True, self.draw.pick(NAMING).format(s=me, c=text)
        else:
            is_ours = self.unsure or way == 'other' or any(
                name in self.owned[one] for one in self.above(other))
            good, text = good and is_ours and (whole or way == 'other'), whole.format(
                c=text, s=mine) if way == 'class' else own.format(s=text + '()')
        self.ways += [way] if good else []
        return text if good else ''

    def names(self):
        return [(self.file_of(kind) + '.py', '%s.%s' % (kind, one)) for kind, names in self.owned.items()
                for one in names]

    def visited(self):
        return [(self.file_of(kind), kind) for kind in self.kinds]

    def texts(self):
        return {file + '.py': '\n\n\n'.join(parts) + '\n' for file, parts in self.parts.items()}
