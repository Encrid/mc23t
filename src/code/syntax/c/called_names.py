# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""called_names takes from 1 syntax tree each function with its calls, and each
place that keeps the address of a function.

A call through a table or a parameter does not name its function. So this file
tells which addresses each place gets, and the check joins the trees.

key_of      2 files can each have a static function with 1 name, so the file
            that declares it is a part of its key.
whole_name  The language gives an operator its name, so 2 types can have the
            same one. Its types are a part of the name.
Reader      functions has the path, the name, if it is static, the place, its
            direct calls and its calls through a value. Keys are the keys of
            the functions by the id of clang. The calls in the value of a
            variable run before main, so no function has them.
            An address that a function names counts as a call of it, since
            the function that gets it can call it at once. If it names its own
            one, the call is OWN. A comparison gives it to nobody,
            but a call in the comparison is a call.
flows       A place and the values that come into it. A value is the key of a
            function after `f:`, a place, the result of a call after `r`, or
            UNKNOWN.
passes      A call that gives an address as an argument: the called values, the
            number of the argument, its values, the caller and the place.
slot_of     A field has 1 place for all objects of its type, by the type and by
            its number. An array has 1 place for all its elements. The id of
            the field leads to its type, since the text of a pointer can hold
            only a second name of it. 2 files can each have a type with 1
            name. So the file of the type stands before it, as `file|type`.
field_owners
            The type and the number of each field, also of the system. files
            gets the file of each type of the project.
short_type  A list of values shows its type with no second name.
addresses   The names of types that are functions or pointers to them. The type
            of a pointer to such a type shows only its name.
is_address  Only a pointer to a function, or a pointer to such pointers.
values_of   What an expression can be. A cast from another type hides it.
            A copy of bytes, such as memcpy, is not followed. If a place gets 1
            function by an assignment and others by such a copy, nothing names
            the others.
