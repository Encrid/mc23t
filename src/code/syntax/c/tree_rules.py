# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""tree_rules takes from 1 syntax tree each place that breaks a rule which the
text alone does not show.

is_written_here
              A macro of a library can write code into ours. So the text of the
              place must stand in a file of the project.
endless       A condition that reads nothing gives the same answer in each
              turn. Only `do { } while (0)` ends at once, and has no turn.
              sizeof reads only the type of its value. A pointer that
              cannot change can show a value that does. Hardware can change a
              value that is const and volatile.
arrows        The `->` on the way from the name to the last field, also through
              a cast, a sum or a `*`. The way follows each kind of node but a
              call: its result is a new value. An index is no part of the way.
hides_pointer The type behind a name is a pointer, or an array of them. The way
              to it goes through each other name and each kind of type. Only
              the kinds of ENDS end it, and a kind with no way on is a fault. A
              pointer to a function can have a name, also if the system calls
              it in its own way.
atomic_use    An operator on an atomic value, and a read of it with no call.
              Its first value is no operator. C++ gets these types from the
              same header, since A3 allows no other one.
"""
import re

from syntax.c.called_names import below
from syntax.c.code_model import offset_of
from syntax.c.syntax_tree import HOLDERS, children, given_value, project_path
from syntax.c.tree_declarations import SECOND, Around, declared, is_fixed, variables_shown, whole_type
from syntax.c.unread_code import unread_in

LOOPS = {'WhileStmt': -2, 'DoStmt': 1, 'ForStmt': 2, 'CXXForRangeStmt': None}
READS = ('CallExpr', 'CXXMemberCallExpr', 'CXXOperatorCallExpr', 'UnresolvedLookupExpr', 'CXXDependentScopeMemberExpr',
         'AtomicExpr', 'BinaryOperator=', 'CompoundAssignOperator')
VARIES = ('VarDecl', 'ParmVarDecl', 'BindingDecl')
SIZE = 'UnaryExprOrTypeTraitExpr'
FIELDS = ('MemberExpr', 'CXXDependentScopeMemberExpr')
CALLS = ('CallExpr', 'CXXMemberCallExpr', 'CXXOperatorCallExpr', 'LambdaExpr', SIZE)
INDEXED = ('ArraySubscriptExpr', 'BinaryOperator')
POINTERS = ('PointerType', 'MemberPointerType', 'BlockPointerType')
CALLABLE = ('FunctionProtoType', 'FunctionNoProtoType')
ENDS = (*POINTERS, *CALLABLE, 'BuiltinType', 'BitIntType', 'RecordType', 'EnumType', 'InjectedClassNameType',
        'TemplateTypeParmType', 'SubstTemplateTypeParmType', 'DependentNameType', 'TemplateSpecializationType')
ATOMIC = re.compile(r'(?:const |volatile )*_Atomic\(')
CHANGES = ('=', '++', '--')
ENDLESS = 'C5 a loop with no condition that can change'
DEEP = 'V4 more than 2 levels of dereference in one expression'
HIDDEN = "V4 the type '%s' hides a pointer"
UNFOLLOWED = "V4 the check cannot follow the type '%s' to its end: %s"
OPERATOR = 'A3 an operator on an atomic value: call a function of <stdatomic.h>'


def spelled_place(place):
    return place.get('spellingLoc', place)


def is_written_here(node, root):
    place = node.get('loc') or node.get('range', {}).get('begin', {})
    return bool(project_path(spelled_place(place), root))


def reads_nothing(condition):
    waiting = [condition]
    while waiting:
        node = waiting.pop()
        named = node.get('referencedDecl', {})
        if node['kind'] + ('=' if node.get('opcode') == '=' else '') in READS or node.get('opcode') in CHANGES:
            return False
        if node['kind'] == 'ArraySubscriptExpr' or node.get('isArrow') or node.get('opcode') == '*' \
                and node['kind'] == 'UnaryOperator' or named.get('kind') in VARIES and (
                    not is_fixed(named) or 'volatile' in whole_type(named)):
            return False
        waiting += [] if node['kind'] == SIZE else children(node)
    return True


def endless(node):
    if node['kind'] not in LOOPS or LOOPS[node['kind']] is None:
        return None
    condition = node['inner'][LOOPS[node['kind']]]
    if not condition.get('kind'):
        return ENDLESS
    ends = node['kind'] == 'DoStmt' and given_value(condition) == 0
    return ENDLESS if reads_nothing(condition) and not ends else None


def levels_before(node):
    if node['kind'] in CALLS:
        return []
    parts = children(node)
    if node['kind'] in INDEXED:
        return [one for one in parts if '*' in whole_type(one)] or parts[:1]
    return parts[1:] if node['kind'] == 'ConditionalOperator' else parts


def arrows(node):
    if node['kind'] not in FIELDS or not node.get('isArrow'):
        return None
    most, waiting = 0, [(node, 0)]
    while waiting:
        one, count = waiting.pop()
        count += one['kind'] in FIELDS and bool(one.get('isArrow'))
        most = max(most, count)
        waiting += [(part, count) for part in levels_before(one)]
    return DEEP if most == 3 else None


def end_of_type(node):
    while node['kind'] not in ENDS or node['kind'] == 'TemplateSpecializationType':
        inner = [one for one in children(node) if one['kind'].endswith('Type')]
        if not inner:
            break
        node = inner[-1]
    return node


def hides_pointer(node):
    if node['kind'] not in SECOND or not children(node):
        return None
    kind = end_of_type(node)
    if kind['kind'] in ENDS and kind['kind'] not in POINTERS:
        return None
    shown = children(kind)[-1:] if kind['kind'] in POINTERS else []
    if not shown:
        return UNFOLLOWED % (node.get('name', ''), kind['kind'])
    return None if end_of_type(shown[0])['kind'] in CALLABLE else HIDDEN % node.get('name', '')


def atomic_use(node):
    kind, parts = node['kind'], children(node)
    if node.get('castKind') == 'AtomicToNonAtomic':
        return OPERATOR
    changes = kind == 'CompoundAssignOperator' or kind in ('BinaryOperator', 'UnaryOperator') and node.get(
        'opcode') in CHANGES
    return OPERATOR if changes and ATOMIC.match(whole_type(parts[0])) else None


ANYWHERE, INSIDE = (hides_pointer,), (endless, arrows, hides_pointer, atomic_use)
TYPES = ('RecordDecl', 'CXXRecordDecl', 'ClassTemplateSpecializationDecl', 'ClassTemplatePartialSpecializationDecl')


def broken_in(root, _, tree):
    found, shown = set(), variables_shown(root, below(children(tree), HOLDERS))
    waiting = [(one, False, False) for one in children(tree)]
    while waiting:
        node, inside, in_type = waiting.pop()
        at = node.get('loc') or node.get('range', {}).get('begin', {})
        path = project_path(at.get('expansionLoc', at), root) if is_written_here(node, root) else None
        if path:
            said = [rule(node) for rule in (INSIDE if inside else ANYWHERE)]
            said += declared(node, Around(path, inside, in_type, shown))
            found |= {(path, offset_of(node), what) for what in said if what}
        in_type = node['kind'] in TYPES or in_type and node['kind'] != 'CompoundStmt'
        inside = inside or node['kind'] == 'CompoundStmt'
        waiting += [(one, inside, in_type) for one in children(node)]
    return sorted(found.union(unread_in(root, tree)))
