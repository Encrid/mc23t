# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""memory_paths follows the addresses of a project through its functions.

TAKES     The functions of the C libraries that give a new block. realpath
          gives one only if the call lends it no block.
is_new    If a value is a new block, also when a function of ours gives it.
callers   Each call of a function, with the function that holds the call.
by_pointer
          A function that no function of ours calls by its name has the calls
          through a pointer that give the same types.
inside    The object that a call gets a part of: the function returns a place
          in what its parameter names.
returned  The parameters that a function gives back. A new block stays new when
          it goes through such a function.
reaching  The functions that call one of these, also through others.
same      The variables of a function that can hold the address of 1 of them.
frees     The parameters that a function gives to free, also through others.
closers   The parameters whose object loses a block to free in the function.
freed     The fields whose block a function of ours gives to free.
stays     The types whose values live after a call: a block or a global holds
          them, or a row, or a type that stays.
"""
import collections
import functools

from syntax.c.code_model import callees, record_of
from syntax.c.expressions import called, field_of, place, settings_of, uncast, values, walk

TAKES = ('malloc', 'calloc', 'aligned_alloc', 'strdup', '_strdup', 'strndup', 'wcsdup', '_wcsdup', 'realpath')
GROWS = ('realloc', '_recalloc')
NOTHING = ('CXXNullPtrLiteralExpr', 'GNUNullExpr', 'IntegerLiteral')


def taking_name(call):
    name = called(call)
    lent = name == 'realpath' and uncast(call['inner'][2])['kind'] not in NOTHING
    return None if lent else name


def with_waiting(first, passed):
    found, waiting = set(), list(first)
    while waiting:
        key = waiting.pop()
        if key not in found:
            found.add(key)
            waiting += passed[key]
    return found


class Memory:
    def __init__(self, functions):
        self.functions, self.callee = functions, callees(functions)
        self.calls = {one: [(taking_name(call), call) for call in walk(one.node) if call['kind'] == 'CallExpr']
                      for one in functions}
        self.locals = {one: {node['id']: node for node in walk(one.node) if node['kind'] == 'VarDecl'}
                       for one in functions}
        self.sets = {one: list(settings_of(one.node)) for one in functions}
        self.params = {one: [node['id'] for node in one.node['inner'] if node['kind'] == 'ParmVarDecl']
                       for one in functions}
        self.callers, self.alike = collections.defaultdict(list), {}
        for one in functions:
            for name, call in self.calls[one]:
                for other in self.callee(name, one):
                    self.callers[other].append((one, call))
        self.by_pointer()
        self.through = {one: self.returned(one) for one in functions}
        self.givers, grown = set(), True
        while grown:
            more = {one for one in functions if one not in self.givers and self.gives(one)}
            self.givers, grown = self.givers | more, bool(more)

    def by_pointer(self):
        shapes = collections.defaultdict(list)
        for one in self.functions:
            for name, call in self.calls[one]:
                if not name:
                    shapes[tuple(part.get('type') for part in call['inner'][1:])].append((one, call))
        for one in self.functions:
            kinds = tuple(node.get('type') for node in one.node['inner'] if node['kind'] == 'ParmVarDecl')
            if not self.callers[one] and kinds:
                self.callers[one] = shapes[kinds]

    def inside(self, one, node):
        node = uncast(node)
        for other in self.callee(called(node), one) if node['kind'] == 'CallExpr' else ():
            given = [part for back in walk(other.node) if back['kind'] == 'ReturnStmt' and back['inner']
                     for part in values(back['inner'][0])]
            for start, way in map(place, given):
                if start and way and start[2] in self.params[other]:
                    yield node['inner'][1 + self.params[other].index(start[2])], way

    def returned(self, one):
        given = [uncast(part) for node in walk(one.node) if node['kind'] == 'ReturnStmt' and node['inner']
                 for part in values(node['inner'][0])]
        params = self.params[one]
        return {params.index(part['to'][2]) for part in given if part['kind'] == 'DeclRefExpr'
                and part['to'][2] in params}

    def is_new(self, one, node):
        left = [node]
        while left:
            node = uncast(left.pop())
            if node['kind'] == 'CallExpr':
                others = self.callee(called(node), one)
                if taking_name(node) in TAKES + GROWS or any(other in self.givers for other in others):
                    return True
                left += [part for other in others for at, part in enumerate(node['inner'][1:])
                         if at in self.through[other]]
        return False

    def gives(self, one):
        new = {to for to, way, value, _ in self.sets[one] if not way
               and any(self.is_new(one, part) for part in values(value))}
        given = [part for node in walk(one.node) if node['kind'] == 'ReturnStmt' and node['inner']
                 for part in values(node['inner'][0])]
        return any(self.is_new(one, part) or part['kind'] == 'DeclRefExpr' and part['to'][2] in new for part in given)

    def same(self, one, name):
        if (one, name) in self.alike:
            return self.alike[one, name]
        found, grown = {name}, True
        while grown:
            more = {to for to, way, value, _ in self.sets[one] if to and not way and to not in found
                    and any(start and start[2] in found and not steps for start, steps in map(place, values(value)))}
            found, grown = found | more, bool(more)
        self.alike[one, name] = found
        return found

    def reaching(self, names):
        found = {one for one in self.functions if any(name in names for name, _ in self.calls[one])}
        grown = True
        while grown:
            more = {one for one in self.functions if one not in found and any(
                other in found for name, _ in self.calls[one] for other in self.callee(name, one))}
            found, grown = found | more, bool(more)
        return found

    @functools.cached_property
    def frees(self):
        direct, passed = set(), collections.defaultdict(set)
        for one in self.functions:
            for at, param in enumerate(self.params[one]):
                names = self.same(one, param)
                for name, call in self.calls[one]:
                    for n, (start, way) in enumerate(map(place, call['inner'][1:])):
                        if start and start[2] in names and not way:
                            direct |= {(one, at)} if name == 'free' else set()
                            for other in self.callee(name, one):
                                passed[other, n].add((one, at))
        return with_waiting(direct, passed)

    def is_freed(self, one, name, at):
        return name == 'free' or any((other, at) in self.frees for other in self.callee(name, one))

    @functools.cached_property
    def closers(self):
        direct, passed = set(), collections.defaultdict(set)
        for one in self.functions:
            for at, param in enumerate(self.params[one]):
                names = self.same(one, param)
                for name, call in self.calls[one]:
                    for n, (start, way) in enumerate(map(place, call['inner'][1:])):
                        if start and start[2] in names and way and self.is_freed(one, name, n):
                            direct.add((one, at))
                        elif start and start[2] in names:
                            for other in self.callee(name, one):
                                passed[other, n].add((one, at))
        return with_waiting(direct, passed)

    def freed(self):
        found = set()
        for one in self.functions:
            held = {to: field_of(value) for to, way, value, _ in self.sets[one] if to and not way}
            for name, call in self.calls[one]:
                for at, part in enumerate(call['inner'][1:]):
                    start, way = place(part)
                    field = field_of(part) or not way and start and held.get(start[2])
                    if field and self.is_freed(one, name, at):
                        found.add(field)
        return found


def stays(memory, types, variables, rows):
    found = set(rows) | {record_of(node.get('type', ''), types) for _, node in variables}
    for one in memory.functions:
        for node in walk(one.node):
            if node['kind'] in ('ImplicitCastExpr', 'CStyleCastExpr') and node.get('type', '').endswith('*'):
                if memory.is_new(one, node):
                    found.add(record_of(node['type'][:-1], types))
    grown = True
    while grown:
        more = {record_of(field['type'], types) for name in found if name for field in types[name]['fields']} - found
        found, grown = found | more, bool(more)
    return found - {None}