THROUGH     An expression that has the value of its first part, or its address.
"""
import re

from syntax.c.code_model import offset_of, owned_name
from syntax.c.syntax_tree import children, project_path

UNKNOWN = '?'
FUNCTIONS = ('FunctionDecl', 'CXXMethodDecl', 'CXXConstructorDecl', 'CXXDestructorDecl', 'CXXConversionDecl')
OPERATOR = 'CXXOperatorCallExpr'
CALLS = ('CallExpr', 'CXXMemberCallExpr', OPERATOR)
THROUGH = ('ParenExpr', 'ConstantExpr', 'ExprWithCleanups', 'MaterializeTemporaryExpr', 'CompoundLiteralExpr',
           'ArraySubscriptExpr', 'UnaryOperator', 'SubstNonTypeTemplateParmExpr')
CASTS = ('ImplicitCastExpr', 'CStyleCastExpr', 'CXXStaticCastExpr', 'CXXReinterpretCastExpr')
SAME = ('FunctionToPointerDecay', 'LValueToRValue', 'NoOp', 'ArrayToPointerDecay', 'BuiltinFnToFnPtr')
METHOD = '<bound member function type>'
RECORDS = ('RecordDecl', 'CXXRecordDecl', 'ClassTemplateSpecializationDecl')
TYPES = ('TypedefDecl', 'TypeAliasDecl')
NAMING = (*TYPES, *RECORDS, 'ClassTemplateDecl')
OWN = ''
NAMES = ('DeclRefExpr', 'MemberExpr', 'UnresolvedLookupExpr')
COMPARES = ('==', '!=', '<', '>', '<=', '>=')
IS_FUNCTION = re.compile(r'\(\*|\)$')
NAME = re.compile(r'\w+')
IS_OPERATOR = re.compile(r'operator\b')
WORDS = re.compile(r'\b(?:const|volatile|restrict|__restrict|struct|union|class)\b|<.*>|[*&]\s*(?=[*&]|$)')


def key_of(path, name, static):
    return '%s:%s' % (path, name) if static else name


def whole_name(node):
    name = node.get('name', '')
    return name + ''.join(type_of(node).partition('(')[1:]) if IS_OPERATOR.match(name) else name


def has_body(node):
    return any(one['kind'] == 'CompoundStmt' for one in children(node))


def type_of(node):
    kind = node.get('type', {})
    return kind.get('desugaredQualType', kind.get('qualType', ''))


def short_type(node):
    return ' '.join(WORDS.sub(' ', type_of(node)).split()).rpartition('::')[2]


def named_alone(node):
    while children(node) and node['kind'] in ('ParenExpr', 'UnaryOperator', *CASTS):
        node = children(node)[0]
    return id(node)


def every_part(node):
    waiting = [node]
    while waiting:
        one = waiting.pop()
        yield one
        waiting += reversed(children(one))


def below(nodes, holders):
    found, waiting = [], list(reversed(nodes))
    while waiting:
        node = waiting.pop()
        if node['kind'] in holders:
            waiting += reversed(children(node))
        else:
            found.append(node)
    return found


def field_owners(tops, root, files):
    fields, names, places = {}, {}, {}
    for node in (part for top in tops for part in every_part(top)):
        if node['kind'] in TYPES:
            names[owned_name(node)] = node.get('name', '')
        elif node['kind'] in RECORDS:
            own = [one for one in children(node) if one['kind'] == 'FieldDecl'
                   and (one.get('name') or not one.get('isBitfield'))]
            fields.update({one['id']: (node['id'], node.get('name', ''), at) for at, one in enumerate(own)})
            places[node['id']] = project_path(node.get('loc', {}), root, None) if own else ''
    owners = {field: (name or names.get(record, ''), at) for field, (record, name, at) in fields.items()}
    files.update({owners[field][0]: places[record] for field, (record, _, _) in fields.items()})
    return owners


def named_addresses(tops):
    names = set()
    for node in (part for top in tops if top['kind'] in NAMING for part in every_part(top)):
        if node['kind'] in TYPES and (IS_FUNCTION.search(type_of(node)) or names & {*NAME.findall(type_of(node))}):
            names.add(node.get('name', ''))
    return names


class Reader:
    def __init__(self, root, keys, tops):
        self.root, self.keys, self.addresses = root, keys, named_addresses(tops)
        self.functions, self.flows, self.passes, self.places, self.files = [], [], [], {}, {}
        self.fields = field_owners([top for top in tops if top['kind'] in NAMING], root, self.files)

    def is_address(self, node):
        text = type_of(node)
        return '(*' in text or not self.addresses.isdisjoint(NAME.findall(text))

    def declared(self, top):
        self.fields.update({} if top['kind'] in NAMING else field_owners([top], self.root, self.files))
        for node in every_part(top):
            kind = node['kind']
            if kind == 'VarDecl':
                path = project_path(node.get('loc', {}), self.root, None)
                name, shared = node.get('name', ''), node is top and not is_static(node)
                self.places[node['id']] = 'v:' + (name if shared else '%s:%d:%s' % (path, offset_of(node), name))
            elif kind in FUNCTIONS and node.get('id') in self.keys:
                for at, one in enumerate(one for one in children(node) if one['kind'] == 'ParmVarDecl'):
                    self.places[one['id']] = 'p:%s:%d' % (self.keys[node['id']][0], at)

    def slot_of(self, node):
        base = children(node)
        owner, at = self.fields.get(node.get('referencedMemberDecl'), ('', node.get('name', '')))
        return self.slot(owner or (short_type(base[0]) if base else ''), at)

    def slot(self, owner, at):
        return 's:%s|%s.%s' % (self.files.get(owner, ''), owner, at)

    def values_of(self, node):
        whole = []
        waiting = [(node, whole)]
        while waiting:
            one, found = waiting.pop()
            kind, parts, to = one['kind'], children(one), one.get('referencedDecl', {})
            if kind in CASTS:
                cast = one.get('castKind')
                if cast in SAME or cast == 'BitCast' and self.is_address(parts[-1]):
                    waiting.append((parts[-1], found))
                elif cast != 'NullToPointer':
                    found.append(UNKNOWN)
            elif kind in THROUGH and parts:
                waiting.append((parts[0], found))
            elif kind == 'DeclRefExpr' and to.get('kind') in FUNCTIONS:
                found.append('f:' + self.key(to)[0])
            elif kind == 'DeclRefExpr':
                found.append(self.places.get(to.get('id'), 'v:' + to.get('name', '')))
            elif kind == 'MemberExpr':
                known = self.keys.get(one.get('referencedMemberDecl'))
                method = known or type_of(one) == METHOD and (one.get('name', ''),)
                found.append('f:' + method[0] if method else self.slot_of(one))
            elif kind == 'UnresolvedLookupExpr':
                found += ['f:' + self.key(each)[0] for each in one.get('lookups', [])] or [UNKNOWN]
            elif kind == 'ConditionalOperator':
                waiting += [(part, found) for part in parts[1:]]
            elif kind == 'BinaryOperator' and one.get('opcode') in (',', '='):
                waiting.append((parts[-1], found))
            elif kind == 'BinaryOperator':
                waiting += [(part, found) for part in parts if self.is_address(part)]
            elif kind in CALLS and parts:
                found.append(['r', []])
                waiting.append((parts[0], found[-1][1]))
            elif kind not in ('ImplicitValueInitExpr', 'CXXNullPtrLiteralExpr', 'GNUNullExpr'):
                found.append(UNKNOWN)
        return whole

    def key(self, to):
        return self.keys.get(to.get('id'), (whole_name(to), whole_name(to)))[:2]

    def put(self, place, node):
        waiting = [node]
        while waiting:
            one = waiting.pop()
            while one['kind'] in ('CompoundLiteralExpr', 'ParenExpr', 'ConstantExpr', 'ExprWithCleanups'):
                one = children(one)[0]
            if one['kind'] == 'InitListExpr' and (type_of(one).endswith(']') or self.is_address(one)):
                waiting += children(one)
            elif self.is_address(one):
                values = self.values_of(one)
                self.flows += [[place, values]] if values else []

    def read(self, top, caller=''):
        self.calls, self.through = [], []
        compared, direct = set(), set()
        for node in every_part(top):
            kind, parts, to = node['kind'], children(node), node.get('referencedDecl', {})
            if kind in NAMES and id(node) in compared:
                continue
            if kind == 'BinaryOperator' and node.get('opcode') in COMPARES:
                compared |= {named_alone(one) for one in parts}
            elif kind == 'DeclRefExpr' and to.get('kind') in FUNCTIONS:
                key, name = self.key(to)
                self.calls.append([key, OWN if key == caller and id(node) not in direct else name, offset_of(node)])
            elif kind == 'MemberExpr' and node.get('referencedMemberDecl') in self.keys:
                self.calls.append([*self.keys[node['referencedMemberDecl']][:2], offset_of(node)])
            elif kind == 'UnresolvedLookupExpr':
                self.calls += [[*self.key(one), offset_of(node)] for one in node.get('lookups', [])]
            elif kind == 'VarDecl' and parts:
                for one in parts:
                    self.put(self.places[node['id']], one)
            elif kind == 'InitListExpr' and not type_of(node).endswith(']'):
                for at, one in enumerate(parts):
                    owner, at = self.fields.get(node.get('field', {}).get('id'), ('', at))
                    self.put(self.slot(owner or short_type(node), at), one)
            elif kind == 'BinaryOperator' and node.get('opcode') == '=':
                for place in self.values_of(parts[0]) if self.is_address(parts[0]) else ():
                    self.put(place, parts[1])
            elif kind == 'ReturnStmt' and parts:
                self.put('r:' + caller, parts[0])
            elif kind in CALLS and parts:
                direct.add(named_alone(parts[0]))
                self.called(node, parts, caller)

    def called(self, node, parts, caller):
        values = self.values_of(parts[0])
        if any(one[:2] != 'f:' for one in values) or not values:
            self.through.append([offset_of(node), values])
        first = 2 if node['kind'] == OPERATOR and is_member(parts[0]) else 1
        for at, one in enumerate(parts[first:]):
            given = self.values_of(one) if self.is_address(one) else []
            if given:
                self.passes.append([values, at, given, caller, offset_of(node)])

    def function(self, node, path, static):
        key, name = self.keys[node['id']][:2]
        self.read(node, key)
        self.functions.append([path, name, static, offset_of(node), self.calls, self.through])

    def facts(self):
        return {'functions': self.functions, 'flows': self.flows, 'passes': self.passes}


def is_member(node):
    return any(one.get('referencedDecl', {}).get('kind') == 'CXXMethodDecl' for one in every_part(node))


def is_static(node):
    return node.get('storageClass') == 'static'


def calls_in(root, _, tree):
    nodes = [node for node in children(tree) if not node.get('isImplicit')]
    paths = {node['id']: project_path(node.get('loc', {}), root) for node in nodes if 'id' in node}
    keys = {}
    for node in nodes:
        if node['kind'] == 'FunctionDecl':
            keys[node['id']] = keys.get(node.get('previousDecl'), (
                key_of(paths[node['id']], node.get('name', ''), is_static(node)), node.get('name', '')))
    reader = Reader(root, keys, nodes)
    ours = [node for node in nodes if paths.get(node.get('id'))]
    for node in ours:
        reader.declared(node)
    for node in ours:
        if node['kind'] == 'VarDecl':
            reader.read(node)
        elif node['kind'] == 'FunctionDecl' and has_body(node):
            reader.function(node, paths[node['id']], keys[node['id']][0] != node['name'])
    return reader.facts()
