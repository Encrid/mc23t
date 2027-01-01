# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""expressions reads the nodes of a code model.

uncast    A node with no cast and no parentheses around it.
place     The variable at the start of an expression, and the way from it: the
          names of the fields, [] for an index and * for a pointer.
is_open   If the length of an array is not in its type.
values    Each value that an expression can have.
stepped   The variables that a loop counts with.
moving    The variables that change from 1 turn of a loop to the next one. The
          loop counts with it, or its condition reads what a turn sets. A
          variable that gets a value from such a variable is one too.
          With fields, an object whose field gets such a value is one too.
"""
import re

CASTS = ('ImplicitCastExpr', 'CStyleCastExpr', 'ParenExpr', 'ConstantExpr', 'ExprWithCleanups',
         'CompoundLiteralExpr')
LOOPS = ('ForStmt', 'WhileStmt', 'DoStmt')
SETS = ('BinaryOperator', 'CompoundAssignOperator')
NUMBERS = ('IntegerLiteral', 'CharacterLiteral', 'UnaryExprOrTypeTraitExpr')


def walk(node):
    waiting = [node]
    while waiting:
        one = waiting.pop()
        yield one
        waiting += reversed(one['inner'])


def uncast(node):
    while node['kind'] in CASTS and node['inner']:
        node = node['inner'][-1]
    return node


def place(node):
    way = []
    while True:
        node = uncast(node)
        if node['kind'] == 'DeclRefExpr':
            return node['to'], way[::-1]
        if node['kind'] == 'MemberExpr':
            way.append(node.get('name', ''))
        elif node['kind'] == 'ArraySubscriptExpr':
            way.append('[]')
        elif node['kind'] == 'UnaryOperator' and node['op'] == '*':
            way.append('*')
        elif not (node['kind'] == 'UnaryOperator' and node['op'] in ('&', '++', '--')
                  or node['kind'] == 'BinaryOperator' and node['op'] in ('+', '-')):
            return None, way[::-1]
        node = node['inner'][0]


def field_of(node):
    node = uncast(node)
    while node['kind'] == 'UnaryOperator' and node['op'] == '&':
        node = uncast(node['inner'][0])
    return (node['of'], node['name']) if node['kind'] == 'MemberExpr' and 'of' in node else None


def values(node):
    left, found = [node], []
    while left:
        one = uncast(left.pop())
        if one['kind'] == 'ConditionalOperator':
            left += [one['inner'][2], one['inner'][1]]
        elif one['kind'] == 'BinaryOperator' and one['op'] in ('=', ','):
            left.append(one['inner'][1])
        else:
            found.append(one)
    return found


def called(node):
    one = uncast(node['inner'][0])
    if one['kind'] == 'UnaryOperator' and one['inner']:
        one = uncast(one['inner'][0])
    return one['to'][1] if one['kind'] == 'DeclRefExpr' and one['to'][0] == 'FunctionDecl' else None


def names_used(node):
    return {one['to'][2] for one in walk(node) if one['kind'] == 'DeclRefExpr' and one['to'][0] != 'FunctionDecl'}


def settings_of(node):
    for one in walk(node):
        if one['kind'] == 'VarDecl' and one['inner'] and not one['inner'][-1]['kind'].endswith('Attr'):
            yield one['id'], [], one['inner'][-1], one
        elif one['kind'] in SETS and one['op'].endswith('=') and one['op'] not in ('==', '!=', '<=', '>='):
            start, way = place(one['inner'][0])
            yield start[2] if start else None, way, one['inner'][1], one


def stepped(loop):
    places = [place(one['inner'][0]) for one in walk(loop) if one['kind'] == 'UnaryOperator'
              and one['op'] in ('++', '--') or one['kind'] == 'CompoundAssignOperator']
    return {start[2] for start, way in places if start and not way}


def moving(loop, fields=True):
    head = {name for part in loop['inner'] if part is not body_of(loop) for name in names_used(part)}
    turned = [part for part in loop['inner'][-2:] if part['kind'] != 'DeclStmt']
    sets = [(name, way, names_used(value)) for name, way, value, _ in settings_of(loop)]
    found = stepped(loop) | {name for part in turned for name, way, _, _ in settings_of(part)
                             if name in head and not way}
    grown = True
    while grown:
        more = {name for name, way, used in sets if name and name not in found and used & found and (fields or not way)}
        found, grown = found | more, bool(more)
    return found


def body_of(loop):
    return loop['inner'][0] if loop['kind'] == 'DoStmt' else loop['inner'][-1]


def is_number(node):
    node = uncast(node)
    return node['kind'] in NUMBERS or node['kind'] == 'DeclRefExpr' and node['to'][0] == 'EnumConstantDecl'


def is_open(node):
    while node['kind'] == 'ParenExpr':
        node = node['inner'][0]
    return not (node.get('cast') == 'ArrayToPointerDecay' and re.search(r'\[\d+\]', node['inner'][0].get('type', '')))
