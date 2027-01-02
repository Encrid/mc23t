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
READER   Gives the circles and the calls that no line explains.
LONGEST  The seconds of the processor that 1 program can take the reader. MOST
         only ends a run that hangs. It shows no claim about time, so it is far
         more than a slow machine needs for all of them.
watch    The reader notes the program that it begins. If that one has had its
         seconds of the processor, the reader names it and ends. So a fault with
         no end needs no wait, and a slow PC breaks no claim.
judged   Each function that ran again stands in a circle of P8. If the program
         hides a call or a base, it is enough that the circle has a call that is
         counted. A function that only calls what it gets is none of the steps: the one
         that gives it answers. A program with no circle gives none.
visit    drawn_classes gives classes. Each method runs with an object of each
         class below its own, so Python shows each call that can be.
compared These calls are the ones that the reader gives, and no other one. If a
         base is unsure, the reader can give more. In drawn_asks it can also
         count the line in place of a name.
FEWER    A run with a fault draws only 1 part of so many. The kept programs find
         the known faults, and the good form looks for a new one with all of them.
         A fault of FIRST is found with no line of an object that is unsure.
LOOSE    The same reader, but no line comes after another one. So it finds also
         each circle that only the order of the lines ends. Each of these is a
         fault of the good reader, or 1 of its lines is counted. So a wrong
         answer about the order is never silent.
SAME     The reader gets the files 2 times, and Python orders its sets in 2 ways.
Kept     A program of true_circles.toml. It has the form of a drawn one. If the
         lines show each of its calls, none is counted.
OWN      A file of the project has the name of a module of Python. If it runs,
         `ran` shows it.
TABLES   The names in the tables of the reader. drawn_asks gives each one a call,
         and the class with all methods must hear from each one.
orders   drawn_orders puts a new function into the place of an old one. In which
         order the lines run says if that is a circle.
bodies   drawn_bodies calls a function in the body of a class inside it, or a
         function that an other line puts there.
givers   drawn_givers lets Python call a function of ours with a function.
MIXED    mixed_programs gives right programs of each form, and no one runs them. The
         reader answers for each one. If it ends by an error, that is a fault.
crowd    1 program of each seed has so many tables and values at 1 place that the
         reader joins them.
