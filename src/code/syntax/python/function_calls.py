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
            object of this same class. A class of Python has only its name.
found_by    An import can start from the folder of its file. A name can also
            come from the __init__.py of a folder, before a file of that name.
followed    A file can give a name that it has from another file.
used_by     A function that is only given to another one counts too, since that
            one can call it.
targets_of  What a name means. A class means its `__init__`. The object `self`
            can be of a class below, so a function there counts too. If no
            line shows the class of an object, there is no key.
CLASS       A class of Python, or 1 of its functions with a small letter that
            make an object.
guessed     A call on such an object can go to each class of ours that has a
            method with this name. No call is left out in silence.
function_circles
            The functions that can reach themselves. Each circle is 1 row, and
            its first function in the file gives the line. If it needs a guess,
            the row has the calls that no line explains.
"""
import ast
import builtins
import collections
import dataclasses
import re

FUNCTIONS = ast.FunctionDef, ast.AsyncFunctionDef
SCOPES = (*FUNCTIONS, ast.ClassDef)
CLASS = re.compile(r'(?:^|\.)([A-Z][A-Za-z]*|(de)?compressobj|popen|signature)$')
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


def imports_in(top):
    for node in ast.walk(top):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            yield from ((node, alias) for alias in node.names)


def file_of(folder, name, paths):
    whole = '/'.join([*folder, *filter(None, name.split('.'))])
    ends = [whole + '.py', whole + '/__init__.py'] if whole else []
    return next((path for end in ends for path in paths
                 if path == end or not folder and path.endswith('/' + end)), None)


def found_by(path, node, alias, trees):
    if isinstance(node, ast.Import):
        return file_of([], alias.name, trees), None
    folder = path.split('/')[:-node.level] if node.level else []
    inner = file_of(folder, '%s.%s' % (node.module or '', alias.name), trees)
    above = file_of(folder, node.module or '', trees)
    return (above, alias.name) if above and (not inner or alias.name in names_there(trees[above])) else (inner, None)


def modules_in(path, trees):
    return {alias.asname or alias.name: found_by(path, node, alias, trees) for node, alias in imports_in(trees[path])}


def names_there(tree):
    return {node.name for node in own_nodes(tree) if isinstance(node, SCOPES)} | {
        node.id for node in own_nodes(tree) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)} | {
        alias.asname or alias.name for _, alias in imports_in(tree)}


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


def library_pair(node, alias):
    if isinstance(node, ast.ImportFrom):
        return alias.asname or alias.name, '%s%s.%s' % ('.' * node.level, node.module or '', alias.name)
    if alias.asname:
        return alias.asname, alias.name
    first = alias.name.split('.')[0]
    return first, first


class Calls:
    def __init__(self, trees):
        self.libraries = {path: dict(library_pair(*one) for one in imports_in(tree)) for path, tree in trees.items()}
        self.paths, self.nodes, self.members, self.scopes, self.fields = trees, {}, {}, {}, {}
        self.having = collections.defaultdict(list)
        for path, tree in trees.items():
            self.read_scopes(Scope((path, ''), tree, modules_in(path, trees), {}, None))
        for scope in self.scopes.values():
            scope.names.update({name: self.followed(key) for name, key in scope.names.items()})
        firsts = {name.split('.')[0] for names in self.libraries.values() for name in names.values()} - {''}
        self.modules = tuple(sorted(first for first in firsts if not file_of([], first, trees)))
        self.bases = {key: self.above(key) for key, node in self.nodes.items() if isinstance(node, ast.ClassDef)}
        for scope in self.scopes.values():
            if isinstance(scope.node, ast.ClassDef):
                self.fields[scope.key] = self.fields_of(scope)
        for scope in self.scopes.values():
            scope.kinds.update(self.kinds_of(scope))
        held = [(scope, key, value) for scope in self.scopes.values() for key, value in self.held_in(scope)]
        self.nodes.update({key: value for _, key, value in held})
        for key in [key for key, node in self.nodes.items() if isinstance(node, ast.ClassDef)]:
            for name, inner in self.members[key].items():
                self.having[name].append(self.meant(inner))
        rows = [(scope, scope.key, list(own_nodes(scope.node)), ()) for scope in self.scopes.values()
                if isinstance(scope.node, FUNCTIONS)]
        rows += [(scope, key, list(ast.walk(value)), called_first(value)) for scope, key, value in held]
        self.uses = {key: self.used_by(scope, nodes, first) for scope, key, nodes, first in rows}
        self.guesses = {key: self.guessed(scope, nodes, first) for scope, key, nodes, first in rows}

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

    def followed(self, key):
        seen = set()
        while key[0] and key[1] and key not in seen and key[1] not in self.members[key[0], '']:
            seen.add(key)
            key = self.scopes[key[0], ''].names.get(key[1], key)
        return key

    def held_in(self, scope):
        if isinstance(scope.node, ast.ClassDef):
            return []
        return [(self.members[scope.key][name], value) for name, value in held_of(scope).items()
                if not isinstance(self.nodes.get(self.members[scope.key][name]), SCOPES)]

    def made_by(self, value, scope):
        if not isinstance(value, ast.Call):
            return None
        key = self.named(value.func, scope)
        first, _, rest = ast.unparse(value.func).partition('.')
        if not key and CLASS.search(rest) and first in self.libraries[scope.key[0]]:
            return '%s.%s' % (self.libraries[scope.key[0]][first], rest)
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
        path, inside = scope.names.get(ast.unparse(name)) or NOTHING
        return path, inside or ''

    def named(self, node, scope):
        if isinstance(node, ast.Name):
            return scope.names.get(node.id)
        return self.member(self.place_of(node, scope), node.attr) if isinstance(node, ast.Attribute) else None

    def library_name(self, node, scope):
        words = ast.unparse(node).split('.')
        whole = self.libraries[scope.key[0]].get(words[0])
        starts = ['.'.join(words[:count]) for count in range(1, len(words) + 1)]
        ours = any(scope.names.get(start, NOTHING)[0] for start in starts)
        if ours or self.kind_of(ast.Name(words[0]), scope) or not all(word.isidentifier() for word in words):
            return None
        return '.'.join([whole, *words[1:]]) if whole else words[0] if hasattr(builtins, words[0]) else None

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

    def guessed(self, scope, nodes, first):
        calls = [node.func for node in nodes if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                 and node.func not in first and ast.unparse(node.func.value) != 'super()']
        left = [node for node in calls if not self.targets_of(node, scope) and not self.kind_of(node.value, scope)
                and not self.library_name(node, scope)]
        return {key: ast.unparse(node) for node in left for key in self.having.get(node.attr, ())}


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
    return sorted((sorted(circle, key=lambda key: calls.nodes[key].lineno), texts)
                  for circle, texts in {**guessed, **sure}.items())
