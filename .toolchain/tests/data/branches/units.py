# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import re
from pathlib import Path

MAIN = 'src/w.c'
HEAD = 'src/w.h'
OUTSIDE = '/usr/include/sys.h'
DEFINES = {'SAME': ('b', ['b']), 'WRAP': ('c', ['(', 'c', ')']), 'TWICE': ('a', ['(', '(', 'a', ')', '*', '2', ')']),
           'LIMIT': (None, ['10']), 'PICK': ('c', ['c', '?', '0', ':', '1']), 'BOTH': ('d', ['d', '&&', 'd']),
           'IFPOS': ('e', ['if', '(', '(', 'e', ')', '>', '0', ')']),
           'MAKE': ('name', ['static', 'int', 'name', '(', 'int', 'v', ')', '{', 'return', 'v', '>', '0', '?', '1',
                             ':', '0', ';', '}'])}
DEFINES['HBODY'] = DEFINES['MAKE']
BRACE = 7
LEFT_BARE = ('leaf', 'not', 'paren', 'same', 'wrap', 'twice', 'limit')
KINDS = ['if', 'while', 'do', 'for', 'for-empty', 'ternary', 'logical', 'stripped', 'case', 'default', 'case-colon',
         'static', 'sizeof', 'global', 'header', 'outside', 'prototype', 'same-begin', 'same-end', 'macro-whole',
         'macro-object', 'macro-partial', 'macro-written', 'macro-other', 'ifpos', 'cxx', 'wasm', 'guard',
         'decided', 'enum-decided', 'one-runtime', 'const-runtime', 'reference', 'alias']
CUTS = {
    'no-depth': ('branches', "((begin, 1, depth), prefix + '(('), ((end, 0, -depth),",
                 "((begin, 1, 0), prefix + '(('), ((end, 0, 0),"),
    'no-logical': ('branches', '        elif inside and joining:', '        elif False:'),
    'no-strip': ('branches', "    node = stripped(node)\n    return node.get('kind') == 'BinaryOperator'",
                 "    return node.get('kind') == 'BinaryOperator'"),
    'no-unmeasured': ('branches', "        if kind in UNMEASURED or (kind == 'VarDecl' and stored):",
                      '        if False:'),
    'no-decided': ('branches', "{'IfStmt': 0, 'WhileStmt': 0, 'DoStmt': 1, 'ConditionalOperator': 0,",
                   "{'DoStmt': 1,"),
    'no-do': ('branches', "'DoStmt': 1", "'DoStmt': 0"),
    'no-for': ('branches', "'ForStmt': 2", "'ForStmt': 1"),
    'no-label': ('branches', "            at, path = byte_of(first.get('range', {}).get('end'), True, self.root)",
                 '            at = shown'),
    'no-function': ('branches', "        self.add(path, ('function', at), ('function', at + 1, named if isinstance("
                    "named, int) else at))", '        pass'),
    'no-edge': ('branches', "        end = self.called(path, end) if rewrite.is_macro(ends.get('end')) else end",
                '        end = end'),
    'no-partial': ('branches', "        if 'macro' in (begin, end) or (not fixed and self.partial(node)):",
                   "        if 'macro' in (begin, end):"),
    'no-arg-edge': ('branches', "        if at == 'macro' and 'offset' in loc['expansionLoc']:", '        if False:'),
    'no-inward': ('branches', '        if self.inward(begin):\n            return',
                  '        if False:\n            return'),
    'no-macro-function': ('branches', "            self.skip(begin, 'function')", '            pass'),
    'no-fixed': ('branches', '        fixed = self.fixed(node)', '        fixed = False'),
    'any-leaf': ('branches', 'all(self.fixed(kid) for kid in kids)', 'any(self.fixed(kid) for kid in kids)'),
    'any-variable': ('branches', "named.get('id') in self.constants", 'bool(named)'),
    'any-reference': ('branches', " and not is_reference(node['type']):", ':'),
    'no-alias': ('branches', "kind.get('desugaredQualType', kind['qualType'])", "kind['qualType']"),
    'no-enum': ('branches', "named.get('kind') == 'EnumConstantDecl' or ", ''),
    'cxx-map': ('branches', '#if !defined(__wasm__) && !defined(__cplusplus)', '#if !defined(__wasm__)'),
}


def loc_of(path, at, size):
    return {'offset': at, 'tokLen': size, '_file': path}


