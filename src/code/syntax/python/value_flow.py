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
stores      The steps that put a value into a place or a table.
in_time     A line has no value that only later lines of its own function put
            there. But the next run can still find it. So `late` has each step
            that lost a value, and no one asks here if the place is new.
with_later  The same flow, but these values stay. What only they show is
            counted and never silent, so no reader has to know about it. A
            wrong answer of is_later can only make a count of a fault. Only
            sets get values. A table with lists is always made again as a
            whole, so the first flow stays as it is.
here        The step that asks for a value now. A reader that comes after the
            flow sets it too. So it asks from the line that it reads.
is_later    The order of 2 lines says nothing if a loop has both. A generator
            can run later than its line. A call can give what it just put.
standing    The body of a class runs at the line of the class. So does a lambda
            that its own line calls or takes for a decorator, if it is no
            generator. So their lines also stand in the function around them.
homes       The function that makes the table. There the table holds what this
            call gives it, and each other place sees the values of all calls.
GIVEN       An argument has the value of its call. The function that gives it
            answers for it, so a circle needs no guess about the other calls.
SELF        The object of a method can be of a class below too. The type of an
            argument says the same.
key_rows    The keys of a table, apart from all that it holds. A loop over a
            table gives its keys alone.
begun       The fields that the `__init__` of a class sets. Each object has
            them.
UNKNOWN     A value that no line shows. The last round gives it to each part of
            the code that has no value. Each call on it is counted.
ONE_OF      The field of each object has 1 of these functions, and no line
            shows which one.
OPEN        A value with 1 of these can be an object that no line shows. So it
            proves no call.
THEIRS      Python states that this object is one of its own, and not of which
            class. All that only nobody knows is UNKNOWN.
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
import copy
import dataclasses
import heapq
import io

from syntax.python.class_orders import class_orders
from syntax.python.scopes import (
    INNER, PYTHON, fields_begun, found_by, imports_in, is_generator, loop_names, names_defined, names_of_scope,
    scope_nodes)

