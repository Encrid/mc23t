# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""value_flow tells what each name, field and expression of Python can hold. It
has the tables and runs the steps. value_members and held_values fill them.

A function, a class or a file has a key: its file, its name with the names
around it, and a number. 2 definitions of 1 name are 2 keys.
A value is a tuple. Its first word is the form, and the rest says which one.

filled      A step reads 1 part of the code and only adds values. It runs again
            when a row that it read has more. The end is the row with no step.
first_steps The order of the methods needs all classes above. So the lines that
            can show them come first. If a later line shows more, all begins
            again with the new classes.
stored      A step reads only what stood there before it, and its own values
            come in at its end. If tables come together, the first one in the
            code stays. So the order in a set of Python changes no answer.
places      A name belongs to the function, the class or the file that sets it.
            A field belongs to the class of the object that gets it.
contents    What an object of Python holds. The node that makes it names it, so
            a table has 1 content under all its names.
GIVEN       An argument has the value of its call. The function that gives it
            answers for it, so a circle needs no guess about the other calls.
            A value that a function puts into a table comes from all calls.
SELF        The object of a method can be of a class below too. The type of an
            argument says the same.
UNKNOWN     A value that no line shows. The last round gives it to each part of
            the code that has no value.
THEIRS      An object of Python whose class no line shows. It is none of ours.
MOST        A row with more tables than this has 1 table in their place, so the
            work has an end. mixed has the tables that came together so.
SHARED      The names of methods that Python itself uses, as `read` and `keys`.
            Its own functions can call such a method of an object of ours.
LARGE       A row with more values than this keeps only those that can be a
            function of ours.