class Unit:
    def __init__(self, draw):
        self.draw = draw
        self.texts = {MAIN: [], HEAD: []}
        self.sizes = {MAIN: 0, HEAD: 0}
        self.path = MAIN
        self.count = 0
        self.call = None
        self.defines = {}
        self.seen = set()
        self.labels = []
        self.functions = []
        self.makes = []
        self.gaps = {}
        self.held = {}

    def number(self):
        self.count += 1
        return self.count

    def put(self, text):
        at = self.sizes[self.path]
        self.texts[self.path].append(text)
        self.sizes[self.path] += len(text)
        return at

    def word(self, text):
        at = self.put(text)
        self.put(' ')
        loc = loc_of(self.path, at, len(text))
        if self.call:
            loc = {'spellingLoc': loc, 'expansionLoc': {'offset': self.call['at'], 'tokLen': len(self.call['name']),
                                                       'isMacroArgExpansion': True, '_file': self.path},
                   '_file': self.path}
        return self.token(at, len(text), loc, self.call)

    def token(self, at, size, loc, call):
        one = {'at': at, 'size': size, 'loc': loc, 'id': self.number(), 'call': call}
        if call:
            call['tokens'].add(one['id'])
        return one

    def body(self, call, index):
        path, at, size = self.defines[call['name']][index]
        loc = {'spellingLoc': loc_of(path, at, size), 'expansionLoc': {'offset': call['at'], 'tokLen': len(
            call['name']), '_file': self.path}, '_file': self.path}
        return self.token(at, size, loc, call)

    def node(self, kind, first, last, inner=(), **more):
        one = {'id': '0x%x' % self.number(), 'kind': kind, 'range': {'begin': first['loc'], 'end': last['loc']},
               'inner': list(inner)}
        one.update(more)
        return one

    def define(self, name):
        param, words = DEFINES[name]
        self.put('#define %s%s ' % (name, '(%s)' % param if param else ''))
        found = []
        for word in words:
            found.append((self.path, self.put(word), len(word)))
            self.put(' ')
        self.defines[name] = found
        self.put('\n')

    def opened(self, name):
        token = self.word(name)
        call = {'name': name, 'at': token['at'], 'tokens': set(), 'end': None}
        return call

    def draws(self, count):
        return next(self.draw) % count


def expression(kind, node, tokens, kids=()):
    return {'kind': kind, 'node': node, 'tokens': tokens, 'kids': list(kids)}


def reference(unit, name, token):
    kind, one = unit.held[name]
    return unit.node('ImplicitCastExpr', token, token, [unit.node('DeclRefExpr', token, token, referencedDecl={
        'id': one, 'kind': kind, 'name': name})])


def flagged(unit):
    name = ['CFLAG', 'CFLAG', 'EFLAG', 'KFLAG', 'RFLAG', 'AFLAG', '7'][unit.draws(7)]
    first = unit.word(name)
    held = unit.node('IntegerLiteral', first, first) if name == '7' else reference(unit, name, first)
    fixed = name not in ('KFLAG', 'RFLAG', 'AFLAG')
    unit.seen.add({'EFLAG': 'enum-decided', 'KFLAG': 'const-runtime', 'RFLAG': 'reference',
                   'AFLAG': 'alias'}.get(name, 'decided'))
    if unit.draws(2):
        return dict(expression('leaf', held, [first]), fixed=fixed)
    sign = unit.word('+')
    if unit.draws(2):
        last = unit.word('1')
        more = unit.node('IntegerLiteral', last, last)
    else:
        last = unit.word('x0')
        more, fixed = unit.node('ImplicitCastExpr', last, last, [unit.node('DeclRefExpr', last, last)]), False
        unit.seen.add('one-runtime')
    node = unit.node('BinaryOperator', first, last, [held, more], opcode='+')
    return dict(expression('leaf', node, [first, sign, last]), fixed=fixed)


def leaf(unit, simple=False):
    if not simple and unit.draws(4) == 0:
        return flagged(unit)
    name = unit.word('x%d' % unit.draws(2))
    held = unit.node('ImplicitCastExpr', name, name, [unit.node('DeclRefExpr', name, name)])
    if simple or unit.draws(3) == 0:
        return expression('leaf', held, [name])
    text = ['>', '==', '<'][unit.draws(3)]
    sign, value = unit.word(text), unit.word(str(unit.draws(9)))
    node = unit.node('BinaryOperator', name, value, [held, unit.node('IntegerLiteral', value, value)], opcode=text)
    return expression('leaf', node, [name, sign, value])


def parenthesized(unit, inner):
    left = unit.word('(')
    kid = inner()
    right = unit.word(')')
    return expression('paren', unit.node('ParenExpr', left, right, [kid['node']]), [left] + kid['tokens'] + [right],
                      [kid])


def form_of(unit, depth):
    forms = ['leaf', 'leaf', 'not', 'paren', 'and', 'or', 'ternary']
    if unit.call is None and unit.path == MAIN:
        forms += ['same', 'wrap', 'twice', 'limit', 'pick', 'both']
    return forms[unit.draws(len(forms))] if depth > 0 else 'leaf'


def condition(unit, depth, bare=None, form=None):
    form = form or form_of(unit, depth)
    if bare is not None and form not in bare:
        return parenthesized(unit, lambda: shaped(unit, form, depth))
    return shaped(unit, form, depth)


