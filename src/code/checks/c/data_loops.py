# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""data_loops checks what the loops of C do with the rows: Data in code.md.

skipped     The test of a place at the start of a turn: an empty address, or
            the field live. It holds the rest of the turn, or a continue. An
            array of a constant size has no such places, and an index from a
            list is the repair. A turn that adds the place to a list makes
            that list.
single      A call through an address of ours, the same one in each turn, with
            an argument that changes. An address that others declare is their
            interface, so only they can repair it.
staying     The nodes of a turn after which the loop goes on. A path that ends
            with return is in no loop, and one that ends with break is not in
            the innermost loop.
new_blocks  1 fault for each call, at the innermost loop.
"""
from checks.c.data_model import data_checked
from syntax.c.expressions import (LOOPS, body_of, called, is_open, moving, names_used, settings_of, stepped, uncast,
                                  walk)
from syntax.c.memory_paths import NOTHING, TAKES, Memory

LEADING = ('DeclStmt', 'BinaryOperator', 'UnaryOperator', 'CompoundAssignOperator', 'NullStmt')
COUNTS = ('count', 'len', 'length', 'size', 'max', 'most')
STOPS = ('ReturnStmt', 'BreakStmt', 'GotoStmt')


def loops_in(node):
    return [one for one in walk(node) if one['kind'] in LOOPS]


def questions(node):
    found, left = [], [node]
    while left:
        node = uncast(left.pop())
        joins = node['kind'] == 'BinaryOperator' and node['op'] in ('&&', '||')
        if joins or node['kind'] == 'UnaryOperator' and node['op'] == '!':
            left += reversed(node['inner'][:2])
        elif node['kind'] == 'BinaryOperator' and node['op'] in ('==', '!=') \
                and uncast(node['inner'][1])['kind'] in NOTHING:
            left.append(node['inner'][0])
        else:
            found.append(node)
    return found


def is_mark(node, loop, sets):
    if node['kind'] == 'MemberExpr' and node['name'] == 'live':
        node = uncast(node['inner'][0])
    elif not node.get('type', '').endswith('*'):
        return False
    if node['kind'] == 'DeclRefExpr':
        given = [value for name, way, value, _ in sets if name == node['to'][2] and not way]
        node = uncast(given[0]) if len(given) == 1 else node
    if node['kind'] == 'UnaryOperator' and node['op'] == '&':
        node = uncast(node['inner'][0])
    return node['kind'] == 'ArraySubscriptExpr' and is_open(node['inner'][0]) \
        and bool(names_used(node['inner'][1]) & stepped(loop)) \
        and not any(one['kind'] == 'ArraySubscriptExpr' for one in walk(node['inner'][1]))


def adds(node):
    return node['kind'] == 'ArraySubscriptExpr' and uncast(node['inner'][1]).get('op') == '++'


def skipped(loop):
    body = body_of(loop)
    parts = body['inner'] if body['kind'] == 'CompoundStmt' else [body]
    after = [one for one in parts if one['kind'] not in LEADING]
    if not after or after[0]['kind'] != 'IfStmt':
        return None
    first = after[0]
    held = first['inner'][1]['inner'] if first['inner'][1]['kind'] == 'CompoundStmt' else first['inner'][1:2]
    goes_on = [one['kind'] for one in held] == ['ContinueStmt']
    whole = len(after) == 1 and len(first['inner']) == 2 and not any(one['kind'] in STOPS or adds(one)
                                                                     for one in walk(first))
    sets = list(settings_of(loop))
    asks = any(is_mark(one, loop, sets) for one in questions(first['inner'][0]))
    return first if (goes_on or whole) and asks else None


def lists_of(functions, types, variables):
    known = {(name, field['name']): field['given'] for name, one in types.items() for field in one['fields']}
    known.update({node['id']: node['given'] for one in functions for node in walk(one.node) if 'given' in node})
    known.update({node['id']: node['given'] for _, node in variables if 'given' in node})
    return known


def single(loop, known):
    turned, chosen = moving(loop), moving(loop, fields=False)
    for call in (one for one in walk(body_of(loop)) if one['kind'] == 'CallExpr' and not called(one)):
        start = uncast(call['inner'][0])
        while start['kind'] == 'UnaryOperator' and start['op'] == '*':
            start = uncast(start['inner'][0])
        key = (start.get('of'), start.get('name')) if start['kind'] == 'MemberExpr' else start.get('to', [0, 0, 0])[2]
        given = known.get(key)
        if given is not None and not names_used(call['inner'][0]) & chosen \
                and any(names_used(one) & turned for one in call['inner'][1:]) \
                and not any(one.rpartition('_')[2] in COUNTS for one in given):
            yield call, start.get('name') or start['to'][1]


def staying(loop):
    left = [(loop, True)]
    while left:
        node, own = left.pop()
        inner, own = node['inner'], own and node['kind'] != 'SwitchStmt'
        ends = [one['kind'] == 'ReturnStmt' or own and one['kind'] == 'BreakStmt' for one in inner]
        if node['kind'] == 'ReturnStmt' or node['kind'] == 'CompoundStmt' and any(ends) and not any(
                one['kind'] == 'ContinueStmt' for part in inner[:ends.index(True)] for one in walk(part)):
            continue
        yield node
        left += [(one, own and one['kind'] not in LOOPS) for one in reversed(inner)]


def new_blocks(one, memory, takers):
    seen = {id(call): (call, called(call)) for loop in loops_in(one.node) for call in staying(loop)
            if call['kind'] == 'CallExpr'}
    return [(call, call.get('name', name)) for call, name in seen.values()
            if name in TAKES or any(other in takers for other in memory.callee(name, one))]


def faults(_, functions, types, variables):
    memory, known = Memory(functions), lists_of(functions, types, variables)
    takers = memory.reaching(TAKES)
    for one in functions:
        for loop in loops_in(one.node):
            first = skipped(loop)
            if first:
                yield one, first['at'], "a loop of '%s' asks if a place is in use: walk a list of the rows in use" \
                    % one.said
            for call, name in single(loop, known):
                yield one, call['at'], "'%s' calls %s for each row: give it the first row and their count" % (one.said,
                                                                                                              name)
        for call, name in new_blocks(one, memory, takers):
            yield one, call['at'], "a loop of '%s' takes a new block with %s: take 1 block before the loop" % (one.said,
                                                                                                               name)


def main():
    return data_checked(faults)