"""
import ast
import collections
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

from checks.drawn_asks import Asks
from checks.drawn_bodies import drawn_bodies
from checks.drawn_calls import Program
from checks.drawn_classes import GONE, Kin
from checks.drawn_gaps import NEW, Gaps, function_lines, method_lines, node_lines, operator_lines
from checks.drawn_givers import drawn_givers
from checks.drawn_orders import drawn_orders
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
OWN, HEARD = 'the reader runs no file of the project', 'each name in the tables of the reader calls a method'
ENDS = 'almost each drawn call ends'
EVERY = 'a function of Python that no table has can call each method of an object'
RIGHT = 'the reader ends by itself for each right program'
STAYS = 'a circle that only the order of the lines ends is counted'
CLAIMS = NAMED, LOST, WRONG, JOINED, SLOW, FIRST, SAME, SHOWN, OWN, HEARD, EVERY, ENDS, RIGHT, STAYS
FLOW, HELD, MEMBERS, USES, ASKED, ORDERS, SCOPES, POSSIBLE, BACKS, DROPPED = ('syntax/python/%s.py' % name for name in (
    'value_flow', 'held_values', 'value_members', 'function_calls', 'asked_methods', 'class_orders',
    'scopes', 'possible_calls', 'library_calls', 'dropped_results'))
FAULTS = {
    'a method that Python calls on an object with no class is not counted': (
        MEMBERS, '                self.note(self.unclear, self.at, names)\n', '                pass\n', LOST),
    'the values of an iterator are not followed, only counted': (
        HELD, 'self.fill(node, self.looped_over(self.seen(first, None)) if len(node.args) < 2 else {UNKNOWN})', 'pass',
        NAMED),
    'a table that a line fills holds nothing more': (
        MEMBERS, 'one.slice, ast.Slice) else given)\n', 'one.slice, ast.Slice) else ())\n', NAMED),
    'nobody follows what an operator calls': (
        HELD, 'self.note(self.hidden, node, asked | told)', 'self.note(self.hidden, node, told)', NAMED),
    'nobody follows what a function of Python calls': (
        ASKED, "found | self.methods(self.read(*called), '__call__'))", 'NOTHING)', NAMED),
    'a call that hands on a function calls nothing': (
        POSSIBLE, 'self.runs if sure else self.can_run', 'self.can_run', NAMED),
    'an object of a class that the lines show is not known': (
        USES, 'return bool(values) and all(one', 'return not values and all(one', SHOWN),
    'a place can have any number of tables': (FLOW, ', 8, 24\n', ', 8000, 24\n', JOINED),
    'a place can have any number of values': (FLOW, ', 8, 24\n', ', 8, 24000\n', JOINED),
    'a step runs again for what it only reads': (
        FLOW, 'for key in self.changed:', 'for key in self.asked | self.changed:', SLOW),
    'the bases of a class have the order of a set': (
        HELD, '[self.classes_in(base) - {key} for base in node.bases]',
        '[{one} for one in set().union(*map(self.classes_in, node.bases)) - {key}]', SAME),
    'a base goes to its end before the next one': (
        ORDERS, 'one = in_order([*(order for _, order in way), tuple(dict.fromkeys(base for base, _ in way))])',
        'one = tuple(dict.fromkeys(above for _, order in way for above in order))', FIRST),
    'a class of Python has no place in the order': (
        HELD, '*(python_order(one[1])[:1] for', '*(NOTHING for', FIRST),
    'the order of a class that Python lacks counts as known': (
        ORDERS, 'if count <= MOST and is_certain(every):', 'if count <= MOST:', FIRST),
    'nobody follows a function beside a None in partial': (
        HELD, 'OURS) for one in first - {NONE}):', 'OURS) for one in first):', NAMED),
    'a base that no line shows is not counted': (
        USES, 'if UNKNOWN in self.graph.read(base) and not', 'if False and not', LOST),
    'bytes loops before it asks for a number': (
        ASKED, "'bytes': ('__bytes__', '__index__',", "'bytes': ('__bytes__',", NAMED),
    'the other side of != has only __eq__': (
        HELD, 'if names[-1] in EQUAL else', 'if names == EQUAL else', FIRST),
    'a table never compares 2 keys': (ASKED, 'if self.can_have(one, self.methods({one}, *HASH))}', 'if False}', FIRST),
    'pow asks only its first argument': (
        ASKED, 'if name in PAIRED:', "if name in PAIRED and name != 'pow':", FIRST),
    'join asks for no length': (ASKED, "if name == 'join':", 'if False:', NAMED),
    'an object with no iterator is asked for its length': (
        ASKED, 'if long and self.can_have(one, each) else', 'if long else', WRONG),
    'a table has a function that calls no method': (
        ASKED, "'abs': ('__abs__',)", "'abs': ('__abs__',), 'vars': ('__abs__',)", HEARD),
    'a function with no row calls nothing': (
        POSSIBLE, 'UNKNOWN in every or self.magic_of(every)', 'UNKNOWN in every', EVERY),
    'a view has the class of its table': (
        HELD, 'VIEWS.get(name, kind), node)', 'kind, node)', LOST),
    'a dict calls what it gets with a name': (
        POSSIBLE, ' and not (kept and one.arg)', '', SHOWN),
    'a call through a class stops at a class of Python': (
        MEMBERS, 'if value[0] == OURS:\n            found = found', 'if False:\n            found = found', NAMED),
    'an object with no __contains__ compares nothing': (
        HELD, '                found |= self.searched(last, first)\n', '', NAMED),
    'a new kind of node calls nothing': (
        POSSIBLE, 'if kind._fields and kind not in NEUTRAL}', 'if False}', EVERY),
    'Python calls only the names with 2 lines before and after': (FLOW, ' or name in SHARED))', '))', EVERY),
    'a row tells of each argument': (
        POSSIBLE, 'node.args[has_row(name):]', 'node.args[9 * has_row(name):]', LOST),
    'a call gives no default': (
        HELD, 'usual_values(top) if name not in given]', 'usual_values(top) if False]', NAMED),
    'a function does not answer for its defaults': (
        MEMBERS, 'for name, one in usual_values(top):', 'for name, one in ():', NAMED),
    'a method of Python calls none of ours': (
        MEMBERS, 'for inner in names)))\n        if any(', 'for inner in ())))\n        if any(', NAMED),
    'a text that begins a name is no name': (BACKS, 'starts.add(start)', 'pass', NAMED),
    'an object that goes on is not counted': (MEMBERS, 'every if row.is_loose else ', '', LOST),
    'a name on a different object is not counted': (MEMBERS, 'every & row.others', 'set()', LOST),
    'the class of an object is unknown by its name': (MEMBERS, "if name == '__class__':", 'if False:', NAMED),
    'an answer of Python that nobody knows is none of ours': (
        HELD, '(name, False) is False else {UNKNOWN}', '(name, False) is False else {THEIRS}', LOST),
    'a line that only names a function calls it': (
        USES, 'self.shown(key, node, {one for one in made if one[0] == OURS})', 'self.meant(self.graph.read(node))',
        WRONG),
    'a field that __init__ sets can lack': (POSSIBLE, ' or name in self.begun.get(key, ())', '', SHOWN),
    'a set looks for an object and not for what it gives': (
        HELD, 'self.deep(self.given_in([*filter(None, keys)]))', 'self.deep(self.read(*keys))', WRONG),
    'a file of the project runs if it has the name of a module': (
        SCOPES, 'if has_module(inner[0]) else ():', 'if inner[0] in sys.stdlib_module_names else ():', OWN),
    'a method of a class of Python does not end the search': (
        MEMBERS, "ends_at(one[1], name) if one[0] == PYTHON", 'False if one[0] == PYTHON', FIRST),
    'super() goes through what stands above its own class': (
        MEMBERS, 'if value[0] in (SELF, SUPER) else', 'if value[0] == SELF else', FIRST),
    'a class with too many orders has each class above, but none after another': (
        ORDERS, 'tuple((owner, *two) for two in itertools.permutations(every, min(len(every), 2)))',
        'tuple((owner, one) for one in every)', FIRST),
    'the classes above come from the first turns only': (
        FLOW, 'while not self.last or self.grown() != self.bases:', 'for _ in range(3):', FIRST),
    'a line that asks for the class of an object makes one': (
        USES, 'self.graph.read(node.exc) if isinstance(node, ast.Raise) and node.exc else NOTHING',
        'self.graph.read(node)', FIRST),
    'the class of a method has no class of Python above it': (
        MEMBERS, 'if one[0] == PYTHON and is_shown(one[1])]', 'if False]', SHOWN),
    'each call names an object': (
        USES, 'NONE} if isinstance(node, ast.Attribute) else ()', 'NONE}', "has no attribute 'value'", RIGHT),
    'only a function with a name makes the object of a with': (
        DROPPED, 'for node in own_nodes(calls.graph.inner[key].node)]', 'for node in own_nodes(calls.nodes[key])]',
        'KeyError: ', RIGHT),
    'each call of format stands behind its text': (
        ASKED, "getattr(node.func, 'value', None)", 'node.func.value', "has no attribute 'value'", RIGHT),
    'each type in a class stands behind a name': (
        HELD, '\n                    and isinstance(one.target, ast.Name)]', ']', "has no attribute 'id'", RIGHT),
    'a line has each function that a later line puts there': (
        FLOW, 'in values and all(map(self.is_later, every))}', 'in values and not every}', WRONG),
    'nobody reads the values again that a later line puts there': (
        USES, 'if self.graph.late:', 'if False:', STAYS),
    'a circle that only a later line makes is silent': (
        USES, 'later = self.only_late() if self.late else ()', 'later = ()', STAYS),
    'the body of a class has no order with the function around it': (
        FLOW, 'return isinstance(top, ast.ClassDef) or not', 'return not', WRONG),
    'a class in a class has no order with the function around both': (
        FLOW, 'while self.runs_at_once(scope.node):', 'if self.runs_at_once(scope.node):', WRONG),
    'a lambda that its own line calls has no order with that line': (
        FLOW, "getattr(above, 'func', None) is top or ", '', WRONG),
    'a lambda that is a decorator has no order with its line': (
        FLOW, " or top in getattr(above, 'decorator_list', ())", '', WRONG),
    'nobody reads the calls that only the next run does not explain': (
        USES, '*(self.late.untold_calls() if self.late else ())', '*()', LOST),
    'the next run finds no function in a name of its own': (
        FLOW, '[self.here] if later else ()',
        '[self.here] if later and (key in self.homes or key[0] != self.steps[self.at][0].key) else ()', STAYS),
    'the body of a class in a function belongs to none': (
        USES, 'nodes += scope_nodes(one) if isinstance(one, ast.ClassDef) else []', 'pass', NAMED),
    'nobody counts an argument that only Python gives': (
        POSSIBLE, 'for name in names) else NOTHING)', 'for name in ()) else NOTHING)', LOST),
    'an argument that our function never calls is counted': (
        POSSIBLE, 'self.got(self.wants, (key, name)) - {HELD} for name in names', 'name for name in names', SHOWN),
    'what functools.partial calls stands at no line': (
        HELD, 'self.bound_to(one, rest), node, rest)', 'self.bound_to(one, rest), rest, rest)', LOST),
    'a table that a function makes is new in each run': (
        FLOW, '[self.here] if later else ()', '[self.here] if later and key not in self.homes else ()', LOST),
    '2 parts of 1 line have no order': (FLOW, 'return puts[0] in reads or ', 'return ', WRONG),
    'the order of 2 lines counts in a loop too': (
        FLOW, 'isinstance(one, LOOPS) and one in puts for', 'False for', NAMED),
    'only the loop next to both lines takes the order away': (
        FLOW, 'for reads, puts in both for one in reads)', 'for reads, puts in both[:1] for one in reads)', NAMED),
    'a generator runs at its line': (FLOW, 'isinstance(one, ast.GeneratorExp) for', 'False for', NAMED),
    'only a generator next to both lines runs later': (
        FLOW, 'for *_, reads in levels for one in reads)', 'for reads, _ in both[:1] for one in reads)', NAMED),
    'a lambda with a yield runs at its line': (FLOW, 'not is_generator(top) and (', '(', NAMED),
    'nobody counts what a second run of the function finds': (
        FLOW, 'self.late.update([self.here] if later else ())', 'pass', LOST),
    'of the tables that come together, a random one stays': (
        FLOW, 'return self.numbers[site], words', "return hash('%s' % self.numbers[site]), words", SAME)}
TURNS = '', 'shared', '', 'many', '', 'shared', '', ''
ROWS = tomllib.loads(Path(__file__).with_suffix('.toml').read_text(encoding='utf-8'))['program']
COUNT, KINDS, LONGEST, MOST, DEPTH, ENDLESS, SHARE, LINES, FEWER = 160, 60, 10, 300, 12, 3, 0.02, 300, 6
MIXES = 1000
ENDLESS_ONE = 3
PLACE = re.compile(r'"([^"]*)_a\.py", line (\d+) in ')
LIMIT = '''LEFT = [1000000]


def done():
    LEFT[0] -= 1
    return LEFT[0] < 0


class Plain:
    def __add__(self, other):
        return NotImplemented
'''
RUNNER = '''import faulthandler
import importlib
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
                if (isinstance(value, (classmethod, property)) or callable(value)) and [
                        name, first_of(value).__qualname__] not in endless:
                    faulthandler.dump_traceback_later(%d, exit=True)
                    limit.LEFT[0] = %d
                    one = kind if isinstance(value, classmethod) else kind()
                    limit.LEFT[0] = %d
                    first_of(value)(*[one, 1][:first_of(value).__code__.co_argcount])


found, endless = {}, json.load(open('endless.json'))
for name, places in json.load(open('names.json')).items():
    if places is None:
        continue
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
                edges.add(tuple((one.f_globals['__name__'] + '.py', one.f_code.co_qualname.replace('.<locals>', ''))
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
        faulthandler.cancel_dump_traceback_later()
    found[name] = sorted(again), sorted(edges)
print(json.dumps(found))
''' % (ENDLESS, *(DEPTH,) * 4)
PARSED = NEW + '''

class Newer(ast.NodeTransformer):
    def visit_Call(self, node):
        self.generic_visit(node)
        new = getattr(node.func, 'id', '') == 'NEW'
        return ast.copy_location(ast.New(node.args[0]), node) if new else node


def parsed(path):
    return Newer().visit(ast.parse(path.read_text()))


'''
READER = '''import ast
import json
import os
import sys
import threading
import time
from pathlib import Path

%s
sys.path.insert(0, sys.argv[1])
from syntax.python.function_calls import Calls, function_circles

begun = ['own.py', time.process_time()]


def watch():
    while time.process_time() - begun[1] < %d:
        time.sleep(0.05)
    print(begun[0], 'takes the reader %d s of the processor', flush=True)
    os._exit(%d)


threading.Thread(target=watch, daemon=True).start()
Calls({'own.py': ast.parse('import colorsys\\nclass Own(colorsys.Kind): pass')})
found = {'ran': 'colorsys' in sys.modules}
for name in {*json.load(open('names.json'))} - {*sys.argv[2:]}:
    begun[:] = name, time.process_time()
    trees = {path.name: parsed(path) for path in sorted(Path('.').glob(name + '_*.py'))}
    calls = Calls({**trees, 'limit.py': ast.parse(Path('limit.py').read_text())})
    circles = [(key[0], one) for circle in function_circles(calls) for key in circle
               for one in (key[1], calls.line_of(key))]
    edges = sorted((key[:2], one[:2]) for key, others in calls.uses.items() for one in others)
    counts = len(calls.graph.mixed), len(calls.graph.wide)
    told = sorted({*calls.untold(), *calls.blind()})
    found[name] = circles, told, edges, *counts
begun[1] = time.process_time()
print(json.dumps(found))
''' % (PARSED, LONGEST, LONGEST, ENDLESS_ONE)

LOOSE = '''import ast
import json
import sys
from pathlib import Path

%s
sys.path.insert(0, sys.argv[1])
from syntax.python.function_calls import Calls, function_circles
from syntax.python.value_flow import Flow

is_later, found = Flow.is_later, {}
for name in {*json.load(open('names.json'))} - {'gaps'}:
    trees = {path.name: parsed(path) for path in sorted(Path('.').glob(name + '_*.py'))}
    trees['limit.py'] = ast.parse(Path('limit.py').read_text())
    Flow.is_later = is_later
    calls = Calls(trees)
    told, sure = {one[:2] for one in (*calls.untold(), *calls.blind())}, [{*one} for one in function_circles(calls)]
    Flow.is_later = lambda *_: False
    calls = Calls(trees)
    lines = [(circle, {(key[0], calls.lines[key, one].lineno) for key in circle for one in calls.uses[key] & {*circle}})
             for circle in function_circles(calls)]
    found[name] = [(circle, sorted(each)) for circle, each in lines if told.isdisjoint(each) and not any(
        one.issuperset(circle) for one in sure)]
print(json.dumps(found))
''' % PARSED
MIXED = '''import sys

sys.path[:0] = sys.argv[1:3]
from checks.mixed_programs import read_all

read_all(*sys.argv[3:])
'''
TABLES = '''import ast
import importlib.util
import json
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from syntax.python import asked_methods
from syntax.python.library_answers import python_gives

names = {'builtins'}
for path in Path(sys.argv[1]).rglob('*.py'):
    for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
        names.update(alias.name for alias in getattr(node, 'names', ()) if isinstance(node, ast.Import))
        names.update([node.module] if isinstance(node, ast.ImportFrom) and node.module else [])
functions = set()
for name in sorted(names):
    if name.partition('.')[0] in sys.stdlib_module_names and importlib.util.find_spec(name.partition('.')[0]):
        one = importlib.import_module(name)
        functions.update(word if name == 'builtins' else name + '.' + word for word in sorted(vars(one))
                         if not word.startswith('_') and callable(getattr(one, word)))
print(json.dumps([['%s.%s' % (name, word) for name, table in sorted(vars(asked_methods).items())
                   if name.isupper() and isinstance(table, (dict, tuple)) for word in table
                   if isinstance(word, str) and not word.startswith('__')], sorted(functions),
                  [one for one in sorted(functions) if python_gives(one, False) is False]]))
'''


class Kept:
    def __init__(self, row):
        self.name, self.circle, self.kinds, self.steps, self.text = (
            row['name'], row.get('circle', False), row.get('kinds', []), row['steps'], row['text'].lstrip())
        self.hidden, self.unsure, self.ways = row.get('hidden', False), row.get('unsure', False), []
        self.open = self.hidden or self.unsure or row.get('counted', False)

    def names(self):
        return [(self.name + '_a.py', one) for one in self.steps]

    def visited(self):
        return [(self.name + '_a', kind) for kind in self.kinds]

    def texts(self):
        return {self.name + '_a.py': self.text}


def run_programs(place, programs):
    endless = []
    while True:
        put_text(place / 'endless.json', json.dumps(endless))
        done = started(place, [RUNNER], 'a drawn program')
        if not done.returncode:
            return json.loads(done.stdout.splitlines()[-1]), endless
        name, line = next(((Path(name).name, int(line)) for name, line in PLACE.findall(done.stderr)), ('', 0))
        step = next((one.step_at(line) for one in programs if one.name == name and isinstance(one, Asks)), None)
        if step is None:
            raise ValueError('a drawn program ends with %d: %s' % (done.returncode, done.stderr[-3000:]))
        endless.append([name, step])


def started(place, words, what, turn=1):
    try:
        return subprocess.run([sys.executable, '-c', *words], cwd=place, capture_output=True, encoding='utf-8',
                              stdin=subprocess.DEVNULL, timeout=MOST, env=environment({'PYTHONHASHSEED': turn}, {}))
    except subprocess.TimeoutExpired:
        raise Broken('%s: %s did not end in %d s' % (SLOW, what, MOST)) from None


def answered(tools, place, words, what, turn=1):
    done = started(place, words, what, turn)
    tools.need_stand(done.returncode, done.stdout + done.stderr, (0, ENDLESS_ONE))
    if done.returncode == ENDLESS_ONE:
        raise Broken('%s: %s' % (SLOW, done.stdout.strip()))
    if done.returncode:
        raise ValueError('%s ends with %d: %s' % (what, done.returncode, done.stderr[-3000:]))
    return json.loads(done.stdout.splitlines()[-1])


def drawn_asks(draw, aimed, tables):
    more = [*method_lines(draw.inner('methods')), *function_lines(draw.inner('functions'), tables)]
    count = LINES // FEWER if aimed else LINES
    more = [*node_lines(), *draw.inner('more').order(more)[:count], *draw.inner('each').order(
        operator_lines(draw.inner('operators')))[:count]]
    return [Asks(draw.inner('asks %s' % one), 'asks%d' % one, tables, unsure=one, more=more if one else ())
            for one in (False, True) if not one or aimed != FIRST]


def drawn(draw, aimed, tables):
    count, kinds = (COUNT // FEWER, KINDS // FEWER) if aimed else (COUNT, KINDS)
    programs = [Program(draw.inner(str(at)), 'p%d' % at, circle=at % 3 != 2)
                for at in range(count if aimed in ('', NAMED, LOST, WRONG, STAYS) else 0)]
    kinds = [Kin(draw.inner('kin %d' % at), 'k%d' % at, unsure=at % 4 == 3, shape=TURNS[at % 8] if at else 'long')
             for at in range(kinds if aimed in ('', FIRST, SAME, SHOWN) else 0)]
    kept = map(Kept, ROWS)
    twins = Program(draw.inner('twins'), 'twins', circle=False, twins=True)
    asks = drawn_asks(draw, aimed, tables) if aimed in ('', FIRST, HEARD) else []
    orders = drawn_orders(draw) if aimed in ('', NAMED, LOST, WRONG, STAYS) else []
    givers = drawn_givers(draw) if aimed in ('', LOST, WRONG, SHOWN, STAYS) else []
    bodies = drawn_bodies() if aimed in ('', NAMED, LOST, WRONG, SHOWN, STAYS) else []
    every = [*programs, *orders, *bodies, *givers, *kinds, *asks, *kept]
    every += [twins, Program(draw.inner('crowd'), 'crowd', circle=False, crowd=True)]
    twice = [name for name, count in collections.Counter(one.name for one in every).items() if count > 1]
    if twice:
        raise ValueError('2 programs have the file of 1, and only the last one runs: %s' % twice)
    return every


def text_of(program):
    return '%s\n%s' % (' '.join(program.ways), '\n'.join('# %s\n%s' % one for one in program.texts().items()))


def judged(program, again, circles, untold):
    shown = ['%s: %s in %s' % (SHOWN, untold, text_of(program))] if untold and not getattr(
        program, 'open', True) else []
    named, steps = {*map(tuple, circles)}, {*program.names()}
    is_hidden = program.hidden or getattr(program, 'unsure', False)
    counted = is_hidden and any(
        file == path and first <= line <= last for path, _, first, last in again for file, line, _ in untold)
    lost = [] if counted else [(path, name) for path, name, first, _ in again if (path, name) in steps
                               and (path, first if name.endswith('<lambda>') else name) not in named]
    if program.circle and not steps & {(path, name) for path, name, *_ in again}:
        raise ValueError('a program with a circle never runs again: %s' % text_of(program))
    wrong = shown + (['%s: %s in %s' % (LOST if is_hidden else NAMED, lost, text_of(program))] if lost else [])
    return wrong + (['%s: %s in %s' % (WRONG, circles, text_of(program))]
                    if not again and circles and not program.visited() else [])


def told_in(program, untold):
    found = set()
    for path, text in program.texts().items():
        lines = {line for name, line, _ in untold if name == path}
        for kind in [node for node in ast.parse(text).body if isinstance(node, ast.ClassDef)]:
            steps = [(one.name, one) for one in kind.body if isinstance(one, ast.FunctionDef)]
            steps += [('%s.%s' % (name, one.name), one) for name, top in steps for one in ast.walk(top) if isinstance(
                one, (ast.FunctionDef, ast.AsyncFunctionDef)) and one is not top]
            found |= {(path, '%s.%s' % (kind.name, name)) for name, one in steps if not lines.isdisjoint(
                range(one.lineno, one.end_lineno + 1))}
    return found


def compared(program, truth, read):
    steps, (_, untold, edges, *_) = {*program.names()}, read
    made, given = ({(tuple(one), tuple(other)) for one, other in each} for each in (truth, edges))
    made, given = ({edge for edge in each if steps.issuperset(edge)} for each in (made, given))
    lost, more = sorted(made - given), sorted(given - made) if not program.unsure else []
    lost = [edge for edge in lost if edge[0] not in told_in(program, untold)] if lost and program.unsure else lost
    wrong = ['%s: not given %s, not made %s' % (FIRST, lost, more)] if lost or more else []
    if isinstance(program, Asks):
        untold = [one for one in untold if not program.is_compared(one[1])]
    wrong += ['%s: %s' % (SHOWN, untold)] if untold and not program.unsure else []
    return ['%s in %s' % (one, text_of(program)) for one in wrong]


def faults_of(programs, truth, read, second):
    for one in programs:
        (again, edges), mine = truth[one.name], read[one.name]
        yield from judged(one, again, *mine[:2])
        yield from compared(one, edges, mine) if one.visited() else ()
        if mine != second[one.name]:
            yield '%s: %s and %s in %s' % (SAME, mine, second[one.name], text_of(one))
    silent = [name for one in programs if isinstance(one, Asks) for name in one.silent(truth[one.name][1])]
    if silent:
        yield '%s: not %s' % (HEARD, silent)
    unheard = [name for one in programs if isinstance(one, Asks) for name in one.unheard(read[one.name][2])]
    if unheard:
        yield '%s: %s calls no __call__' % (HEARD, unheard)
    if read['ran']:
        yield '%s: colorsys.py ran' % OWN
    *_, mixed, wide = read['crowd']
    if not (mixed and wide):
        yield '%s: %d tables and %d places' % (JOINED, mixed, wide)


def mixed_ends(draw, world, place, home):
    digest, ends = answered(world.tools, place, [
        MIXED, home, str(Path(__file__).parents[1]), str(draw.seed), str(MIXES), str(LONGEST)], 'the mixed programs')
    return digest, ['%s: %s in %s' % (RIGHT, *one) for one in ends]


def holds(draw, world):
    place, home = world.place / 'programs', str(world.tools.home / 'src' / 'code')
    place.mkdir(parents=True)
    digest, ends = mixed_ends(draw, world, place, home) if world.aimed in ('', RIGHT) else ('', [])
    if world.aimed == RIGHT:
        claim(not ends, *ends)
        return digest
    needs = world.aimed in ('', FIRST, HEARD, EVERY)
    tables, functions, silent = answered(
        world.tools, place, [TABLES, home], 'the list of the tables') if needs else ([], [], [])
    programs, rows = drawn(draw, world.aimed, tables), {one.partition('.')[2] for one in tables}
    gaps = Gaps(draw.inner('gaps'), [
        one for one in functions if one not in {*rows, 'collections.namedtuple'}], {*silent})
    texts = {'limit.py': LIMIT, 'gone.py': GONE, 'colorsys.py': '', 'gaps_a.py': gaps.text,
             'names.json': json.dumps({'gaps': None, **{one.name: one.visited() for one in programs}})}
    for program in programs:
        texts |= program.texts()
    for name, text in texts.items():
        put_text(place / name, text)
    (truth, endless), words = run_programs(place, programs), [READER, home]
    asked = sum(len(one.asking) for one in programs if isinstance(one, Asks))
    print('%d of %d drawn calls did not end, and tell nothing: %s' % (len(endless), asked, endless))
    claim(len(endless) <= SHARE * asked, '%s: %s' % (ENDS, endless))
    asked = world.aimed in ('', EVERY)
    read = [answered(world.tools, place, [*words, *([] if asked else ['gaps'])], 'the reader')]
    if world.aimed in ('', SAME):
        read.append({**read[0], **answered(world.tools, place, [*words, 'asks1', 'gaps'], 'the reader', 2)})
    wrong = [*ends, *faults_of(programs, truth, read[0], read[-1])]
    loose = answered(
        world.tools, place, [LOOSE, home], 'the reader with no order') if world.aimed in ('', STAYS) else {}
    wrong += ['%s: %s in %s' % (STAYS, loose[one.name], text_of(one)) for one in programs if loose.get(one.name)]
    _, told, sure, *_ = read[0]['gaps'] if asked else [()] * 3
    wrong += ['%s: %s' % (EVERY, one) for one in (gaps.missed(sure, told) if asked else ())]
    claim(not wrong, *wrong)
    return digest + repr((texts, collections.Counter(way for one in programs for way in one.ways)))
