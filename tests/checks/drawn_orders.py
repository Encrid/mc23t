# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""drawn_orders makes small programs that keep a function, put a new one into its
place, and then call the new one. The order of these lines says if there is a
circle.

PLACES    Where the function stands: what the file states for it, the first line
          of `put`, and the text that names the place.
OWN       Each run of `put` makes such a place again.
KEPT      `put` makes the table of such a place too. But it also gives the table
          to a place outside, and the next run takes it back from there.
WAYS      What the new function calls. With `around` it is the function that
          stood there before, and that is no circle. With `itself` it is what
          stands there at the call, so the new function calls itself.
LOOPS     A loop around both lines gives the new function to the line that keeps
          one. A loop that ends before the new one comes does not.
FORMS     How the new function is made. `swap` does both lines in 1.
turns     The second run of `put` keeps the function that the first run made. So
          there is a circle then, if the place is not of its own.
hidden    The reader only counts such a call: it does not know how often `put`
          runs. It also counts the call of a field that each object has for
          itself. What the closure gives can come from the run before.
"""
PLACES = {
    'class': ('class Place:\n    call = first\n', '', 'Place.call'),
    'object': ('class Place:\n    def __init__(self):\n        self.call = first\n\n\nPLACE = Place()\n', '',
               'PLACE.call'),
    'file': ('import {n}_b as place\n', '', 'place.call'),
    'global': ('PLACE = first\n', 'global PLACE', 'PLACE'),
    'table': ("PLACE = {{'a': first}}\n", '', "PLACE['a']"),
    'own name': ('', 'place = first', 'place'), 'own table': ('', "place = {{'a': first}}", "place['a']")}
OWN = 'own name', 'own table'
KEPT = {
    'kept by a table': ('KEPT = {{}}\n', "place = KEPT.setdefault('a', {{'a': first}})"),
    'kept by a field': ('class Place:\n    held = None\n', "place = Place.held = Place.held or {{'a': first}}"),
    'kept by an argument': ('', "place = old or {{'a': first}}"),
    'kept by a result': ('', "place = GIVEN[0] or {{'a': first}}"),
    'kept by a closure': ('class Place:\n    held = None\n',
                          "place = {{'a': first}}\nPlace.held = Place.held or (lambda: place)\nplace = Place.held()")}
PLACES.update({name: (*row, "place['a']") for name, row in KEPT.items()})
WAYS = {'around': 'kept', 'itself': '{p}'}
LOOPS = 'none', 'both', 'kept'
FORMS = {
    'lambda': (['kept = {p}'], ['{p} = lambda *_: 0 if done() else ({c}(), 0)[1]'], '<lambda>'),
    'swap': ([], ['kept, {p} = {p}, lambda *_: 0 if done() else ({c}(), 0)[1]'], '<lambda>'),
    'def': (['kept = {p}'], ['def after(*_):', '    return 0 if done() else ({c}(), 0)[1]', '{p} = after'], 'after'),
    'object': (['kept = {p}'], ['{p} = After(lambda: {c}())'], '')}
TOP = '''{imports}from limit import done


def first(*_):
    return 0


class After:
    def __init__(self, call):
        self.call = call

    def __call__(self, *_):
        return 0 if done() else (self.call(), 0)[1]


GIVEN = [None]
{place}

def put(old):
{body}
    return {back}


def begin():
    for _ in range({turns}):
        GIVEN[0] = put(GIVEN[0])
'''


class Order:
    def __init__(self, draw, name, place, way, loop):
        self.name, self.form, self.turns = name, draw.pick(FORMS), 1 + draw.below(2)
        above, before, where = (text.format(n=name) for text in PLACES[place])
        keeps, puts, made = FORMS[self.form]
        words = {'p': where, 'c': WAYS[way].format(p=where)}
        keeps, puts = ([line.format(**words) for line in lines] for lines in (keeps, puts))
        again, is_closed = self.turns > 1 and place not in OWN, place == 'kept by a closure'
        self.circle = way == 'itself' or loop == 'both' or again
        self.hidden = self.circle and (self.form == 'object' or way == 'around' and loop != 'both' or is_closed)
        self.step = 'After.__call__' if self.form == 'object' else 'put.' + made
        lines = {'none': [*keeps, *puts], 'both': ['for _ in range(2):', *('    ' + one for one in (*keeps, *puts))],
                 'kept': ['for _ in range(2):', *('    ' + one for one in keeps or ['pass']), *puts]}[loop]
        body = [one for one in (*before.splitlines(), *lines, where + '()') if one]
        back = 'place' if place in ('kept by an argument', 'kept by a result') else 'None'
        is_import = above.startswith('import ')
        self.ways = [place, way, loop, self.form, str(self.turns)]
        self.text = TOP.format(imports=above if is_import else '', place='' if is_import else above + '\n',
                               body='\n'.join('    ' + line for line in body), turns=self.turns, back=back)

    def names(self):
        return [(self.name + '_a.py', self.step)]

    def visited(self):
        return []

    def texts(self):
        return {self.name + '_a.py': self.text,
                self.name + '_b.py': 'def call(*_):\n    return 0\n'}


def drawn_orders(draw):
    every = [(place, way, loop) for place in PLACES for way in WAYS for loop in LOOPS]
    return [Order(draw.inner('order %d' % at), 'order%d' % at, *one) for at, one in enumerate(every)]