def shaped(unit, form, depth):
    if form == 'leaf':
        return leaf(unit)
    if form == 'not':
        bang = unit.word('!')
        kid = condition(unit, depth - 1, ('leaf', 'paren', 'same', 'wrap'))
        return expression('not', unit.node('UnaryOperator', bang, kid['tokens'][-1], [kid['node']], opcode='!'),
                          [bang] + kid['tokens'], [kid])
    if form == 'paren':
        return parenthesized(unit, lambda: condition(unit, depth - 1))
    if form in ('and', 'or'):
        return joined(unit, depth, '&&' if form == 'and' else '||')
    if form == 'ternary':
        return chosen(unit, depth)
    return MACROS[form](unit, depth)


def joined(unit, depth, sign):
    unit.seen.add('logical')
    first = condition(unit, depth - 1, LEFT_BARE + (('and', 'both') if sign == '&&' else ('or',)))
    token = unit.word(sign)
    second = condition(unit, depth - 1, LEFT_BARE)
    node = unit.node('BinaryOperator', first['tokens'][0], second['tokens'][-1], [first['node'], second['node']],
                     opcode=sign)
    return expression('logic', node, first['tokens'] + [token] + second['tokens'], [first, second])


def chosen(unit, depth):
    unit.seen.add('ternary')
    test = condition(unit, depth - 1, ('leaf', 'not', 'paren', 'and', 'or', 'same', 'wrap', 'twice', 'limit', 'both'))
    asked = unit.word('?')
    yes = condition(unit, depth - 1, ('leaf', 'paren', 'same', 'wrap'))
    told = unit.word(':')
    no = condition(unit, depth - 1)
    node = unit.node('ConditionalOperator', test['tokens'][0], no['tokens'][-1], [test['node'], yes['node'],
                                                                                 no['node']])
    return expression('ternary', node, test['tokens'] + [asked] + yes['tokens'] + [told] + no['tokens'],
                      [test, yes, no])


def argument(unit, call, inner):
    unit.word('(')
    unit.call = call
    try:
        kid = inner()
    finally:
        unit.call = None
    call['end'] = unit.word(')')['at'] + 1
    return kid


def same(unit, depth):
    call = unit.opened('SAME')
    return argument(unit, call, lambda: condition(unit, depth - 1, ('leaf', 'paren', 'not')))


def wrap(unit, depth):
    call = unit.opened('WRAP')
    kid = argument(unit, call, lambda: condition(unit, depth - 1))
    left, right = unit.body(call, 0), unit.body(call, 2)
    return expression('paren', unit.node('ParenExpr', left, right, [kid['node']]), [left] + kid['tokens'] + [right],
                      [kid])


def twice(unit, depth):
    call = unit.opened('TWICE')
    kid = argument(unit, call, lambda: leaf(unit, True))
    words = [unit.body(call, index) for index in (0, 1, 3, 4, 5, 6)]
    sign, value = unit.word('=='), unit.word(str(unit.draws(9)))
    inner = unit.node('ParenExpr', words[1], words[2], [kid['node']])
    times = unit.node('BinaryOperator', words[1], words[4], [inner, unit.node('IntegerLiteral', words[4], words[4])],
                      opcode='*')
    outer = unit.node('ParenExpr', words[0], words[5], [times])
    node = unit.node('BinaryOperator', words[0], value, [outer, unit.node('IntegerLiteral', value, value)],
                     opcode='==')
    return expression('other', node, words[:2] + kid['tokens'] + words[2:] + [sign, value])


def limit(unit, depth):
    if unit.draws(2):
        kid, sign = leaf(unit, True), unit.word('<')
        call = unit.opened('LIMIT')
        ten = unit.body(call, 0)
        node = unit.node('BinaryOperator', kid['tokens'][0], ten, [kid['node'], unit.node('IntegerLiteral', ten, ten)],
                         opcode='<')
        return expression('other', node, kid['tokens'] + [sign, ten])
    call = unit.opened('LIMIT')
    ten = unit.body(call, 0)
    sign, kid = unit.word('>'), leaf(unit, True)
    node = unit.node('BinaryOperator', ten, kid['tokens'][-1], [unit.node('IntegerLiteral', ten, ten), kid['node']],
                     opcode='>')
    return expression('other', node, [ten, sign] + kid['tokens'])


def picked(unit, depth):
    first, sign = leaf(unit, True), unit.word('==')
    call = unit.opened('PICK')
    second = argument(unit, call, lambda: leaf(unit, True))
    asked, zero, told, one = (unit.body(call, index) for index in (1, 2, 3, 4))
    plus, last = unit.word('+'), unit.word('1')
    test = expression('other', unit.node('BinaryOperator', first['tokens'][0], second['tokens'][-1],
                                         [first['node'], second['node']], opcode='=='),
                      first['tokens'] + [sign] + second['tokens'])
    nothing = expression('other', unit.node('IntegerLiteral', zero, zero), [zero])
    added = expression('other', unit.node('BinaryOperator', one, last, [unit.node('IntegerLiteral', one, one),
                                                                       unit.node('IntegerLiteral', last, last)],
                                          opcode='+'), [one, plus, last])
    node = unit.node('ConditionalOperator', first['tokens'][0], last, [test['node'], nothing['node'], added['node']])
    return expression('ternary', node, test['tokens'] + [asked, zero, told] + added['tokens'], [test, nothing, added])


