# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""tree_declarations takes from 1 syntax tree each variable that breaks a rule,
and each second name of a type. A declaration has more forms than a pattern
can read, so no check of the text decides them.

Around        Where a node stands: its file, if a function or a type has it,
              and the variables that a header declares.
can_stay      A variable that has its value in the next call too.
must_change   G4 refuses a value that stays and can change. It becomes constant
              or an object of the caller, and its name follows from that. So
              V1 says nothing about the name that it has now.
stay_faults   G4: what such a variable needs.
is_fixed      The variable itself is constant. A `const` before a `*` is about
              what the pointer shows. A reference shows 1 object for ever.
names_a_call  G4 allows a static thread_local pointer or count, and no array of
              them.
shown_blocks  The literal in the value of such a variable stays for the whole
              program. If its type is not constant, each function can change
              it.
is_of_system  A variable with a name for the linker belongs to the system, and
              its form too.
name_faults   V1 and G5. A name that no header declares is for 1 file.
second_name   A type with a base or with a mark of a library can hold such
              names, and the rules of C++ read them there.
variables_shown
              A source can give the value of a variable that a header declares.
"""
import re
import typing

from core.languages import HEADERS, language_named
from syntax.c.c_source import SNAKE, UPPER
from syntax.c.syntax_tree import children, project_path

ARRAY, HELD = re.compile(r'(?:\s*\[[^\]]*\])+$'), re.compile(r'<[^<>]*>')
INNER = re.compile(r'\((?:\w+::)*\*([^()*]*)\)')
CONST = re.compile(r'\bconst\b')
COUNT = re.compile(r'(?:std::)?(?:u?int(?:8|16|32|64)_t|size_t)')
SECOND = ('TypedefDecl', 'TypeAliasDecl')
STATE = "G4 '%s' is static and can change: the caller gives the object that keeps a value between 2 calls"
GLOBAL = "G4 '%s' is a global variable that is not constant"
BLOCK = "G4 '%s' shows a block that each function can change: write const before the type of the block"
RUNS = "G4 '%s' stays, and has no constexpr and no constinit"
VALUE = "H1 '%s' is defined in a header and is not constexpr"
ALONE = "G5 '%s' is used in this file alone, and is not static"
CONSTANT, OTHER = "V1 the global constant '%s' is not in UPPER_CASE", "V1 '%s' is not in snake_case"
ENDED, TYPE = "V1 the type '%s' does not end with _t", 'H1 a type is declared in a source file'


class Around(typing.NamedTuple):
    path: str
    in_function: bool
    in_type: bool
    shown: set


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


def can_stay(node, around):
    return not around.in_function or node.get('storageClass') == 'static' or 'tls' in node


def must_change(node, around):
    return can_stay(node, around) and not is_fixed(node) and not names_a_call(node)


def is_of_system(node):
    return node.get('storageClass') == 'extern' and any(one['kind'] == 'AsmLabelAttr' for one in children(node))


def shown_blocks(node):
    waiting = children(node)
    while waiting:
        one = waiting.pop()
        if one['kind'] == 'CompoundLiteralExpr' and not is_fixed(one):
            return True
        waiting += children(one)
    return False


def stay_faults(node, around):
    name = node['name']
    if must_change(node, around):
        yield (STATE if around.in_function else GLOBAL) % name
    elif language_named(around.path) == 'cxx' and not node.get('constexpr') and node.get('storageClass') != 'extern' \
            and not any(one['kind'] == 'ConstInitAttr' for one in children(node)):
        yield RUNS % name
    if not around.in_function and shown_blocks(node):
        yield BLOCK % name


def name_faults(node, around):
    name, fixed, known = node['name'], is_fixed(node), not must_change(node, around)
    if around.in_function:
        if known and not SNAKE.match(name) and not (fixed and UPPER.match(name)):
            yield OTHER % name
        return
    if known and not (UPPER if fixed else SNAKE).match(name):
        yield (CONSTANT if fixed else OTHER) % name
    if around.path.endswith(HEADERS):
        if 'init' in node and not node.get('constexpr'):
            yield VALUE % name
    elif 'storageClass' not in node and not node.get('constexpr') and node['id'] not in around.shown:
        yield ALONE % name


def second_name(node, around):
    if not node.get('name', '').endswith('_t'):
        yield ENDED % node.get('name', '')
    if not around.path.endswith(HEADERS):
        yield TYPE


def declared(node, around):
    if around.in_type or node.get('isImplicit'):
        return
    if node['kind'] in SECOND:
        yield from second_name(node, around)
    elif node['kind'] == 'VarDecl' and node.get('name') and not is_of_system(node):
        yield from name_faults(node, around)
        if can_stay(node, around):
            yield from stay_faults(node, around)


def variables_shown(root, tops):
    shown = set()
    for node in (one for one in tops if one['kind'] == 'VarDecl'):
        path = project_path(node.get('loc', {}).get('expansionLoc', node.get('loc', {})), root, None) or ''
        if path.endswith(HEADERS) or node.get('previousDecl') in shown:
            shown.add(node['id'])
    return shown
