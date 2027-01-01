# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""drawn_bodies puts a call into the body of a class that stands in a function.
Python runs that body at once, so the call is one of the function.

BODIES    Where the call stands. Python runs the body of a class in a class too.
          It does not run a method, so there a circle needs a call of it. Nobody
          calls this one.
LINES     How the function calls itself: with its name, through a function, or
          through one of Python.
"""
BODIES = {'class': ['class Made:', '    found = {line}'],
          'class in a class': ['class Made:', '    class Deep:', '        found = {line}'],
          'method': ['class Made:', '    def found(self):', '        return {line}'],
          'method of a class in a class': ['class Made:', '    class Deep:', '        def found(self):',
                                           '            return {line}']}
LINES = {'name': 'walk()', 'through': 'step()', 'python': 'sorted([1], key=walk)'}
TOP = '''from limit import done


def step():
    return walk()


def walk(*_):
{body}
    return 0


def begin():
    walk()
'''


class Body:
    hidden = open = False

    def __init__(self, name, body, line):
        self.name, self.circle, self.ways = name, not body.startswith('method'), [body, line]
        called = '0 if done() else (%s, 0)[1]' % LINES[line]
        self.text = TOP.format(body='\n'.join('    ' + one.format(line=called) for one in BODIES[body]))

    def names(self):
        return [(self.name + '_a.py', 'walk')]

    def visited(self):
        return []

    def texts(self):
        return {self.name + '_a.py': self.text}


def drawn_bodies():
    every = [(body, line) for body in BODIES for line in LINES]
    return [Body('body%d' % at, *one) for at, one in enumerate(every)]
