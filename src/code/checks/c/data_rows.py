# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""data_rows checks the tables of C and their rows, as code.md says.

rows        A row is a type of ours in an array whose length only the program
            knows, and a loop or a call chooses the place. A type that is only
            read through const is a constant table.
owning      The types with a block of their own, also in a structure they hold.
chained     A field that leads to the next value of its own type in a loop.
            The loop can also take the first one off a list.
led_to      The fields that hold a list of addresses, or 1 part of a chain. The
            type behind them is a row too, only its table is missing.
faults      A field with the address of a row is no fault if it is freed, since
            it is the owner. With an index on it or a count beside it, it is
            a range.
"""
import re
from pathlib import Path

from building.build_setup import ready
from building.c.syntax_tree_steps import each
from core.arguments import arguments
from core.file_classes import CODE, none_of, taken
from core.report import report
from syntax.c.code_model import join_models, line_in, model_of, record_of
from syntax.c.expressions import LOOPS, field_of, is_number, is_open, place, settings_of, uncast, walk
from syntax.c.memory_paths import Memory, stays

READS = ((CODE,), ('c',))
ROW_BYTES = 64
COUNTS = re.compile(r'(?:.*_)?(?:count|len|length|size|room|most|max)')
ADDRESS = re.compile(r'(\w+)\*')
LIST = re.compile(r'(\w+)\*(?:\*|\[\d*\])+')


def indexings(node):
    for one in walk(node):
        if one['kind'] == 'ArraySubscriptExpr' or one['kind'] == 'BinaryOperator' and one['op'] in ('+', '-') \
                and one.get('type', '').endswith('*'):
            yield one['inner'][0], one['inner'][1]
        elif one['kind'] == 'UnaryOperator' and one['op'] in ('++', '--') and one.get('type', '').endswith('*'):
            yield one['inner'][0], None


def written_types(functions, types):
    held = [field['type'] for one in types.values() for field in one['fields'] if not field['const']]
    named = {node['type'][:-1] for one in functions for node in walk(one.node)
             if node['kind'] in ('VarDecl', 'ParmVarDecl') and not node['const']}
    return named | {re.sub(r'\*$|\[\d*\]$', '', kind) for kind in held}


def counted(functions):
    for loop in (node for one in functions for node in walk(one.node) if node['kind'] in LOOPS):
        ends = [one for part in loop['inner'][:-1] for one in walk(part) if one['kind'] == 'BinaryOperator'
                and one['op'] in ('<', '<=', '!=', '>', '>=') and not any(map(is_number, one['inner']))]
        names = {place(end['inner'][0])[0][2] for end in ends if place(end['inner'][0])[0]}
        for start, at in indexings(loop):
            chosen = at and place(at)
            if chosen and chosen[0] and chosen[0][2] in names and not chosen[1]:
                yield start


def rows(functions, types):
    found = {record_of(start.get('type', '')[:-1], types) for start in counted(functions)}
    for one in functions:
        for start, at in indexings(one.node):
            kind = start.get('type', '')
            if is_open(start) and (at is None or not is_number(at)) and kind.endswith('*'):
                found.add(record_of(kind[:-1], types))
    return (found - {None}) & written_types(functions, types)


def chained(functions):
    found = set()
    for loop in (node for one in functions for node in walk(one.node) if node['kind'] in LOOPS):
        sets = [(name, way, uncast(value)) for name, way, value, _ in settings_of(loop)]
        after = {name: field_of(value) for name, way, value in sets if name and not way}
        taken_from = {field[1] for field in after.values() if field}
        for name, way, value in sets:
            field = field_of(value) or after.get(value['to'][2] if value['kind'] == 'DeclRefExpr' else None)
            if field and (name and not way or way and way[-1] in taken_from):
                found.add(field)
    return found


def owning(types, freed):
    found = {name for name, _ in freed}
    grown = True
    while grown:
        more = {name for name, one in types.items() if name not in found
                and any(record_of(field['type'], types) in found for field in one['fields'])}
        found, grown = found | more, bool(more)
    return found


def ranges(functions):
    return {field_of(start) for one in functions for start, _ in indexings(one.node)} - {None}


def has_count(fields, at):
    return any(COUNTS.fullmatch(one['name']) and '*' not in one['type'] for one in fields[at + 1:at + 2])


def led_to(functions, types, held):
    chain, found = chained(functions), {}
    for name in held:
        for field in types[name]['fields']:
            many, address = LIST.fullmatch(field['type']), ADDRESS.fullmatch(field['type'])
            if many and many.group(1) in types:
                found[name, field['name']] = many.group(1)
            elif address and address.group(1) == name and (name, field['name']) in chain:
                found[name, field['name']] = name
    return found


def type_faults(name, one, owned):
    size, flags = one['size'] or 0, [field for field in one['fields'] if field['type'] == 'bool']
    if size > ROW_BYTES:
        yield one, one['at'], 'a row of %s has %d bytes, and %d is the most' % (name, size, ROW_BYTES)
    if len(flags) > 1:
        yield one, flags[1]['at'], 'a row of %s has %d flags, and 1 is the most: %s' % (
            name, len(flags), ', '.join(field['name'] for field in flags))
    for field in one['fields']:
        if (name, field['name']) in owned:
            yield one, field['at'], '%s.%s is memory that 1 row owns: keep a range of 1 store' % (name, field['name'])


def faults(functions, types, variables):
    memory, listed, ranged = Memory(functions), rows(functions, types), ranges(functions)
    freed, held = memory.freed(), stays(memory, types, variables, listed)
    leads = led_to(functions, types, held)
    listed |= set(leads.values())
    chains = {kind for (name, _), kind in leads.items() if name == kind}
    owners = owning(types, freed) - listed
    owned = freed | {(name, field['name']) for name in listed for field in types[name]['fields']
                     if record_of(field['type'], types) in owners}
    for name in sorted(listed):
        yield from type_faults(name, types[name], owned)
    for name in sorted(held | listed):
        fields = types[name]['fields']
        for at, field in enumerate(fields):
            key, address = (name, field['name']), ADDRESS.fullmatch(field['type'])
            if key in leads:
                yield types[name], field['at'], '%s.%s leads to addresses of %s: keep them in 1 table' % (
                    *key, leads[key])
            elif address and address.group(1) in listed and key not in freed | ranged \
                    and (address.group(1) in chains or not has_count(fields, at)):
                yield types[name], field['at'], '%s.%s keeps the address of a row: keep its number' % key


def main():
    args = arguments()
    if not taken(args.root, *READS):
        return report([], 0, absent=none_of(READS[1]))
    config, values = ready(args)
    root = Path(values['root'])
    model = join_models(part for part, _ in each(config, values, model_of, mark='model'))
    found = {'%s:%d: %s' % (one['path'], line_in(root, one['path'], at), text) for one, at, text in faults(*model)}
    return report(sorted(found), len({one.path for one in model[0]}))
