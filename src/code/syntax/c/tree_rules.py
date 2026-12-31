# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""tree_rules takes from 1 syntax tree each place that breaks a rule which the
text alone does not show.

is_written_here
              A macro of a library can write code into ours. So the text of the
              place must stand in a file of the project.
is_kept       A variable of a function that has its value in the next call too.
              `style` and `cxx_style` read the ones outside of a function.
is_fixed      The variable itself is constant. A `const` before a `*` is about
              what the pointer shows. A reference shows 1 object for ever.
names_a_call  G4 allows a static thread_local pointer or count, and no array of
              them.
"""
import re

from syntax.c.code_model import offset_of
from syntax.c.syntax_tree import children, project_path

ARRAY, HELD = re.compile(r'(?:\s*\[[^\]]*\])+$'), re.compile(r'<[^<>]*>')
INNER = re.compile(r'\((?:\w+::)*\*([^()*]*)\)')
CONST = re.compile(r'\bconst\b')
COUNT = re.compile(r'(?:std::)?(?:u?int(?:8|16|32|64)_t|size_t)')
STATE = "G4 '%s' is static and can change: the caller gives the object that keeps a value between 2 calls"


def spelled_type(node):
    begin = node.get('loc', {})
    return begin.get('spellingLoc', begin)


def is_written_here(node, root):
    return bool(project_path(spelled_type(node), root))


def bare_type(node):
    kind = node.get('type', {})
    text = kind.get('desugaredQualType', kind.get('qualType', ''))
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
    text, kind = bare_type(node), node['type']
    if ARRAY.search(kind.get('desugaredQualType', kind['qualType'])) or '[' in (INNER.search(text) or '  ')[1]:
        return False
    return '*' in text or bool(COUNT.fullmatch(kind['qualType']))


def is_kept(node):
    return node['kind'] == 'VarDecl' and (node.get('storageClass') == 'static' or 'tls' in node)


def broken_in(root, _, tree):
    found, waiting = set(), [(one, False) for one in children(tree)]
    while waiting:
        node, inside = waiting.pop()
        if inside and is_kept(node) and is_written_here(node, root) and not is_fixed(node) and not names_a_call(node):
            path = project_path(node['loc'].get('expansionLoc', node['loc']), root)
            found |= {(path, offset_of(node), STATE % node.get('name', ''))} if path else set()
        inside = inside or node['kind'] == 'CompoundStmt'
        waiting += [(one, inside) for one in children(node)]
    return sorted(found)
