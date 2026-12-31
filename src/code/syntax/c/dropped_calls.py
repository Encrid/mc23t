# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""dropped_calls finds the calls of 1 syntax tree whose result nothing uses, in C
and in C++.

ATOMIC      clang shows a function of stdatomic.h as a kind of its own.
BODIES      A statement in one of these has no user for its value.
FOR         The parts of a for loop that are statements.
JOINED      A macro made the name of the call with ##.
DEPENDENT   A template has no type here. Each copy of it has one.
dropped     The calls whose value goes nowhere, if this expression is a
            statement. A branch of ?: and the end of a comma count too.
written_at  A macro can give only the function, and its use has the call.
hidden      A cast to void of a macro of others drops the value. Then only a
            call that our code writes is a fault.
used_at     A macro of others can make the call, for example putc.
within      A cast to void that our code writes drops each of these calls.
statements  The last line of a statement expression is its value.
"""
from syntax.c.syntax_tree import children, project_path

ATOMIC = 'AtomicExpr'
CALLS = ('CallExpr', 'CXXMemberCallExpr', 'UserDefinedLiteral', ATOMIC)
LAST = slice(-1, None)
BODIES = {'CompoundStmt': slice(None), 'IfStmt': slice(1, None), 'DoStmt': slice(1), 'ForStmt': slice(None),
          **dict.fromkeys(('WhileStmt', 'SwitchStmt', 'CaseStmt', 'DefaultStmt', 'LabelStmt', 'AttributedStmt',
                           'CXXForRangeStmt'), LAST)}
FOR = (0, 3, 4)
DEPENDENT = '<dependent type>'
JOINED = '<scratch space>'
WRAPS = ('ParenExpr', 'ExprWithCleanups', 'ConstantExpr')
CAST, CHOICE, PAIR = 'ToVoid', 'ConditionalOperator', 'BinaryOperator'


def begin_of(node):
    return node.get('range', {}).get('begin', {})


def written_at(node, root):
    begin = begin_of(node)
    at = begin.get('spellingLoc', begin)
    if JOINED in str(at.get('_file')) or 'spellingLoc' not in node.get('range', {}).get('end', begin):
        at = begin.get('expansionLoc', begin)
    return project_path(at, root), at.get('offset', 0)


def used_at(node, root):
    at = begin_of(node).get('expansionLoc', begin_of(node))
    return project_path(at, root), at.get('offset', 0)


def gives_value(node):
    names = {node.get('type', {}).get(key) for key in ('qualType', 'desugaredQualType')}
    return node['kind'] in CALLS and not names & {'void', DEPENDENT}


def called_name(node):
    if node['kind'] == ATOMIC:
        return 'an atomic function'
    while node.get('inner') and 'referencedDecl' not in node and node['kind'] != 'MemberExpr':
        node = children(node)[0]
    return (node.get('referencedDecl', {}).get('name') or node.get('name', 'a function')).lstrip('.->')


def unused_parts(node, root):
    kind, inner = node['kind'], children(node)
    if node.get('castKind') == CAST:
        return [] if written_at(node, root)[0] else inner
    if kind == CHOICE:
        return inner[1:]
    if kind == PAIR and node.get('opcode') in (',', '&&', '||'):
        return inner[node['opcode'] != ',':]
    if kind == 'StmtExpr':
        return children(inner[0])[-1:]
    return inner if kind.endswith('CastExpr') or kind in WRAPS or node.get('opcode') == '__extension__' else []


def dropped(node, root):
    left, found = [(node, False)], []
    while left:
        one, hidden = left.pop()
        if gives_value(one):
            found.append((one, hidden))
        else:
            hidden = hidden or one.get('castKind') == CAST
            left += [(part, hidden) for part in reversed(unused_parts(one, root))]
    return found


def within(node):
    left, found = [node], []
    while left:
        one = left.pop()
        if gives_value(one):
            found.append(one)
        else:
            left += reversed(children(one))
    return found


def statements(node, last_is_value):
    if node['kind'] not in BODIES:
        return []
    inner = [node['inner'][at] for at in FOR] if node['kind'] == 'ForStmt' else node.get('inner', [])
    found = [one for one in inner[BODIES[node['kind']]] if isinstance(one, dict) and one.get('kind')]
    return found[:-1] if last_is_value and node['kind'] == 'CompoundStmt' else found


def drops_of(node, root, value):
    found = []
    ours = written_at(node, root)[0]
    for one in statements(node, value):
        for call, hidden in dropped(one, root):
            place = written_at if written_at(call, root)[0] or hidden or not ours else used_at
            path, at = place(call, root)
            if path:
                found.append((path, at, "the result of '%s' is dropped" % called_name(call)))
    if node.get('castKind') == CAST and written_at(node, root)[0]:
        path, at = written_at(node, root)
        found += [(path, at, "a cast to void drops the result of '%s'" % called_name(call)) for call in within(node)]
    return found


def dropped_in(root, _, tree):
    left, found = [(node, False) for node in children(tree)], set()
    while left:
        node, value = left.pop()
        found.update(drops_of(node, root, value))
        left += [(one, node['kind'] == 'StmtExpr') for one in children(node)]
    return sorted(found)
