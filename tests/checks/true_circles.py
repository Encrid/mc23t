# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""true_circles: the reader of Python finds each function that really runs again
while it still runs, and names no other one.

drawn_calls makes the programs. The rule runs each one and notes which functions
begin again before they end. Python tells that itself, so the truth does not
come from our code. Then the reader gets the same files.

RUNNER   Runs the programs. Its profile function sees each call of Python. A
         frame that is open with the same code means a circle.
READER   Gives the circles and the calls that no line explains, with the time.
LONGEST  The seconds that 1 program can take the reader. MOST is for all of them.
judged   Each function that ran again stands in a circle of P8. If the program
         hides a call, it is enough that a call of the circle is counted. A
         function that only calls what it gets is none of the steps: the one
         that gives it answers. A program with no circle gives none.
visit    drawn_classes gives classes. Each method runs with an object of each
         class below its own, so Python shows each call that can be.
compared These calls are the ones that the reader gives, and no other one. If a
         base is unsure, the reader can give more.
SAME     The reader gets the files 2 times, and Python orders its sets in 2 ways.
crowd    1 program of each seed has so many tables and values at 1 place that the
         reader joins them.
"""
import collections
import json
import subprocess
import sys

from checks.drawn_calls import Program
from checks.drawn_classes import Kin
from projects.claims import Broken, claim
from projects.put_files import put_text
from testing.test_process import environment

NAMED = 'a circle is named if a line shows each call'
LOST = 'a circle with a call that no line shows is named, or the call is counted'
WRONG = 'a program with no circle gives no fault'
JOINED, SLOW = 'the reader joins what is too much for 1 place', 'the reader ends soon for each program'
FIRST = 'a call of a method goes to the one that Python takes'
SAME = 'the reader gives the same answer in each run'
SHOWN = 'a call that the lines show is not counted'
CLAIMS = NAMED, LOST, WRONG, JOINED, SLOW, FIRST, SAME, SHOWN
FLOW, HELD, MEMBERS, USES, ASKED, ORDERS = ('syntax/python/%s.py' % name for name in (
    'value_flow', 'held_values', 'value_members', 'function_calls', 'asked_methods', 'class_orders'))
FAULTS = {
    'a method that Python calls on an object with no class is not counted': (
        MEMBERS, '                self.note(self.unclear, self.at, names)\n', '                pass\n', LOST),
    'the values of an iterator are not followed, only counted': (
        HELD, '            self.fill(node, self.elements(first))\n', '', NAMED),
    'a table that a line fills holds nothing more': (
        MEMBERS, '                self.filled_with(whole, given)\n', '', NAMED),
    'nobody follows what an operator calls': (
        HELD, 'self.note(self.hidden, node, asked | told)', 'self.note(self.hidden, node, told)', NAMED),
    'nobody follows what a function of Python calls': (
        ASKED, "found | self.methods(self.read(*called), '__call__'))", 'NOTHING)', NAMED),
    'a line that gives a function does not call it': (
        USES, 'found |= self.meant(self.graph.read(node))', 'pass', NAMED),
    'an object can be of each class that has the method': (
        USES, 'return bool(values) and all(one', 'return not values and all(one', WRONG),
    'a place can have any number of tables': (FLOW, ', 8, 24\n', ', 8000, 24\n', JOINED),
    'a place can have any number of values': (FLOW, ', 8, 24\n', ', 8, 24000\n', JOINED),
    'a step runs again for what it only reads': (
        FLOW, 'for key in self.changed:', 'for key in self.asked | self.changed:', SLOW),
    'the bases of a class have the order of a set': (
        HELD, '[{one[1] for one in self.read(base) if one[0] == OURS} - {key} for base in node.bases]',
        '[{one[1]} for one in self.read(*node.bases) if one[0] == OURS and one[1] != key]', SAME),
    'a base goes to its end before the next one': (
        ORDERS, 'one = in_order([*(order for _, order in way), tuple(dict.fromkeys(base for base, _ in way))])',
        'one = tuple(dict.fromkeys(above for _, order in way for above in order))', FIRST),
    'super() goes through what stands above its own class': (
        MEMBERS, 'if value[0] in (SELF, SUPER) else', 'if value[0] == SELF else', FIRST),
    'a class with too many orders has each class above, but none after another': (
        ORDERS, 'tuple((owner, *two) for two in itertools.permutations(every, min(len(every), 2)))',
        'tuple((owner, one) for one in every)', FIRST),
    'the classes above come from the first turns only': (
        FLOW, 'while not self.last or self.grown() != self.bases:', 'for _ in range(3):', FIRST),
    'a line that asks for the class of an object makes one': (
        USES, 'for one in self.only_named(node)', 'for one in ()', FIRST),
    'the class of a method has no class of Python above it': (
        MEMBERS, '(SELF, value[1]) if value[0] == SUPER else value', 'value', SHOWN),
    'of the tables that come together, a random one stays': (
        FLOW, 'return self.numbers[site], words', "return hash('%s' % self.numbers[site]), words", SAME)}
TURNS = '', 'shared', '', 'many', '', 'shared', '', ''
COUNT, KINDS, LONGEST, MOST, DEPTH = 160, 60, 10, 40, 12
LIMIT = '''LEFT = [1000000]


def done():
    LEFT[0] -= 1
    return LEFT[0] < 0


class Plain:
    def __add__(self, other):
        return NotImplemented
'''
RUNNER = '''import importlib
import json
import sys

import limit

sys.path.insert(0, '.')
def first_of(value):
    value = getattr(value, 'fget', value)
    return getattr(value, '__func__', value)


def visit(name, places):
    kinds = [getattr(importlib.import_module(file), kind) for file, kind in places]
    if not kinds:
        importlib.import_module(name + '_a').begin()
    for kind in kinds:
        for above in (one for one in kind.__mro__ if one.__module__.startswith(name + '_')):
            for value in list(vars(above).values()):
                if isinstance(value, (classmethod, property)) or callable(value):
                    limit.LEFT[0] = %d
                    one = kind if isinstance(value, classmethod) else kind()
                    limit.LEFT[0] = %d
                    first_of(value)(*[one, 1][:first_of(value).__code__.co_argcount])


found = {}
for name, places in json.load(open('names.json')).items():
    open_now, again, edges = [], set(), set()
    limit.LEFT[0] = %d
    [importlib.import_module(file) for file, _ in places or [(name + '_a', '')]]

    def seen(frame, event, _):
        if not frame.f_globals['__name__'].startswith(name + '_'):
            return
        if event == 'call':
            if any(one.f_code is frame.f_code and one is not frame for one in open_now):
                code = frame.f_code
                again.add((frame.f_globals['__name__'] + '.py', code.co_qualname.replace('.<locals>', ''),
                           code.co_firstlineno, max([0, *(line for *_, line in code.co_lines() if line)])))
            if open_now:
                edges.add(tuple((one.f_globals['__name__'] + '.py', one.f_code.co_qualname)
                                for one in (open_now[-1], frame)))
            open_now.append(frame)
        elif event == 'return' and frame in open_now:
            open_now.remove(frame)
    limit.LEFT[0] = %d
    sys.setprofile(seen)
    try:
        visit(name, places)
    finally:
        sys.setprofile(None)
    found[name] = sorted(again), sorted(edges)
print(json.dumps(found))
''' % ((DEPTH,) * 4)
READER = '''import ast
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from syntax.python.function_calls import Calls, function_circles

found = {}
for name in json.load(open('names.json')):
    start = time.monotonic()
    trees = {path.name: ast.parse(path.read_text()) for path in sorted(Path('.').glob(name + '_*.py'))}
    calls = Calls({**trees, 'limit.py': ast.parse(Path('limit.py').read_text())})
    circles = [(key[0], one) for circle, _ in function_circles(calls) for key in circle
               for one in (key[1], calls.line_of(key))]
    edges = sorted((key[:2], one[:2]) for key, others in calls.uses.items() for one in others)
    counts = len(calls.graph.mixed), len(calls.graph.wide)
    found[name] = [circles, sorted(calls.untold()), edges, *counts], time.monotonic() - start
print(json.dumps(found))
'''


def answered(place, words, what, turn=1):
    try:
        done = subprocess.run([sys.executable, '-c', *words], cwd=place, capture_output=True, encoding='utf-8',
                              stdin=subprocess.DEVNULL, timeout=MOST, env=environment({'PYTHONHASHSEED': turn}, {}))
    except subprocess.TimeoutExpired:
        raise Broken('%s: %s did not end in %d s' % (SLOW, what, MOST)) from None
    if done.returncode:
        raise ValueError('%s ends with %d: %s' % (what, done.returncode, done.stderr[-3000:]))
    return json.loads(done.stdout.splitlines()[-1])


def drawn(draw, aimed):
    programs = [Program(draw.inner(str(at)), 'p%d' % at, circle=at % 3 != 2)
                for at in range(COUNT if aimed in ('', NAMED, LOST, WRONG) else 0)]
    kinds = [Kin(draw.inner('kin %d' % at), 'k%d' % at, unsure=at % 4 == 3, shape=TURNS[at % 8] if at else 'long')
             for at in range(KINDS if aimed in ('', FIRST, SAME, SHOWN) else 0)]
    twins = Program(draw.inner('twins'), 'twins', circle=False, twins=True)
    return [*programs, *kinds, twins, Program(draw.inner('crowd'), 'crowd', circle=False, crowd=True)]


def text_of(program):
    return '%s\n%s' % (' '.join(program.ways), '\n'.join('# %s\n%s' % one for one in program.texts().items()))


def judged(program, again, circles, untold):
    named, steps = {*map(tuple, circles)}, {*program.names()}
    counted = program.hidden and any(
        file == path and first <= line <= last for path, _, first, last in again for file, line, _ in untold)
    lost = [] if counted else [(path, name) for path, name, first, _ in again if (path, name) in steps
                               and (path, first if name == '<lambda>' else name) not in named]
    if program.circle and not steps & {(path, name) for path, name, *_ in again}:
        raise ValueError('a program with a circle never runs again: %s' % text_of(program))
    wrong = ['%s: %s in %s' % (LOST if program.hidden else NAMED, lost, text_of(program))] if lost else []
    return wrong + (['%s: %s in %s' % (WRONG, circles, text_of(program))]
                    if not again and circles and not program.visited() else [])


def compared(program, truth, read):
    steps, (_, untold, edges, *_) = {*program.names()}, read
    made, given = ({(tuple(one), tuple(other)) for one, other in each} for each in (truth, edges))
    made, given = ({edge for edge in each if steps.issuperset(edge)} for each in (made, given))
    lost, more = sorted(made - given), sorted(given - made) if not program.unsure else []
    wrong = ['%s: not given %s, not made %s' % (FIRST, lost, more)] if lost or more else []
    wrong += ['%s: %s' % (SHOWN, untold)] if untold and not program.unsure else []
    return ['%s in %s' % (one, text_of(program)) for one in wrong]


def faults_of(programs, truth, read, second):
    for one in programs:
        (again, edges), mine = truth[one.name], read[one.name][0]
        yield from judged(one, again, *mine[:2])
        yield from compared(one, edges, mine) if one.visited() else ()
        if mine != second[one.name][0]:
            yield '%s: %s and %s in %s' % (SAME, mine, second[one.name][0], text_of(one))
        if read[one.name][1] > LONGEST:
            yield '%s: %s takes %.1f s' % (SLOW, one.name, read[one.name][1])
    *_, mixed, wide = read['crowd'][0]
    if not (mixed and wide):
        yield '%s: %d tables and %d places' % (JOINED, mixed, wide)


def holds(draw, world):
    place, programs = world.place / 'programs', drawn(draw, world.aimed)
    texts = {'limit.py': LIMIT, 'names.json': json.dumps({one.name: one.visited() for one in programs})}
    for program in programs:
        texts |= program.texts()
    place.mkdir(parents=True)
    for name, text in texts.items():
        put_text(place / name, text)
    truth, words = answered(place, [RUNNER], 'a drawn program'), [READER, str(world.tools.home / 'src' / 'code')]
    read = [answered(place, words, 'the reader', turn) for turn in ((1, 2) if world.aimed in ('', SAME) else (1,))]
    wrong = [*faults_of(programs, truth, read[0], read[-1])]
    claim(not wrong, *wrong)
    return repr((texts, collections.Counter(way for one in programs for way in one.ways)))