def copied(unit, one, call):
    twin = {}

    def cloned(node):
        return dict(node, id='0x%x' % unit.number(), inner=[cloned(kid) for kid in node.get('inner', [])])
    for token in one['tokens']:
        twin[token['id']] = unit.token(token['at'], token['size'], token['loc'], call)
    return expression(one['kind'], cloned(one['node']), [twin[token['id']] for token in one['tokens']])


def both(unit, depth):
    call = unit.opened('BOTH')
    first = argument(unit, call, lambda: leaf(unit, True))
    sign = unit.body(call, 1)
    second = copied(unit, first, call)
    node = unit.node('BinaryOperator', first['tokens'][0], second['tokens'][-1], [first['node'], second['node']],
                     opcode='&&')
    return expression('logic', node, first['tokens'] + [sign] + second['tokens'], [first, second])


MACROS = {'same': same, 'wrap': wrap, 'twice': twice, 'limit': limit, 'pick': picked, 'both': both}


def statement(kind, node, last, kids=(), test=None, skip=False):
    return {'kind': kind, 'node': node, 'last': last, 'kids': list(kids), 'test': test, 'skip': skip}


def stated(unit, depth):
    forms = ['if', 'while', 'do', 'for', 'switch', 'assign', 'local', 'static', 'sizeof', 'use', 'block']
    forms += ['ifpos'] if unit.path == MAIN else []
    form = forms[unit.draws(len(forms))] if depth > 0 else ['assign', 'use'][unit.draws(2)]
    unit.seen.add(form)
    one = STATEMENTS[form](unit, depth)
    unit.put('\n')
    return one


def guarded(unit, depth, kind):
    first = unit.word(kind)
    unit.word('(')
    test = condition(unit, 2)
    unit.word(')')
    then = stated(unit, depth - 1)
    kids, last = [then], then['last']
    if kind == 'if' and unit.draws(3) == 0:
        unit.word('else')
        kids.append(stated(unit, depth - 1))
        last = kids[-1]['last']
    node = unit.node('IfStmt' if kind == 'if' else 'WhileStmt', first, last, [test['node']] + [kid['node']
                                                                                              for kid in kids])
    return statement(kind, node, last, [test] + kids, test)


def done(unit, depth):
    first = unit.word('do')
    body = stated(unit, depth - 1)
    unit.word('while')
    unit.word('(')
    test = condition(unit, 2)
    last = unit.word(')')
    unit.word(';')
    return statement('do', unit.node('DoStmt', first, last, [body['node'], test['node']]), last, [body, test], test)


def looped(unit, depth):
    first = unit.word('for')
    unit.word('(')
    unit.word(';')
    test = condition(unit, 2) if unit.draws(4) else None
    unit.word(';')
    unit.word(')')
    unit.seen.add('for' if test else 'for-empty')
    body = stated(unit, depth - 1)
    inner = [{}, {}, test['node'] if test else {}, {}, body['node']]
    return statement('for', unit.node('ForStmt', first, body['last'], inner), body['last'],
                     [body] + ([test] if test else []), test)


def constant(unit):
    form = unit.draws(3)
    if form == 0:
        value = unit.word(str(unit.draws(9)))
        return unit.node('IntegerLiteral', value, value), value
    if form == 1:
        unit.seen.add('case-colon')
        words = [unit.word(text) for text in ('1', '?', str(unit.draws(9)), ':', '0')]
        literals = [unit.node('IntegerLiteral', words[index], words[index]) for index in (0, 2, 4)]
        return unit.node('ConditionalOperator', words[0], words[4], literals), words[4]
    words = [unit.word(text) for text in ('1', '&&', str(unit.draws(9)))]
    literals = [unit.node('IntegerLiteral', words[index], words[index]) for index in (0, 2)]
    return unit.node('BinaryOperator', words[0], words[2], literals, opcode='&&'), words[2]


def switched(unit, depth):
    first = unit.word('switch')
    unit.word('(')
    value = leaf(unit, True)
    unit.word(')')
    unit.word('{')
    labels = []
    for _ in range(1 + unit.draws(3)):
        if unit.draws(3):
            shown = unit.word('case')
            held, end = constant(unit)
            colon = unit.word(':')
            unit.seen.add('case')
            unit.labels.append((unit.path, end['at'] + end['size'], shown['at'], colon['at']))
            inner = [unit.node('ConstantExpr', shown, end, [held])]
        else:
            shown = unit.word('default')
            colon = unit.word(':')
            unit.seen.add('default')
            unit.labels.append((unit.path, shown['at'] + len('default'), shown['at'], colon['at']))
            inner = []
        kid = stated(unit, 0)
        labels.append((unit.node('CaseStmt' if inner else 'DefaultStmt', shown, kid['last'], inner + [kid['node']]),
                       kid))
    last = unit.word('}')
    block = unit.node('CompoundStmt', first, last, [node for node, _ in labels])
    return statement('switch', unit.node('SwitchStmt', first, last, [value['node'], block]), last,
                     [kid for _, kid in labels])


