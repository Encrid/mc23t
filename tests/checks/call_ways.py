# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""call_ways is the list of the ways in which Python can hold a function, hand it
on and call it. drawn_calls makes programs of them.

KINDS     What a step can be. Each has its line, the value that others hold, how
          they use it, and what it gives. An operator gets an object.
USES      More lines that make Python call the same method. A table has the key 1,
          and each hash is 1. So Python also compares the 2 keys.
TUPLES    Only the older versions of Python ask for a length here. No program has
          these lines and a method for the length.
DARK      No reader can follow these lines, so it can only count them.
HOLDS     A hold has lines for the top of the file, lines before the use, and
          the value after it. `{e}` is the value before, and `{k}` a number that
          no other hold has.
FUNCTIONS The holds that only a function can take.
UNSEEN    The holds that no reader can follow. They are as DARK.
INSIDE    The holds that no top of a file can have.
CALLS     How a function is called.
"""
KINDS = {
    'function': ('def {n}(*_):', '{n}', None, '0'), 'cached': ('@functools.cache\ndef {n}(*_):', '{n}', None, '0'),
    'method': ('def {n}(self, *_):', '{o}.{n}', None, '0'),
    'static': ('@staticmethod\ndef {n}(*_):', '{o}.{n}', None, '0'),
    'classmethod': ('@classmethod\ndef {n}(cls, *_):', '{o}.{n}', None, '0'),
    'property': ('@property\ndef {n}(self):', '{o}', '{e}.{n}', '0'),
    'inner': ('def {n}(*_):', '{n}_outer()', None, '0'), 'lambda': ('', '{n}', None, '0'),
    '__call__': ('def __call__(self, *_):', '{o}', None, '0'),
    '__str__': ('def __str__(self):', '{o}', 'str({e})', "'a'"),
    '__repr__': ('def __repr__(self):', '{o}', 'repr({e})', "'a'"),
    '__format__': ('def __format__(self, form):', '{o}', "f'{{{e}}}'", "'a'"),
    '__len__': ('def __len__(self):', '{o}', 'len({e})', '0'),
    '__bool__': ('def __bool__(self):', '{o}', 'not {e}', 'True'),
    '__hash__': ('def __hash__(self):', '{o}', 'hash({e})', '1'),
    '__int__': ('def __int__(self):', '{o}', 'int({e})', '1'),
    '__add__': ('def __add__(self, other):', '{o}', '{e} + 1', '1'),
    '__radd__': ('def __radd__(self, other):', '{o}', '1 + {e}', '1'),
    '__iadd__': ('def __iadd__(self, other):', '{o}', '{e} += 1', 'self'),
    '__neg__': ('def __neg__(self):', '{o}', '-{e}', '1'),
    '__eq__': ('def __eq__(self, other):', '{o}', '{e} == 1', 'True'),
    '__lt__': ('def __lt__(self, other):', '{o}', '{e} < 1', 'True'),
    '__contains__': ('def __contains__(self, one):', '{o}', '1 in {e}', 'True'),
    '__getitem__': ('def __getitem__(self, at):', '{o}', '{e}[0]', '1'),
    '__setitem__': ('def __setitem__(self, at, one):', '{o}', '{e}[0] = 1', 'None'),
    '__iter__': ('def __iter__(self):', '{o}', 'list({e})', 'iter(())'),
    '__next__': ('def __next__(self):', '{o}', 'next({e})', '1'),
    '__enter__': ('def __enter__(self):', '{o}', 'with {e}:\n    pass', 'self'),
    '__getattr__': ('def __getattr__(self, name):', '{o}', '{e}.absent', '1'),
    '__init__': ('def __init__(self):', '{c}', '{e}()', 'None'),
    '__delitem__': ('def __delitem__(self, at):', '{o}', 'del {e}[0]', 'None'),
    '__setattr__': ('def __setattr__(self, name, one):', '{o}', '{e}.more = 1', 'None'),
    '__delattr__': ('def __delattr__(self, name):', '{o}', 'del {e}.more', 'None'),
    '__getattribute__': ('def __getattribute__(self, name):', '{o}', '{e}.absent', '1'),
    '__exit__': ('def __exit__(self, *_):', '{o}', 'with {e}:\n    pass', 'False'),
    '__reversed__': ('def __reversed__(self):', '{o}', 'list(reversed({e}))', 'iter(())'),
    '__ne__': ('def __ne__(self, other):', '{o}', '{e} != 1', 'True'),
    '__divmod__': ('def __divmod__(self, other):', '{o}', 'divmod({e}, 1)', '1'),
    '__index__': ('def __index__(self):', '{o}', 'hex({e})', '1'),
    '__fspath__': ('def __fspath__(self):', '{o}', 'os.fspath({e})', "'a'"),
    '__copy__': ('def __copy__(self):', '{o}', 'copy.copy({e})', '1'),
    '__bytes__': ('def __bytes__(self):', '{o}', 'bytes({e})', "b'a'"),
    '__float__': ('def __float__(self):', '{o}', 'float({e})', '1.0'),
    '__round__': ('def __round__(self):', '{o}', 'round({e})', '1')}
SIGNS = {'sub': '-', 'mul': '*', 'matmul': '@', 'truediv': '/', 'floordiv': '//', 'mod': '%', 'pow': '**',
         'lshift': '<<', 'rshift': '>>', 'and': '&', 'or': '|', 'xor': '^'}
for WORD, SIGN in SIGNS.items():
    KINDS['__%s__' % WORD] = 'def __%s__(self, other):' % WORD, '{o}', '{e} %s 1' % SIGN, '1'
    KINDS['__r%s__' % WORD] = 'def __r%s__(self, other):' % WORD, '{o}', '1 %s {e}' % SIGN, '1'
    KINDS['__i%s__' % WORD] = 'def __i%s__(self, other):' % WORD, '{o}', '{e} %s= 1' % SIGN, 'self'
for WORD, SIGN in (('le', '<='), ('gt', '>'), ('ge', '>=')):
    KINDS['__%s__' % WORD] = 'def __%s__(self, other):' % WORD, '{o}', '{e} %s 1' % SIGN, 'True'
for WORD, SIGN in (('pos', '+'), ('invert', '~')):
    KINDS['__%s__' % WORD] = 'def __%s__(self):' % WORD, '{o}', SIGN + '{e}', '1'
KINDS['__abs__'] = 'def __abs__(self):', '{o}', 'abs({e})', '1'
BOX = 'class Box{k}:\n    def __init__(self, step=None):\n        self.step = step\n'
TUPLES = 'tuple({e})', 'print(*{e}, end="")'
USES = {
    '__iter__': ('[*{e}]', '(*{e},)', '{{*{e}}}', 'bytes({e})', *TUPLES, '[one for one in {e}]', 'sum({e})', 'set({e})',
                 'max({e}, default=0)', 'dict.fromkeys({e})', "','.join({e})", '[].extend({e})', 'list(map(str, {e}))',
                 'list(zip({e}))', 'any({e})', 'sorted({e})', 'len([*{e}, 1])', 'list(iter({e}))',
                 'list(enumerate({e}))'),
    '__str__': ("f'{{{e}}}'", "'%s' % {e}", "'{{}}'.format({e})", "'%s %s' % ({e}, 1)", 'list(map(str, [{e}]))'),
    '__repr__': ('str({e})', "'%r' % {e}", "f'{{{e}!r}}'", 'str([{e}])', "'{{!r}}'.format({e})"),
    '__format__': ('format({e})', "'{{}}'.format({e})"),
    '__len__': ('not {e}', 'bool({e})', '0 if {e} else 1', 'list(map(len, [{e}]))'),
    '__bool__': ('bool({e})', '0 if {e} else 1', '{e} and 1', 'any([{e}])', 'all([{e}])', 'list(filter(None, [{e}]))',
                 '[one for one in [1] if {e}]'),
    '__hash__': ('{{1: 1, {e}: 1}}', '{{1, {e}}}', 'set([1, {e}])', 'dict([(1, 1), ({e}, 1)])',
                 'dict.fromkeys([1, {e}])', '{{1: 1}}.get({e})', '{{1}}.add({e})'),
    '__int__': ("'%d' % {e}",), '__add__': ('operator.add({e}, 1)',),
    '__radd__': ('sum([{e}])', 'Plain() + {e}'),
    '__eq__': ('{e} != 1', '{e} in [1]', '[1].count({e})', '1 == {e}', '[{e}] == [1]'),
    '__lt__': ('1 > {e}', 'max({e}, 1)', 'sorted([1, {e}])'),
    '__getitem__': ('operator.getitem({e}, 0)',),
    '__contains__': ('1 not in {e}', 'operator.contains({e}, 1)'),
    '__getattr__': ("getattr({e}, 'absent')", "hasattr({e}, 'absent')", "getattr({e}, 'absent', 1)"),
    'property': ("getattr({e}, '{n}')", "hasattr({e}, '{n}')"),
    '__next__': ('next({e}, 0)',)}
DARK = {'__getitem__': 'operator.itemgetter(0)({e})', 'property': "operator.attrgetter('{n}')({e})"}
HOLDS = {
    'name': ('', 'step{k} = {e}', 'step{k}'), 'typed': ('', 'step{k}: object = {e}', 'step{k}'),
    'walrus': ('', 'if (step{k} := {e}) is not None:\n    pass', 'step{k}'),
    'parts': ('', 'step{k}, *rest{k} = {e}, 1', 'step{k}'),
    'loop': ('', 'for step{k} in ({e},):\n    pass', 'step{k}'), 'choice': ('', '', '({e} if done else None)'),
    'other': ('', '', '(None or {e})'), 'list': ('', 'kept{k} = [{e}]', 'kept{k}[0]'),
    'table': ('', "kept{k} = {{'a': {e}}}", "kept{k}['a']"),
    'filled': ('', "kept{k} = {{}}\nkept{k}['a'] = {e}", "kept{k}['a']"),
    'updated': ('', 'kept{k} = {{}}\nkept{k}.update(a={e})', "kept{k}['a']"),
    'joined': ('', "kept{k} = {{}}\nkept{k} |= {{'a': {e}}}", "kept{k}['a']"),
    'default': ('', "kept{k} = {{}}", "kept{k}.setdefault('a', {e})"),
    'got': ('', "kept{k} = {{'a': {e}}}", "kept{k}.get('a')"),
    'popped': ('', 'kept{k} = [{e}]\nstep{k} = kept{k}.pop()', 'step{k}'),
    'appended': ('', 'kept{k} = []\nkept{k}.append({e})', 'kept{k}[-1]'),
    'extended': ('', 'kept{k} = []\nkept{k}.extend([{e}])', 'kept{k}[0]'),
    'inserted': ('', 'kept{k} = []\nkept{k}.insert(0, {e})', 'kept{k}[0]'),
    'added': ('', 'kept{k} = [] + [{e}]', 'kept{k}[0]'),
    'values': ('', "for step{k} in {{'a': {e}}}.values():\n    pass", 'step{k}'),
    'items': ('', "for name{k}, step{k} in {{'a': {e}}}.items():\n    pass", 'step{k}'),
    'zipped': ('', "for name{k}, step{k} in zip('a', [{e}]):\n    pass", 'step{k}'),
    'counted': ('', 'for at{k}, step{k} in enumerate([{e}]):\n    pass', 'step{k}'),
    'match': ('', 'match {e}:\n    case step{k}:\n        pass', 'step{k}'),
    'tried': ('', 'try:\n    step{k} = {e}\nfinally:\n    pass', 'step{k}'),
    'made': ('', '', '[one for one in [{e}]][0]'), 'named': ('', '', "dict(a={e})['a']"),
    'copied': ('', '', 'list(({e},))[0]'), 'next': ('', '', 'next(iter([{e}]))'),
    'deep': ('', "kept{k} = {{'a': [{e}]}}", "kept{k}['a'][0]"), 'star': ('', '', '[*[{e}]][0]'),
    'answer': ('def give{k}(step):\n    return step', '', 'give{k}({e})'),
    'keyword': ('def give{k}(*, step=None):\n    return step', '', 'give{k}(step={e})'),
    'many': ('def give{k}(*steps):\n    return steps[0]', '', 'give{k}({e})'),
    'words': ("def give{k}(**steps):\n    return steps['a']", '', 'give{k}(a={e})'),
    'yielded': ('def give{k}(step):\n    yield step', '', 'next(give{k}({e}))'),
    'lent': ('@contextlib.contextmanager\ndef lent{k}(step):\n    yield step',
             'with lent{k}({e}) as step{k}:\n    pass', 'step{k}'), 'field': (BOX, '', 'Box{k}({e}).step'),
    'set': (BOX, 'box{k} = Box{k}()\nbox{k}.step = {e}', 'box{k}.step'),
    'asked': (BOX, '', "getattr(Box{k}({e}), 'step')"),
    'put': (BOX, "box{k} = Box{k}()\nsetattr(box{k}, 'step', {e})", 'box{k}.step'),
    'row': ('@dataclasses.dataclass\nclass Box{k}:\n    step: object', '', 'Box{k}({e}).step'),
    'rows': ('@dataclasses.dataclass\nclass Box{k}:\n    step: object\n\n\n@dataclasses.dataclass\nclass Side{k}:\n'
             '    side: object\n\n\n@dataclasses.dataclass\nclass Low{k}(Box{k}, Side{k}):\n    low: object = None', '',
             'Low{k}(None, {e}).step'),
    'below': (BOX + '\n\nclass Low{k}(Box{k}):\n    pass', '', 'Low{k}({e}).step'),
    'above': (BOX + '\n\nclass Low{k}(Box{k}):\n    def __init__(self, step):\n        super().__init__(step)', '',
              'Low{k}({e}).step'),
    'shared': (BOX + '\n\nclass Side{k}(Box{k}):\n    pass\n\n\nclass More{k}(Box{k}):\n    def give(self):\n'
               '        return self.step\n\n\nclass Low{k}(Side{k}, More{k}):\n    pass', '', 'Low{k}({e}).give()'),
    'tuple': ("Box{k} = collections.namedtuple('Box{k}', 'step')", '', 'Box{k}({e}).step'),
    'method': ('class Box{k}:\n    def give(self, step):\n        return step', '', 'Box{k}().give({e})'),
    'global': ('SET{k} = None\n\n\ndef set{k}(step):\n    global SET{k}\n    SET{k} = step', 'set{k}({e})', 'SET{k}'),
    'noted': ('KEPT{k} = []\n\n\ndef put{k}(step):\n    KEPT{k}.append(step)\n    return step', 'put{k}({e})',
              'KEPT{k}[-1]'),
    'nonlocal': ('', 'step{k} = None\n\ndef set{k}():\n    nonlocal step{k}\n    step{k} = {e}\nset{k}()', 'step{k}')}
FUNCTIONS = {
    'partial': ('', '', 'functools.partial({e})'), 'lambda': ('', '', '(lambda *_: {e}())'),
    'class': ('', 'class Kept{k}:\n    step = staticmethod({e})', 'Kept{k}.step'),
    'wrapped': ('def wrap{k}(step):\n    def inner(*words):\n        return step(*words)\n    return inner', '',
                'wrap{k}({e})')}
UNSEEN = {
    'spelled': (BOX, '', "getattr(Box{k}({e}), ''.join(['st', 'ep']))"),
    'vars': (BOX, '', "vars(Box{k}({e}))['step']"), 'getter': ('', '', 'operator.itemgetter(0)([{e}])'),
    'picked': (BOX, '', "operator.attrgetter('step')(Box{k}({e}))"),
    'evaluated': ('', "step{k} = {e}\nseen{k} = eval('step{k}')", 'seen{k}')}
INSIDE = 'nonlocal',
CALLS = {
    'plain': ('', '{e}()'), 'mapped': ('', 'list(map({e}, [1]))'),
    'given': ('def call{k}(step):\n    return step()', 'call{k}({e})'), 'inline': ('', '(lambda: {e}())()'),
    'each': ('', '[{e}(one) for one in [1]]'), 'key': ('', 'sorted([1], key={e})'),
    'most': ('', 'max([1, 2], key={e})'), 'reduced': ('', 'functools.reduce({e}, [1, 2])'),
    'spread': ('', '{e}(*[1])'), 'kept': ('', 'list(filter({e}, [1]))'),
    'method': ('class Caller{k}:\n    def call(self, step):\n        return step()', 'Caller{k}().call({e})')}
