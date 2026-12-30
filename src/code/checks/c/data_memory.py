# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""data_memory checks who owns each block of C, by the page code.md.

TEXTS     The ends of a block that are faults: block_owners. A block that
          nobody keeps is a leak, and `test --leaks` finds it.
by_row    A table whose new size is its count and a number, with no factor. A
          count is a field, or a variable that the function counts with.
outside   The language C++ gives each function of a project an allocator.
rows_said    The rows of the header that say SAID. A function that calls for
          memory needs such a row, and no other function has one.
"""
from checks.c.data_model import data_checked
from core.headers import header_of, named_rows
from core.languages import language_named
from syntax.c.allocators import roles
from syntax.c.block_owners import BRIEF, GROWN, LATE, Owners
from syntax.c.expressions import uncast, names_used, place, stepped, walk
from syntax.c.memory_paths import GROWS, TAKES, Memory

SAID = 'It takes memory'
TEXTS = {BRIEF: "'%s' takes a block for 1 call: its object owns the block, or the caller lends it",
         LATE: "'%s' gives a new block to an object that exists: take the block when the object is made"}


def parts_of(memory, one, call):
    names, found = names_used(call), list(walk(call))
    for _ in range(3):
        for to, way, value, _ in memory.sets[one]:
            if to in names and not way:
                found += walk(value)
                names |= names_used(value)
    return found


def by_row(memory, one, call):
    sums = [node for node in parts_of(memory, one, call) if node['kind'] == 'BinaryOperator']
    counted = stepped(one.node)

    def numbers(node):
        return [int(part.get('value', 0)) for part in map(uncast, node['inner']) if part['kind'] == 'IntegerLiteral']

    def is_count(node):
        start, way = place(node)
        return start and (way or start[2] in counted)

    return any(node['op'] == '+' and numbers(node) and any(map(is_count, node['inner'])) for node in sums) \
        and not any(node['op'] in ('*', '/', '<<', '>>') and numbers(node) for node in sums)


def rows_said(root, path):
    found = header_of(path, (root / path).read_text(encoding='utf-8').replace('\r\n', '\n'))
    lines = found[0] if found else []
    rows = list(named_rows(lines)) + [(len(lines) + 1, '')]
    return {name for (start, names), (end, _) in zip(rows, rows[1:])
            if SAID in ' '.join(' '.join(lines[start - 1:end - 1]).split()) for name in names.split(', ')}


def ends_of(memory):
    for one, call, ends in Owners(memory).ends():
        for end, other, at in ends:
            if end in TEXTS:
                yield other, at, TEXTS[end] % other.said
        if any(end == GROWN for end, _, _ in ends) and by_row(memory, one, call):
            yield one, call['at'], "'%s' grows a table by a number of rows: give it 1.5 times its size" % one.said


def unsaid(root, memory):
    for path in sorted({one.path for one in memory.functions}):
        rows = rows_said(root, path)
        for one in (one for one in memory.functions if one.path == path):
            takes = any(name in TAKES + GROWS for name, _ in memory.calls[one])
            if takes != bool({one.said, one.said.rpartition('::')[2]} & rows):
                yield one, one.node['at'], "'%s' takes %s memory, and the header %s" % (
                    one.said, *(('new', 'does not say "%s"' % SAID) if takes else ('no', 'says "%s"' % SAID)))


def outside(memory, types, variables):
    tables = {name for name, one in types.items() if roles(name, one['fields'])}
    held = [node for _, node in variables] + [node for one in memory.functions for node in memory.locals[one].values()]
    given = {part['to'][1] for node in held if node.get('type') in tables for part in walk(node)
             if part['kind'] == 'DeclRefExpr'}
    for one in (one for one in memory.functions if language_named(one.path) == 'cxx' and one.name not in given):
        for name, call in memory.calls[one]:
            if name in (*TAKES, *GROWS, 'free') and 'name' not in call:
                yield one, call['at'], "'%s' calls %s: only a function of an allocator does" % (one.said, name)


def faults(root, functions, types, variables):
    memory = Memory(functions)
    yield from ends_of(memory)
    yield from unsaid(root, memory)
    yield from outside(memory, types, variables)


def main():
    return data_checked(faults)
