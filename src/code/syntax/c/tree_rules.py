# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""tree_rules takes from 1 syntax tree each place that breaks a rule which the
text alone does not show.

is_written_here
              A macro of a library can write code into ours. So the text of the
              place must stand in a file of the project.
state         A variable of a function that has its value in the next call too.
              `style` and `cxx_style` read the ones outside of a function.
is_fixed      The variable itself is constant. A `const` before a `*` is about
              what the pointer shows. A reference shows 1 object for ever.
names_a_call  G4 allows a static thread_local pointer or count, and no array of
              them.
endless       A condition that reads nothing gives the same answer in each
              turn. Only `do { } while (0)` ends at once, and has no turn.
              sizeof reads only the type of its value. A pointer that
              cannot change can show a value that does.
arrows        The `->` on the way from the name to the last field.
hides_pointer The type behind a name is a pointer, or an array of them. A
              pointer to a function can have a name, also if the system calls
              it in its own way.
atomic_use    An operator on an atomic value, and a read of it with no call.
              Its first value is no operator. C++ gets these types from the
              same header, since A3 allows no other one.
"""
import re

from syntax.c.code_model import offset_of
from syntax.c.syntax_tree import children, given_value, project_path
from syntax.c.unread_code import unread_in

ARRAY, HELD = re.compile(r'(?:\s*\[[^\]]*\])+$'), re.compile(r'<[^<>]*>')
INNER = re.compile(r'\((?:\w+::)*\*([^()*]*)\)')
CONST = re.compile(r'\bconst\b')
COUNT = re.compile(r'(?:std::)?(?:u?int(?:8|16|32|64)_t|size_t)')
LOOPS = {'WhileStmt': -2, 'DoStmt': 1, 'ForStmt': 2, 'CXXForRangeStmt': None}
READS = ('CallExpr', 'CXXMemberCallExpr', 'CXXOperatorCallExpr', 'UnresolvedLookupExpr', 'CXXDependentScopeMemberExpr',
         'AtomicExpr', 'BinaryOperator=', 'CompoundAssignOperator')
VARIES = ('VarDecl', 'ParmVarDecl', 'BindingDecl')
SIZE = 'UnaryExprOrTypeTraitExpr'
AROUND = ('ParenExpr', 'ImplicitCastExpr', 'ArraySubscriptExpr', 'MemberExpr')
NAMED = ('ElaboratedType', 'ParenType', 'ConstantArrayType', 'IncompleteArrayType', 'QualType', 'AttributedType')
CALLABLE = ('FunctionProtoType', 'FunctionNoProtoType')
ATOMIC = re.compile(r'(?:const |volatile )*_Atomic\(')
CHANGES = ('=', '++', '--')
STATE = "G4 '%s' is static and can change: the caller gives the object that keeps a value between 2 calls"
ENDLESS = 'C5 a loop with no condition that can change'
DEEP = 'V4 more than 2 levels of dereference in one expression'
HIDDEN = "V4 the type '%s' hides a pointer"
OPERATOR = 'A3 an operator on an atomic value: call a function of <stdatomic.h>'


def spelled_place(place):
    return place.get('spellingLoc', place)


def is_written_here(node, root):
    place = node.get('loc') or node.get('range', {}).get('begin', {})
    return bool(project_path(spelled_place(place), root))


def whole_type(node):
    kind = node.get('type', {})
    return kind.get('desugaredQualType', kind.get('qualType', ''))


def bare_type(node):
    text = whole_type(node)
    while HELD.search(text):
        text = HELD.sub('', text)
    return ARRAY.sub('', text)


def is_fixed(node):
    text = bare_type(node)
    inner = INNER.search(text)
    if node.get('constexpr') or text.endswith('&'):
        return True
    return bool(CONST.search(inner[1] if inner else text.rpartition('*')[2]))


def names_a_call(node):
    if 'tls' not in node or node.get('storageClass') != 'static':
        return False
    text = bare_type(node)
    if ARRAY.search(whole_type(node)) or '[' in (INNER.search(text) or '  ')[1]:
        return False
    return '*' in text or bool(COUNT.fullmatch(node['type'].get('qualType', '')))


def state(node):
    kept = node['kind'] == 'VarDecl' and (node.get('storageClass') == 'static' or 'tls' in node)
    return STATE % node.get('name', '') if kept and not is_fixed(node) and not names_a_call(node) else None


def reads_nothing(condition):
    waiting = [condition]
    while waiting:
        node = waiting.pop()
        named = node.get('referencedDecl', {})
        if node['kind'] + ('=' if node.get('opcode') == '=' else '') in READS or node.get('opcode') in CHANGES:
            return False
        if node['kind'] == 'ArraySubscriptExpr' or node.get('isArrow') or node.get('opcode') == '*' \
                and node['kind'] == 'UnaryOperator' or named.get('kind') in VARIES and not is_fixed(named):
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


def arrows(node):
    count = 0
    if node['kind'] != 'MemberExpr' or not node.get('isArrow'):
        return None
    while node['kind'] in AROUND and children(node):
        count += node.get('isArrow', False)
        node = children(node)[0]
    return DEEP if count == 3 else None


def hides_pointer(node):
    if node['kind'] not in ('TypedefDecl', 'TypeAliasDecl') or not children(node):
        return None
    kind = children(node)[0]
    while kind['kind'] in NAMED and children(kind):
        kind = children(kind)[0]
    if kind['kind'] != 'PointerType':
        return None
    shown = (children(kind) or [kind])[0]
    while shown['kind'] in ('ParenType', 'AttributedType') and children(shown):
        shown = children(shown)[0]
    return None if shown['kind'] in CALLABLE else HIDDEN % node.get('name', '')


def atomic_use(node):
    kind, parts = node['kind'], children(node)
    if node.get('castKind') == 'AtomicToNonAtomic':
        return OPERATOR
    changes = kind == 'CompoundAssignOperator' or kind in ('BinaryOperator', 'UnaryOperator') and node.get(
        'opcode') in CHANGES
    return OPERATOR if changes and ATOMIC.match(whole_type(parts[0])) else None


ANYWHERE, INSIDE = (hides_pointer,), (state, endless, arrows, hides_pointer, atomic_use)


def broken_in(root, _, tree):
    found, waiting = set(), [(one, False) for one in children(tree)]
    while waiting:
        node, inside = waiting.pop()
        for rule in INSIDE if inside else ANYWHERE:
            what = rule(node)
            if what and is_written_here(node, root):
                at = node.get('loc') or node['range']['begin']
                path = project_path(at.get('expansionLoc', at), root)
                found |= {(path, offset_of(node), what)} if path else set()
        inside = inside or node['kind'] == 'CompoundStmt'
        waiting += [(one, inside) for one in children(node)]
    return sorted(found.union(unread_in(root, tree)))
