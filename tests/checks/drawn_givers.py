# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""drawn_givers makes small programs in which only Python gives a function of
ours its argument. That function calls it, so a circle can go through Python.

GIVERS    The lines that hand the function to Python, and where its argument
          comes from. `handled` stands for each object of Python that gets a
          function of ours in a field.
TAKERS    What our function is, and how it calls its argument. `keeps` is none
          of them, since it calls nothing.
WAYS      What the argument is. With `itself` the line is in the function that
          stands in the argument, so it runs again. With `other` it is a
          different one, and that is no circle.
hidden    No line shows that Python puts the one into the other. So the reader
          only counts such a line.
open      If our function calls nothing, the line is not counted.
"""
GIVERS = {
    'map': 'list(map({f}, [{w}]))', 'filter': 'list(filter({f}, [{w}]))', 'sorted': 'sorted([{w}], key={f})',
    'max': 'max([{w}], key={f})', 'reduce': 'functools.reduce({f}, [0], {w})',
    'starmap': 'list(itertools.starmap({f}, [({w},)]))', 'groupby': 'list(itertools.groupby([{w}], {f}))',
    'partial': 'functools.partial({f}, {w})()', 'field': 'handled({f}, {w})'}
TAKERS = {
    'lambda': ('', '(lambda one, *_: one())'),
    'function': ('def take(one, *_):\n    return one()\n', 'take'),
    'inner': ('def take(one, *_):\n    def deep():\n        return one()\n    return deep()\n', 'take'),
    'passed': ('def use(one):\n    return one()\n\n\ndef take(one, *_):\n    return use(one)\n', 'take'),
    'table': ("def take(one, *_):\n    return {'a': one}['a']()\n", 'take'),
    'every': ('def take(*every):\n    return every[0]()\n', 'take'),
    'object': ('class Take:\n    def __call__(self, one, *_):\n        return one()\n', 'Take()'),
    'method': ('class Take:\n    def run(self, one, *_):\n        return one()\n', 'Take().run'),
    'class': ('class Take:\n    def __init__(self, one, *_):\n        self.made = one()\n', 'Take')}
KEEPS = 'def take(one, *_):\n    return one is None\n', 'take'
WAYS = {'itself': 'walk', 'other': 'first'}
TOP = '''import functools
import itertools
import logging

from limit import done


def first(*_):
    return 0


def handled(take, one):
    handler = logging.Handler()
    handler.emit = take
    handler.handle(one)


{taker}

def walk(*_):
    return 0 if done() else ({line}, 0)[1]


def begin():
    walk()
'''


class Giver:
    def __init__(self, name, giver, taker, way):
        above, called = KEEPS if taker == 'keeps' else TAKERS[taker]
        self.name, self.circle = name, way == 'itself' and taker != 'keeps'
        self.hidden, self.open = self.circle, taker != 'keeps' or giver in ('partial', 'field')
        self.ways = [giver, taker, way]
        self.text = TOP.format(taker=above, line=GIVERS[giver].format(f=called, w=WAYS[way]))

    def names(self):
        return [(self.name + '_a.py', 'walk')]

    def visited(self):
        return []

    def texts(self):
        return {self.name + '_a.py': self.text}


def drawn_givers(draw):
    every = [(giver, taker, 'itself') for giver in GIVERS for taker in TAKERS]
    for giver in GIVERS:
        every += [(giver, draw.pick(TAKERS), 'other'), (giver, 'keeps', draw.pick(WAYS))]
    return [Giver('giver%d' % at, *one) for at, one in enumerate(every)]
