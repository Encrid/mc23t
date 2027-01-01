# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""drawn_gaps asks for what no table of the reader has. No list by hand stands
behind it: `ast` names the kinds of nodes, and each module names its functions.

NODES    1 text for each kind of node that takes a value. A version of Python
         with a new kind has no text here, and that is a fault. None is a kind
         that takes no value of a run, or that Python 3.13 cannot read.
Gaps     The reader knows what a namedtuple keeps, so it is none of the
         functions here.
NEW      A kind of node that no version of Python has. The reader still names
         each method of the object in it.
PURE     These modules only compute, so a program can call each function of
         them. Then Python itself shows the methods. For the functions of all
         modules, Gaps asks the reader alone, and nothing runs. So no function
         that writes a file, ends a program or opens a socket ever runs here.
OBJECTS  Each operator meets each of them on both sides, and also what 1 of its
         methods gives.
PLACES   Where the object stands in the call.
FORMS    How the object comes to a function of Python that has no row.
ANSWERED This one gives the object to the answer of the function. Nobody can call
         None, so a function that gives nothing does not get this form.
FEW      The names with no lines before and after that Python calls too. An object
         with these alone shows if the reader knows them.
METHODS  Python can call each of them. That is more than it ever does, so the
         answer needs no run.
"""
import ast
import collections
import importlib

from checks.drawn_asks import ANSWERS, LATER, MORE

NODES = {
    'FunctionDef': '@self\ndef one(): pass', 'AsyncFunctionDef': '@self\nasync def one(): pass',
    'ClassDef': 'class One(metaclass=self): pass', 'Return': 'def one(): return self\none() + 1',
    'Delete': 'del self[0]',
    'Assign': 'one, two = self', 'TypeAlias': None, 'AugAssign': 'one = [1]\none += self',
    'AnnAssign': 'self[0]: int = 1',
    'For': 'for one in self: pass', 'AsyncFor': 'async def one():\n    async for _ in self: pass\none().send(None)',
    'While': 'while self: break', 'If': 'if self: pass', 'Match': 'match self:\n    case 1: pass',
    'Raise': 'raise ValueError from self', 'Assert': 'assert self', 'Expr': '-self', 'BoolOp': 'self and 1',
    'NamedExpr': '(one := self) + 1', 'BinOp': '[1] * self', 'UnaryOp': '-self', 'Lambda': '(lambda: self)() + 1',
    'IfExp': '1 if self else 2', 'Dict': '{**self}', 'Set': '{self}', 'ListComp': '[1 for _ in self]',
    'SetComp': '{self for _ in (1, 2)}', 'DictComp': '{self: 1 for _ in (1, 2)}',
    'GeneratorExp': '[*(1 for _ in self)]',
    'Await': 'async def one(): await self\none().send(None)', 'Yield': 'def one(): yield self\n[*one()][0] + 1',
    'YieldFrom': 'def one(): yield from self\n[*one()]', 'Compare': 'self in [1]', 'Call': 'self()',
    'FormattedValue': "f'{self}'", 'Interpolation': None, 'JoinedStr': "f'{self!r:>{self}}'", 'TemplateStr': None,
    'Attribute': 'self.other = 1', 'Subscript': '[1, 2][self]', 'Starred': '[*self]', 'Name': 'self + 1',
    'List': '[self] == [1]',
    'Tuple': '(self,) == (1,)', 'Slice': '[1, 2][self:]', 'comprehension': '[1 for _ in (1, 2) if self]',
    'ExceptHandler': 'try: raise ValueError\nexcept self: pass', 'arguments': '(lambda one=self: one + 1)()',
    'arg': '(lambda one, two=self: two + 1)(1)', 'keyword': '(lambda one: one + 1)(one=self)',
    'withitem': 'with self: pass', 'match_case': 'match 1:\n    case _ if self: pass',
    'MatchValue': 'match self:\n    case int.real: pass', 'MatchMapping': "match self:\n    case {'one': 1}: pass",
    'MatchClass': 'match self:\n    case int(): pass', 'Expression': None, 'FunctionType': None, 'TypeVar': None,
    'ParamSpec': None, 'TypeVarTuple': None}
PURE = ('base64', 'bisect', 'builtins', 'collections', 'copy', 'dataclasses', 'datetime', 'fractions', 'functools',
        'graphlib', 'hashlib', 'heapq', 'itertools', 'json', 'math', 'operator', 'posixpath', 'random', 're', 'shlex',
        'string', 'struct', 'types', 'urllib.parse', 'zlib')
UNSAFE = 'breakpoint', 'copyright', 'credits', 'exec', 'exit', 'help', 'input', 'license', 'open', 'quit'
PLACES = '(self)', '(1, self)', '([1], self)', "('a', self)", '(self, 1)', '(self, self)', '([self])', '([1], 1, self)'
ANSWERED = '{}(1)(one)'
FORMS = ('{}(one)', '{}([one])', '{}(1, one)', '{}(one=one)', '{}(*[1, one])', "{}({{'a': [one]}})",
         'list(map({}, [one]))', 'functools.partial({}, one)()', '[{}][0](one)', ANSWERED, '{}(one).two(3)',
         'sorted([one], key={})', 'given({}, one)', '{}((one, 1), 2)')
FEW = 'keys', 'read', 'write', 'close'
METHODS = (*ANSWERS, *LATER, *MORE, *FEW[1:], '__never_seen__')
OBJECTS = {
    '[1]': list, '{1: 1}': dict, '{1}': set, '(1, 2)': tuple, "'a'": str, "b'a'": bytes, '[self]': list,
    '{1: self}': dict, '(1)': int, '1.5': float, 'True': bool, 'None': type(None), 'frozenset([1])': frozenset,
    'collections.deque([1])': collections.deque, 'collections.OrderedDict({1: 1})': collections.OrderedDict,
    'collections.defaultdict(int)': collections.defaultdict, '{1: 1}.keys()': type({}.keys()),
    '{1: 1}.values()': type({}.values()), '{1: 1}.items()': type({}.items()), '{1: self}.items()': type({}.items()),
    "bytearray(b'a')": bytearray, "memoryview(b'a')": memoryview, 'range(3)': range, 'iter([1])': type(iter([]))}
CHANGES = '+', '-', '*', '@', '/', '//', '%', '**', '<<', '>>', '|', '^', '&'
OPERATORS = *CHANGES, '==', '!=', '<', '<=', '>', '>=', 'in', 'not in'
COUNT, LISTED = 120, '[*zip(range(3), %s)]'
NEW = '''class New(ast.expr):
    _fields = 'value',


ast.New = New
'''


def node_lines():
    kinds = [one for one in vars(ast).values() if isinstance(one, type) and issubclass(one, ast.AST)]
    takes = [one.__name__ for one in kinds if any('expr' in str(each) for each in getattr(
        one, '_field_types', {'one': 'expr'} if one.__name__ in NODES else {}).values())]
    if not {*takes} <= {*NODES}:
        raise ValueError('kinds of nodes with no text in NODES: %s' % sorted({*takes} - {*NODES}))
    return [('NODES.' + one, NODES[one]) for one in takes if NODES[one]]


def methods_of(kind):
    return [name for name in dir(kind) if not name.startswith('_')]


def method_lines(draw):
    return [('a method', LISTED % ('%s.%s%s' % (text, name, draw.pick(['()', *PLACES]))))
            for text, kind in OBJECTS.items() for name in methods_of(kind)]


def operator_lines(draw):
    found = []
    for text, kind in OBJECTS.items():
        for sign in OPERATORS:
            for other in (text, text + draw.pick(['.%s()' % name for name in methods_of(kind)] or [''])):
                found += ['(%s) %s self' % (other, sign), 'self %s (%s)' % (sign, other)]
                found += ['one = %s\none %s= self' % (other, sign)] * (sign in CHANGES)
    return [('an operator', line) for line in found]


def public_functions(modules):
    for name in modules:
        for word, one in sorted(vars(importlib.import_module(name)).items()):
            if callable(one) and not word.startswith('_'):
                yield word if name == 'builtins' else '%s.%s' % (name, word)


def function_lines(draw, tables):
    rows = {one.partition('.')[2] for one in tables if one.partition('.')[2] in {*public_functions(PURE)}}
    names = [*sorted(rows), *draw.order([one for one in public_functions(PURE) if one not in rows])[:200]]
    return [('a function', LISTED % (one + draw.pick(PLACES))) for one in names if one not in UNSAFE]


class Gaps:
    def __init__(self, draw, functions, silent):
        self.lines = [draw.pick(form for form in FORMS if form != ANSWERED or one not in silent).format(one)
                      for one in draw.order(functions)[:COUNT]] + ['NEW(one)']
        modules = sorted({one.rpartition('.')[0] for one in functions} - {''} | {'functools'})
        text = ['import ' + one for one in modules]
        text += ['', '', 'def given(kind, one):', '    kind(one)', '']
        for kind, names in (('Kind', METHODS), ('Few', FEW)):
            text += ['', 'class %s:' % kind]
            for one in names:
                text += ['    def %s(self, *args):' % one, '        pass', '']
        self.starts = {}
        for number, line in enumerate(self.lines):
            self.starts['ask_%d' % number] = len(text) + 2
            text += ['def ask_%d():' % number, '    one = %s()' % self.kind_at(number)[0], '    ' + line, '']
        self.text = '\n'.join(text)

    def kind_at(self, number):
        return ('Few', FEW) if number % 2 else ('Kind', METHODS)

    def missed(self, edges, untold):
        named, lines = {(one[1], other[1]) for one, other in edges}, {line for _, line, _ in untold}
        for number, line in enumerate(self.lines):
            step, (kind, names) = 'ask_%d' % number, self.kind_at(number)
            left = [one for one in names if (step, '%s.%s' % (kind, one)) not in named]
            if left and self.starts[step] + 1 not in lines:
                yield '%s: not %s' % (line, left)