def assigned(unit, depth):
    name = unit.word('x0')
    unit.word('=')
    value = condition(unit, 2)
    last = unit.word(';')
    node = unit.node('BinaryOperator', name, last, [unit.node('DeclRefExpr', name, name), value['node']], opcode='=')
    return statement('assign', node, last, [value])


def declared(unit, depth, static):
    first = unit.word('static' if static else 'int')
    unit.word('int') if static else None
    name = unit.word('v%d' % unit.draws(9))
    unit.word('=')
    value = condition(unit, 2)
    if not static and unit.draws(3) == 0:
        value = expression('cast', unit.node('ImplicitCastExpr', value['tokens'][0], value['tokens'][-1],
                                             [value['node']]), value['tokens'], [value])
    last = unit.word(';')
    more = {'storageClass': 'static'} if static else {}
    variable = unit.node('VarDecl', first, last, [value['node']], loc=name['loc'], **more)
    return statement('local', unit.node('DeclStmt', first, last, [variable]), last, [value], skip=static)


def measured_size(unit, depth):
    name = unit.word('x1')
    unit.word('=')
    size = unit.word('sizeof')
    value = parenthesized(unit, lambda: condition(unit, 2))
    last = unit.word(';')
    held = unit.node('UnaryExprOrTypeTraitExpr', size, value['tokens'][-1], [value['node']])
    node = unit.node('BinaryOperator', name, last, [unit.node('DeclRefExpr', name, name), held], opcode='=')
    return statement('sizeof', node, last)


def used(unit, depth):
    name = unit.word('use')
    unit.word('(')
    value = condition(unit, 2)
    unit.word(')')
    last = unit.word(';')
    callee = unit.node('ImplicitCastExpr', name, name, [unit.node('DeclRefExpr', name, name)])
    return statement('use', unit.node('CallExpr', name, last, [callee, value['node']]), last, [value])


def blocked(unit, depth):
    first = unit.word('{')
    kids = [stated(unit, depth - 1) for _ in range(1 + unit.draws(2))]
    last = unit.word('}')
    return statement('block', unit.node('CompoundStmt', first, last, [kid['node'] for kid in kids]), last, kids)


def positive(unit, depth):
    call = unit.opened('IFPOS')
    kid = argument(unit, call, lambda: leaf(unit, True))
    words = [unit.body(call, index) for index in (0, 1, 2, 4, 5, 6, 7)]
    then = stated(unit, depth - 1)
    paren = unit.node('ParenExpr', words[2], words[3], [kid['node']])
    test = expression('other', unit.node('BinaryOperator', words[2], words[5], [paren, unit.node(
        'IntegerLiteral', words[5], words[5])], opcode='>'), words[2:3] + kid['tokens'] + words[3:6])
    node = unit.node('IfStmt', words[0], then['last'], [test['node'], then['node']])
    return statement('ifpos', node, then['last'], [test, then], test)


STATEMENTS = {'if': lambda unit, depth: guarded(unit, depth, 'if'),
              'while': lambda unit, depth: guarded(unit, depth, 'while'), 'do': done, 'for': looped,
              'switch': switched, 'assign': assigned, 'local': lambda unit, depth: declared(unit, depth, False),
              'static': lambda unit, depth: declared(unit, depth, True), 'sizeof': measured_size, 'use': used,
              'block': blocked, 'ifpos': positive}


def plain_function(unit):
    first = unit.word('static')
    unit.word('int')
    name = unit.word('f%d' % unit.number())
    unit.word('(')
    params = []
    for text in ('x0', 'x1'):
        unit.word('int')
        params.append(unit.word(text))
        unit.word(',' if text == 'x0' else ')')
    opened = unit.word('{')
    unit.put('\n')
    kids = [stated(unit, 2) for _ in range(1 + unit.draws(4))]
    last = unit.word('}')
    unit.put('\n')
    unit.functions.append((unit.path, opened['at'], name['at'], kids))
    unit.seen.add('header' if unit.path == HEAD else 'function')
    body = unit.node('CompoundStmt', opened, last, [kid['node'] for kid in kids])
    return unit.node('FunctionDecl', first, last, [unit.node('ParmVarDecl', one, one) for one in params] + [body],
                     loc=name['loc'])


def written_function(unit, name):
    call = unit.opened(name)
    named = argument(unit, call, lambda: unit.word('m%d' % unit.number()))
    unit.put('\n')
    words = [unit.body(call, index) if index != 2 else named for index in range(len(DEFINES[name][1]))]
    test = unit.node('BinaryOperator', words[9], words[11], [unit.node('DeclRefExpr', words[9], words[9]),
                                                            unit.node('IntegerLiteral', words[11], words[11])],
                     opcode='>')
    chosen_node = unit.node('ConditionalOperator', words[9], words[15], [test] + [
        unit.node('IntegerLiteral', words[index], words[index]) for index in (13, 15)])
    body = unit.node('CompoundStmt', words[BRACE], words[17], [unit.node('ReturnStmt', words[8], words[15],
                                                                         [chosen_node])])
    if name == 'MAKE':
        unit.makes.append(call['at'])
        unit.seen.add('macro-written')
    else:
        unit.gaps.setdefault(MAIN, {})[call['at']] = 'function'
        unit.seen.add('macro-other')
    return unit.node('FunctionDecl', words[0], words[17], [unit.node('ParmVarDecl', words[4], words[5]), body],
                     loc=named['loc'])


