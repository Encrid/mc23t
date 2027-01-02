# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""function_calls tells which function of Python uses which other one.

used_by     A function calls what its calls, decorators and errors name. A name
            alone calls nothing. So a `return`, a field and a table call
            nothing. The later call of that value is read at its own place. A
            class means its `__init__` and what makes its fields.
nodes_run   The body of a class runs where it stands. So the function around it
            runs that too. This has an end and gives each node 1 time: a class
            has only the nodes below it. Its bases are nodes of the function.
runs        A call hands on a function, and the one that gets it shows that it
            calls it. If no line shows it, the call is counted.
unsure      The lines with a value of OPEN. Each one is counted.
is_sure     The line shows each step to the object whose method Python calls.
untold      The calls that no line explains. A call of an argument is none of
            them, as value_flow says at GIVEN.
blind       The places where Python, or a value that is not sure, could run a
            function of ours. Each one is counted, and is no fault.
late        The same calls with the values of `with_later`. A place that only
            they show is counted. So is each step of a circle that is only
            there.
told_always A fault of a line needs it in both. If only 1 of them has it, the
            line is counted.
behind      An object of ours is the decorator of a function, and its `__get__`
            calls that function. The name of the field shows which one, so this
            is a proof for each object apart.
runs_own    The functions that call a field of ONE_OF.
below_gives What a method of Python gives that takes the answer of ours. Only
            the line that names the object and the method shows that. If ours
            can stand in place of the method, nobody knows it here.
function_circles
            The functions that can reach themselves. Each circle is 1 row, and
            its first function in the file gives the line.
