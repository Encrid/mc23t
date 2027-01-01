# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""drawn_calls makes small programs of Python whose functions call each other in
ways that hide the call.

A program has 1 to 3 steps. Each step is a function that calls the next one. In
a program with a circle, the last step calls the first one. Between 2 steps, 1
to 4 holds carry the function, or the object that has it.

COMMON    A step is one of these more often, since the operators are so many.
FREE      A step of this kind has no class around it.
ALONE     No other step can stand in the class of such a method.
done      Each step asks it first. It ends the calls after some of them, so a
          circle ends too.
shared    2 steps can be methods of 1 class. Then one can reach the other
          through self.
hidden    The program has a line that no reader can follow.
twins     2 classes have a method with the same name, and one calls the other.
crowded   A program with so many tables and functions at 1 place that the reader
          joins them.
ROWS      A class whose rows come together in several ways, 1 after another. The
          answer then depends on the table that stays, so it shows a reader that
          takes any one. A crowd has COPIES of it, each with its own order.
SHARED    The same for a table that each call makes anew, and 1 that a line makes.
          Only the first kind has another function for each call.
"""
import ast

from checks.call_ways import CALLS, DARK, FUNCTIONS, HOLDS, INSIDE, KINDS, TUPLES, UNSEEN, USES

COMMON = ('function', 'cached', 'method', 'static', 'classmethod', 'property', 'inner', 'lambda', '__call__', '__str__',
          '__iter__', '__init__')
FREE = 'function', 'cached', 'inner', 'lambda'
MORE = {'__enter__': 'def __exit__(self, *_):\n    return False', '__exit__': 'def __enter__(self):\n    return self'}
ALONE = {'__init__', '__getattr__', '__getattribute__', '__setattr__', '__delattr__', '__enter__', '__exit__'}
METHODS = 'run', 'append', 'get', 'read', 'close', 'join', 'update', 'items', 'copy', 'sort'
IMPORTS = ('import collections\nimport contextlib\nimport copy\nimport dataclasses\nimport functools\n'
           'import operator\nimport os\nimport %s\n%s\nfrom limit import Plain, done\n')
MOST_TABLES, MOST_STEPS, COPIES = 12, 30, 12
GIVEN = '((0 if at else None,),)', '(self.at,)', '(self,)', '(self.last(),)', '([self.last],)'
ROWS = '''class Rows{k}:
    def __init__(self):
        self.at = 0
        self.empty, self.rows = [], []
        self.rows.append(self.body())
        self.rows += self.forced()

    def forced(self):
        fixed, own = [], []
        if self.at:
            return [own, ([],)]
        return [fixed, *(self.step(at) for at in range(12)), ([],), *(self.labeled() for at in range(2)), (self,)]

    def labeled(self):
        return [], []

    def last(self):
        return 0

    def body(self):
        self.empty.append([])
        return self.empty

    def step(self, at):
{rows}
        return [self.last], self.body()


Rows{k}()
'''
SHARED = '''def made{k}(call):
    return [call] or (call,) or [call, 1] or (call, 1) or [call, 2]


def shared{k}():
    rows = made{k}(crowd0) or made{k}(crowd1) or [crowd0] or (crowd0,) or [crowd0, 1] or (crowd0, 1) or [crowd0, 2]
    return rows[0]()


shared{k}()
'''


def moved(text, by=1):
    return ''.join(' ' * 4 * by + line + '\n' if line else '\n' for line in text.splitlines())


def is_statement(use):
    return not isinstance(ast.parse(use.format(e='a', n='b')).body[0], ast.Expr)


class Step:
    def __init__(self, at, kind, home):
        self.at, self.kind, self.home, self.owner, self.name = at, kind, home, '', 'step_%s' % at
        self.lines, self.use, self.lower = [], '', False

    def shown(self):
        head, *_, neutral = KINDS[self.kind]
        if self.kind == 'lambda':
            return '%s = lambda *_: 0 if done() else (%s, 0)[1]\n' % (self.name, self.use or '0')
        body = ['if done():\n    return %s' % neutral, *self.lines, self.use, 'return %s' % neutral]
        text = head.format(n=self.name) + '\n' + moved('\n'.join(line for line in body if line))
        text += '\n' + MORE[self.kind] + '\n' if self.kind in MORE else ''
        return text if self.kind != 'inner' else 'def %s_outer():\n%s    return %s\n' % (
            self.name, moved(text), self.name)


class Program:
    def __init__(self, draw, name, circle, crowd=False, twins=False):
        self.draw, self.name, self.circle, self.twins, self.count, self.ways = draw, name, circle, twins, 0, []
        self.hidden = False
        self.files = ['%s_%s' % (name, one) for one in 'ab'[:1 if twins else 1 + draw.below(2)]]
        self.top, self.late, self.owners = ({file: [] for file in self.files} for _ in range(3))
        self.steps = []
        kinds = ['method'] * 2 if twins else [
            draw.pick(draw.pick((KINDS, COMMON))) for _ in range(1 + draw.below(3))]
        for at, kind in enumerate(kinds):
            self.steps.append(self.drawn_step(at, 'function' if kind == 'lambda' and any(
                is_statement(KINDS[one][2] or '0') for one in kinds) else kind))
        if twins:
            self.steps[1].name = self.steps[0].name
        last = [self.steps[0]] if circle else []
        for one, other in zip(self.steps, [*self.steps[1:], *last]):
            self.edge(one, other)
        self.begin = Step('begin', 'function', self.files[0])
        self.begin.name = 'begin'
        self.edge(self.begin, self.steps[0])
        if crowd:
            self.crowded()

    def number(self):
        self.count += 1
        return self.count

    def drawn_step(self, at, kind):
        step = Step(at, kind, self.draw.pick(self.files))
        if step.kind in FREE:
            return step
        before = self.steps[-1] if self.steps else None
        mates = [one for one in self.steps if before and one.owner and one.owner == before.owner]
        kinds = {one.kind for one in mates}
        shared = mates and step.kind not in kinds and not ALONE & {*kinds, step.kind} \
            and self.draw.happens()
        step.owner, step.home = (before.owner, before.home) if shared else ('Owner%d' % at, step.home)
        step.lower = before.lower if shared else self.draw.happens(4)
        named = not step.kind.startswith('__')
        step.name = self.draw.pick(
            one for one in METHODS if not shared or one not in {mate.name for mate in mates}) if named else step.kind
        return step

    def edge(self, one, other):
        _, value, use, _ = KINDS[other.kind]
        mine = one.owner and one.owner == other.owner and one.kind not in (
            'static', 'classmethod') and self.draw.happens()
        owner = other.owner + '_low' * other.lower
        made = self.draw.pick(('self', 'type(self)()')) if mine else owner + '()'
        value = value.format(n=other.name, c=owner, o=made)
        if self.twins:
            one.use = value + '()'
            return
        if not mine:
            count = self.draw.below(3)
            value = self.carried(value, other, other.home, count, self.late[other.home])
            value = self.brought(value, one, other, count)
        room = one.kind != 'lambda'
        value = self.carried(value, other, one.home, self.draw.below(3), one.lines if room else None)
        self.used(one, other, value, use)

    def holds(self, other, room, top):
        rows = {**HOLDS, **({} if self.object_of(other) else FUNCTIONS)}
        rows = {name: row for name, row in rows.items() if (room or not row[1]) and not (top and name in INSIDE)}
        hidden = {name: row for name, row in UNSEEN.items() if room or not row[1]}
        if not self.circle or top or not self.draw.happens(12):
            return rows
        self.hidden = True
        return hidden

    def object_of(self, other):
        return other.kind.startswith('__') and other.kind != '__init__' or other.kind == 'property'

    def carried(self, value, other, home, count, lines):
        top = lines is self.late[home]
        for _ in range(count):
            rows, k = self.holds(other, lines is not None, top), self.number()
            way = self.draw.pick(rows)
            above, before, value_after = (text.format(e=value, k=k) for text in rows[way])
            self.ways.append(way)
            self.top[home] += [above] if above else []
            if before:
                lines.append(before)
            value = value_after
        return value

    def brought(self, value, one, other, count):
        far = one.home != other.home
        if not far and not count and self.draw.happens():
            return value
        name = 'held%d' % self.number()
        self.late[other.home].append('%s = %s' % (name, value))
        if not far:
            return name
        if one.kind == 'lambda' or self.draw.happens():
            return '%s.%s' % (other.home, name)
        one.lines.append('from %s import %s' % (other.home, name))
        return name

    def used(self, one, other, value, use):
        if use is None:
            way = self.draw.pick(CALLS)
            above, use = CALLS[way]
            k = self.number()
            self.ways.append(way)
            self.top[one.home] += [above.format(k=k)] if above else []
            text = use.format(e=value, k=k)
        elif is_statement(use):
            name = 'last%d' % self.number()
            text = '%s = %s\n%s' % (name, value, use.format(e=name))
        else:
            dark = other.kind in DARK and self.circle and self.draw.happens(4)
            self.hidden |= dark
            long = '__len__' in {step.kind for step in self.steps}
            use = DARK[other.kind] if dark else self.draw.pick(
                one for one in (use, *USES.get(other.kind, ())) if not (long and one in TUPLES))
            self.ways.append(use)
            text = use.format(e=value, n=other.name)
        one.use = text

    def crowded(self):
        home, names = self.files[0], ['crowd%d' % at for at in range(MOST_STEPS)]
        self.top[home] += ['def %s(*_):\n    return %d' % (name, at) for at, name in enumerate(names)]
        self.late[home] += ['\n'.join('CROWD = [%s]' % name for name in names[:MOST_TABLES]), 'CROWD[0]()',
                            'MANY = [%s]' % ', '.join(names), 'MANY[0]()']
        for k in range(COPIES):
            given = self.draw.order([*GIVEN, *GIVEN[2:], GIVEN[-1]])
            self.late[home].append(SHARED.format(k=k))
            self.late[home].append(ROWS.format(k=k, rows='\n'.join(
                '        if at == %d:\n            return %s' % one for one in enumerate(given))))

    def text_of(self, file):
        others = [one for one in self.files if one != file]
        parts, owners = [IMPORTS % ('sys', 'import ' + others[0] if others else ''), *self.top[file]], {}
        for step in self.steps:
            if step.home == file and step.owner:
                owners.setdefault(step.owner, []).append(step)
            elif step.home == file:
                parts.append(step.shown())
        for owner, steps in owners.items():
            parts.append('class %s:\n%s' % (owner, moved('\n'.join(step.shown() for step in steps))))
            if steps[0].lower:
                parts.append('class %s_low(%s):\n    pass\n' % (owner, owner))
        parts += self.late[file]
        parts += [self.begin.shown()] if file == self.begin.home else []
        return '\n\n'.join(part.rstrip('\n') + '\n' for part in parts)

    def names(self):
        for step in self.steps:
            outer = '%s_outer.' % step.name if step.kind == 'inner' else step.owner + '.' * bool(step.owner)
            yield step.home + '.py', '<lambda>' if step.kind == 'lambda' else outer + step.name

    def visited(self):
        return []

    def texts(self):
        return {file + '.py': self.text_of(file) for file in self.files}