def other_item(unit, kind):
    unit.seen.add(kind)
    if kind == 'outside':
        spot = [{'offset': at, 'tokLen': 1, '_file': OUTSIDE} for at in (4, 9, 12, 20, 30)]
        test = {'id': '0x%x' % unit.number(), 'kind': 'BinaryOperator', 'opcode': '>', 'inner': [],
                'range': {'begin': spot[2], 'end': spot[3]}}
        stop = {'id': '0x%x' % unit.number(), 'kind': 'IfStmt', 'range': {'begin': spot[2], 'end': spot[3]},
                'inner': [test, {'id': '0x%x' % unit.number(), 'kind': 'NullStmt', 'range': {'begin': spot[3],
                                                                                            'end': spot[3]}}]}
        body = {'id': '0x%x' % unit.number(), 'kind': 'CompoundStmt', 'range': {'begin': spot[1], 'end': spot[4]},
                'inner': [stop]}
        return {'id': '0x%x' % unit.number(), 'kind': 'FunctionDecl', 'loc': spot[0], 'inner': [body],
                'range': {'begin': spot[0], 'end': spot[4]}}
    first = unit.word('int')
    name = unit.word('%s%d' % (kind[0], unit.number()))
    if kind == 'prototype':
        for text in ('(', 'void', ')'):
            unit.word(text)
        last = unit.word(';')
        unit.put('\n')
        return unit.node('FunctionDecl', first, last, loc=name['loc'])
    unit.word('=')
    value = condition(unit, 2, form='ternary')
    last = unit.word(';')
    unit.put('\n')
    return unit.node('VarDecl', first, last, [value['node']], loc=name['loc'])


def flags_of(unit):
    found = []
    for name, kind, more in (('CFLAG', 'VarDecl', {'constexpr': True, 'type': {'qualType': 'const int'}}),
                             ('RFLAG', 'VarDecl', {'constexpr': True, 'type': {'qualType': 'const int &'}}),
                             ('AFLAG', 'VarDecl', {'constexpr': True, 'type': {'qualType': 'const R',
                                                                               'desugaredQualType': 'int &'}}),
                             ('KFLAG', 'VarDecl', {'type': {'qualType': 'int'}}),
                             ('EFLAG', 'EnumConstantDecl', {})):
        first, value = unit.word(name), unit.word('1')
        unit.put('\n')
        one = unit.node(kind, first, value, [unit.node('IntegerLiteral', value, value)], loc=first['loc'], **more)
        unit.held[name] = (kind, one['id'])
        found.append(one if kind == 'VarDecl' else unit.node('EnumDecl', first, value, [one]))
    return found


def decides(one):
    if one['kind'] in ('leaf', 'other') or not one['kids']:
        return one.get('fixed', False)
    return all(decides(kid) for kid in one['kids'])


def unit_made(draw):
    unit = Unit(draw)
    unit.path = HEAD
    unit.define('HBODY')
    top = flags_of(unit) + [plain_function(unit) for _ in range(unit.draws(3))]
    unit.path = MAIN
    unit.put('#include "w.h"\n')
    for name in ('SAME', 'WRAP', 'TWICE', 'LIMIT', 'PICK', 'BOTH', 'IFPOS', 'MAKE'):
        unit.define(name)
    for _ in range(1 + unit.draws(4)):
        kind = ['plain', 'plain', 'plain', 'prototype', 'global', 'MAKE', 'HBODY', 'outside'][unit.draws(8)]
        top.append(plain_function(unit) if kind == 'plain' else written_function(unit, kind)
                   if kind in ('MAKE', 'HBODY') else other_item(unit, kind))
    tree = {'id': '0x0', 'kind': 'TranslationUnitDecl', 'inner': top}
    unit.draw = None
    return {'texts': {path: ''.join(parts) for path, parts in unit.texts.items()}, 'tree': tree, 'unit': unit}


def logical(one):
    while one['kind'] in ('paren', 'not', 'cast'):
        one = one['kids'][0]
    return one['kind'] == 'logic'


def visited(one, found, seen):
    if one.get('skip'):
        return
    tests = [one['test']] if one.get('test') else []
    tests += one['kids'][:1] if one['kind'] == 'ternary' else one['kids'][:2] if one['kind'] == 'logic' else []
    for test in tests:
        if logical(test):
            seen.add('stripped') if test['kind'] != 'logic' else None
        else:
            found.append(test)
    for kid in one['kids']:
        visited(kid, found, seen)


def placed(text, at):
    return text.count('\n', 0, at) + 1, at - (text.rfind('\n', 0, at) + 1) + 1


