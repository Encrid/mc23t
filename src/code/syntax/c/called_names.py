# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""called_names takes from 1 syntax tree each function with its calls, and each
place that keeps the address of a function.

A call through a table or a parameter does not name its function. So this file
tells which addresses each place gets, and the check joins the trees.

key_of      2 files can each have a static function with 1 name, so the file
            that declares it is a part of its key.
Reader      functions has the path, the name, if it is static, the place, its
            direct calls and its calls through a value. Keys are the keys of
            the functions by the id of clang. The calls in the value of a
            variable run before main, so no function has them.
            An address that a function names counts as a call of it.
flows       A place and the values that come into it. A value is the key of a
            function after `f:`, a place, the result of a call after `r`, or
            UNKNOWN.
passes      A call that gives an address as an argument: the called values, the
            number of the argument, its values, the caller and the place.
slot_of     A field has 1 place for all objects of its type, by the type and by
            its number. An array has 1 place for all its elements.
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

from syntax.c.code_model import offset_of
from syntax.c.syntax_tree import children, project_path

UNKNOWN = '?'
FUNCTIONS = ('FunctionDecl', 'CXXMethodDecl', 'CXXConstructorDecl', 'CXXDestructorDecl', 'CXXConversionDecl')
CALLS = ('CallExpr', 'CXXMemberCallExpr')
THROUGH = ('ParenExpr', 'ConstantExpr', 'ExprWithCleanups', 'MaterializeTemporaryExpr', 'CompoundLiteralExpr',
           'ArraySubscriptExpr', 'UnaryOperator', 'SubstNonTypeTemplateParmExpr')
CASTS = ('ImplicitCastExpr', 'CStyleCastExpr', 'CXXStaticCastExpr', 'CXXReinterpretCastExpr')
SAME = ('FunctionToPointerDecay', 'LValueToRValue', 'NoOp', 'ArrayToPointerDecay', 'BuiltinFnToFnPtr')
METHOD = '<bound member function type>'
RECORDS = ('RecordDecl', 'CXXRecordDecl', 'ClassTemplateSpecializationDecl')
TYPES = ('TypedefDecl', 'TypeAliasDecl')
NAMING = (*TYPES, *RECORDS)
IS_FUNCTION = re.compile(r'\(\*|\)$')
NAME = re.compile(r'\w+')
WORDS = re.compile(r'\b(?:const|volatile|restrict|__restrict|struct|union|class)\b|<.*>|[*&]\s*(?=[*&]|$)')


def key_of(path, name, static):
    return '%s:%s' % (path, name) if static else name


def has_body(node):
    return any(one['kind'] == 'CompoundStmt' for one in children(node))


def type_of(node):
    kind = node.get('type', {})
    return kind.get('desugaredQualType', kind.get('qualType', ''))


def owner_type(node):
    return ' '.join(WORDS.sub(' ', type_of(node)).split())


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


def named_addresses(tops):
    names = set()
    for node in (part for top in tops if top['kind'] in NAMING for part in every_part(top)):
        if node['kind'] in TYPES and (IS_FUNCTION.search(type_of(node)) or names & {*NAME.findall(type_of(node))}):
            names.add(node.get('name', ''))
    return names


class Reader:
    def __init__(self, root, keys, tops):
        self.root, self.keys, self.addresses = root, keys, named_addresses(tops)
        self.functions, self.flows, self.passes, self.places, self.fields = [], [], [], {}, {}

    def is_address(self, node):
        text = type_of(node)
        return '(*' in text or not self.addresses.isdisjoint(NAME.findall(text))

    def declared(self, top):
        for node in every_part(top):
            kind = node['kind']
            if kind in RECORDS:
                fields = [one for one in children(node) if one['kind'] == 'FieldDecl'
                          and (one.get('name') or not one.get('isBitfield'))]
                self.fields.update({one['id']: at for at, one in enumerate(fields)})
            elif kind == 'VarDecl':
                path = project_path(node.get('loc', {}), self.root, None)
                name, shared = node.get('name', ''), node is top and not is_static(node)
                self.places[node['id']] = 'v:' + (name if shared else '%s:%d:%s' % (path, offset_of(node), name))
            elif kind in FUNCTIONS and node.get('id') in self.keys:
                for at, one in enumerate(one for one in children(node) if one['kind'] == 'ParmVarDecl'):
                    self.places[one['id']] = 'p:%s:%d' % (self.keys[node['id']][0], at)

    def slot_of(self, node):
        base = children(node)
        at = self.fields.get(node.get('referencedMemberDecl'), node.get('name', ''))
        return 's:%s.%s' % (owner_type(base[0]) if base else '', at)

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
        return self.keys.get(to.get('id'), (to.get('name', ''), to.get('name', '')))[:2]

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
        for node in every_part(top):
            kind, parts, to = node['kind'], children(node), node.get('referencedDecl', {})
            if kind == 'DeclRefExpr' and to.get('kind') in FUNCTIONS:
                self.calls.append([*self.key(to), offset_of(node)])
            elif kind == 'MemberExpr' and node.get('referencedMemberDecl') in self.keys:
                self.calls.append([*self.keys[node['referencedMemberDecl']][:2], offset_of(node)])
            elif kind == 'UnresolvedLookupExpr':
                self.calls += [[*self.key(one), offset_of(node)] for one in node.get('lookups', [])]
            elif kind == 'VarDecl' and parts:
                for one in parts:
                    self.put(self.places[node['id']], one)
            elif kind == 'InitListExpr' and not type_of(node).endswith(']'):
                for at, one in enumerate(parts):
                    self.put('s:%s.%s' % (owner_type(node), self.fields.get(node.get('field', {}).get('id'), at)), one)
            elif kind == 'BinaryOperator' and node.get('opcode') == '=':
                for place in self.values_of(parts[0]) if self.is_address(parts[0]) else ():
                    self.put(place, parts[1])
            elif kind == 'ReturnStmt' and parts:
                self.put('r:' + caller, parts[0])
            elif kind in CALLS and parts:
                self.called(node, parts, caller)

    def called(self, node, parts, caller):
        values = self.values_of(parts[0])
        if any(one[:2] != 'f:' for one in values) or not values:
            self.through.append([offset_of(node), values])
        for at, one in enumerate(parts[1:]):
            given = self.values_of(one) if self.is_address(one) else []
            if given:
                self.passes.append([values, at, given, caller, offset_of(node)])

    def function(self, node, path, static):
        key, name = self.keys[node['id']][:2]
        self.read(node, key)
        self.functions.append([path, name, static, offset_of(node), self.calls, self.through])

    def facts(self):
        return {'functions': self.functions, 'flows': self.flows, 'passes': self.passes}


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
