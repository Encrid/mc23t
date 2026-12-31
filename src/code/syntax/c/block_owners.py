# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""block_owners says what becomes of each new block of memory.

MADE      An object that is made owns the block.
GROWN     The block replaces a smaller one of the same field, with its rows.
BRIEF     The block goes before the function ends.
LATE      An object that was there before gets the block.
LOST      No function that is seen keeps the block or gives it to free.
OPEN      The way comes back to a place that it had before: no end.
site      The end of the block that 1 call gives, with the place in the code
          where it is decided. A function can serve several callers, so 1 call
          can have several ends.
into      The end of a block that a field gets. If the object comes from the
          caller, each caller decides.
fate      The end of a block that a local variable holds. If nothing decides
          it, the end has the name of the variable. It then says nothing when
          it comes back to the same variable. A structure on the stack that
          holds the block has the same end. It is an object of its own if a
          function closes it.
is_object If a function sets the fields of 1 structure in the block. Such a
          block is an object of its own, and it can come late. If 1 function
          opens it and a different one closes it, it can also go soon.
moved     The end of a block in a field of a structure on the stack, if a
          function gives the block to a different object.
grown     The old block goes before the field gets the new one, or later
          through a variable that kept it. A block that goes after that is
          a cleanup.
sets_all  A function that sets the whole object makes it.
ask       Each question to one of ASKED is a row: the function that answers it,
          the place, and what is asked. The row has its answer, and the rows
          that wait for it. A new row has the answer OPEN, so a question that
          comes back to itself adds no end.
answered  Takes rows until no answer changes. The rows that wait keep the order
          of their questions, so each run takes them in the same order. An
          answer gets ends and loses none, and OPEN does not come back to it.
          The code has a finite number of ends, so this comes to an end by
          itself.
closes    The rows that are still OPEN then wait for each other. OPEN counts as
          no end for the last one, and the others go on with its answer. A row
          that got its answer from it later gives it more ends. A circle with
          site goes through returned, so a function in it calls itself. C4
          refuses that. So no sample of C shows it, and a rule draws it.