def condition_edge(test):
    first, last = test['tokens'][0], test['tokens'][-1]
    begin = first['call']['at'] if first['call'] else first['at']
    if not last['call']:
        return begin, last['at'] + last['size']
    call = last['call']
    return begin, call['end'] if call['end'] is not None else call['at'] + len(call['name'])


def unit_wanted(one):
    unit, texts = one['unit'], one['texts']
    edits, gaps, seen = {}, {path: dict(table) for path, table in unit.gaps.items()}, set(unit.seen)
    pairs, decided = {}, {}
    for path, opened, name, kids in unit.functions:
        edits.setdefault(path, {})[('function', opened)] = ('function', opened + 1, name)
        found = []
        for kid in kids:
            visited(kid, found, seen)
        for test in found:
            ids, calls = {token['id'] for token in test['tokens']}, [token['call'] for token in test['tokens']
                                                                     if token['call']]
            if decides(test):
                decided.setdefault(path, set()).add(condition_edge(test))
            elif all(call['tokens'] <= ids for call in calls):
                begin, end = condition_edge(test)
                edits[path][('condition', begin, end)] = ('condition', begin, end)
                pairs.setdefault(path, []).append((begin, end))
                seen |= {'macro-object' if call['end'] is None else 'macro-whole' for call in calls}
            else:
                at = (test['tokens'][0]['call'] or test['tokens'][-1]['call'])['at']
                gaps.setdefault(path, {})[at] = 'condition'
                seen.add('macro-partial')
    for path, at, shown, _ in unit.labels:
        edits.setdefault(path, {})[('case', at)] = ('case', at, shown)
    brace = unit.defines['MAKE'][BRACE][1]
    for number, at in enumerate(unit.makes, 1):
        edits.setdefault(MAIN, {})[('macro', at, number)] = ('macro', brace + 1, at, number)
    for path, found in pairs.items():
        seen |= {'same-begin'} if len({one[0] for one in found}) < len(found) else set()
        seen |= {'same-end'} if len({one[1] for one in found}) < len(found) else set()
    seen |= {'cxx', 'wasm'} if MAIN in edits else set()
    seen |= {'guard'} if HEAD in edits else set()
    want = {'edits': edits, 'gaps': gaps, 'decided': decided, 'pairs': pairs, 'texts': texts}
    return want, sorted(seen & set(KINDS))


class Held:
    def __init__(self, text):
        self.text = text

    def read_bytes(self):
        return self.text.encode()


class Tree:
    def __init__(self, texts):
        self.texts = texts

    def __truediv__(self, path):
        return Held(self.texts[path])

    def as_posix(self):
        return '/the/root'


def unit_compared(mods, folder):
    def compared(one, want):
        probing = mods['branches'].walked(Tree(one['texts']), MAIN, one['tree'])
        got = {path: {key: value[:3] if value[0] == 'condition' else value for key, value in table.items()}
               for path, table in probing.edits.items()}
        faults = [] if got == want['edits'] else ['the probes differ: %s' % differed(got, want['edits'])]
        faults += [] if probing.decided == want['decided'] else ['it leaves out %r, not %r' % (probing.decided,
                                                                                              want['decided'])]
        faults += [] if probing.skips == want['gaps'] else ['the gaps are %r, not %r' % (probing.skips, want['gaps'])]
        if faults:
            return faults
        for path, table in probing.edits.items():
            prefix = 'c23b_h0_' if path.endswith('.h') else 'c23b_'
            out, rows = mods['branches'].probed_text(one['texts'][path].encode(), path, table, prefix,
                                                     (0, 2 * max(1, len(table))))
            faults += ['%s: %s' % (path, fault) for fault in text_faults(one, want, path, out.decode(), rows, prefix)]
        return faults
    return compared


def differed(got, want):
    lines = []
    for path in sorted(set(got) | set(want)):
        mine, theirs = got.get(path, {}), want.get(path, {})
        lines += ['%s gives %r, not %r' % (path, mine.get(key), theirs.get(key)) for key in sorted(
            set(mine) | set(theirs), key=repr) if mine.get(key) != theirs.get(key)]
    return '; '.join(lines)


def pieces(prefix):
    spots = {'p': re.escape(prefix)}
    return re.compile(r'(?P<open>{p}\(\()|(?P<close>\), (?P<n>\d+)\))|(?P<hit> {p}hit_\((?P<h>\d+)\);)'
                      r'|(?P<count> {p}hit_\((?P<f>\d+) \+ __COUNTER__ - {p}count\);)'
                      r'|(?P<enum>_Pragma\("[^\n]*?"\) enum \{{ {p}count = __COUNTER__ \+ 1 \}}; )'.format(**spots))


def scanned(body, prefix):
    found = {'pairs': [], 'hits': [], 'counts': [], 'enums': [], 'faults': []}
    plain, last, source, stack = [], 0, 0, []
    for match in pieces(prefix).finditer(body):
        plain.append(body[last:match.start()])
        source += match.start() - last
        last = match.end()
        if match.group('open'):
            stack.append(source)
        elif match.group('close'):
            found['pairs'].append((stack.pop(), source, int(match.group('n')))) if stack else found['faults'].append(
                'a probe closes at %d and none is open' % source)
        elif match.group('hit'):
            found['hits'].append((source, int(match.group('h'))))
        elif match.group('count'):
            found['counts'].append((source, int(match.group('f'))))
        else:
            found['enums'].append(source)
    plain.append(body[last:])
    found['faults'] += ['%d probes stay open' % len(stack)] if stack else []
    return ''.join(plain), found


