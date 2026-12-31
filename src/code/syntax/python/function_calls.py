# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""function_calls reads which function of Python uses which other one, from the
place that declares each name.

A function has a key: its file, and its name with the names around it.

Scope       A function, a class or a file, with what each name means there.
bound_in    A name that a function sets has no meaning from outside there.
own_nodes   The parts of a function, without those of a function or a class in
            it. These have their own row.
held_of     A name of the module can hold functions, as a table does. So can a
            name with a lambda. Such a name uses all that its value has. A call
            in the value ran before the name was there, so it does not count.
kinds_of    The class of an object, if each line that sets the name makes an
            object of this same class.
used_by     A function that is only given to another one counts too, since that
            one can call it.
targets_of  What a name means. A class means its `__init__`. The object `self`
            can be of a class below, so a function there counts too. If no
            line shows the class of an object, there is no key.
function_circles
            The functions that can reach themselves. Each circle is 1 row, and
            its first function in the file gives the line.
"""
import ast
import dataclasses

FUNCTIONS = ast.FunctionDef, ast.AsyncFunctionDef
SCOPES = (*FUNCTIONS, ast.ClassDef)
START, NOTHING = '__init__', (None, None)


@dataclasses.dataclass(frozen=True)
class Scope:
    key: tuple
    node: object
    names: dict
    kinds: dict
    owner: tuple


def own_nodes(top):
    left = list(ast.iter_child_nodes(top))
    while left:
        node = left.pop()
        yield node
        if not isinstance(node, SCOPES):
            left += ast.iter_child_nodes(node)


def file_of(name, paths):
    end = name.replace('.', '/') + '.py'
    return next((path for path in paths if path == end or path.endswith('/' + end)), None)


def modules_in(nodes, paths):
    found = {}
    for node in nodes:
        for alias in node.names if isinstance(node, (ast.Import, ast.ImportFrom)) else []:
            above = file_of(node.module or '', paths) if isinstance(node, ast.ImportFrom) else None
            whole = '%s.%s' % (node.module, alias.name) if isinstance(node, ast.ImportFrom) else alias.name
            found[alias.asname or alias.name] = (above, alias.name) if above else (file_of(whole, paths), None)
    return found


def bound_in(top):
    if not isinstance(top, FUNCTIONS):
        return set()
    given = {node.arg for node in ast.walk(top.args) if isinstance(node, ast.arg)}
    return given | {node.id for node in own_nodes(top)
                    if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}


def set_values(nodes):
    for node in nodes:
        for target in node.targets if isinstance(node, ast.Assign) else []:
            pairs = [(target, node.value)]
            if isinstance(target, ast.Tuple) and isinstance(node.value, ast.Tuple):
                pairs = zip(target.elts, node.value.elts)
            yield from pairs
        if isinstance(node, ast.withitem) and node.optional_vars:
            yield node.optional_vars, node.context_expr


def held_of(scope):
    whole = isinstance(scope.node, ast.Module)
    return {target.id: value for target, value in set_values(own_nodes(scope.node))
            if isinstance(target, ast.Name) and (whole or isinstance(value, ast.Lambda))}


def called_first(value):
    if isinstance(value, ast.Lambda):
        return set()
    return {node.func for node in ast.walk(value) if isinstance(node, ast.Call)}


class Calls:
    def __init__(self, trees):
        self.paths, self.nodes, self.members, self.scopes, self.fields = trees, {}, {}, {}, {}
        for path, tree in trees.items():
            self.read_scopes(Scope((path, ''), tree, modules_in(ast.walk(tree), trees), {}, None))
        self.bases = {key: self.above(key) for key, node in self.nodes.items() if isinstance(node, ast.ClassDef)}
        for scope in self.scopes.values():
            if isinstance(scope.node, ast.ClassDef):
                self.fields[scope.key] = self.fields_of(scope)
        for scope in self.scopes.values():
            scope.kinds.update(self.kinds_of(scope))
        held = [(scope, key, value) for scope in self.scopes.values() for key, value in self.held_in(scope)]
        self.nodes.update({key: value for _, key, value in held})
        self.uses = {scope.key: self.used_by(scope, own_nodes(scope.node)) for scope in self.scopes.values()
                     if isinstance(scope.node, FUNCTIONS)}
        for scope, key, value in held:
            self.uses[key] = self.used_by(scope, ast.walk(value), called_first(value))

    def read_scopes(self, top):
        left = [top]
        while left:
            scope = left.pop()
            start = scope.key[1] + '.' if scope.key[1] else ''
            inner = {node: (scope.key[0], start + node.name) for node in own_nodes(scope.node)
                     if isinstance(node, SCOPES)}
            mine = {node.name: key for node, key in inner.items()}
            in_class = isinstance(scope.node, ast.ClassDef)
            held = {} if in_class else {name: (scope.key[0], start + name) for name in held_of(scope)}
            self.members[scope.key] = {**held, **mine}
            bound = bound_in(scope.node)
            around = {name: key for name, key in scope.names.items() if name not in bound}
            names = around if in_class else {**around, **held, **mine}
            self.nodes[scope.key] = scope.node
            self.scopes[scope.key] = dataclasses.replace(scope, names=names)
            left += [Scope(key, node, names, {}, scope.key if in_class else scope.owner)
                     for node, key in inner.items()]

    def held_in(self, scope):
        if isinstance(scope.node, ast.ClassDef):
            return []
        return [(self.members[scope.key][name], value) for name, value in held_of(scope).items()
                if not isinstance(self.nodes.get(self.members[scope.key][name]), SCOPES)]

    def made_by(self, value, scope):
        if not isinstance(value, ast.Call):
            return None
        key = self.named(value.func, scope)
        return key if isinstance(self.nodes.get(key), ast.ClassDef) else None

    def kinds_of(self, scope):
        return self.one_kind([(target.id, self.made_by(value, scope))
                              for target, value in set_values(own_nodes(scope.node)) if isinstance(target, ast.Name)])

    def fields_of(self, scope):
        inner = [one for one in self.scopes.values() if one.owner == scope.key]
        return self.one_kind([(target.attr, self.made_by(value, one)) for one in inner
                              for target, value in set_values(own_nodes(one.node))
                              if isinstance(target, ast.Attribute) and ast.unparse(target.value) == 'self'])

    @staticmethod
    def one_kind(rows):
        found = {}
        for name, kind in rows:
            found.setdefault(name, set()).add(kind)
        return {name: next(iter(kinds)) for name, kinds in found.items() if len(kinds) == 1}

    def above(self, owner):
        found = []
        for base in getattr(self.nodes.get(owner), 'bases', []):
            path, name = self.place_of(base, self.scopes[owner])
            key = self.members.get((path, name), {}).get(base.attr) if isinstance(base, ast.Attribute) else (path, name)
            found += [key] if key in self.nodes else []
        return found

    def below(self, owner):
        found, left = [], [owner]
        while left and owner:
            one = left.pop()
            found += [one] if one not in found else []
            left += [key for key, above in self.bases.items() if one in above and key not in found]
        return found[1:]

    def member(self, owner, name):
        left, seen = [owner], set()
        while left:
            one = left.pop()
            if name in self.members.get(one, {}):
                return self.members[one][name]
            left += [] if one in seen else reversed(self.bases.get(one, []))
            seen.add(one)
        return None

    @staticmethod
    def place_of(node, scope):
        name = node.value if isinstance(node, ast.Attribute) else node
        path, inside = scope.names.get(name.id) or NOTHING if isinstance(name, ast.Name) else NOTHING
        return path, inside or ''

    def named(self, node, scope):
        if isinstance(node, ast.Name):
            return scope.names.get(node.id)
        return self.member(self.place_of(node, scope), node.attr) if isinstance(node, ast.Attribute) else None

    def start_kind(self, node, scope):
        if isinstance(node, ast.Call) and ast.unparse(node) == 'super()':
            return next(iter(self.bases.get(scope.owner, [])), None)
        if not isinstance(node, ast.Name):
            return self.made_by(node, scope)
        around = scope.key
        while node.id not in self.scopes[around].kinds and around[1]:
            around = around[0], around[1].rpartition('.')[0]
        return scope.owner if node.id == 'self' else self.scopes[around].kinds.get(node.id)

    def kind_of(self, node, scope):
        names = []
        while isinstance(node, ast.Attribute):
            names.append(node.attr)
            node = node.value
        kind = self.start_kind(node, scope)
        for name in reversed(names):
            kind = self.fields.get(kind, {}).get(name)
        return kind

    def targets_of(self, node, scope):
        if isinstance(node, ast.Name):
            key, holder, name = scope.names.get(node.id), node, '__call__'
        elif not isinstance(node, ast.Attribute):
            return set()
        else:
            key, holder, name = self.named(node, scope), node.value, node.attr
        kind = None if key else self.kind_of(holder, scope)
        same = isinstance(holder, ast.Name) and holder.id == 'self'
        keys = [key, *(self.member(one, name) for one in [kind, *(self.below(kind) if same else [])])]
        return {self.meant(one) for one in keys} - {None}

    def meant(self, key):
        node = self.nodes.get(key)
        return self.member(key, START) if isinstance(node, ast.ClassDef) else \
            None if node is None or isinstance(node, ast.Module) else key

    def used_by(self, scope, nodes, first=()):
        nodes = [node for node in nodes if isinstance(node, (ast.Name, ast.Attribute)) and node not in first
                 and isinstance(node.ctx, ast.Load)]
        starts = {node.value for node in nodes if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)}
        return {key for node in nodes if node not in starts for key in self.targets_of(node, scope)}


def reached_from(key, uses):
    seen, left = set(), [*uses[key]]
    while left:
        one = left.pop()
        if one not in seen:
            seen.add(one)
            left += uses.get(one, ())
    return seen


def function_circles(calls):
    reached = {key: reached_from(key, calls.uses) for key in calls.uses}
    found = {frozenset(one for one in seen if key in reached.get(one, ())) for key, seen in reached.items()
             if key in seen}
    return sorted(sorted(circle, key=lambda key: calls.nodes[key].lineno) for circle in found)
