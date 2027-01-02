# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""drawn_bodies makes small programs in which the line of a call tells if there is
a circle. Python runs the body of a class at once, so a call in it is one of the
function around the class. The same holds for a lambda that its own line calls.

BODIES    Where the call stands. Python runs the body of a class in a class too.
          It does not run a method, so there a circle needs a call of it. Nobody
          calls this one.
LINES     How the function calls itself: with its name, through a function, or
          through one of Python.
PLACES    Where the function stands that the line calls: what the file states,
          the first line of `walk`, the place, if each run makes it again, and
          the CALLS that it can have.
CALLS     How the line reaches it. `run`, `each` and `call` get the place or
          its function.
LATE      A line that keeps the place before the call, and the call itself. The
          function then runs at the end, so it sees what comes between both.
          A generator has no `before`: the reader does not see that a line takes
          the function away again.
AROUND    What stands around the call. With `loop` both lines stand in the body
          of a class, and each turn of a loop runs that body.
ORDERS    With `before` the function comes before the call, and a different one
          after it. So each run is a circle. With `after` the function itself
          comes after the call. Then only the next run or turn can find it.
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
CALLS = {'call': '{p}()', 'python': 'sorted([1], key={p})', 'given': 'call({p})', 'table': 'run(mine)',
         'loop': 'each(mine)'}
LATE = {'partial': (['late = functools.partial(run, mine)'], 'late()'),
        'generator': (['late = (lambda: ({p}() for _ in [1]))()'], 'list(late)'),
        'yield': (['late = (lambda: (yield {p}()))()'], 'list(late)'),
        'generator of a class': (['class Kept:', '    late = ({p}() for _ in [1])'], 'list(Kept.late)')}
NAMED = ('call', 'python', 'given', *[*LATE][1:])
PLACES = {'table': ("KEEP = {{'go': first}}", 'mine = KEEP', "mine['go']", False, (*CALLS, *LATE)),
          'own table': ('', "mine = {{'go': first}}", "mine['go']", True, (*CALLS, *LATE)),
          'own empty table': ('', 'mine = {{}}', "mine['go']", True, ('loop', *LATE)),
          'name': ('KEEP = first', 'global KEEP', 'KEEP', False, NAMED),
          'own name': ('', 'mine = first', 'mine', True, NAMED)}
AROUND = {'none': ['{line}'], 'class': BODIES['class'], 'class in a class': BODIES['class in a class'],
          'lambda': ['(lambda: {line})()'], 'decorator': ['@(lambda _: {line})', 'def made():', '    pass'],
          'loop': ['for _ in range(2):', '    class Made:', '        found = {line}', '        {later}']}
ORDERS = 'before', 'after'
LATER = '''import functools

from limit import done


def first(*_):
    return 0


def call(one):
    return one()


def run(table):
    return table['go']()


def each(table):
    for one in table.values():
        one()


{above}


def walk(*_):
{body}
    return 0


def begin():
    for _ in range(2):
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


class Later(Body):
    open = True

    def __init__(self, name, place, call, around, order):
        above, start, where, is_own, _ = PLACES[place]
        self.name, self.ways, is_after = name, [place, call, around, order], order == 'after'
        self.circle = is_after if call in LATE else around == 'loop' or not is_after or not is_own
        self.hidden = self.circle and (call in ('loop', 'partial') or call in CALLS and is_after and around != 'loop')
        keeps, line = LATE.get(call, ([], CALLS.get(call)))
        before, later = ('pass', where + ' = walk') if is_after else (where + ' = walk', where + ' = first')
        lines = [start, before, *keeps, *([later] if call in LATE else []), *AROUND[around],
                 *([] if call in LATE or around == 'loop' else [later])]
        words = {'p': where, 'later': later, 'line': '0 if done() else (%s, 0)[1]' % line.format(p=where)}
        self.text = LATER.format(above=above.format(), body='\n'.join('    ' + one.format(**words) for one in lines))


def drawn_bodies():
    every = [(body, line) for body in BODIES for line in LINES]
    later = [(place, call, around, order) for place, row in PLACES.items() for call in row[-1] for around in AROUND
             for order in ORDERS if (around != 'loop' or 'table' in place and call in CALLS) and (
                 order == 'after' or call not in [*LATE][1:])]
    return [*(Body('body%d' % at, *one) for at, one in enumerate(every)),
            *(Later('later%d' % at, *one) for at, one in enumerate(later))]