"""
import typing

from syntax.c.expressions import place, uncast, values, walk
from syntax.c.memory_paths import GROWS, TAKES

MADE, GROWN, BRIEF, LATE, LOST = 'made', 'grown', 'brief', 'late', 'lost'
LISTS = ('InitListExpr', 'DesignatedInitExpr')
COPIES = ('memcpy', 'memmove')


class End(typing.NamedTuple):
    kind: str | None
    function: object
    at: int
    name: str | None = None


OPEN = End(None, None, 0)


def ends_in(value):
    left, found = values(value)[::-1], []
    while left:
        one = left.pop()
        if one['kind'] in LISTS:
            left += [part for inner in reversed(one['inner']) for part in reversed(values(inner))]
        else:
            found.append(one)
    return found


def held_by(value):
    return [(start[2], way) for start, way in map(place, ends_in(value)) if start]


def gives(value, call):
    return any(one is call for one in ends_in(value))


def fields(way):
    return [one for one in way if one not in ('*', '[]')]


class Owners:
    def __init__(self, memory):
        self.memory, self.locals = memory, memory.locals
        self.copying = memory.reaching(COPIES)
        self.rows, self.answers, self.waits, self.opened, self.left, self.row = {}, {}, {}, [], [], None
        self.closing = None

    def put_question(self, row):
        key = tuple(id(one) if isinstance(one, dict) else tuple(one) if isinstance(one, list) else one for one in row)
        if key not in self.rows:
            self.rows[key], self.answers[key], self.waits[key] = row, {OPEN}, {}
            self.left.append(key)
            self.opened.append(key)
        return key

    def ask(self, *row):
        key = self.put_question(row)
        if self.row:
            self.waits[key][self.row] = True
        return self.answers[key]

    def closes(self):
        while self.opened and OPEN not in self.answers[self.opened[-1]]:
            del self.opened[-1]
        self.closing = self.opened[-1] if self.opened else None
        self.left += self.opened[-1:]
        return self.opened

    def no_end(self):
        return {OPEN} if self.row == self.closing else set()

    def answered(self, *row):
        first = self.put_question(row)
        while self.left or self.closes():
            self.row = self.left.pop()
            before = self.answers[self.row]
            kind, *asked = self.rows[self.row]
            found = ASKED[kind](self, *asked) - self.no_end()
            answer = found | before if OPEN in found & before else (found | before) - {OPEN}
            if answer != before:
                self.answers[self.row] = answer
                self.left += self.waits[self.row]
        self.row = None
        return self.answers[first]

    def is_address(self, one, name):
        return self.locals[one].get(name, {'type': '*'}).get('type', '').endswith('*')

    def sets_all(self, one, name):
        return any(to == name and way == ['*'] for to, way, _, _ in self.memory.sets[one]) \
            or any(what == 'memset' and call['inner'][1:] and (place(call['inner'][1])[0] or [0, 0, 0])[2] == name
                   for what, call in self.memory.calls[one])

    def into(self, one, name, way):
        params = self.memory.params[one]
        if name in params:
            return {End(MADE, one, one.node['at'])} if self.sets_all(one, name) \
                else self.ask('from_callers', one, params.index(name))
        if name not in self.locals[one]:
            return {End(LATE, one, one.node['at'])}
        if not self.is_address(one, name):
            return self.kept_open(self.ask('fate', one, name, self.locals[one][name]['at'], fields(way)[-1:]))
        for to, path, value, node in self.memory.sets[one]:
            for part in values(value) if to == name and not path else []:
                start, _ = place(part)
                if self.memory.is_new(one, part):
                    return self.kept_open(self.ask('fate', one, name, node['at'], fields(way)[-1:]))
                if start:
                    return self.ask('into', one, start[2], path)
                for whole, path in self.memory.inside(one, part):
                    return self.ask('into_part', one, whole, path, node)
        return {End(LATE, one, self.locals[one][name]['at'])}

    def into_part(self, one, part, way, node):
        start, path = place(part)
        if start and not path and uncast(part)['kind'] == 'UnaryOperator' and self.is_address(one, start[2]):
            return {end for end in self.ask('fate', one, start[2], node['at']) if end.kind != LOST}
        if start:
            return self.ask('into', one, start[2], path or way)
        for whole, path in self.memory.inside(one, part):
            return self.ask('into_part', one, whole, path, node)
        return {End(LATE, one, node['at'])}

    def kept_open(self, ends):
        return {end._replace(kind=MADE) if end.kind == LATE else end for end in ends}

    def from_callers(self, one, at):
        found = set() if self.memory.callers[one] else {End(LATE, one, one.node['at'])}
        for other, call in self.memory.callers[one]:
            if len(call['inner']) > 1 + at:
                found |= self.ask('into_part', other, call['inner'][1 + at], [], call)
        return found

    def fate(self, one, name, at, field=()):
        held, found = self.memory.same(one, name), set()
        for node in walk(one.node):
            if node['kind'] == 'ReturnStmt' and node['inner'] and any(
                    to in held and '*' not in way and not (way and self.is_address(one, to))
                    for to, way in held_by(node['inner'][0])):
                found |= self.ask('returned', one)
        for to, way, value, node in self.memory.sets[one]:
            if (to not in held or way) and any(start in held and not path for start, path in held_by(value)):
                found |= self.ask('stored', one, to, way, node)
        passed = [(what, call, n) for what, call in self.memory.calls[one]
                  for n, part in enumerate(call['inner'][1:]) for start, _ in held_by(part) if start in held]
        for what, call, n in passed if self.is_address(one, name) else []:
            found |= self.ask('kept', one, what, call, n)
        found |= self.ask('moved', one, name, field) if field else set()
        if self.is_address(one, name) and self.is_object(one, name):
            found = {end._replace(kind=MADE) if end.kind == BRIEF and end.function is not one else end
                     for end in self.kept_open(found)}
        found = {end if (end.function, end.name) != (one, name) else OPEN for end in found}
        found -= self.no_end()
        if found or one.name == 'main':
            return found or {End(MADE, one, at, name)}
        if not self.is_address(one, name) and any((other, n) in self.memory.closers for what, _, n in passed
                                                  for other in self.memory.callee(what, one)):
            return {End(MADE, one, at, name)}
        freed = any(self.memory.is_freed(one, what, n) for what, _, n in passed)
        return {End(BRIEF if freed or self.is_emptied(one, name) else LOST, one, at, name)}

    def moved(self, one, name, field):
        found, places = set(), [(one, name)]
        for place_of in places:
            ends, more = self.moved_in(*place_of, field)
            found |= ends
            places += [other for other in more if other not in places]
        return found

    def moved_in(self, one, name, field):
        held, found, more = self.memory.same(one, name), set(), []
        for to, way, value, node in self.memory.sets[one]:
            if any(start in held and fields(path)[-1:] == field for start, path in held_by(value)):
                if way:
                    found |= self.ask('into', one, to, way) if to not in held else set()
                elif self.is_address(one, to):
                    ends = self.ask('fate', one, to, node['at'])
                    found |= {end for end in ends if end.kind not in (BRIEF, LOST)}
        for what, call in self.memory.calls[one]:
            for n, part in enumerate(call['inner'][1:]):
                for path in [path for start, path in held_by(part) if start in held]:
                    if fields(path)[-1:] == field:
                        found |= self.ask('kept', one, what, call, n)
                    for other in self.memory.callee(what, one) if not fields(path) else []:
                        if n < len(self.memory.params[other]):
                            more.append((other, self.memory.params[other][n]))
        return found, more

    def is_emptied(self, one, name):
        return any(what == 'free' and (place(call['inner'][1])[0] or [0, 0, 0])[2] == name
                   for what, call in self.memory.calls[one])

    def stored(self, one, to, way, node):
        if to in self.locals[one] and not way:
            return set() if self.is_address(one, to) else self.ask('fate', one, to, node['at'])
        found = self.grown(one, way, node) or (set() if to else {End(LATE, one, node['at'])})
        return found or self.ask('into', one, to, way)

    def kept(self, one, what, call, n):
        found = set()
        for other in self.memory.callee(what, one):
            params = self.memory.params[other]
            if n >= len(params):
                continue
            mine = self.memory.same(other, params[n])
            for inner, deeper in self.memory.calls[other]:
                for at, part in enumerate(deeper['inner'][1:]):
                    if any(start in mine and not path for start, path in held_by(part)):
                        found |= self.ask('kept', other, inner, deeper, at)
            for to, way, value, _ in self.memory.sets[other]:
                if not way or to in mine or not any(start in mine and not path for start, path in held_by(value)):
                    continue
                if to in params and params.index(to) + 1 < len(call['inner']):
                    found |= self.ask('into_part', one, call['inner'][params.index(to) + 1], [], call)
                else:
                    found |= self.ask('into', other, to, way)
        return found

    def grown(self, one, way, node):
        last, calls = fields(way)[-1:], self.memory.calls[one]
        olds = {to for to, path, value, _ in self.memory.sets[one] if not path and last
                and any(fields(was)[-1:] == last for _, was in held_by(value))}
        for call in (call for what, call in calls if what == 'free'):
            start, path = place(call['inner'][1])
            before = fields(path)[-1:] == last and call['at'] < node['at']
            if last and start and (before or not path and start[2] in olds):
                return {End(GROWN if self.is_copied(one) else LATE, one, node['at'])}
        return set()

    def is_copied(self, one):
        return one in self.copying or any(way[-1:] == ['[]'] and any('[]' in was for _, was in held_by(value))
                                          for _, way, value, _ in self.memory.sets[one])

    def returned(self, one):
        found = set() if self.memory.callers[one] else {End(MADE, one, one.node['at'])}
        for other, call in self.memory.callers[one]:
            found |= self.ask('site', other, call)
        return found

    def site(self, one, call):
        found, used = set(), False
        for node in walk(one.node):
            if node['kind'] == 'ReturnStmt' and node['inner'] and gives(node['inner'][0], call):
                found, used = found | self.ask('returned', one), True
        for to, way, value, node in self.memory.sets[one]:
            if gives(value, call):
                used = True
                local = to in self.locals[one] and not way
                found |= self.ask('fate', one, to, node['at']) if local else self.ask('stored', one, to, way, node)
        for what, outer in self.memory.calls[one] if not used else []:
            for n, part in enumerate(outer['inner'][1:]):
                if gives(part, call):
                    through = any(n in self.memory.through[other] for other in self.memory.callee(what, one))
                    end = BRIEF if self.memory.is_freed(one, what, n) else LOST
                    ends = self.ask('kept', one, what, outer, n)
                    if not ends:
                        ends = self.ask('site', one, outer) if through else {End(end, one, outer['at'])}
                    found |= ends
        return found or ({End(LOST, one, call['at'])} if not used else set())

    def is_object(self, one, name):
        return any(to == name and way and way[0] != '[]' and (fields(way) or uncast(value)['kind'] in LISTS)
                   for to, way, value, _ in self.memory.sets[one])

    def ends(self):
        for one in self.memory.functions:
            for what, call in self.memory.calls[one]:
                if what in TAKES:
                    yield one, call, self.answered('site', one, call)
                elif what in GROWS:
                    yield one, call, {End(GROWN, one, call['at'])}


ASKED = {'into': Owners.into, 'into_part': Owners.into_part, 'from_callers': Owners.from_callers, 'fate': Owners.fate,
         'moved': Owners.moved, 'stored': Owners.stored, 'kept': Owners.kept, 'returned': Owners.returned,
         'site': Owners.site}