"""
import ast
import builtins
import collections
import collections.abc
import dataclasses
import heapq
import io

from syntax.python.class_orders import class_orders
from syntax.python.scopes import (
    INNER, PYTHON, found_by, imports_in, loop_names, names_defined, names_of_scope, scope_nodes)

UNKNOWN, NONE, THEIRS, NOTHING = ('unknown',), ('none',), ('made', 'an object of Python', None), frozenset()
FUNCTION, OURS, OBJECT, SELF, SUPER = 'function', 'class', 'object', 'self', 'super'
MODULE, LIBRARY, MADE, BOUND, GIVEN = 'module', 'library', 'made', 'bound', 'given'
SITED, KEPT, MOST, LARGE = (MADE, BOUND), (FUNCTION, OURS, OBJECT, SELF, GIVEN, LIBRARY), 8, 24
SHARED = {name for module in (builtins, collections.abc, io) for kind in vars(module).values()
          if isinstance(kind, type) for name in dir(kind)}
CLASSES = ast.Import, ast.ImportFrom, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef


@dataclasses.dataclass(frozen=True)
class Scope:
    key: tuple
    node: object
    names: frozenset
    outer: dict
    around: object
    owner: tuple


def sites_of(values):
    return {one[-1] for one in values if one[0] in SITED and one[-1] is not None}


class Flow:
    def __init__(self, trees, acts):
        self.nodes, self.scopes, self.inner, self.steps, self.acts = {}, {}, {}, [], acts
        self.types, self.parents, self.keys, self.files = {}, {}, {}, {}
        self.dotted, self.renamed, self.numbers = {}, {}, {}
        self.stated = {'__call__'}.union(*map(names_defined, trees.values()))
        self.magic = tuple(sorted(name for name in self.stated if name[:2] == name[-2:] == '__' or name in SHARED))
        self.now, self.later, self.queued, self.at = [], set(), set(), 0
        for path, tree in trees.items():
            self.files.update((alias, found_by(path, node, alias, trees)) for node, alias in imports_in(tree))
            self.dotted[path] = {alias.name: self.files[alias][0] for node, alias in imports_in(tree)
                                 if isinstance(node, ast.Import) and not alias.asname}
            self.read_scopes(path, tree)
        self.emptied()
        self.classes_set({})
        self.filled(self.first_steps())
        while not self.last or self.grown() != self.bases:
            self.classes_set(self.grown())
            self.emptied()
            self.filled(range(len(self.steps)))
            self.last_filled()

    def grown(self):
        return {key: [one | other for one, other in zip(names, self.bases.get(key, names))]
                for key, names in self.found.items()}

    def emptied(self):
        self.facts, self.places, self.contents, self.given, self.answers, self.yields = {}, {}, {}, {}, {}, {}
        self.hidden, self.loose, self.makers, self.free, self.foreign, self.fields = {}, {}, {}, {}, {}, {}
        self.joined_to, self.closed, self.wants, self.unclear, self.lent, self.readers = {}, {}, {}, {}, {}, {}
        self.guesses, self.blind = {}, {}
        self.asked, self.changed, self.mixed, self.wide, self.unsure = set(), set(), set(), set(), set()
        self.last, self.noted, self.added, self.crowds, self.closers = False, {}, {}, [], {}

    def classes_set(self, bases):
        owners = [key for key, node in self.nodes.items() if isinstance(node, ast.ClassDef)]
        self.found, self.bases, self.looks = {}, bases, {}
        self.orders, self.below = class_orders(owners, bases), {key: [] for key in owners}
        for key, orders in self.orders.items():
            for one in dict.fromkeys(above for order in orders for above in order if above[0] != PYTHON):
                self.below[one].append(key)

    def first_steps(self):
        named = {node for _, node, _ in self.steps if isinstance(node, CLASSES) or isinstance(
            node, ast.Assign) and isinstance(node.value, (ast.Name, ast.Attribute))}
        parts = [part for node in named for part in (
            node.bases if isinstance(node, ast.ClassDef) else [getattr(node, 'value', None)]) if part]
        named.update(inner for part in parts for inner in ast.walk(part))
        return [at for at, (_, node, act) in enumerate(self.steps) if act and node in named]

    def last_filled(self):
        self.last, self.closed, waiting = True, {}, {id(self.given), id(self.free)}
        late = {at for key, readers in self.readers.items() if key[0] in waiting for at in readers}
        self.filled(self.unsure | late | {
            at for at, (_, node, _) in enumerate(self.steps)
            if isinstance(node, ast.expr) and not self.facts.get(node)})

    def read_scopes(self, path, tree):
        self.renamed.update(loop_names(tree))
        left, turns = [((path, '', 0), tree, None, None)], collections.Counter()
        while left:
            key, node, around, owner = left.pop()
            nodes = scope_nodes(node)
            scope = Scope(key, node, *names_of_scope(node, nodes, self.renamed), around, owner)
            self.inner[key] = scope
            if not isinstance(node, ast.Lambda):
                self.nodes[key] = node
                self.scopes[key] = scope
            self.numbered((*nodes, *(ast.walk(node.args) if hasattr(node, 'args') else ())))
            self.steps.append((scope, node, None))
            self.steps += [(scope, one, self.acts[type(one)]) for one in nodes if type(one) in self.acts]
            self.parents.update((inner, one) for one in nodes for inner in ast.iter_child_nodes(one))
            named = {one.value: ast.unparse(one.targets[0]) for one in nodes if isinstance(one, ast.Assign)}
            named.update({one.value: ast.unparse(one.target) for one in nodes if isinstance(one, ast.AnnAssign)})
            for one in nodes:
                if isinstance(one, INNER):
                    name = '%s%s' % (key[1] + '.' if key[1] else '', getattr(one, 'name', named.get(one, 'a lambda')))
                    inner = self.keys[one] = path, name, turns[name]
                    turns[name] += 1
                    left.append((inner, one, scope, key if isinstance(node, ast.ClassDef) else owner))

    def numbered(self, nodes):
        self.numbers.update({node: at for at, node in enumerate(nodes, len(self.numbers))})

    def number_of(self, site):
        words = []
        while isinstance(site, tuple):
            words.append(site[1])
            site = site[0]
        return self.numbers[site], words

    def filled(self, starts):
        self.later = set(starts)
        while self.later:
            self.now, self.later = sorted(self.later), set()
            self.queued = {*self.now}
            while self.now:
                self.at = heapq.heappop(self.now)
                self.queued.discard(self.at)
                self.asked, self.changed = set(), set()
                scope, node, act = self.steps[self.at]
                self.step(scope, node, act)
                self.stored()
                for key in self.asked:
                    self.readers.setdefault(key, set()).add(self.at)
                for key in self.changed:
                    self.told(key)

    def step(self, scope, node, act):
        if act is None:
            self.arguments_set(scope)
            return
        values = self.seen(act(self, node, scope) or NOTHING, scope)
        silent = self.last and isinstance(node, ast.expr) and not values and not self.facts.get(node)
        self.add(self.facts, node, {UNKNOWN} if silent else values)

    def stored(self):
        for table, key, values in self.noted.values():
            table[key] = values.union(table.get(key, NOTHING))
        self.changed.update(self.noted)
        sums = [(place, table, key, self.rooted(values.union(table.get(key, NOTHING))))
                for place, (table, key, values) in self.added.items()]
        groups = [*self.crowds, *(sites for *_, values in sums if len(sites := sites_of(values)) > MOST)]
        self.brought_together(groups)
        for place, table, key, values in sums:
            new = self.thinned(self.rooted(values) if groups else values, place)
            if new != table.get(key):
                table[key] = new
                self.changed.add(place)
        self.noted, self.added, self.crowds = {}, {}, []

    def told(self, key):
        if key[0] == id(self.given):
            for token in self.closers.pop(key[1], ()):
                if token in self.closed:
                    del self.closed[token]
        for one in self.readers.pop(key, ()):
            if one <= self.at:
                self.later.add(one)
            elif one not in self.queued:
                self.queued.add(one)
                heapq.heappush(self.now, one)

    def got(self, table, key):
        self.asked.add((id(table), key))
        return table.get(key, NOTHING)

    def give(self, key, values):
        held = {one for one in values if one[0] in KEPT}
        self.add(self.given, key, held if len(held) == len(values) else held | {UNKNOWN})

    def note(self, table, key, values):
        if not table.get(key, NOTHING).issuperset(values):
            self.noted.setdefault((id(table), key), (table, key, set()))[2].update(values)

    def add(self, table, key, values):
        values = self.rooted(values)
        if not values <= table.get(key, NOTHING):
            self.added.setdefault((id(table), key), (table, key, set()))[2].update(values)

    def thinned(self, values, place):
        if len(values) > LARGE or place in self.wide:
            self.wide.add(place)
            values = {one for one in values if one[0] in KEPT} | {UNKNOWN} | {
                (MADE, THEIRS[1], one[2]) for one in values if one[0] == MADE and one[2] is not None}
        return frozenset(values)

    def read(self, *nodes):
        return NOTHING.union(*(self.got(self.facts, node) for node in nodes if node))

    def root(self, site):
        above = self.joined_to.get(site)
        if above is None or above not in self.joined_to:
            return above or site
        passed = [site]
        while passed[-1] in self.joined_to:
            passed.append(self.joined_to[passed[-1]])
        self.joined_to.update(dict.fromkeys(passed[:-1], passed[-1]))
        return passed[-1]

    def held(self, site):
        return self.got(self.contents, self.root(site))

    def rooted(self, values):
        for one in values:
            if one[0] in SITED and one[-1] in self.joined_to:
                break
        else:
            return values if isinstance(values, (set, frozenset)) else {*values}
        return {(*one[:-1], self.root(one[-1])) if one[0] in SITED else one for one in values}

    def brought_together(self, groups):
        for sites in groups:
            for site in sites:
                first, other = sorted(map(self.root, (min(sites, key=self.number_of), site)), key=self.number_of)
                if first is not other:
                    self.joined_to[other] = first
                    self.changed.update(((id(self.contents), first), (id(self.contents), other)))
                    self.contents[first] = self.contents.pop(other, NOTHING) | self.contents.pop(first, NOTHING)
        self.mixed.update(self.root(site) for sites in groups for site in sites)

    def fill(self, site, values):
        values = self.seen(values, None)
        self.add(self.contents, self.root(site), values)

    def seen(self, values, scope):
        values = self.rooted(values)
        tokens = [one for one in values if one[0] == GIVEN]
        if not tokens:
            return values
        mine, one = set(), scope
        while one:
            mine.add(one.key)
            one = one.around
        found = {one for one in values if one[0] != GIVEN or one[1] in mine}
        for one in tokens:
            if one[1] not in mine:
                inner, passed = self.closed.get(one) or self.closed_now(one)
                self.asked.update((id(self.given), other[1:]) for other in (one, *passed))
                found.update(inner, (one for one in passed if one[1] in mine))
        return found

    def closed_now(self, token):
        left, found = [token], set()
        for one in left:
            given = self.got(self.given, one[1:])
            self.closers.setdefault(one[1:], set()).add(token)
            found.update(inner for inner in given if inner[0] != GIVEN)
            left += [inner for inner in given if inner[0] == GIVEN and inner not in left]
            if self.last and (not given or self.got(self.free, one[1])):
                found.add(UNKNOWN)
        found = self.rooted(found)
        if len(sites_of(found)) > MOST:
            self.crowds.append(sites_of(found))
            return found, left[1:]
        self.closed[token] = self.thinned(found, token), left[1:]
        return self.closed[token]
