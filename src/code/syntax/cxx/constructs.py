# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""constructs takes from 1 syntax tree of C++ what the rules of the constructs
need: the refused constructs, the functions and their calls.

found_in    The faults, the functions and the calls of members of 1 tree. A
            header counts in each such tree, so the check removes copies.
Reader      Walks the code of the project. A template counts where it stands,
            and not in each of its copies. An implicit part is no code of ours.
in_macro    The text of a macro of others belongs to them. cxx_style reads the
            macros of the project.
IMPLICIT    An attribute or a type: cxx_style reads their words. An
            initializer is a part of its constructor.
OF_OTHERS   A construct that is allowed only for a class of an adapter.
MEMBERS     A class of an adapter has these. cxx_style checks them. The tree
            shows its base, and no mark, so the check asks the text for the
            marks.
declared    The name of a function with its namespaces. The trees of C give the
            other functions, so a cycle through both languages shows.
            A body outside of its class has the name of its first declaration.
named       A structure in a function has functions too, and so has a friend.
            They are read only in our own code. 2 functions can hold
            2 structures of the same name, so such a name counts only in its
            file. A friend is no member of the structure.
"""
from core.settings import tools_table
from syntax.c.called_names import FUNCTIONS, Reader as Calls, below, has_body, is_static, key_of, every_part, whole_name
from syntax.c.code_model import offset_of
from syntax.c.syntax_tree import children, is_macro, project_path

ALLOWED = frozenset(tools_table()['style']['cxx']['constructs'])
IMPLICIT = ('Attr', 'Type', 'Comment', 'CXXCtorInitializer')
OF_OTHERS = ('CXXFunctionalCastExpr', 'CXXTemporaryObjectExpr', 'CXXNewExpr')
RECORDS = ('CXXRecordDecl', 'ClassTemplateSpecializationDecl')
MEMBERS = ('CXXMethodDecl', 'CXXConstructorDecl', 'AccessSpecDecl', 'CXXThisExpr')
DERIVED = '*'
HOLDERS = ('LinkageSpecDecl', 'NamespaceDecl')
NAMED = (*FUNCTIONS, *RECORDS, *HOLDERS, 'FunctionTemplateDecl', 'ClassTemplateDecl')


def in_macro(node):
    return is_macro(node.get('range', {}).get('begin', {})) or is_macro(node.get('loc', {}))


def is_of_others(node, kind):
    if kind == 'CXXNewExpr':
        return bool(node.get('isPlacement'))
    return node.get('castKind', 'ConstructorConversion') == 'ConstructorConversion'


def owner_of(node, name):
    return DERIVED if node.get('bases') else name


class Reader:
    def __init__(self, root):
        self.root, self.path = root, None
        self.faults, self.names, self.calls, self.called = [], {}, [], None

    def declared(self, top):
        left = [(top, ((), (), False), '', False)]
        while left:
            node, around, owner, ours = left.pop()
            if node is None:
                self.templated(around, owner)
                continue
            around, owner = self.named(node, around, owner)
            if node['kind'] == 'FunctionTemplateDecl':
                left.append((None, node, owner, ours))
            ours = ours or node['kind'] not in HOLDERS and bool(project_path(node.get('loc', {}), self.root))
            left += [(one, around, owner, ours) for one in reversed(children(node))
                     if one['kind'] in NAMED or ours and not one.get('isImplicit')]

    def templated(self, node, owner):
        name = node.get('name', '')
        self.names[node['id']] = next((self.names[one['id']] for one in children(node) if one.get('id') in self.names),
                                      (name, name, owner))

    def named(self, node, around, owner):
        kind, name = node['kind'], whole_name(node)
        spaces, outer, inside = around
        if kind in FUNCTIONS:
            static, whole = inside or kind == 'FunctionDecl' and is_static(node), '::'.join([*spaces, name])
            key = key_of(project_path(node.get('loc', {}), self.root), whole, static)
            self.names[node.get('id')] = self.names.get(node.get('previousDecl'), (key, whole, owner))
            around = ((*spaces, name), (*spaces, name), True)
        elif kind == 'FriendDecl':
            around, owner = (outer, outer, inside), ''
        elif name and kind == 'NamespaceDecl':
            around, owner = ((*spaces, name), (*spaces, name), inside), owner_of(node, name)
        elif name and kind in RECORDS:
            around, owner = ((*spaces, name), outer, inside), owner_of(node, name)
        return around, owner

    def read(self, top):
        left = [(top, '')]
        while left:
            node, owner = left.pop()
            if not node.get('isImplicit') and 'TemplateInstantiationPattern' not in node \
                    and not node['kind'].endswith(IMPLICIT):
                owner = self.read_node(node, owner)
                left += [(one, owner) for one in reversed(children(node))]

    def read_node(self, node, owner):
        kind = node['kind']
        owner = owner_of(node, node.get('name', '')) if kind in RECORDS else self.names.get(
            node.get('id'), ('', '', owner))[2]
        if not in_macro(node) and kind not in ALLOWED and not (kind in OF_OTHERS and is_of_others(node, kind)):
            self.faults.append((self.path, offset_of(node), kind, owner if kind in MEMBERS else ''))
        if kind in FUNCTIONS and has_body(node):
            key, name, _ = self.names[node['id']]
            self.called.function(node, self.path, key != name)
            self.calls += [(self.path, offset_of(one), *self.names[one['referencedMemberDecl']][1:])
                           for one in every_part(node) if one.get('referencedMemberDecl') in self.names]
        return owner


def found_in(root, _, tree):
    reader, waiting = Reader(root), children(tree)
    for node in waiting:
        reader.declared(node)
    tops = below(children(tree), HOLDERS)
    called = reader.called = Calls(root, reader.names, tops)
    for node in tops:
        if project_path(node.get('loc', {}), root):
            called.declared(node)
    while waiting:
        node = waiting.pop(0)
        reader.path = project_path(node.get('loc', {}), root)
        if reader.path:
            reader.read(node)
        elif node['kind'] in HOLDERS:
            waiting += children(node)
    for node in tops:
        if node['kind'] == 'VarDecl' and project_path(node.get('loc', {}), root):
            called.read(node)
    return [reader.faults, reader.called.facts(), reader.calls]
