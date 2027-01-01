# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""drawn_asks makes a small program for each name in the tables of
asked_methods. It gives an object with some methods to that function, method or
operator of Python. The program runs, and that shows which methods Python calls.

Python takes the first method that fits, so `bytes(x)` asks for `__index__` and
then does not loop. No order stands here, since the versions of Python differ.
The rule ran with 3.13, 3.14 and 3.15. Each machine runs it with its own Python.
For example, only 3.13 asks for a text in the error of `[1].index(x)`.

ANSWERS  The methods, and what each one gives.
FORMS    The line for a name, if the one of its table in COMMON does not fit.
ELSEWHERE
         Python calls these in a different thread or at its end, so no run
         shows them. The reader has to name the method here for each one.
SILENT   Python calls nothing for the names of these tables.
MORE     Methods that only some kinds of nodes and functions need.
more     Lines of drawn_gaps. The reader can name too much for them.
UNSURE   The order of the values, or the version of Python, says which method it
         is. A reader names each one.
COMPARED Python always calls `__hash__` for these. Only the hash says if it calls
         `__eq__` too, so a reader can count the line. It still names `__hash__`.
LATER    Python calls these methods only later, or in some versions only. A
         reader names them, so a program with them is unsure.
all      1 class has each method. So each name must ask it for something.
"""
import ast
import textwrap

SIGNS = ('add', 'sub', 'mul', 'matmul', 'truediv', 'floordiv', 'mod', 'divmod', 'pow', 'lshift', 'rshift', 'or', 'xor',
         'and')
ANSWERS = {
    '__bytes__': "b'a'", '__complex__': '1j', '__float__': '1.0', '__iter__': 'iter(())', '__len__': '0',
    '__length_hint__': '0', '__repr__': "'a'", '__str__': "'a'", '__format__': "'a'", '__reversed__': 'iter(())',
    '__dir__': '[]', '__next__': '1', '__fspath__': "'a'", '__bool__': 'True',
    **dict.fromkeys(('__index__', '__int__', '__trunc__', '__floor__', '__ceil__', '__round__', '__abs__', '__hash__',
                     '__neg__', '__pos__', '__invert__', '__copy__', '__deepcopy__', '__call__'), '1'),
    **dict.fromkeys(('__eq__', '__ne__', '__lt__', '__le__', '__gt__', '__ge__', '__contains__'), 'True'),
    **{'__%s%s__' % (side, one): '1' for side in ('', 'r', 'i') for one in SIGNS if side + one != 'idivmod'}}
LATER = {'__getitem__': '[1, 1][args[0]] if args and type(args[0]) is int else 1'}
MORE = {
    **dict.fromkeys(('__set_name__', '__set__', '__delete__', '__enter__', '__exit__', '__setitem__', '__delitem__',
                     '__setattr__', '__delattr__', '__reduce__', '__getstate__', '__missing__'), 'None'),
    **dict.fromkeys(('__get__', '__getattr__', '__sizeof__', '__instancecheck__', '__subclasscheck__', '__replace__',
                     '__aexit__', '__buffer__', '__mro_entries__', '__class_getitem__', '__getnewargs__'), '1'),
    '__await__': 'iter(())', '__aiter__': 'self', 'keys': '[1]', 'read': "''", 'write': '1', 'close': 'None'}
UNSURE = ('LONG.tuple', 'LOOPS.tuple', 'ASKED.int', 'WITHIN.sorted', 'WITHIN.min', 'WITHIN.max', 'WITHIN.sum',
          'LEAST_OF.min', 'LEAST_OF.max', 'RUN.default_factory', 'RUN.target', 'WHOLE.min', 'WHOLE.max',
          'STORED.setdefault', 'ASKED.operator.getitem', 'KEYED.index', 'OWN.copy.copy')
COMPARED = ('HASHED.set', 'HASHED.collections.defaultdict', 'HASHED.collections.OrderedDict', 'KEYED.add',
            'KEYED.setdefault')
ELSEWHERE = {'RUN.initializer': '__call__', 'RUNS.submit': '__call__', 'RUNS.atexit.register': '__call__',
             'PASSED.submit': '__str__', 'PASSED.atexit.register': '__str__'}
SILENT = 'FREE', 'QUIET', 'STORED'
COMMON = {
    **dict.fromkeys(('ASKED', 'OWN', 'FIRSTS', 'FREE', 'LOOPS', 'LONG', 'TEXTED', 'TEXTS'), '{}(self)'),
    'LEAST_OF': '{}(self, 1)',
    'WITHIN': '{}([self, 1])', 'WHOLE': '{}(1, self)', 'ORDERED': 'self in {}([1])', 'STORED': '{{1: 1}}.{}(2, self)',
    'QUIET': '[self].{}()',
    'MAPS': '{}(int).update(self)', 'KEYED': '[1].{}(self)', 'LOOPED': '{{1}}.{}(self)',
    'RUNS': 'list({}(self, [1, 2]))',
    'RUN': 'max([1, 2], {}=self)'}
FORMS = {
    'TEXTED.print': 'print(self, file=io.StringIO())',
    'MAPS.dict': '{}.update(self)', 'PASSED.functools.partial': 'functools.partial(str, self)()',
    'PASSED.submit': 'concurrent.futures.ThreadPoolExecutor(1).submit(str, self)',
    'PASSED.atexit.register': 'atexit.register(str, self)', 'HASHED.dict': '{1: 1, self: 1}',
    'HASHED.collections.defaultdict': 'collections.defaultdict(int, {1: 1})[self]',
    'HASHED.collections.OrderedDict': 'collections.OrderedDict({1: 1})[self]',
    'HASHED.set': '{1}.add(self)', 'HASHED.frozenset': 'self in frozenset([1])',
    'MAPS.collections.OrderedDict': 'collections.OrderedDict().update(self)',
    'ASKED.operator.contains': 'operator.contains(self, 1)', 'ASKED.operator.getitem': 'operator.getitem(self, 1)',
    'WHOLE.zip': 'list(zip([1], self))', 'WHOLE.map': 'list(map(max, [1], self))',
    'WHOLE.filter': 'list(filter(id, self))',
    'WHOLE.print': 'print(1, self, file=io.StringIO())', 'WHOLE.super': 'super(int, self)',
    'WHOLE.getattr': "getattr(self, 'one', 1)", 'WHOLE.setattr': "setattr(self, 'one', 1)",
    'WHOLE.functools.partial': 'functools.partial(str, self)()', 'FREE.super': 'super(self, 1)',
    'FREE.functools.partial': 'functools.partial(id, self)',
    'WHOLE.functools.reduce': 'functools.reduce(self, [1, 2])',
    'FREE.getattr': "getattr(self, 'one', 1)", 'FREE.setattr': "setattr(self, 'one', 1)",
    'FREE.hasattr': "hasattr(self, 'one')", 'FREE.delattr': "delattr(self, 'one')",
    'FREE.isinstance': 'isinstance(self, int)',
    'STORED.append': '[1].append(self)', 'STORED.insert': '[1].insert(0, self)',
    'STORED.appendleft': 'collections.deque().appendleft(self)',
    'QUIET.items': '{1: self}.items()', 'QUIET.keys': '{1: self}.keys()', 'QUIET.values': '{1: self}.values()',
    'QUIET.popleft': 'collections.deque([self]).popleft()', 'QUIET.popitem': '{1: self}.popitem()',
    'STORED.send': '(one for one in [1]).send(self)', 'QUIET.close': '(one for one in [self]).close()',
    'QUIET.throw': '(one for one in [1]).throw(ValueError)',
    'LOOPS.map': 'list(map(id, self))', 'LOOPS.filter': 'list(filter(None, self))', 'KEYED.get': '{1: 1}.get(self)',
    'LOOPS.functools.reduce': 'functools.reduce(min, self, 0)', 'KEYED.setdefault': '{1: 1}.setdefault(self, 1)',
    'KEYED.add': '{1}.add(self)', 'KEYED.discard': '{1}.discard(self)', 'KEYED.pop': '{1: 1}.pop(self, 0)',
    'LONG.extend': '[].extend(self)', 'LOOPED.extend': '[].extend(self)', 'LOOPED.join': "','.join(self)",
    'LOOPED.extendleft': 'collections.deque().extendleft(self)', 'LOOPED.writelines': 'io.StringIO().writelines(self)',
    'RUNS.functools.reduce': 'functools.reduce(self, [1, 2])', 'RUNS.functools.partial': 'functools.partial(self)()',
    'RUNS.itertools.starmap': 'list(itertools.starmap(self, [(1,)]))', 'RUNS.atexit.register': 'atexit.register(self)',
    'RUNS.submit': 'concurrent.futures.ThreadPoolExecutor(1).submit(self)',
    'RUN.initializer': 'concurrent.futures.ThreadPoolExecutor(1, initializer=self)',
    'RUN.target': 'threading.Thread(target=self).run()',
    'RUN.default_factory':
        "dataclasses.make_dataclass('Row', [('one', int, dataclasses.field(default_factory=self))])()"}
TOP = '\n'.join('import ' + one for one in (
    'atexit', 'base64', 'bisect', 'builtins', 'collections', 'concurrent.futures', 'copy', 'dataclasses', 'datetime',
    'fractions', 'functools',
    'graphlib', 'hashlib', 'heapq', 'io', 'itertools', 'json', 'math', 'operator', 'os', 'posixpath', 'random', 're',
    'shlex',
    'string', 'struct', 'threading', 'types', 'urllib.parse', 'zlib'))
STEPS = 4


def lines_of(name, unsure):
    table, _, word = name.partition('.')
    me, other = ast.Name('self'), ast.List([ast.Constant(1)]) if word in ('In', 'NotIn') else ast.Constant(1)
    if table in ('SWAPPED', 'ORDERS', 'SIGNS'):
        sign = getattr(ast, word)()
        forms = [ast.UnaryOp(sign, me)] if table == 'SIGNS' else [
            one for a, b in ((me, other), (other, me)) for one in (
                [ast.BinOp(a, sign, b)] if table == 'SWAPPED' else [ast.Compare(a, [sign], [b])])]
        if unsure and table == 'ORDERS' and word not in ('In', 'NotIn'):
            forms.append(ast.Compare(ast.List([me]), [sign], [ast.List([other])]))
        more = ['self %s 1' % (ast.unparse(forms[0])[5:-2] + '=')] if table == 'SWAPPED' else []
        return [*map(ast.unparse, forms), *more]
    if table == 'PAIRED':
        return ['%s(self, 1)' % word, '%s(1, self)' % word]
    more = ['%s([(self,), (1,)])' % word] if unsure and name in ('WITHIN.sorted', 'WITHIN.min', 'WITHIN.max') else []
    return [FORMS[name] if name in FORMS else COMMON[table].format(word), *more]


class Asks:
    def __init__(self, draw, name, tables, unsure=False, more=()):
        self.draw, self.name, self.unsure, self.circle, self.hidden = draw, name, unsure, False, False
        self.ways = tables
        answers = {**ANSWERS, **LATER, **MORE} if unsure else ANSWERS
        lines = [(one, line) for one in draw.order(self.ways) if unsure or one not in (*UNSURE, *ELSEWHERE)
                 for line in lines_of(one, unsure)] + [*more]
        self.steps, self.parts, self.asking = [], [TOP], {}
        for at in range(0, len(lines), STEPS):
            parts = 2 + draw.below(4)
            self.drawn_class([one for one in draw.order(answers) if draw.happens(parts)], lines[at:at + STEPS], answers)
        self.drawn_class([*answers], lines, answers)

    def drawn_class(self, methods, lines, answers):
        kind = 'Kind_%d' % len(self.parts)
        answers = {**answers, '__eq__': repr(self.draw.happens())}
        text = ['class %s:' % kind]
        for one in methods:
            text += ['    def %s(self, *args):' % one, '        return ' + answers[one], '']
        for number, (name, line) in enumerate(lines):
            self.asking['%s.ask_%d' % (kind, number)] = name
            text += ['    def ask_%d(self):' % number, '        try:', textwrap.indent(line, ' ' * 12),
                     '        except Exception:', '            pass', '']
        self.steps += ['%s.%s' % (kind, one) for one in (*methods, *(
            'ask_%d%s' % (one, inner) for one in range(len(lines)) for inner in ('', '.one')))]
        self.parts.append('\n'.join(text))

    def step_at(self, line):
        text = '\n'.join('\n\n'.join(self.parts).split('\n')[:line])
        kind, found = text.rpartition('class Kind_')[2], text.rpartition('    def ask_')[2]
        return 'Kind_%s.ask_%s' % (kind.partition(':')[0], found.partition('(')[0])

    def is_compared(self, line):
        return self.asking.get(self.step_at(line)) in COMPARED

    def silent(self, edges):
        asked, last = {one[1] for one, _ in edges}, 'Kind_%d.' % (len(self.parts) - 1)
        free = {name.partition('.')[2] for name in self.ways if name.partition('.')[0] in SILENT}
        return sorted({name for step, name in self.asking.items() if step.startswith(last) and step not in asked
                       and name not in ELSEWHERE and name.partition('.')[2] not in free and name in self.ways})

    def unheard(self, edges):
        last = 'Kind_%d.' % (len(self.parts) - 1)
        asked = {(one[1], other[1]) for one, other in edges}
        return [name for step, name in self.asking.items() if step.startswith(last) and name in ELSEWHERE
                and (step, last + ELSEWHERE[name]) not in asked]

    def names(self):
        return [(self.name + '_a.py', one) for one in self.steps]

    def visited(self):
        return [(self.name + '_a', 'Kind_%d' % at) for at in range(1, len(self.parts))]

    def texts(self):
        return {self.name + '_a.py': '\n\n'.join(self.parts)}
