# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""allocators finds the calls that take memory through a table of functions.

An allocator is a structure with 2 pointers to functions. The first one gives
an address for a size. The second one takes such an address back, after the
same parameters that lead to the state of the allocator.

parts_of_call   The result of a pointer to a function, and its parameters.
roles           The functions of the C library that the fields stand for, and
                the place of the block in their arguments.
in_plain_calls  Writes a call through such a field as the call of the C
                library, so each reader of a model follows its block. The call
                keeps the name of the field.
"""
import re

from core.text_splitting import split_top
from syntax.c.expressions import uncast, walk

POINTER = re.compile(r'(.*\S)\s*\(\*(?:const)?\)\((.*)\)(?: noexcept)?')
ADDRESS = 'void *'
SIZES = ('size_t', 'unsigned long long', 'unsigned long')


def parts_of_call(text):
    found = POINTER.fullmatch(text)
    return (found.group(1), [one.strip() for one in split_top(found.group(2), ',')]) if found else ('', [])


def roles(name, fields):
    shapes = {field['name']: parts_of_call(field['whole']) for field in fields}
    counts = {one: given.count(ADDRESS) for one, (_, given) in shapes.items()}
    gives = [one for one, (result, given) in shapes.items() if result == ADDRESS and set(given) & set(SIZES)]
    ends = [one for one, (result, _) in shapes.items() if result == 'void' and counts[one]]
    found = {}
    for first in gives:
        for last in ends:
            if counts[last] == counts[first] + 1:
                found[name, first], found[name, last] = ('malloc', None), ('free', at_of(shapes[last][1]))
    return {**{(name, one): ('realloc', at_of(shapes[one][1])) for one in gives if found}, **found}


def at_of(given):
    return max(n for n, one in enumerate(given) if one == ADDRESS)


def in_plain_calls(found):
    known = {}
    for name, one in found['types'].items():
        known.update(roles(name, one['fields']))
    nodes = [node for *_, node in found['functions']] if known else []
    for call in (one for node in nodes for one in walk(node) if one['kind'] == 'CallExpr'):
        to = uncast(call['inner'][0])
        what, at = known.get((to.get('of'), to.get('name')), (None, None))
        if what:
            given = call['inner'][1:]
            block, sizes = [] if at is None else [given[at]], [one for one in given if not is_address(one)]
            call['name'] = to['name']
            call['inner'] = [dict(to, kind='DeclRefExpr', to=['FunctionDecl', what, what], inner=[]), *block,
                             *(sizes if what != 'free' else [])]
    return found


def is_address(node):
    return node.get('type', '').endswith('*')
