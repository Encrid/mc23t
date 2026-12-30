# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""block_owners says what becomes of each new block of memory.

MADE      An object that is made owns the block.
GROWN     The block replaces a smaller one of the same field, with its rows.
BRIEF     The block goes before the function ends.
LATE      An object that was there before gets the block.
LOST      No function that is seen keeps the block or gives it to free.
ROUND     The way comes back to a place that it had before: no end.
site      The end of the block that 1 call gives, with the place in the code
          where it is decided. A function can serve several callers, so 1 call
          can have several ends.
into      The end of a block that a field gets. If the object comes from the
          caller, each caller decides.
fate      The end of a block that a local variable holds. A structure on the
          stack that holds the block has the same end. It is an object of its
          own if a function closes it.
is_object If a function sets the fields of 1 structure in the block. Such a
          block is an object of its own, and it can come late. If 1 function
          opens it and a different one closes it, it can also go soon.
moved     The end of a block in a field of a structure on the stack, if a
          function gives the block to a different object.
grown     The old block goes before the field gets the new one, or later
          through a variable that kept it. A block that goes after that is
          a cleanup.
sets_all  A function that sets the whole object makes it.
"""
from syntax.c.expressions import place, uncast, values, walk
from syntax.c.memory_paths import GROWS, TAKES

MADE, GROWN, BRIEF, LATE, LOST = 'made', 'grown', 'brief', 'late', 'lost'
LISTS = ('InitListExpr', 'DesignatedInitExpr')
ROUND = {('round', None, 0)}
COPIES = ('memcpy', 'memmove')


def held_by(value):
    value = uncast(value)
    if value['kind'] in LISTS:
        return [pair for one in value['inner'] for pair in held_by(one)]
    found = []
    for one in values(value):
        start, way = place(one)
        found += held_by(one) if one['kind'] in LISTS else [(start[2], way)] if start else []
    return found


def gives(value, call):
    value = uncast(value)
    return value is call or any(gives(one, call) for one in (value['inner'] if value['kind'] in LISTS else
                                                             [one for one in values(value) if one is not value]))


def fields(way):
    return [one for one in way if one not in ('*', '[]')]


class Owners:
    def __init__(self, memory):
        self.memory, self.locals = memory, memory.locals
        self.copying = memory.reaching(COPIES)
    def is_address(self, one, name):
        return self.locals[one].get(name, {'type': '*'}).get('type', '').endswith('*')

    def sets_all(self, one, name):
        return any(to == name and way == ['*'] for to, way, _, _ in self.memory.sets[one]) \
            or any(what == 'memset' and call['inner'][1:] and (place(call['inner'][1])[0] or [0, 0, 0])[2] == name
                   for what, call in self.memory.calls[one])

    def into(self, one, name, way, seen):
        params = self.memory.params[one]
        if (one.node['at'], one.path, name) in seen:
            return ROUND
        seen = seen | {(one.node['at'], one.path, name)}
        if name in params:
            return self.from_callers(one, params.index(name), seen) if not self.sets_all(one, name) \
                else {(MADE, one, one.node['at'])}
        if name not in self.locals[one]:
            return {(LATE, one, one.node['at'])}
        if not self.is_address(one, name):
            return self.kept_open(self.fate(one, name, self.locals[one][name]['at'], seen, fields(way)[-1:]))
        for to, path, value, node in self.memory.sets[one]:
            for part in values(value) if to == name and not path else []:
                start, _ = place(part)
                if self.memory.is_new(one, part):
                    return self.kept_open(self.fate(one, name, node['at'], seen, fields(way)[-1:]))
                if start:
                    return self.into(one, start[2], path, seen)
                for whole, path in self.memory.inside(one, part):
                    return self.into_part(one, whole, path, node, seen)
        return {(LATE, one, self.locals[one][name]['at'])}

    def into_part(self, one, part, way, node, seen):
        start, path = place(part)
        if start and not path and uncast(part)['kind'] == 'UnaryOperator' and self.is_address(one, start[2]):
            return {end for end in self.fate(one, start[2], node['at'], seen) if end[0] != LOST}
        if start:
            return self.into(one, start[2], path or way, seen)
        for whole, path in self.memory.inside(one, part):
            return self.into_part(one, whole, path, node, seen)
        return {(LATE, one, node['at'])}

    def kept_open(self, ends):
        return {(MADE if end == LATE else end, one, at) for end, one, at in ends}

    def from_callers(self, one, at, seen):
        found = set() if self.memory.callers[one] else {(LATE, one, one.node['at'])}
        for other, call in self.memory.callers[one]:
            if len(call['inner']) > 1 + at:
                found |= self.into_part(other, call['inner'][1 + at], [], call, seen)
        return found

    def fate(self, one, name, at, seen, field=()):
        if (one, name) in seen:
            return ROUND
        seen, held = seen | {(one, name)}, self.memory.same(one, name)
        found = set()
        for node in walk(one.node):
            if node['kind'] == 'ReturnStmt' and node['inner'] and any(
                    to in held and '*' not in way and not (way and self.is_address(one, to))
                    for to, way in held_by(node['inner'][0])):
                found |= self.returned(one, seen)
        for to, way, value, node in self.memory.sets[one]:
            if (to not in held or way) and any(start in held and not path for start, path in held_by(value)):
                found |= self.stored(one, to, way, node, seen)
        passed = [(what, call, n) for what, call in self.memory.calls[one]
                  for n, part in enumerate(call['inner'][1:]) for start, _ in held_by(part) if start in held]
        for what, call, n in passed if self.is_address(one, name) else []:
            found |= self.kept(one, what, call, n, seen)
        found |= self.moved(one, name, field, seen) if field else set()
        if self.is_address(one, name) and self.is_object(one, name):
            found = {(MADE if end == BRIEF and other is not one else end, other, at)
                     for end, other, at in self.kept_open(found)}
        if found or one.name == 'main':
            return found or {(MADE, one, at)}
        if not self.is_address(one, name) and any((other, n) in self.memory.closers for what, _, n in passed
                                                  for other in self.memory.callee(what, one)):
            return {(MADE, one, at)}
        freed = any(self.memory.is_freed(one, what, n) for what, _, n in passed)
        return {(BRIEF if freed or self.is_emptied(one, name) else LOST, one, at)}

    def moved(self, one, name, field, seen):
        if (one, name, 'moved') in seen:
            return set()
        seen, held, found = seen | {(one, name, 'moved')}, self.memory.same(one, name), set()
        for to, way, value, node in self.memory.sets[one]:
            if any(start in held and fields(path)[-1:] == field for start, path in held_by(value)):
                if way:
                    found |= self.into(one, to, way, seen) if to not in held else set()
                elif self.is_address(one, to):
                    found |= {end for end in self.fate(one, to, node['at'], seen) if end[0] not in (BRIEF, LOST)}
        for what, call in self.memory.calls[one]:
            for n, part in enumerate(call['inner'][1:]):
                for path in [path for start, path in held_by(part) if start in held]:
                    if fields(path)[-1:] == field:
                        found |= self.kept(one, what, call, n, seen)
                    for other in self.memory.callee(what, one) if not fields(path) else []:
                        if n < len(self.memory.params[other]):
                            found |= self.moved(other, self.memory.params[other][n], field, seen)
        return found

    def is_emptied(self, one, name):
        return any(what == 'free' and (place(call['inner'][1])[0] or [0, 0, 0])[2] == name
                   for what, call in self.memory.calls[one])

    def stored(self, one, to, way, node, seen):
        if to in self.locals[one] and not way:
            return set() if self.is_address(one, to) else self.fate(one, to, node['at'], seen)
        return self.grown(one, way, node) or (self.into(one, to, way, seen) if to else {(LATE, one, node['at'])})

    def kept(self, one, what, call, n, seen):
        found = set()
        for other in self.memory.callee(what, one):
            params = self.memory.params[other]
            if n >= len(params):
                continue
            if (other, 'kept', n) in seen:
                found |= ROUND
                continue
            mine, within = self.memory.same(other, params[n]), seen | {(other, 'kept', n)}
            for inner, deeper in self.memory.calls[other]:
                for at, part in enumerate(deeper['inner'][1:]):
                    if any(start in mine and not path for start, path in held_by(part)):
                        found |= self.kept(other, inner, deeper, at, within)
            for to, way, value, _ in self.memory.sets[other]:
                if not way or to in mine or not any(start in mine and not path for start, path in held_by(value)):
                    continue
                if to in params and params.index(to) + 1 < len(call['inner']):
                    found |= self.into_part(one, call['inner'][params.index(to) + 1], [], call, within)
                else:
                    found |= self.into(other, to, way, within)
        return found

    def grown(self, one, way, node):
        last, calls = fields(way)[-1:], self.memory.calls[one]
        olds = {to for to, path, value, _ in self.memory.sets[one] if not path and last
                and any(fields(was)[-1:] == last for _, was in held_by(value))}
        for call in (call for what, call in calls if what == 'free'):
            start, path = place(call['inner'][1])
            before = fields(path)[-1:] == last and call['at'] < node['at']
            if last and start and (before or not path and start[2] in olds):
                return {(GROWN if self.is_copied(one) else LATE, one, node['at'])}
        return set()

    def is_copied(self, one):
        return one in self.copying or any(way[-1:] == ['[]'] and any('[]' in was for _, was in held_by(value))
                                          for _, way, value, _ in self.memory.sets[one])

    def returned(self, one, seen):
        found = set() if self.memory.callers[one] else {(MADE, one, one.node['at'])}
        for other, call in self.memory.callers[one]:
            found |= self.site(other, call, seen)
        return found

    def site(self, one, call, seen=frozenset()):
        found, used = set(), False
        for node in walk(one.node):
            if node['kind'] == 'ReturnStmt' and node['inner'] and gives(node['inner'][0], call):
                found, used = found | self.returned(one, seen), True
        for to, way, value, node in self.memory.sets[one]:
            if gives(value, call):
                used = True
                local = to in self.locals[one] and not way
                found |= self.fate(one, to, node['at'], seen) if local else self.stored(one, to, way, node, seen)
        for what, outer in self.memory.calls[one] if not used else []:
            for n, part in enumerate(outer['inner'][1:]):
                if gives(part, call):
                    through = any(n in self.memory.through[other] for other in self.memory.callee(what, one))
                    end = BRIEF if self.memory.is_freed(one, what, n) else LOST
                    found |= self.kept(one, what, outer, n, seen) or (
                        self.site(one, outer, seen) if through else {(end, one, outer['at'])})
        return found or ({(LOST, one, call['at'])} if not used else set())

    def is_object(self, one, name):
        return any(to == name and way and way[0] != '[]' and (fields(way) or uncast(value)['kind'] in LISTS)
                   for to, way, value, _ in self.memory.sets[one])

    def ends(self):
        for one in self.memory.functions:
            for what, call in self.memory.calls[one]:
                if what in TAKES:
                    yield one, call, self.site(one, call) - ROUND
                elif what in GROWS:
                    yield one, call, {(GROWN, one, call['at'])}