"""
import ast

from syntax.python.asked_methods import HASHED, ORDERED
from syntax.python.held_values import held_values
from syntax.python.library_answers import asks_below, most_of, python_gives
from syntax.python.scopes import decorated, is_plain, own_nodes, scope_nodes
from syntax.python.value_flow import (
    FUNCTION, GIVEN, LIBRARY, MADE, NONE, NOTHING, OBJECT, ONE_OF, OPEN, OURS, SELF, SUPER, THEIRS, UNKNOWN)

LAZY = 'generator', 'map', 'filter', 'zip', 'enumerate', 'reversed'


class Calls:
    late = None

    def __init__(self, trees):
        self.set_from(held_values(trees))
        if self.graph.late:
            self.late = object.__new__(Calls)
            self.late.set_from(self.graph.with_later())

    def set_from(self, graph):
        self.graph = graph
        self.nodes, self.scopes = self.graph.nodes, self.graph.scopes
        self.scope_of = {scope.node: scope for scope in self.graph.inner.values()}
        self.having = {}
        for (key, name), values in self.graph.places.items():
            if isinstance(self.nodes.get(key), ast.ClassDef):
                self.having.setdefault(name, set()).update(values)
        for name, values in self.graph.loose.items():
            self.having.setdefault(name, set()).update(values)
        functions = [key for key in self.graph.inner if not isinstance(self.nodes.get(key), (ast.ClassDef, ast.Module))]
        self.inside = {key: self.nodes_run(self.graph.inner[key].node) for key in functions}
        self.unsure, self.lines = set(), {}
        self.step_of = {node: at for at, (_, node, act) in enumerate(self.graph.steps) if act}
        self.runs_own = {key for key, nodes in self.inside.items() if any(
            isinstance(one, ast.Call) and ONE_OF in self.graph.read(one.func) for one in nodes)}
        self.uses = {key: self.used_by(key) for key in functions}
        self.graph.reader = self.graph.here = None

    def nodes_run(self, top):
        nodes = [*scope_nodes(top)]
        for one in nodes:
            nodes += scope_nodes(one) if isinstance(one, ast.ClassDef) else []
        return nodes

    def meant(self, values, called=False):
        found, left = set(), list(values)
        for one in left:
            if one[0] == FUNCTION:
                found.add(one[1])
            elif one[0] == OURS:
                found |= self.graph.starts_of(one[1])
            elif one[0] == MADE and one[2] is not None and not (called and is_plain(one[1])):
                left += [inner for inner in self.graph.held(one[2]) | self.graph.keys_of({one}) if inner not in left]
        return found | (self.graph.methods(values, '__call__') if called else set())

    def used_by(self, key):
        found, top, self.graph.reader = set(), self.graph.inner[key].node, key
        for node in [top, *self.inside[key]]:
            self.graph.here = self.step_of.get(node)
            mine = self.asked_at(key, node) | (self.called_at(key, node) if node is not top else NOTHING)
            self.lines.update(((key, one), node) for one in mine - found)
            found |= mine
        return found

    def asked_at(self, key, node):
        hidden = self.graph.hidden.get(node, NOTHING)
        sure = {one for one in hidden if self.is_sure(node, one)}
        self.unsure.update([(key, node)] if sure != hidden else ())
        return sure | (self.behind(node) if not sure.isdisjoint(self.runs_own) else NOTHING)

    def called_at(self, key, node):
        made = self.graph.read(node.exc) if isinstance(node, ast.Raise) and node.exc else NOTHING
        found = self.shown(key, node, {one for one in made if one[0] == OURS})
        for one in [node.func] if isinstance(node, ast.Call) else getattr(node, 'decorator_list', ()):
            found |= self.shown(key, one, self.graph.read(one), called=True)
        runs, is_open = self.graph.runs.get(node, NOTHING), not OPEN.isdisjoint(self.graph.read(getattr(
            node, 'func', None)))
        self.unsure.update([(key, node)] if self.graph.can_run.get(node) or runs and is_open else ())
        return found | (NOTHING if is_open else runs)

    def behind(self, node):
        values = self.graph.in_class(self.graph.read(node.value), node.attr) if isinstance(
            node, ast.Attribute) else NOTHING
        return {one[1] for one in values if one[0] == FUNCTION and any(
            not self.runs_own.isdisjoint(self.graph.functions_of((OBJECT, made[1]), '__get__'))
            for named in getattr(self.graph.inner[one[1]].node, 'decorator_list', ())
            for made in self.graph.read(named) if made[0] == OURS)}

    def shown(self, key, node, values, called=False):
        found = self.meant(values, called)
        if OPEN.isdisjoint(values):
            return found
        self.unsure.update([(key, node)] if found else ())
        return NOTHING

    def is_sure(self, node, key):
        name, parts = key[1].rpartition('.')[2], [self.graph.read(one.value if isinstance(
            one, (ast.keyword, ast.Starred)) else one) for one in ast.iter_child_nodes(node)]
        left, kinds = [values for values in parts if OPEN.isdisjoint(values)], (*ORDERED, *HASHED, *LAZY)
        has = [any(key in self.graph.functions_of(value, name) for value in self.graph.deep(
            values) if value[0] in (OBJECT, SELF, SUPER)) for values in parts]
        for values in left if any(has) else ():
            if any(key in self.graph.functions_of(one, name) for one in values if one[0] in (OBJECT, SELF, SUPER)):
                return True
            inner = [part({one}) for one in values if one[0] == MADE and one[1] in kinds
                     for part in (self.graph.elements, self.graph.keys_of)]
            left += [one for one in inner if OPEN.isdisjoint(one) and one not in left]
        return not any(has) and len(left) == len(parts)

    def is_known(self, node):
        values = self.graph.read(node) - {NONE}
        return bool(values) and all(one != UNKNOWN and one[0] != GIVEN for one in values)

    def untold(self):
        told = [*self.untold_calls()]
        return [*told, *{*(self.late.untold_calls() if self.late else ())}.difference(told)]

    def untold_calls(self):
        for scope in self.scopes.values():
            for node in own_nodes(scope.node):
                if not isinstance(node, ast.Call):
                    continue
                values = self.graph.read(node.func)
                if isinstance(node.func, ast.Attribute) and not self.is_known(node.func.value):
                    values = self.having.get(node.func.attr, NOTHING)
                    values = {UNKNOWN} if self.meant(values) or any(one[0] == GIVEN for one in values) else values
                if UNKNOWN in values:
                    yield scope.key[0], node.lineno, ast.unparse(node.func)
        for key, node in self.nodes.items():
            for base in node.bases if isinstance(node, ast.ClassDef) else ():
                if UNKNOWN in self.graph.read(base) and not self.graph.classes_in(base):
                    yield key[0], node.lineno, ast.unparse(base)
        yield from self.told_at(at for at, names in self.graph.unclear.items() if any(map(self.runs_alone, names)))

    def blind(self):
        later = self.only_late() if self.late else ()
        return {*self.places(), *(self.late.places() if self.late else ()), *(
            (key[0], node.lineno, ast.unparse(node)) for key, node in later)}

    def places(self):
        told = self.told_at(self.graph.blind) if self.graph.magic else ()
        return {*told, *((key[0], node.lineno, ast.unparse(node)) for key, node in self.unsure)}

    def only_late(self):
        uses = self.late.uses
        return {(key, self.late.lines[key, one]) for circle in circles_in(uses) for key in circle
                for one in uses[key] & circle - self.uses[key]}

    def told_at(self, places):
        for at in places:
            scope, node, _ = self.graph.steps[at]
            line = next((one.lineno for one in ast.walk(node) if hasattr(one, 'lineno')), 0)
            yield scope.key[0], line, ast.unparse(node)

    def runs_alone(self, name):
        return name == '__call__' or name in self.having and (name.startswith('__') or any(
            one[0] == FUNCTION and decorated(self.nodes.get(one[1]), 'property', 'cached_property')
            for one in self.having[name]))

    def targets_of(self, node):
        return self.meant(self.graph.read(node), called=True)

    def library_name(self, node):
        found = self.graph.read(node)
        return next(iter(found))[1] if len(found) == 1 and next(iter(found))[0] == LIBRARY else None

    def kind_of(self, node):
        values = self.graph.read(node) - {NONE}
        if not self.is_known(node) or any(one[:2] == THEIRS[:2] for one in values):
            return None
        kinds = {one[1] for one in values if one[0] in (OBJECT, SELF, SUPER, MADE)}
        return kinds.pop() if len(kinds) == 1 and all(
            one[0] in (OBJECT, SELF, SUPER, MADE) for one in values) else None

    def python_owners(self, node):
        values = self.graph.read(node.value) - {NONE}
        known = self.is_known(node.value) and all(one[0] in (OBJECT, SELF, SUPER) for one in values)
        return {one for value in values for one in self.graph.python_with(value, node.attr)} if known else set()

    def class_of(self, node):
        scope = self.scope_of.get(node)
        return (OBJECT, scope.owner) if scope and scope.owner and scope.around.key == scope.owner else None

    def python_above(self, node):
        return self.graph.python_above(self.class_of(node)) if self.class_of(node) else ()

    def is_open(self, node):
        return bool(self.class_of(node)) and self.graph.is_open(self.class_of(node))

    def below_gives(self, node, givers):
        values = self.graph.read(node.value) - {NONE} if isinstance(node, ast.Attribute) else ()
        ours = {place for one in values if one[0] in (OBJECT, SELF)
                for place in self.graph.members_of(one, node.attr, fields=True)[0]} - {None}
        owners = self.python_owners(node) if values and not ours else ()
        every, left = {False if owners else None}, [(value, one, node.attr) for value in values for one in owners]
        for value, owner, name in left:
            usual = asks_below('%s.%s' % (owner, name))
            keys = {key for inner in self.graph.comes_back(value[:2], owner, name)[0]
                    for key in self.graph.functions_of(value, inner)}
            every |= {givers[key] for key in keys} if usual is not None else {
                python_gives('%s.%s' % (owner, name), False)}
            more = [(value, one, inner) for inner in usual or () if not self.graph.functions_of(value, inner)
                    for one in self.graph.python_with(value, inner)]
            left += [one for one in more if one not in left]
        return most_of(every)

    def made_by(self, node):
        return self.kind_of(node) if isinstance(node, ast.Call) else None

    def functions_at(self, owner, name):
        return self.graph.functions_of((OBJECT, owner), name)

    def line_of(self, key):
        return self.graph.inner[key].node.lineno


def reached_from(key, uses):
    seen, left = set(), [*uses[key]]
    while left:
        one = left.pop()
        if one not in seen:
            seen.add(one)
            left += uses.get(one, ())
    return seen


def circles_in(uses):
    reached = {key: reached_from(key, uses) for key in uses}
    return {frozenset(one for one in seen if key in reached.get(one, ())) for key, seen in reached.items()
            if key in seen}


def told_always(calls, told):
    sure, counted = told(calls)
    later, more = told(calls.late) if calls.late else (sure, counted)
    unproven = {*counted, *more}
    lines = {one[:2] for one in unproven}
    return [one for one in sure if one in later], [
        *unproven, *(one for one in {*sure} ^ {*later} if one[:2] not in lines)]


def function_circles(calls):
    return sorted(sorted(circle, key=lambda key: (calls.line_of(key), key)) for circle in circles_in(calls.uses))
