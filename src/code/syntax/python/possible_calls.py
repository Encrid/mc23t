# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""possible_calls names what Python can call where no row says it.

No list of the functions of Python would ever be whole. So a function with no
row can call each `__method__` that the class of an object states, for each
object that it gets. A row only makes this answer smaller. The same holds for
each kind of node, so new syntax is never a gap.

can_ask    The objects of an argument come from its calls. So ANY stands in
           `wants`, and each call names them.
counted    The line goes into `blind`.
run_by     A function gets one of ours. RUN_IT says that it calls it, and
           CAN_RUN that no line shows it. An inner function can run later. So
           a call there proves nothing for the outer one.
goes_out   Code that is not ours gets one of ours. It can call it with values
           that no line of ours shows. So if ours calls such an argument, the
           line is counted. `wants` tells that.
taken_by   The same for a function of Python. handed_functions reads it.
TABLES     The tables of Python. Each other object of Python can work later, as
           `map` does. So a line that names it can call what it holds.
with_names A `dict` only keeps what it gets with a name.
NEUTRAL    The kinds of nodes that take a value and call nothing on it.
possible   What a node of each other kind does.
meets      An operator with an object of Python on 1 side. `bytes` asks the
           other side for a number or for its bytes.
"""
import ast

from syntax.python.asked_methods import (
    ASKED, FREE, HASHED, KEYED, LOOPED, LOOPS, MAPS, ORDERED, OWN, PAIRED, QUIET, RUN, RUNS, STORED, TEXTED,
    WHOLE, Asked, runs_first)
from syntax.python.handed_functions import python_runs
from syntax.python.scopes import arguments_of, every_argument, python_object
from syntax.python.value_flow import (
    ANY, CAN_RUN, FUNCTION, GIVEN, HELD, LIBRARY, MADE, NOTHING, OBJECT, OPEN, OURS, RUN_IT, SELF, UNKNOWN)
from syntax.python.value_members import NUMBERS, TEXTS

WITH_BYTES = ('__index__', '__buffer__')
TABLES = *ORDERED, *HASHED, 'generator'
NEUTRAL = ast.Expr, ast.Raise, ast.Delete, ast.keyword, ast.arg, ast.arguments, ast.Slice, ast.JoinedStr, ast.Match


def is_theirs(value):
    return value[0] == LIBRARY and not callable(python_object(value[1])) or value[0] == MADE and value[1] not in (
        *TABLES, *TEXTS, *NUMBERS)


def has_row(name):
    return any(name in rows for rows in (FREE, ASKED, LOOPS, TEXTED, WHOLE, RUNS))


class Possible(Asked):
    def magic_of(self, values):
        return {key for one in values if one[0] in (OBJECT, SELF) for name in self.magic
                for key in self.functions_of(one, name)}

    def can_ask(self, node, values):
        every = self.deep(values)
        for one in every:
            if one[0] == GIVEN:
                self.note(self.wants, one[1:], {ANY})
        self.counted(node, UNKNOWN in every or self.magic_of(every))

    def counted(self, node, found):
        if found:
            self.note(self.blind, self.at, {node})

    def run_by(self, node, values, runs):
        every = self.deep(values) if runs is not False else NOTHING
        keys = {one[1] for one in every if one[0] == FUNCTION}.union(*(
            self.starts_of(one[1]) for one in every if one[0] == OURS))
        for one in every:
            if one[0] == GIVEN:
                self.note(self.wants, one[1:], {RUN_IT if runs and one[1] == self.steps[self.at][0].key else CAN_RUN})
        sure = runs and every.isdisjoint(OPEN)
        self.note(self.runs if sure else self.can_run, node, keys)

    def goes_out(self, node, values, runs=None):
        self.run_by(node, values, runs)
        for one in self.seen(self.deep(values), None) if runs is not False else ():
            for _, key, bound in [one] if one[0] == FUNCTION else [(FUNCTION, key, 1) for key in (
                    self.starts_of(one[1]) if one[0] == OURS else self.functions_of(one, '__call__') if one[0] in (
                        OBJECT, SELF) else ())]:
                top = self.inner[key].node
                names = every_argument(top) - {*arguments_of(top)[:bound]}
                self.note(self.can_run, node, {key} if any(
                    self.got(self.wants, (key, name)) - {HELD} for name in names) else NOTHING)

    def taken_by(self, node, name, is_bound, rest=None):
        places = [*enumerate((rest or node).args), *((one.arg, one.value) for one in node.keywords)]
        for at, one in places:
            star = at is None or isinstance(one, ast.Starred)
            values = self.read(one.value if isinstance(one, ast.Starred) else one)
            if any(inner[0] in (FUNCTION, OURS, GIVEN, OBJECT, SELF) for inner in self.deep(values)):
                asks = name == 'iter' and at == 0 and len(node.args) > 1
                self.goes_out(node, values, asks or (python_runs(name, at, is_bound) if name and not star else None))

    def put_in(self, node, whole, values):
        if any(map(is_theirs, whole)):
            self.can_ask(node, values)
            self.goes_out(node, values)

    def working(self, node, values):
        self.can_ask(node, NOTHING.union(*(
            self.held(one[2]) for one in values if one[0] == MADE and is_theirs(one) and one[2])))

    def values_of(self, nodes):
        return NOTHING.union(*(self.elements(self.read(one.value)) if isinstance(one, ast.Starred) else self.read(one)
                               for one in nodes))

    def with_names(self, node, kept):
        return self.read(*(one.value for one in node.keywords if one.arg not in RUN and not (kept and one.arg)))

    def can_take(self, name, node):
        called = [*node.args[:runs_first(name, node)], *(one.value for one in node.keywords if one.arg in RUN)]
        lone = any(one[0] == LIBRARY and not has_row(one[1]) for one in self.read(*called))
        rest = node.args[name in RUNS:] if lone else [] if name in WHOLE else node.args[has_row(name):]
        given = self.values_of(rest)
        if name in OWN:
            self.called_in(node, given, *OWN[name])
            given = {one for one in given if not self.methods({one}, *OWN[name])}
        self.can_ask(node, given | self.with_names(node, name in MAPS))
        if name in PAIRED and len(node.args) > 1:
            self.meets(node, name.rpartition('.')[2], *(self.values_of([one]) for one in node.args[:2]))

    def can_take_in(self, kind, name, node, held):
        keys = kind in HASHED and name in (*KEYED, *LOOPED)
        if keys:
            self.counted(node, self.same_key(self.deep(held)))
        first = kind in TEXTS and name in ('format', 'join') or name in LOOPED and (
            kind in TABLES or kind.partition('.')[0] in ('io', 'open'))
        table = kind in TABLES and (name in (*QUIET, *STORED, *LOOPED, 'sort') or name in KEYED)
        rest = [] if first or table and name in STORED else node.args[table and name in KEYED:]
        self.can_ask(node, (NOTHING if first or table else held) | self.values_of(rest) | self.with_names(
            node, kind in MAPS and name == 'update'))

    def meets(self, node, name, left, right):
        for word, mine, other, names in (('add', right, left, WITH_BYTES[1:]), ('in', left, right, WITH_BYTES)):
            if name == word and any(one[:2] == (MADE, 'bytes') for one in other):
                self.called_in(node, mine, *names)
        for mine, other in ((left, right), (right, left)):
            if any(map(is_theirs, other)):
                self.can_ask(node, mine)
            if name == 'mul' and any(one[0] not in (OBJECT, SELF) and one[:2] not in {
                    (MADE, kind) for kind in NUMBERS} for one in other):
                self.called_in(node, mine, '__index__')

    def possible(self, node, _):
        self.can_ask(node, self.read(*(one for one in ast.iter_child_nodes(node) if isinstance(one, ast.expr))))
        return {UNKNOWN} if isinstance(node, ast.expr) else NOTHING

    def can_lack(self, node, values, name):
        bare = {one for one in values if one[0] in (OBJECT, SELF) and not any(
            name in self.scopes[key].names or name in self.begun.get(key, ()) for order in self.orders_of(one)
            for key in order if key in self.scopes)}
        self.counted(node, self.methods(bare, '__getattr__') if not hasattr(object, name) else NOTHING)

    def described(self, values, *names):
        return NOTHING.union(*(self.functions_of(one, name) for one in values if one[0] in (OBJECT, SELF)
                               for name in names))

    def class_made(self, node, key):
        fields = NOTHING.union(*(self.got(self.places, (key, name)) for name in self.scopes[key].names))
        self.note(self.hidden, node, self.described(fields, '__set_name__'))
        makers = {(OBJECT, one[1]) if one[0] == OURS else one for one in self.read(*(
            one.value for one in node.keywords))}
        self.note(self.kinds, None, {(key, one[1]) for one in self.read(*(
            one.value for one in node.keywords if one.arg == 'metaclass')) if one[0] == OURS})
        above = {one for one in self.read(*node.bases) if one[0] not in (LIBRARY, OURS, UNKNOWN[0])}
        self.can_ask(node, makers | above)


def node_kinds(tree):
    return [kind for kind in vars(tree).values() if isinstance(kind, type) and issubclass(kind, tree.AST)]


def acts_of(rows):
    return {**{kind: Possible.possible for kind in node_kinds(ast) if kind._fields and kind not in NEUTRAL}, **rows}

