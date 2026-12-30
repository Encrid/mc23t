# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""data_memory checks who owns each block of C, by the page code.md.

TEXTS     The ends of a block that are faults: block_owners. A block that
          nobody keeps is a leak, and `test --leaks` finds it.
by_row    A table whose new size is its count and a number, with no factor. A
          count is a field, or a variable that the function counts with.
rows_said    The rows of the header that say SAID. A function that calls for
          memory needs such a row, and no other function has one.
"""
from pathlib import Path

from building.build_setup import ready
from building.c.syntax_tree_steps import each
from core.arguments import arguments
from core.file_classes import CODE, none_of, taken
from core.headers import header_of, named_rows
from core.report import report
from syntax.c.block_owners import BRIEF, GROWN, LATE, Owners
from syntax.c.code_model import join_models, line_in, model_of
from syntax.c.expressions import uncast, names_used, place, stepped, walk
from syntax.c.memory_paths import GROWS, TAKES, Memory

READS = ((CODE,), ('c',))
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


def faults(functions):
    memory = Memory(functions)
    for one, call, ends in Owners(memory).ends():
        for end, other, at in ends:
            if end in TEXTS:
                yield other, at, TEXTS[end] % other.name
        if any(end == GROWN for end, _, _ in ends) and by_row(memory, one, call):
            yield one, call['at'], "'%s' grows a table by a number of rows: give it 1.5 times its size" % one.name


def unsaid(root, functions):
    takers = {(one.path, one.name) for one, (name, _) in ((one, call) for one in functions
              for call in Memory([one]).calls[one]) if name in TAKES + GROWS}
    for path in sorted({one.path for one in functions}):
        rows = rows_said(root, path)
        for one in (one for one in functions if one.path == path):
            if ((path, one.name) in takers) != (one.name in rows):
                yield one, one.node['at'], "'%s' takes %s memory, and the header %s" % (
                    one.name, *(('new', 'does not say "%s"' % SAID) if (path, one.name) in takers
                                else ('no', 'says "%s"' % SAID)))


def main():
    args = arguments()
    if not taken(args.root, *READS):
        return report([], 0, absent=none_of(READS[1]))
    config, values = ready(args)
    root = Path(values['root'])
    functions = join_models(part for part, _ in each(config, values, model_of, mark='model'))[0]
    found = {'%s:%d: %s' % (one.path, line_in(root, one.path, at), text)
             for rows in (faults(functions), unsaid(root, functions)) for one, at, text in rows}
    return report(sorted(found), len({one.path for one in functions}))
