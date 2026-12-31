# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""function_calls tells which function of Python uses which other one.

used_by     A function that is only given to another one counts too, since that
            one can call it. So does each function that a table holds, if the
            code names the table. A class means its `__init__` and what makes
            its fields. A decorator can call what it gets, and the function
            around it uses the decorator.
only_named  A line that only asks for the class of an object makes none.
guessed     A call on an object that no line shows can go to each class of ours
            that has a method with this name.
untold      The calls that no line explains. A call of an argument is none of
            them, as value_flow says at GIVEN.
blind       A function of Python with no row gets a value of no known class. It
            could call a method of each class of ours. As a guess, that is 1
            circle of almost all functions, and it hides the real ones. So
            these lines have a count of their own, and give no guess.
function_circles
            The functions that can reach themselves. Each circle is 1 row, and
            its first function in the file gives the line. If it needs a guess,
            the row has the calls that no line explains.
"""
import ast

from syntax.python.held_values import held_values
from syntax.python.scopes import decorated, file_of, is_plain, library_names, own_nodes, scope_nodes
from syntax.python.value_flow import (
    FUNCTION, GIVEN, LIBRARY, MADE, NONE, NOTHING, OBJECT, OURS, SELF, SUPER, THEIRS, UNKNOWN)

ASKS = 'isinstance', 'issubclass', 'super'
NAMED = ast.Name, ast.Attribute, ast.Subscript, ast.Call, ast.Lambda


class Calls:
    def __init__(self, trees):
        self.graph = held_values(trees)
        self.nodes, self.scopes = self.graph.nodes, self.graph.scopes
        self.libraries = {path: library_names(tree) for path, tree in trees.items()}
        firsts = {name.split('.')[0] for names in self.libraries.values() for name in names.values()} - {''}
        self.modules = tuple(sorted(first for first in firsts if not file_of([], first, trees)))
        self.having = {}
        for (key, name), values in self.graph.places.items():
            if isinstance(self.nodes.get(key), ast.ClassDef):
                self.having.setdefault(name, set()).update(values)
        for name, values in self.graph.loose.items():
            self.having.setdefault(name, set()).update(values)
        functions = [key for key in self.graph.inner if not isinstance(self.nodes.get(key), (ast.ClassDef, ast.Module))]
        self.inside = {key: scope_nodes(self.graph.inner[key].node) for key in functions}
        self.uses = {key: self.used_by(key) for key in functions}
        self.guesses = {key: self.guessed([self.graph.inner[key].node, *self.inside[key]]) for key in functions}

    def meant(self, values, called=False):
        found, left = set(), list(values)
        for one in left:
            if one[0] == FUNCTION:
                found.add(one[1])
            elif one[0] == OURS:
                found |= self.graph.starts_of(one[1])
            elif one[0] == MADE and one[2] is not None and not (called and is_plain(one[1])):
                left += [inner for inner in self.graph.held(one[2]) if inner not in left]
        return found | (self.graph.methods(values, '__call__') if called else set())

    def used_by(self, key):
        nodes, top = self.inside[key], self.graph.inner[key].node
        starts = {node.value for node in nodes if isinstance(node, ast.Attribute)
                  and isinstance(node.value, (ast.Name, ast.Attribute))}
        starts.update(inner for node in nodes for one in self.only_named(node) for inner in ast.walk(one))
        found = NOTHING.union(*(self.graph.hidden.get(node, NOTHING) for node in [top, *nodes]))
        for node in nodes:
            if isinstance(node, NAMED) and isinstance(getattr(node, 'ctx', None), (ast.Load, type(None))) \
                    and node not in starts:
                found |= self.meant(self.graph.read(node))
            if isinstance(node, ast.Call):
                found |= self.meant(self.graph.read(node.func), called=True)
        return found

    def only_named(self, node):
        if isinstance(node, ast.Call):
            asks = {(LIBRARY, name) for name in ASKS}
            return node.args if self.graph.read(node.func) <= asks and self.graph.read(node.func) else []
        if isinstance(node, ast.Compare):
            same = all(isinstance(one, (ast.Is, ast.IsNot)) for one in node.ops)
            return [one for one in (node.left, *node.comparators) if same and not isinstance(one, ast.Call)]
        return [one for one in (getattr(node, 'annotation', None), node.type if isinstance(
            node, ast.ExceptHandler) else None) if one]

    def guessed(self, nodes):
        calls = [node.func for node in nodes if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)]
        found = {key: node for node in nodes for key in self.graph.guesses.get(node, ())}
        found |= {key: node for node in calls if not self.is_known(node.value)
                  for key in self.meant(self.having.get(node.attr, ()))}
        return {key: ast.unparse(getattr(node, 'func', node)).split('\n')[0] for key, node in found.items()}

    def is_known(self, node):
        values = self.graph.read(node) - {NONE}
        return bool(values) and all(one != UNKNOWN and one[0] != GIVEN for one in values)

    def untold(self):
        for scope in self.scopes.values():
            for node in own_nodes(scope.node):
                if not isinstance(node, ast.Call):
                    continue
                values = self.graph.read(node.func)
                if isinstance(node.func, ast.Attribute) and not self.is_known(node.func.value):
                    values = self.having.get(node.func.attr, NOTHING)
                    values = {UNKNOWN} if any(one[0] == GIVEN for one in values) else values
                if UNKNOWN in values:
                    yield scope.key[0], node.lineno, ast.unparse(node.func)
        for key, node in self.nodes.items():
            for base in node.bases if isinstance(node, ast.ClassDef) else ():
                if UNKNOWN in self.graph.read(base) and not self.graph.classes_in(base):
                    yield key[0], node.lineno, ast.unparse(base)
        yield from self.told_at(at for at, names in self.graph.unclear.items() if any(map(self.runs_alone, names)))

    def blind(self):
        return self.told_at(self.graph.blind) if self.graph.magic else ()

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


def function_circles(calls):
    sure = {circle: () for circle in circles_in(calls.uses)}
    known = {key for circle in sure for key in circle}
    more = circles_in({key: {*calls.uses[key], *calls.guesses[key]} for key in calls.uses})
    guessed = {circle: sorted({text for key in circle for to, text in calls.guesses[key].items()
                               if to in circle and to not in calls.uses[key]}) for circle in more if not circle & known}
    return sorted((sorted(circle, key=lambda key: (calls.line_of(key), key)), texts)
                  for circle, texts in {**guessed, **sure}.items())