UNKNOWN, NONE, THEIRS, NOTHING = ('unknown',), ('none',), ('made', 'an object of Python', None), frozenset()
FUNCTION, OURS, OBJECT, SELF, SUPER = 'function', 'class', 'object', 'self', 'super'
MODULE, LIBRARY, MADE, BOUND, GIVEN = 'module', 'library', 'made', 'bound', 'given'
ONE_OF = ('one of them',)
OPEN = {UNKNOWN, THEIRS, ONE_OF}
ANY, RUN_IT, CAN_RUN, HELD = ('any method',), ('__call__',), ('a call',), ('what it holds',)
SITED, KEPT, MOST, LARGE = (MADE, BOUND), (FUNCTION, OURS, OBJECT, SELF, GIVEN, LIBRARY, NONE[0], ONE_OF[0]), 8, 24
PUT, LOOPS = (FUNCTION, OURS, OBJECT, SELF, GIVEN), (ast.For, ast.AsyncFor, ast.While, ast.comprehension)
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
        self.ordered, self.here, self.late = True, None, set()
        self.nodes, self.scopes, self.inner, self.steps, self.acts = {}, {}, {}, [], acts
        self.types, self.parents, self.keys, self.files, self.homes, self.reader = {}, {}, {}, {}, {}, None
        self.dotted, self.renamed, self.numbers, self.begun = {}, {}, {}, {}
        self.stated = {'__call__'}.union(*map(names_defined, trees.values()))
        self.magic = tuple(sorted(name for name in self.stated if name[:2] == name[-2:] == '__' or name in SHARED))
        self.now, self.later, self.queued, self.at, self.tabled = [], set(), set(), 0, set()
        for path, tree in trees.items():
            self.files.update((alias, found_by(path, node, alias, trees)) for node, alias in imports_in(tree))
            self.dotted[path] = {alias.name: self.files[alias][0] for node, alias in imports_in(tree)
                                 if isinstance(node, ast.Import) and not alias.asname}
            self.read_scopes(path, tree)
        self.emptied()
        self.classes_set({})
        self.filled(self.first_steps())
        self.ended()

    def ended(self):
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
        self.stores = {}
        self.blind, self.kinds, self.key_rows, self.runs, self.can_run, self.begun_with = {}, {}, {}, {}, {}, {}
        self.asked, self.changed, self.mixed, self.wide, self.unsure = set(), set(), set(), set(), set()
        self.last, self.noted, self.added, self.crowds, self.closers = False, {}, {}, [], {}

    def classes_set(self, bases):
        owners = [key for key, node in self.nodes.items() if isinstance(node, ast.ClassDef)]
        self.found, self.bases, self.looks, self.theirs, self.backs = {}, bases, {}, {}, {}
        self.orders, self.below = class_orders(owners, bases), {key: [] for key in owners}
        for key, orders in self.orders.items():
            for one in dict.fromkeys(above for order in orders for above in order if above[0] != PYTHON):
                self.below[one].append(key)

    def with_later(self):
        other, places = copy.copy(self), {}
        for name, table in vars(self).items():
            if isinstance(table, (dict, set)):
                one = {*table} if isinstance(table, set) else {
                    key: {*value} if isinstance(value, set) else value for key, value in table.items()}
                setattr(other, name, one)
                places[id(table)] = id(one)
        other.readers = {(places[table], key): steps for (table, key), steps in other.readers.items()}
        other.ordered, other.noted, other.added, other.crowds = False, {}, {}, []
        other.filled(self.late)
        other.ended()
        return other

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
            if any(isinstance(one, ast.Attribute) and one.attr == '__dict__' for one in nodes):
                self.tabled.add(owner)
            if isinstance(getattr(around, 'node', None), ast.ClassDef):
                self.begun.setdefault(around.key, set()).update(fields_begun(node))
            if not isinstance(node, ast.Lambda):
                self.nodes[key] = node
                self.scopes[key] = scope
            every = (*nodes, *(ast.walk(node.args) if hasattr(node, 'args') else ()))
            self.homes.update(dict.fromkeys(every, key))
            self.numbered(every)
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
                self.at = self.here = heapq.heappop(self.now)
                self.queued.discard(self.at)
                self.asked, self.changed = set(), set()
                scope, node, act = self.steps[self.at]
                self.reader = scope.key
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
        if table is self.places or table is self.contents:
            self.note(self.stores, key, {(one, self.at) for one in values if one[0] in PUT})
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

    def in_time(self, key, values):
        steps = {}
        for one, at in self.got(self.stores, key):
            steps.setdefault(one, []).append(at)
        later = {one for one, every in steps.items() if one in values and all(map(self.is_later, every))}
        self.late.update([self.here] if later else ())
        return values - later if self.ordered else values

    def standing(self, at):
        scope, node, _ = self.steps[at]
        found = [(scope, node)]
        while self.runs_at_once(scope.node):
            scope, node = scope.around, scope.node
            found.append((scope, node))
        return found

    def runs_at_once(self, top):
        above = self.parents.get(top)
        return isinstance(top, ast.ClassDef) or not is_generator(top) and (
            getattr(above, 'func', None) is top or top in getattr(above, 'decorator_list', ()))

    def is_later(self, at):
        if self.here in (None, at):
            return False
        made = {scope.key: node for scope, node in self.standing(at)}
        levels = [(made.get(scope.key), scope, self.around(node, scope)) for scope, node in self.standing(self.here)]
        both = [(reads, self.around(one, scope)) for one, scope, reads in levels if one not in (None, scope.node)]
        if not both or any(isinstance(one, ast.GeneratorExp) for *_, reads in levels for one in reads) or any(
                isinstance(one, LOOPS) and one in puts for reads, puts in both for one in reads):
            return False
        reads, puts = both[0]
        first, last = (next((one for one in every if isinstance(one, ast.stmt)), every[-1]) for every in (reads, puts))
        return puts[0] in reads or (first.lineno, first.col_offset) < (last.lineno, last.col_offset)

    def around(self, node, scope):
        found = [node]
        while found[-1] in self.parents and self.parents[found[-1]] is not scope.node:
            found.append(self.parents[found[-1]])
        return found

    def root(self, site):
        above = self.joined_to.get(site)
        if above is None or above not in self.joined_to:
            return above or site
        passed = [site]
        while passed[-1] in self.joined_to:
            passed.append(self.joined_to[passed[-1]])
        self.joined_to.update(dict.fromkeys(passed[:-1], passed[-1]))
        return passed[-1]

    def home_of(self, site):
        while isinstance(site, tuple):
            site = site[0]
        return self.homes.get(site)

    def held(self, site):
        site = self.root(site)
        scope = self.inner.get(self.home_of(site)) if site not in self.mixed else None
        values = self.got(self.contents, site)
        values = values if site in self.mixed else self.in_time(site, values)
        return self.seen(values, scope if scope and scope.key == self.reader else None)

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
                    for table in (self.contents, self.key_rows):
                        self.changed.update(((id(table), first), (id(table), other)))
                        table[first] = table.pop(other, NOTHING) | table.pop(first, NOTHING)
        self.mixed.update(self.root(site) for sites in groups for site in sites)

    def fill(self, site, values):
        self.add(self.contents, self.root(site), values)

    def fill_keys(self, site, values):
        self.add(self.key_rows, self.root(site), self.seen(values, None))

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