def text_faults(one, want, path, out, rows, prefix):
    text, unit = one['texts'][path], one['unit']
    plain, found = scanned(out[out.index('#line 1\n') + len('#line 1\n'):], prefix)
    faults = found['faults'] + ([] if plain.startswith(text) else ['the text without its probes differs'])
    row = {number: one for number, one in enumerate(rows)}
    pairs = sorted((begin, end) for begin, end, _ in found['pairs'])
    faults += [] if pairs == sorted(want['pairs'].get(path, [])) else ['the probes hold %r, not %r' % (
        pairs, sorted(want['pairs'].get(path, [])))]
    faults += ['the row %d is %r, not the condition at %d' % (number, row.get(number), begin) for begin, _, number
               in found['pairs'] if row.get(number) != dict(zip(('kind', 'line', 'col'), ('condition',) + placed(
                   text, begin)))]
    hits = sorted((at, row.get(number)) for at, number in found['hits'])
    wanted = sorted([(opened + 1, dict(zip(('kind', 'line', 'col'), ('function',) + placed(text, name))))
                     for where, opened, name, _ in unit.functions if where == path]
                    + [(colon + 1, dict(zip(('kind', 'line', 'col'), ('case',) + placed(text, shown))))
                       for where, _, shown, colon in unit.labels if where == path], key=repr)
    faults += [] if sorted(hits, key=repr) == wanted else ['the hits are %r, not %r' % (hits, wanted)]
    if path == MAIN and unit.makes:
        faults += counted(unit, text, found, rows, len(found['pairs']) + len(found['hits']))
    return faults + preprocessed(out, path, prefix)


def counted(unit, text, found, rows, first):
    start = text.rfind('\n', 0, unit.makes[0]) + 1
    brace = unit.defines['MAKE'][BRACE][1] + 1
    if found['enums'] != [start] or found['counts'] != [(brace, first)] or len(rows) != first + len(unit.makes):
        return ['the count of MAKE is %r and %r, not [%d] and [(%d, %d)]' % (found['enums'], found['counts'], start,
                                                                             brace, first)]
    events = sorted([(at, 0) for at in found['enums']] + [(at, 1) for at in unit.makes])
    values = {}
    for number, event in enumerate(events):
        values.setdefault(event, number)
    base = values[(start, 0)] + 1
    faults = []
    for order, at in enumerate(unit.makes):
        index = first + values[(at, 1)] - base
        want = dict(zip(('kind', 'line', 'col'), ('function',) + placed(text, at)))
        faults += [] if index == first + order and rows[index] == want else [
            'the call of MAKE at %d gets the row %d, %r' % (at, index, rows[index] if index < len(rows) else None)]
    return faults


def active(lines, defined):
    defined, stack, kept = set(defined), [], []
    for line in lines:
        word = line.strip()
        live = all(stack)
        if word.startswith(('#ifdef ', '#ifndef ', '#if ')):
            name = word.split(None, 1)[1]
            truth = (name in defined) if word.startswith('#ifdef') else (name not in defined) \
                if word.startswith('#ifndef') else evaluated(name, defined)
            stack.append(live and truth)
        elif word == '#else':
            stack[-1] = all(stack[:-1]) and not stack[-1]
        elif word == '#endif':
            stack.pop()
        elif live:
            defined |= {word.split()[1].split('(')[0]} if word.startswith('#define ') else set()
            kept.append(line)
    return kept


def evaluated(text, defined):
    text = re.sub(r'defined\((\w+)\)', lambda match: str(match.group(1) in defined), text)
    return eval(text.replace('&&', ' and ').replace('||', ' or ').replace('!', ' not '), {'__builtins__': {}})


def preprocessed(out, path, prefix):
    faults, lines = [], out.split('\n')
    plans = {'c': ((), 1, 0, 1), 'c++': (('__cplusplus',), 0, 0, 1), 'wasm': (('__wasm__',), 0, 1, 0)}
    for name, (defined, include, chunk, array) in plans.items():
        kept = '\n'.join(active(lines, defined))
        got = (len(re.findall(r'#include "[^"]*/outcomes\.h"', kept)), kept.count('gnu::section("c23b")'),
               kept.count('static _Atomic unsigned char %shits[' % prefix))
        faults += [] if got == (include, chunk, array) else ['in %s the probes give %r, not %r' % (
            name, got, (include, chunk, array))]
    if path.endswith('.h'):
        doubled = '\n'.join(active(lines + lines, ()))
        faults += [] if doubled.count('static bool %s(bool c' % prefix) == 1 else ['a header read 2 times '
                                                                                  'declares its probes 2 times']
    return faults
